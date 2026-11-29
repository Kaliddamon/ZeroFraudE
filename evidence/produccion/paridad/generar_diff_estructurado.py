"""Genera el diff estructurado a partir de resultados_paridad.json."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_RESULT = ROOT / "evidence" / "produccion" / "paridad" / "resultados_paridad.json"
DEFAULT_OUT = ROOT / "evidence" / "produccion" / "paridad" / "diff_estructurado.csv"
COLUMNS = [
    "campo",
    "valor esperado",
    "valor observado",
    "ruta de código",
    "severidad",
    "efecto posible",
    "forma de verificación",
]


def fmt(value: Any) -> str:
    if isinstance(value, (list, tuple)):
        return ", ".join(str(item) for item in value)
    if isinstance(value, dict):
        return json.dumps(value, ensure_ascii=False, sort_keys=True)
    if isinstance(value, float):
        return repr(value)
    return str(value)


def build_rows(result: dict[str, Any]) -> list[dict[str, str]]:
    lab = result["contrato_laboratorio"]
    prod = result["contrato_productivo"]
    comp = result["comparaciones_por_fixture"]
    vel = result["verificacion_velocity"]
    absent = result["verificacion_ausentes_cold_start"]
    restart = result["verificacion_reinicio"]

    rows = [
        {
            "campo": "hashes de artefactos y código",
            "valor esperado": "sin diferencias respecto de los hashes congelados",
            "valor observado": (
                "sin diferencias"
                if not result["hashes_congelados_antes"] and not result["hashes_congelados_despues"]
                else fmt(result["hashes_congelados_antes"] + result["hashes_congelados_despues"])
            ),
            "ruta de código": "evidence/produccion/paridad/verificar_paridad.py::verify_frozen_hashes",
            "severidad": "INFORMATIVA" if not result["hashes_congelados_antes"] else "GRAVE",
            "efecto posible": "Ninguno si coinciden; invalida la comparación si cambian.",
            "forma de verificación": "verificar_paridad.py; test_hashes_congelados_no_cambiaron",
        },
        {
            "campo": "cantidad de features base",
            "valor esperado": lab["base_feature_count"],
            "valor observado": prod["model_feature_count"],
            "ruta de código": "src/inference/lab_s08_runtime.py::BASE_FEATURES; src/features/feature_pipeline.py::MODEL_FEATURES",
            "severidad": "GRAVE",
            "efecto posible": "El modelo base productivo no es el candidato congelado; los scores no son comparables.",
            "forma de verificación": "test_contrato_laboratorio_orden_y_cantidad; test_ruta_productiva_no_registra_laboratorio",
        },
        {
            "campo": "orden de features base",
            "valor esperado": fmt(lab["base_features"]),
            "valor observado": fmt(prod["model_features"]),
            "ruta de código": "src/inference/lab_s08_runtime.py::BASE_FEATURES; src/inference/service.py::predict",
            "severidad": "GRAVE",
            "efecto posible": "Cambia la asignación posicional de columnas y la salida de LightGBM/IF.",
            "forma de verificación": "test_contrato_laboratorio_orden_y_cantidad; resultados_paridad.json::diferencias_contrato",
        },
        {
            "campo": "is_cold_start en el vector del modelo base",
            "valor esperado": "presente como última columna, decisión [AUTOR-DEC-A]",
            "valor observado": "ausente en MODEL_FEATURES de 25 columnas",
            "ruta de código": "src/experiment_lab/features.py::_attach_extras; src/features/feature_pipeline.py::MODEL_FEATURES",
            "severidad": "GRAVE",
            "efecto posible": "El modelo productivo no puede consumir la señal incluida en el run congelado; corregirlo exige decisión de diseño, no un reordenamiento.",
            "forma de verificación": "test_ruta_productiva_no_registra_laboratorio; diff de listas",
        },
        {
            "campo": "cantidad y orden de entradas del meta",
            "valor esperado": f"{lab['meta_input_count']}: {fmt(lab['meta_inputs'])}",
            "valor observado": "0: FraudDetectionService no carga meta_model.joblib y no calcula logit(fraud_probability)",
            "ruta de código": "src/inference/lab_s08_runtime.py::META_INPUTS; src/inference/service.py::load/predict",
            "severidad": "GRAVE",
            "efecto posible": "No existe `meta_score` productivo; la decisión final no proviene del meta-modelo congelado.",
            "forma de verificación": "resultados_paridad.json::contrato_productivo.meta_model_loaded; test_serializacion_http_no_expone_senales_internas",
        },
        {
            "campo": "semántica de ausentes y defaults",
            "valor esperado": "imputer/encoder congelados del bundle sobre 19 features",
            "valor observado": "combined.get(col, 0.0) sobre 25 features y encoder en try/except con fallback 0.0",
            "ruta de código": "src/experiment_lab/features.py::transform; src/features/feature_pipeline.py::build_feature_vector_inference; src/inference/service.py::predict",
            "severidad": "GRAVE",
            "efecto posible": "Valores ausentes y categorías no vistas pueden resolverse distinto y alterar todos los scores.",
            "forma de verificación": "test_ausentes_y_cold_start; comparación de listas y código",
        },
        {
            "campo": "perfiles y estado de velocity",
            "valor esperado": "train_velocity_history.csv del bundle congelado para ventanas [t-W, t)",
            "valor observado": fmt(restart.get("child_report", {}) or result.get("child_report", {}).get("product_profile_stats", {})),
            "ruta de código": "src/experiment_lab/features.py::load; src/inference/service.py::predict; src/behavioral/profiler.py::get_behavioral_features",
            "severidad": "GRAVE",
            "efecto posible": "El servicio usa perfiles 3.0.0 y fallback recent_*; no está garantizada la paridad de velocity ni de desviación.",
            "forma de verificación": "resultados_paridad.json::verificacion_reinicio y child_report.product_profile_stats",
        },
        {
            "campo": "timestamps iguales",
            "valor esperado": "excluir transacción actual y transacciones simultáneas",
            "valor observado": (
                "verificado: inference y batch coinciden"
                if vel["inference_matches_expected"] and vel["batch_current_row_matches_expected"]
                else fmt(vel)
            ),
            "ruta de código": "src/features/temporal_features.py::add_velocity_features_batch/compute_velocity_for_inference",
            "severidad": "INFORMATIVA" if vel["inference_matches_expected"] else "GRAVE",
            "efecto posible": "Sin diferencia observada en el control acotado.",
            "forma de verificación": "test_velocity_timestamps_iguales_y_exclusion_actual; verificar_paridad.py::velocity_control",
        },
        {
            "campo": "exclusión de la transacción actual",
            "valor esperado": "historial elegible solo con timestamp < t",
            "valor observado": "verificado en las dos implementaciones de velocity",
            "ruta de código": "src/features/temporal_features.py",
            "severidad": "INFORMATIVA",
            "efecto posible": "Sin diferencia observada en el control acotado.",
            "forma de verificación": "test_velocity_timestamps_iguales_y_exclusion_actual",
        },
        {
            "campo": "ausentes y cold start de usuario nuevo",
            "valor esperado": "is_cold_start=1 y behavioral_deviation=0.0",
            "valor observado": fmt(absent["detail"]),
            "ruta de código": "src/experiment_lab/features.py::_cold_start_flags; src/behavioral/profiler.py::get_behavioral_features",
            "severidad": "INFORMATIVA" if absent["cold_start_exact"] and absent["deviation_within_tol"] else "GRAVE",
            "efecto posible": "Sin diferencia observada en el caso ausente controlado.",
            "forma de verificación": "test_ausentes_y_cold_start; verificar_paridad.py::verificacion_ausentes_cold_start",
        },
        {
            "campo": "is_cold_start sobre los 240 fixtures",
            "valor esperado": "igualdad exacta en cada fixture",
            "valor observado": f"{comp['is_cold_start_mismatch']}/{result['fixtures']['seleccionados']} banderas distintas",
            "ruta de código": "src/experiment_lab/features.py::_cold_start_flags; src/behavioral/profiler.py::get_behavioral_features; src/inference/service.py::predict",
            "severidad": "GRAVE" if comp["is_cold_start_mismatch"] else "INFORMATIVA",
            "efecto posible": "Cuarta entrada del meta y bandera HTTP divergen aunque el caso ausente aislado coincida.",
            "forma de verificación": "verificar_paridad.py::compare_rows; resultados_paridad.json::comparaciones_por_fixture.is_cold_start_mismatch",
        },
        {
            "campo": "fraud_probability por fixture",
            "valor esperado": "score del modelo base congelado, sin redondear en proceso",
            "valor observado": f"score productivo; n={comp['abs_fraud_probability']['n_above_tol']}/{result['fixtures']['seleccionados']} fuera de tolerancia, max_abs_diff={comp['abs_fraud_probability']['max']}",
            "ruta de código": "src/inference/lab_s08_runtime.py::predict; src/inference/service.py::predict",
            "severidad": "GRAVE" if comp["abs_fraud_probability"]["n_above_tol"] else "INFORMATIVA",
            "efecto posible": "La señal supervisada difiere y arrastra la banda y la fusión.",
            "forma de verificación": "verificar_paridad.py::compare_rows; resultados_paridad.json::filas",
        },
        {
            "campo": "anomaly_score por fixture",
            "valor esperado": "IF congelado sobre la matriz de 19 features",
            "valor observado": f"IF 3.0.0 sobre matriz de 25 features; n={comp['abs_anomaly_score']['n_above_tol']}/{result['fixtures']['seleccionados']} fuera de tolerancia, max_abs_diff={comp['abs_anomaly_score']['max']}",
            "ruta de código": "src/inference/lab_s08_runtime.py::predict; src/inference/service.py::predict",
            "severidad": "GRAVE" if comp["abs_anomaly_score"]["n_above_tol"] else "INFORMATIVA",
            "efecto posible": "Anomaly alert y la señal auxiliar del meta cambian.",
            "forma de verificación": "verificar_paridad.py::compare_rows; resultados_paridad.json::filas",
        },
        {
            "campo": "behavioral_deviation por fixture",
            "valor esperado": "desviación del perfil congelado del bundle",
            "valor observado": f"desviación del perfil productivo; n={comp['abs_behavioral_deviation']['n_above_tol']}/{result['fixtures']['seleccionados']} fuera de tolerancia, max_abs_diff={comp['abs_behavioral_deviation']['max']}",
            "ruta de código": "src/experiment_lab/features.py::aux_signals; src/behavioral/profiler.py::get_behavioral_features",
            "severidad": "GRAVE" if comp["abs_behavioral_deviation"]["n_above_tol"] else "INFORMATIVA",
            "efecto posible": "Cambia la tercera entrada del meta y las explicaciones.",
            "forma de verificación": "verificar_paridad.py::compare_rows; resultados_paridad.json::filas",
        },
        {
            "campo": "meta_score por fixture",
            "valor esperado": "sigmoid(meta_model) sobre las cuatro entradas congeladas, calculado en proceso",
            "valor observado": f"meta reconstruido con señales serializadas del servicio; n={comp['abs_meta_score']['n_above_tol']}/{result['fixtures']['seleccionados']} fuera de tolerancia, max_abs_diff={comp['abs_meta_score']['max']}",
            "ruta de código": "src/inference/lab_s08_runtime.py::score_meta_signals; src/inference/service.py::predict",
            "severidad": "GRAVE" if comp["abs_meta_score"]["n_above_tol"] else "INFORMATIVA",
            "efecto posible": "La ruta real no produce el score del candidato; no puede declararse paridad.",
            "forma de verificación": "verificar_paridad.py::compare_rows; resultados_paridad.json::filas",
        },
        {
            "campo": "banda de referencia por fixture",
            "valor esperado": "banda del manifiesto calculada sobre meta_score",
            "valor observado": f"risk_level productivo sobre risk_score; n={comp['reference_band_mismatch']}/{result['fixtures']['seleccionados']} distinto",
            "ruta de código": "src/inference/lab_s08_runtime.py::predict; src/risk/fusion.py::classify_risk",
            "severidad": "GRAVE" if comp["reference_band_mismatch"] else "INFORMATIVA",
            "efecto posible": "La categoría entregada al backend no corresponde a la ruta congelada.",
            "forma de verificación": "verificar_paridad.py::compare_rows; resultados_paridad.json::filas",
        },
        {
            "campo": "redondeo y campos HTTP",
            "valor esperado": "senales internas sin redondear; laboratorio expone base_feature_order y meta_input_order",
            "valor observado": f"PredictionOutput con {len(prod['output_fields'])} campos y redondeo a 4 decimales: {fmt(prod['output_fields'])}",
            "ruta de código": "src/validation/schemas.py::PredictionOutput; src/inference/service.py::predict",
            "severidad": "MEDIA",
            "efecto posible": "El cliente recibe menos trazabilidad y precisión que la ruta aislada.",
            "forma de verificación": "test_serializacion_http_no_expone_senales_internas",
        },
        {
            "campo": "política, bandas y acciones",
            "valor esperado": "política inactiva en laboratorio; bandas de referencia 3.1.1 sobre score del manifiesto; sin acciones activas",
            "valor observado": "política productiva activa sobre risk_score=fraud_probability; LOW/MEDIUM sin alerta, HIGH/CRITICAL con alerta; anomaly_alert separado",
            "ruta de código": "artifacts/s08_e18_lab_0.1.0/policy.json; configs/risk_fusion.yaml; configs/thresholds.json; src/inference/service.py::predict",
            "severidad": "DECISIÓN",
            "efecto posible": "Incluso con scores iguales, las acciones no serían equivalentes sin decidir C-040.",
            "forma de verificación": "estado_produccion.md §3 D-POL-01; resultado_integracion_s08.md; diff de configuración",
        },
        {
            "campo": "calibrador Platt",
            "valor esperado": "artefacto congelado cargado pero enabled=false",
            "valor observado": "no cargado ni aplicado por FraudDetectionService; decisión de promoción pendiente",
            "ruta de código": "artifacts/s08_e18_lab_0.1.0/manifest.json; src/inference/service.py",
            "severidad": "DECISIÓN",
            "efecto posible": "El score productivo queda sin la transformación diagnóstica de C-041.",
            "forma de verificación": "estado_cierre.md §C-041; verificar_paridad.py::child_report",
        },
        {
            "campo": "registro de ruta en app.py",
            "valor esperado": "ruta aislada registrada o sustituida por el candidato exacto con manifiesto",
            "valor observado": f"app_registers_lab_runtime={prod['app_registers_lab_runtime']}; model_version={prod['model_version']}",
            "ruta de código": "src/inference/app.py::lifespan/predict",
            "severidad": "GRAVE",
            "efecto posible": "El endpoint productivo no puede servir el candidato congelado.",
            "forma de verificación": "test_ruta_productiva_no_registra_laboratorio",
        },
        {
            "campo": "carga tras reinicio",
            "valor esperado": "mismo hash de archivo y mismo digest de perfiles tras cargar en otro proceso",
            "valor observado": f"hash_ok={restart['profile_hash_roundtrip_ok']}, valores_ok={restart['profile_values_roundtrip_ok']}",
            "ruta de código": "src/behavioral/profiler.py::save/load; evidence/produccion/paridad/verificar_paridad.py::run_child",
            "severidad": "INFORMATIVA" if restart["profile_hash_roundtrip_ok"] else "GRAVE",
            "efecto posible": "Sin diferencia observada en la persistencia controlada; no implica que los perfiles sean los del candidato.",
            "forma de verificación": "verificar_paridad.py::verificacion_reinicio",
        },
    ]
    return rows


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--result", type=Path, default=DEFAULT_RESULT)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    result = json.loads(args.result.read_text(encoding="utf-8"))
    rows = build_rows(result)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    print(f"DIFF_ESCRITO {args.out} filas={len(rows)}")


if __name__ == "__main__":
    main()
