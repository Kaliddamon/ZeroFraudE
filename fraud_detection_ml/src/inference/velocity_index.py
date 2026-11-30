"""Indice inmutable de historial para velocity en la ruta s08@e18.

El calculo de velocity de ``train._compute_velocity_with_history`` reconstruye
un diccionario por usuario recorriendo todo el historial con ``iterrows()`` en
cada llamada. En inferencia esa funcion se invoca dos veces por solicitud
(``FeatureBundle.transform`` y ``FeatureBundle.aux_signals``) sobre 30.380
filas, lo que explica la fase dominante medida en ``crudos/perfilar_fases.json``.

Este modulo prepara ese historial una sola vez y reutiliza el indice. Las
ventanas, el orden de agregacion y los valores devueltos son los mismos:

- historial ordenado por timestamp de forma estable (ignorando filas futuras),
- ventanas ``[t - W, t)`` con ``t`` excluido,
- ``amount_sum_1h`` sumado en el mismo orden cronologico,
- recuento de merchants/countries distintos en ``[t - 24h, t)``.

No modifica artefactos, transformadores, Platt, bandas, umbrales ni acciones.
"""
from __future__ import annotations

import bisect
from typing import Any, Dict, List, Sequence, Tuple

import numpy as np
import pandas as pd

VELOCITY_COLUMNS: Tuple[str, ...] = (
    "tx_count_5min",
    "tx_count_1h",
    "tx_count_24h",
    "amount_sum_1h",
    "unique_merchants_24h",
    "unique_countries_24h",
)

_HISTORY_COLUMNS = ("user_id", "timestamp", "amount", "merchant_id", "country")
_NS_5MIN = int(pd.Timedelta(minutes=5).value)
_NS_1H = int(pd.Timedelta(hours=1).value)
_NS_24H = int(pd.Timedelta(hours=24).value)


class VelocityIndex:
    """Indice de solo lectura construido una vez desde el historial congelado."""

    def __init__(self, history: pd.DataFrame) -> None:
        absent = [c for c in _HISTORY_COLUMNS if c not in history.columns]
        if absent:
            raise ValueError(f"Historial de velocity sin columnas: {absent}")
        self._history = history
        stamps = pd.to_datetime(history["timestamp"], utc=True)
        # Un NaT no tiene equivalente total en el indice numerico; se delega
        # a la implementacion original para conservar su comportamiento.
        self._usable = not bool(stamps.isna().any())
        self._by_user: Dict[str, Tuple[List[int], List[float], List[str], List[str]]] = {}
        if not self._usable:
            return

        ns = stamps.astype("int64").to_numpy()
        order = np.argsort(ns, kind="stable")
        users = history["user_id"].astype(str).to_numpy()[order]
        amounts = history["amount"].to_numpy()[order]
        merchants = history["merchant_id"].astype(str).to_numpy()[order]
        countries = history["country"].astype(str).to_numpy()[order]

        for pos in range(len(order)):
            uid = str(users[pos])
            entry = self._by_user.get(uid)
            if entry is None:
                entry = ([], [], [], [])
                self._by_user[uid] = entry
            entry[0].append(int(ns[order[pos]]))
            entry[1].append(float(amounts[pos]))
            entry[2].append(str(merchants[pos]))
            entry[3].append(str(countries[pos]))

    def compute(self, target: pd.DataFrame) -> pd.DataFrame:
        """Devuelve las seis columnas de velocity para ``target``."""
        if not self._usable:
            from train import _compute_velocity_with_history

            original = _compute_velocity_with_history(self._history, target)
            return original.loc[:, list(VELOCITY_COLUMNS)]

        stamps = pd.to_datetime(target["timestamp"], utc=True)
        users = target["user_id"].astype(str).tolist()
        values: Dict[str, List[Any]] = {c: [] for c in VELOCITY_COLUMNS}

        for i, uid in enumerate(users):
            stamp = stamps.iloc[i]
            entry = self._by_user.get(uid)
            if entry is None or pd.isna(stamp):
                for col in VELOCITY_COLUMNS:
                    values[col].append(0 if col != "amount_sum_1h" else 0.0)
                continue

            times, amounts, merchants, countries = entry
            now = int(stamp.value)
            hi = bisect.bisect_left(times, now)
            i5 = bisect.bisect_left(times, now - _NS_5MIN)
            i1 = bisect.bisect_left(times, now - _NS_1H)
            i24 = bisect.bisect_left(times, now - _NS_24H)

            total_1h = 0.0
            for amount in amounts[i1:hi]:  # mismo orden que la suma original
                total_1h += amount

            values["tx_count_5min"].append(hi - i5)
            values["tx_count_1h"].append(hi - i1)
            values["tx_count_24h"].append(hi - i24)
            values["amount_sum_1h"].append(total_1h)
            values["unique_merchants_24h"].append(len(set(merchants[i24:hi])))
            values["unique_countries_24h"].append(len(set(countries[i24:hi])))

        return pd.DataFrame(values, index=target.index)
