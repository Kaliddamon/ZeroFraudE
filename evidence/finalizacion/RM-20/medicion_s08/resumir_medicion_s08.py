"""Validacion final de la medicion s08: hashes, conteos percentiles y desglose.

No modifica resultados; solo imprime un resumen compacto y senala
inconsistencias. Se ejecuta despues de medir_latencia_s08.py.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
E = Path(__file__).resolve().parent
ML = ROOT / "fraud_detection_ml"
ART = ML / "artifacts" / "s08_e18_lab_0.1.0"
EXPECTED = {
    "base_sha256": "a0de9bb0643cf6f2009226d10dc7949c78a43d54541257d0fa89d92155afbd47",
    "if_sha256": "7a8e147e1cb12b5cc6069857d16390c46142b85aa498d46d223a0d4823c7a56c",
    "meta_sha256": "cc4ddf44fdfaf88492b2d018e4aab6cc86ff56227a8af5f29282451bb9565915",
    "calibrator_sha256": "7952b11edac32a6f50b3d9da4d56fd810ed46c129f5c5fefae2bf205dafc79fb",
}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fmt(stat: dict) -> str:
    if not stat or stat.get("n", 0) == 0:
        return "n=0"
    return (f"n={stat['n']} p50={stat['p50_ms']:.3f} "
            f"p95={stat['p95_ms']:.3f} max={stat['max_ms']:.3f}")


def main() -> int:
    pre = json.loads((E / "preflight_s08.json").read_text(encoding="utf-8"))
    method = json.loads((E / "metodo_s08.json").read_text(encoding="utf-8"))
    res = json.loads((E / "resultados_s08.json").read_text(encoding="utf-8"))
    raw = json.loads((E / "crudos_s08.json").read_text(encoding="utf-8"))
    problems = []
    if not pre.get("passed"):
        problems.append("preflight no paso")
    manifest_hash = sha(ART / "manifest.json")
    if manifest_hash != method.get("manifest_sha256"):
        problems.append(f"manifiesto cambio: {manifest_hash} != {method.get('manifest_sha256')}")
    if sha(ML / "src/inference/lab_s08_runtime.py") != method.get("runtime_module_sha256"):
        problems.append("cambio el modulo del runtime")
    if len(res["configs"]) != 2 or len(raw["configs"]) != 2:
        problems.append("no hay dos configuraciones")
    for cfg in res["configs"]:
        name = cfg["config"]["name"]
        bad = {k: {"server": cfg["health"].get(k), "esperado": v}
               for k, v in EXPECTED.items() if cfg["health"].get(k) != v}
        if bad:
            problems.append(f"{name}: hashes de ruta {bad}")
        if cfg["health"].get("calibration_enabled") != cfg["config"]["calibration_enabled"]:
            problems.append(f"{name}: calibrador no coincide con configuracion")
        for level, stats in cfg["levels"].items():
            if stats["measured_requests"] != 240:
                problems.append(f"{name}/{level}: {stats['measured_requests']} medidos")
            if stats["warmup_requests"] != 20:
                problems.append(f"{name}/{level}: {stats['warmup_requests']} calentamiento")
            if stats["errors"] != stats["timeouts"]:
                problems.append(f"{name}/{level}: errores={stats['errors']} no coinciden con timeouts={stats['timeouts']}")
            if stats["http_latency"]["n"] + stats["timeouts"] != 240:
                problems.append(f"{name}/{level}: respuestas={stats['http_latency']['n']} + timeouts={stats['timeouts']} != 240")
    raw_names = [c["config"]["name"] for c in raw["configs"]]
    if raw_names != [c["config"]["name"] for c in res["configs"]]:
        problems.append("configuraciones de crudos y resultados no coinciden")

    print("ESTADO:", "OK" if not problems else "INCONSISTENTE")
    for p in problems:
        print("  PROBLEMA:", p)
    for cfg in res["configs"]:
        print("\nCONFIG:", cfg["config"]["name"], "calibracion=", cfg["config"]["calibration_enabled"])
        for level in ("1", "5", "10"):
            s = cfg["levels"][level]
            print(f"  c={level}: http {fmt(s['http_latency'])} | "
                  f"throughput={s['throughput_rps']:.3f}/s | "
                  f"errores={s['errors']} timeouts={s['timeouts']}")
            for comp in ("feature_preparation_ms", "base_model_ms", "if_model_ms",
                         "auxiliary_signals_ms", "meta_model_ms", "policy_ms",
                         "calibration_ms", "serialization_ms", "server_total_ms"):
                print(f"    {comp}: {fmt(s[comp])}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
