#!/usr/bin/env python3
"""Verificacion automatizada de instalacion limpia del candidato ``s08@e18``.

El verificador clona el repositorio versionado, crea un entorno virtual
aislado, instala el lockfile documentado, valida todos los hashes, arranca el
servicio con ``MODEL_VARIANT=s08@e18``, envia solicitudes sinteticas
dirigidas, comprueba ``/health``, ``/model-info`` y la version servida, y
repite la comprobacion tras reiniciar el proceso.

No entrena, no recalibra, no lee etiquetas, no usa datos reales y no ejecuta
carga sostenida. Toda la salida queda en ``evidence/produccion/reproducibilidad/``.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shlex
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

REPRO_ID = "REPRO-S08-E18-LIMPIO-2026-11-29"
CANDIDATE_VARIANT = "s08@e18"
SERVICE_TOKEN = "repro-s08-e18-token-20261129"
TOKEN_HEADER = "X-ML-Service-Token"
ARTIFACT_VERSION = "s08_e18_lab/0.1.0"
ARTIFACT_DIRNAME = "s08_e18_lab_0.1.0"
EXPECTED_PYTHON = "3.14.3"
EXPECTED_IDENTITY = {
    "name": CANDIDATE_VARIANT,
    "run_id": "s08_meta_logistic_oof__63aa74ef74ed",
    "config_hash": "bc3b7c0c97e3f61447465a2658021aacc306cfdc83bc493dc9856449b023f066",
    "base_run_id": "e18_conf_full_hygiene__96463c5d184b",
    "base_config_hash": "96463c5d184b1f6fdf4754cde6fe461194d01de0e513ea77e73921f61e1c373c",
}
MANIFEST_REL = "evidence/produccion/reproducibilidad/manifiesto_servicio_s08_e18.json"
LOCK_REL = "fraud_detection_ml/requirements.s08-e18.lock.txt"
ML_REL = "fraud_detection_ml"
FORBIDDEN_PATTERNS = (
    # Ruta absoluta de Windows: requiere un segmento real tras la barra, para
    # no confundir el escape "\\n" de los literales de Python con una unidad.
    r"\b[A-Za-z]:\\(?:[^\\\n\r\"']+[\\/])+",
    r"file:///",
    r"/home/user/",
    r"backup_pre_deploy",
    r"with_run_in_executor",
    r"__pycache__",
    r"\.pytest_cache",
)
SYNTHETIC_TRANSACTIONS = (
    {
        "transaction_id": "repro-s08-e18-sintetica-001",
        "user_id": "repro-usuario-nuevo-001",
        "amount": 125.75,
        "timestamp": "2026-11-28T08:15:00Z",
        "country": "ES",
        "device_id": "repro-dispositivo-001",
        "merchant_id": "repro-comercio-001",
    },
    {
        "transaction_id": "repro-s08-e18-sintetica-002",
        "user_id": "repro-usuario-nuevo-001",
        "amount": 980.40,
        "timestamp": "2026-11-28T08:16:30Z",
        "country": "ES",
        "device_id": "repro-dispositivo-001",
        "merchant_id": "repro-comercio-002",
    },
    {
        "transaction_id": "repro-s08-e18-sintetica-003",
        "user_id": "repro-usuario-nuevo-002",
        "amount": 49.90,
        "timestamp": "2026-11-28T09:00:00Z",
        "country": "CO",
        "device_id": "repro-dispositivo-002",
        "merchant_id": "repro-comercio-003",
    },
)


class VerificationError(RuntimeError):
    """Fallo de una comprobacion; se registra antes de propagarse."""


class Recorder:
    """Registra comandos, salidas y comprobaciones en un log unico."""

    def __init__(self, log_path: Path) -> None:
        self.log_path = log_path
        self.lines: list[str] = []
        self.checks: list[dict[str, Any]] = []
        self.note(f"ID: {REPRO_ID}")
        self.note(f"fecha_utc: {datetime.now(timezone.utc).isoformat()}")
        self.note(f"log: {log_path}")

    def note(self, text: str) -> None:
        self.lines.append(text)

    def section(self, title: str) -> None:
        self.lines.extend(["", f"=== {title} ==="])

    def command(
        self,
        args: Iterable[str],
        *,
        cwd: Path | None = None,
        check: bool = True,
        combine_stderr: bool = True,
    ) -> subprocess.CompletedProcess[str]:
        argv = [str(a) for a in args]
        self.note("$ " + shlex.join(argv) + (f"  # cwd={cwd}" if cwd else ""))
        proc = subprocess.run(
            argv,
            cwd=str(cwd) if cwd else None,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT if combine_stderr else subprocess.PIPE,
        )
        output = (proc.stdout or "").rstrip()
        if output:
            self.lines.append(output)
        self.lines.append(f"[exit={proc.returncode}]")
        if check and proc.returncode != 0:
            raise VerificationError(f"Comando fallido ({proc.returncode}): {shlex.join(argv)}")
        return proc

    def expect(self, name: str, condition: bool, detail: str = "") -> None:
        status = "OK" if condition else "FALLO"
        self.checks.append({"comprobacion": name, "estado": status, "detalle": detail})
        self.note(f"[{status}] {name}" + (f" — {detail}" if detail else ""))
        if not condition:
            raise VerificationError(f"{name}: {detail or 'condicion no cumplida'}")

    def observe(self, name: str, value: Any) -> None:
        self.note(f"[DATO] {name}: {json.dumps(value, ensure_ascii=False, sort_keys=True)}")

    def response(self, label: str, payload: dict[str, Any]) -> None:
        self.note(
            f"[HTTP] {label}: {json.dumps(payload, ensure_ascii=False, sort_keys=True)}"
        )

    def write(self) -> None:
        self.log_path.write_text("\n".join(self.lines) + "\n", encoding="utf-8")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def safe_path(root: Path, relative: str) -> Path:
    base = root.resolve()
    path = (root / relative).resolve()
    if not path.is_relative_to(base):
        raise VerificationError(f"Ruta fuera del clon: {relative!r}")
    return path


def parse_lock(path: Path) -> dict[str, str]:
    pins: dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if "==" not in line:
            raise VerificationError(f"Linea de lockfile no admitida: {line!r}")
        name, version = line.split("==", 1)
        pins[name.strip()] = version.strip()
    return pins


def normalize_name(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def header(headers: dict[str, str], name: str) -> str | None:
    target = name.lower()
    for key, value in headers.items():
        if key.lower() == target:
            return value
    return None


def http_request(
    rec: Recorder,
    base_url: str,
    method: str,
    path: str,
    payload: dict[str, Any] | None = None,
) -> tuple[int, dict[str, str], dict[str, Any]]:
    data = None
    headers = {"Accept": "application/json", TOKEN_HEADER: SERVICE_TOKEN}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(f"{base_url}{path}", data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            status = int(response.status)
            body_raw = response.read().decode("utf-8", errors="replace")
            resp_headers = {k: v for k, v in response.headers.items()}
    except urllib.error.HTTPError as exc:
        status = int(exc.code)
        body_raw = exc.read().decode("utf-8", errors="replace")
        resp_headers = {k: v for k, v in exc.headers.items()}
    try:
        body = json.loads(body_raw) if body_raw else {}
    except json.JSONDecodeError:
        body = {"_texto": body_raw}
    rec.response(f"{method} {path}", {"status": status, "headers": resp_headers, "body": body})
    return status, resp_headers, body


def wait_ready(rec: Recorder, base_url: str, proc: subprocess.Popen[str], label: str) -> dict[str, Any]:
    deadline = time.monotonic() + 180.0
    last: dict[str, Any] = {}
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            raise VerificationError(f"{label}: el proceso termino con exit={proc.returncode}")
        try:
            status, _headers, body = http_request(rec, base_url, "GET", "/health")
            last = body
            if status == 200 and body.get("model_loaded") is True and body.get("status") == "healthy":
                return body
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            pass
        time.sleep(1.0)
    raise VerificationError(f"{label}: /health no quedo listo en 180 s; ultimo={last!r}")


def start_service(
    rec: Recorder,
    clone: Path,
    venv_python: Path,
    port: int,
    log_path: Path,
    label: str,
) -> subprocess.Popen[str]:
    env = os.environ.copy()
    env["MODEL_VARIANT"] = CANDIDATE_VARIANT
    env["MODEL_VERSION"] = ARTIFACT_DIRNAME
    env["ML_AUTH_MODE"] = "token"
    env["ML_SERVICE_TOKEN"] = SERVICE_TOKEN
    env["PYTHONUNBUFFERED"] = "1"
    env.pop("PYTHONPATH", None)
    argv = [
        str(venv_python),
        "-m",
        "uvicorn",
        "src.inference.app:app",
        "--host",
        "127.0.0.1",
        "--port",
        str(port),
    ]
    rec.note("$ " + shlex.join(argv) + f"  # cwd={clone / ML_REL}  # log={log_path}")
    rec.note(
        "[ENV] MODEL_VARIANT=" + CANDIDATE_VARIANT
        + " MODEL_VERSION=" + ARTIFACT_DIRNAME
        + " ML_AUTH_MODE=token ML_SERVICE_TOKEN=<token sintetico local>"
    )
    handle = log_path.open("w", encoding="utf-8")
    proc = subprocess.Popen(
        argv,
        cwd=str(clone / ML_REL),
        env=env,
        stdout=handle,
        stderr=subprocess.STDOUT,
        text=True,
    )
    handle.close()
    return proc


def stop_service(rec: Recorder, proc: subprocess.Popen[str], label: str) -> None:
    if proc.poll() is None:
        rec.note(f"$ STOP {label}: terminate(pid={proc.pid})")
        proc.terminate()
        try:
            proc.wait(timeout=20)
        except subprocess.TimeoutExpired:
            rec.note(f"$ STOP {label}: kill(pid={proc.pid})")
            proc.kill()
            proc.wait(timeout=20)
    rec.note(f"[DATO] {label}_exit={proc.returncode}")


def verify_runtime_identity(rec: Recorder, clone: Path, serving_manifest: dict[str, Any]) -> None:
    rec.section("1. Artefactos versionados, hashes e identidad congelada")
    artifact_rel = f"{ML_REL}/artifacts/{ARTIFACT_DIRNAME}"
    manifest_path = safe_path(clone, f"{artifact_rel}/manifest.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    manifest_hash = sha256_file(manifest_path)
    stored_hash = safe_path(clone, f"{artifact_rel}/manifest.sha256").read_text(
        encoding="utf-8"
    ).strip().split()[0]
    rec.expect(
        "hash del manifiesto de artefactos",
        manifest_hash == stored_hash,
        f"calculado={manifest_hash} declarado={stored_hash}",
    )

    files = manifest.get("files") or {}
    mismatches: list[str] = []
    for name, expected in sorted(files.items()):
        path = safe_path(clone, f"{artifact_rel}/{name}")
        if not path.is_file():
            mismatches.append(f"{name}:ausente")
            continue
        actual = sha256_file(path)
        if actual != expected:
            mismatches.append(f"{name}:{actual}!={expected}")
    rec.expect(
        "todos los hashes de artefactos del manifiesto",
        not mismatches and len(files) >= 15,
        f"archivos={len(files)} desajustes={mismatches}",
    )

    candidate = manifest.get("candidate") or {}
    for key, expected in EXPECTED_IDENTITY.items():
        rec.expect(
            f"identidad candidato.{key}",
            candidate.get(key) == expected,
            f"observado={candidate.get(key)!r} esperado={expected!r}",
        )
    rec.expect(
        "version de artefactos congelada",
        manifest.get("artifact_version") == ARTIFACT_VERSION,
        f"observado={manifest.get('artifact_version')!r}",
    )
    rec.expect(
        "politica de laboratorio inactiva",
        manifest.get("production_policy_active") is False
        and (manifest.get("policy") or {}).get("thresholds_modified") is False
        and (manifest.get("calibrator") or {}).get("enabled") is False,
        "production_policy_active=false, thresholds_modified=false, calibrator.enabled=false",
    )
    rec.expect(
        "manifiesto de serving versionado",
        serving_manifest.get("id") == REPRO_ID
        and serving_manifest.get("candidate", {}).get("name") == CANDIDATE_VARIANT,
        f"id={serving_manifest.get('id')!r}",
    )

    code_hashes = serving_manifest.get("sha256") or {}
    code_mismatches: list[str] = []
    for relative, expected in sorted(code_hashes.items()):
        path = safe_path(clone, relative)
        if not path.is_file():
            code_mismatches.append(f"{relative}:ausente")
            continue
        actual = sha256_file(path)
        if actual != expected:
            code_mismatches.append(f"{relative}:{actual}!={expected}")
    rec.expect(
        "todos los hashes del manifiesto de serving",
        not code_mismatches and len(code_hashes) > 20,
        f"archivos={len(code_hashes)} desajustes={code_mismatches}",
    )

    thresholds = json.loads(safe_path(clone, f"{ML_REL}/configs/thresholds.json").read_text(encoding="utf-8"))
    rec.expect(
        "umbrales servidos sin cambio",
        thresholds.get("version") == "3.1.1"
        and thresholds.get("medium") == 0.05
        and thresholds.get("high") == 0.25
        and thresholds.get("critical") == 0.50
        and thresholds.get("anomaly_alert_threshold") == 0.70,
        f"version={thresholds.get('version')} bandas=0.05/0.25/0.50 alerta=0.70",
    )
    rec.expect(
        "hash del runtime congelado",
        sha256_file(safe_path(clone, f"{ML_REL}/src/inference/lab_s08_runtime.py"))
        == (manifest.get("code") or {}).get("runtime_module_sha256"),
        "manifest.json:code.runtime_module_sha256",
    )


def verify_tracked_layout(rec: Recorder, clone: Path, serving_manifest: dict[str, Any]) -> None:
    rec.section("2. Solo archivos versionados; sin cachés ni carpetas locales")
    head = rec.command(["git", "-C", str(clone), "rev-parse", "HEAD"]).stdout.strip()
    rec.observe("HEAD_clon", head)
    status = rec.command(
        ["git", "-C", str(clone), "status", "--porcelain", "--untracked-files=all"]
    ).stdout.strip()
    rec.expect("clon limpio antes de crear el entorno", status == "", f"status={status!r}")

    required = sorted(serving_manifest.get("sha256") or {})
    required.extend(
        [
            LOCK_REL,
            f"{ML_REL}/src/inference/candidate_s08.py",
            f"{ML_REL}/src/inference/service.py",
            f"{ML_REL}/src/inference/app.py",
            f"{ML_REL}/src/inference/ops.py",
            f"{ML_REL}/src/inference/lab_s08_runtime.py",
            f"{ML_REL}/src/experiment_lab/features.py",
            f"{ML_REL}/src/experiment_lab/errors.py",
            f"{ML_REL}/train.py",
        ]
    )
    untracked: list[str] = []
    for relative in sorted(set(required)):
        proc = rec.command(
            ["git", "-C", str(clone), "ls-files", "--error-unmatch", "--", relative],
            check=False,
        )
        if proc.returncode != 0:
            untracked.append(relative)
    rec.expect(
        "todos los archivos necesarios estan en HEAD",
        not untracked,
        f"ausentes_en_HEAD={untracked}",
    )

    # `experiments/lab_runs/rm21_after/` contiene dos archivos versionados sin
    # relacion con el candidato; no se excluye. Solo se rechazan rutas locales
    # que no pueden estar presentes en un clon limpio.
    forbidden_dirs = (
        f"{ML_REL}/backup_pre_deploy",
        f"{ML_REL}/data/processed",
        f"{ML_REL}/venv",
        f"{ML_REL}/.venv",
        f"{ML_REL}/src/inference/app.py.with_run_in_executor",
    )
    present = [rel for rel in forbidden_dirs if (clone / rel).exists()]
    rec.expect(
        "sin dependencia de carpetas locales o copias no versionadas",
        not present,
        f"presentes={present}",
    )
    caches = [
        str(path.relative_to(clone))
        for path in clone.rglob("__pycache__")
        if ".git" not in path.parts
    ]
    rec.expect("sin __pycache__ en el clon", not caches, f"encontrados={caches[:10]}")

    offending: list[str] = []
    patterns = [re.compile(p) for p in FORBIDDEN_PATTERNS]
    verifier_rel = f"{ML_REL}/scripts/verificar_instalacion_limpia.py"
    for relative in sorted(set(required)):
        # El verificador contiene literalmente los patrones que busca; el
        # manifiesto de artefactos documenta procedencia sin leerla en runtime.
        if relative == verifier_rel or relative.startswith(f"{ML_REL}/artifacts/"):
            continue
        path = safe_path(clone, relative)
        if not path.is_file():
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if any(pattern.search(line) for pattern in patterns):
                offending.append(f"{relative}:{number}")
    rec.expect(
        "sin rutas absolutas ni referencias a cache en el codigo versionado",
        not offending,
        f"ocurrencias={offending[:20]}",
    )


def prepare_environment(rec: Recorder, clone: Path, temp_root: Path) -> tuple[Path, dict[str, str], dict[str, Any]]:
    rec.section("3. Entorno aislado y dependencias documentadas")
    venv_dir = Path(tempfile.mkdtemp(prefix="zf_s08_e18_venv_", dir=str(temp_root))) / "venv"
    rec.command([sys.executable, "-m", "venv", str(venv_dir)])
    venv_python = venv_dir / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    rec.expect("python del entorno aislado", venv_python.is_file(), str(venv_python))
    rec.command([str(venv_python), "-m", "pip", "--version"])
    rec.command(
        [
            str(venv_python),
            "-m",
            "pip",
            "install",
            "--disable-pip-version-check",
            "--no-input",
            "-r",
            str(safe_path(clone, LOCK_REL)),
        ]
    )
    rec.command([str(venv_python), "-m", "pip", "check"])

    pins = parse_lock(safe_path(clone, LOCK_REL))
    probe = (
        "import json,sys,importlib.metadata as m;"
        "d={};"
        "[d.__setitem__((x.metadata.get('Name') or '').lower(),x.version) for x in m.distributions()];"
        "print(json.dumps({'python':'.'.join(map(str,sys.version_info[:3])),'versions':d}))"
    )
    probe_out = rec.command([str(venv_python), "-c", probe]).stdout.strip().splitlines()[-1]
    observed = json.loads(probe_out)
    rec.expect(
        "version exacta de Python",
        observed["python"] == EXPECTED_PYTHON,
        f"observada={observed['python']} esperada={EXPECTED_PYTHON}",
    )
    installed = {normalize_name(k): v for k, v in observed["versions"].items()}
    bad = [
        f"{name}=={version}!={installed.get(normalize_name(name))}"
        for name, version in sorted(pins.items())
        if installed.get(normalize_name(name)) != version
    ]
    rec.expect(
        "todas las dependencias del lockfile instaladas",
        not bad,
        f"paquetes={len(pins)} desajustes={bad}",
    )
    rec.observe("versiones_instaladas", pins)
    return venv_python, pins, observed


def check_contract(rec: Recorder, health: dict[str, Any], model_info: dict[str, Any], label: str) -> None:
    contract = health.get("feature_contract") or {}
    rec.expect(
        f"{label}: health sirve el candidato explicito",
        health.get("status") == "healthy"
        and health.get("model_loaded") is True
        and health.get("model_variant") == CANDIDATE_VARIANT
        and health.get("load_error") is None,
        f"status={health.get('status')!r} variant={health.get('model_variant')!r} error={health.get('load_error')!r}",
    )
    rec.expect(
        f"{label}: contrato de 19 features y 4 entradas del meta",
        contract.get("artifact_version") == ARTIFACT_VERSION
        and contract.get("variant") == CANDIDATE_VARIANT
        and contract.get("base_feature_count") == 19
        and contract.get("meta_input_count") == 4
        and contract.get("policy_active") is False
        and contract.get("calibrator_enabled") is False,
        json.dumps(contract, ensure_ascii=False, sort_keys=True),
    )
    rec.expect(
        f"{label}: model-info y version servida",
        model_info.get("status") == "ready"
        and model_info.get("model_variant") == CANDIDATE_VARIANT
        and model_info.get("model_version") == ARTIFACT_VERSION
        and model_info.get("calibrator_enabled") is False
        and model_info.get("load_error") is None
        and (model_info.get("policy") or {}).get("thresholds_version") == "3.1.1",
        f"model_version={model_info.get('model_version')!r} variant={model_info.get('model_variant')!r}",
    )


def check_prediction(rec: Recorder, status: int, headers: dict[str, str], body: dict[str, Any], label: str) -> dict[str, Any]:
    rec.expect(f"{label}: POST /predict devuelve 200", status == 200, f"status={status} body={body!r}")
    rec.expect(
        f"{label}: cuerpo con version del candidato",
        body.get("model_version") == ARTIFACT_VERSION
        and body.get("risk_level") in ("LOW", "MEDIUM", "HIGH", "CRITICAL")
        and isinstance(body.get("fraud_probability"), (int, float))
        and isinstance(body.get("anomaly_score"), (int, float)),
        f"model_version={body.get('model_version')!r} risk_level={body.get('risk_level')!r}",
    )
    meta = header(headers, "X-S08-Meta-Score")
    rec.expect(
        f"{label}: cabeceras de identidad y politica",
        header(headers, "X-Model-Variant") == CANDIDATE_VARIANT
        and header(headers, "X-Model-Version") == ARTIFACT_VERSION
        and header(headers, "X-Feature-Contract") == f"{ARTIFACT_VERSION}:19"
        and header(headers, "X-Policy-Version") == "3.1.1"
        and header(headers, "X-Calibrator-Enabled") == "false"
        and meta is not None,
        f"variant={header(headers, 'X-Model-Variant')!r} meta={meta!r}",
    )
    return {
        "transaction_id": body.get("transaction_id"),
        "fraud_probability": body.get("fraud_probability"),
        "anomaly_score": body.get("anomaly_score"),
        "risk_score": body.get("risk_score"),
        "risk_level": body.get("risk_level"),
        "meta_score_header": meta,
    }


def run_service_cycle(
    rec: Recorder,
    clone: Path,
    venv_python: Path,
    evidence_dir: Path,
    tag: str,
    port: int,
    label: str,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    service_log = evidence_dir / f"servicio_{label}_{tag}.log"
    if service_log.exists():
        raise VerificationError(f"Ya existe el archivo de evidencia: {service_log}")
    proc = start_service(rec, clone, venv_python, port, service_log, label)
    base_url = f"http://127.0.0.1:{port}"
    try:
        health = wait_ready(rec, base_url, proc, label)
        _s, _h, ready = http_request(rec, base_url, "GET", "/ready")
        rec.expect(f"{label}: /ready 200", ready.get("status") == "ready", f"body={ready!r}")
        _s, _h, model_info = http_request(rec, base_url, "GET", "/model-info")
        check_contract(rec, health, model_info, label)

        signatures: list[dict[str, Any]] = []
        for index, payload in enumerate(SYNTHETIC_TRANSACTIONS, 1):
            status, headers, body = http_request(rec, base_url, "POST", "/predict", payload)
            signatures.append(
                check_prediction(rec, status, headers, body, f"{label}/sintetica-{index}")
            )
        return {"health": health, "model_info": model_info, "ready": ready}, signatures
    finally:
        stop_service(rec, proc, label)
        rec.note(f"--- Salida del servicio {label} ({service_log.name}) ---")
        rec.note(service_log.read_text(encoding="utf-8", errors="replace").rstrip() or "(sin salida)")


def verify(rec: Recorder, args: argparse.Namespace) -> dict[str, Any]:
    repo = args.repo.resolve()
    rec.section("0. Preparacion del clon limpio")
    rec.expect("repositorio de origen", repo.is_dir(), str(repo))
    head_source = rec.command(["git", "-C", str(repo), "rev-parse", "HEAD"]).stdout.strip()

    temp_root = Path(args.temp_root).resolve() if args.temp_root else Path(tempfile.gettempdir())
    temp_root.mkdir(parents=True, exist_ok=True)
    workspace = Path(tempfile.mkdtemp(prefix="zf_s08_e18_repro_", dir=str(temp_root)))
    clone = workspace / "clone"
    rec.command(["git", "clone", "--quiet", "--no-local", str(repo), str(clone)])
    rec.expect("clon creado", (clone / ".git").is_dir(), str(clone))
    # El repositorio versiona .gitattributes con eol=lf para texto; se fuerza
    # ademas en el clon para que los hashes no dependan del core.autocrlf local.
    rec.command(["git", "-C", str(clone), "config", "core.autocrlf", "false"])
    rec.command(["git", "-C", str(clone), "checkout", "--", "."])
    rec.observe("HEAD_origen", head_source)

    serving_path = safe_path(clone, MANIFEST_REL)
    rec.expect(
        "manifiesto de serving presente en el clon",
        serving_path.is_file(),
        str(MANIFEST_REL),
    )
    serving_manifest = json.loads(serving_path.read_text(encoding="utf-8"))
    verify_runtime_identity(rec, clone, serving_manifest)
    verify_tracked_layout(rec, clone, serving_manifest)
    venv_python, pins, observed = prepare_environment(rec, clone, Path(tempfile.gettempdir()))

    rec.section("4. Arranque explicito con MODEL_VARIANT=s08@e18")
    port = free_port()
    rec.observe("puerto_tcp_local", port)
    first, first_signatures = run_service_cycle(
        rec, clone, venv_python, args.evidence_dir, args.tag, port, "arranque"
    )

    rec.section("5. Reinicio del servicio con la misma configuracion")
    port2 = free_port()
    rec.observe("puerto_tcp_local_tras_reinicio", port2)
    second, second_signatures = run_service_cycle(
        rec, clone, venv_python, args.evidence_dir, args.tag, port2, "reinicio"
    )
    rec.expect(
        "tras reiniciar: health y model-info siguen en el candidato",
        second["health"].get("model_variant") == CANDIDATE_VARIANT
        and second["model_info"].get("model_version") == ARTIFACT_VERSION
        and second["ready"].get("status") == "ready",
        "variant=s08@e18 version=s08_e18_lab/0.1.0 ready=200",
    )
    rec.expect(
        "tras reiniciar: solicitudes sinteticas reproducen la misma señal",
        first_signatures == second_signatures,
        f"primera={first_signatures[0]} segunda={second_signatures[0]}",
    )

    return {
        "id": REPRO_ID,
        "resultado": "PASS",
        "head_origen": head_source,
        "head_clon": rec.command(["git", "-C", str(clone), "rev-parse", "HEAD"]).stdout.strip(),
        "workspace_aislado": str(clone),
        "python": observed["python"],
        "dependencias": pins,
        "hashes_artefactos": len(json.loads(safe_path(clone, f"{ML_REL}/artifacts/{ARTIFACT_DIRNAME}/manifest.json").read_text(encoding="utf-8")).get("files") or {}),
        "hashes_servicio": len(serving_manifest.get("sha256") or {}),
        "arranque": first,
        "reinicio": second,
        "solicitudes_sinteticas": {"arranque": first_signatures, "reinicio": second_signatures},
        "comprobaciones": rec.checks,
    }


def build_parser(default_repo: Path, default_evidence: Path) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=default_repo, help="Raiz del repositorio versionado")
    parser.add_argument(
        "--evidence-dir",
        type=Path,
        default=default_evidence,
        help="Directorio de evidencia",
    )
    parser.add_argument("--tag", default=None, help="Sufijo unico para los archivos de evidencia")
    parser.add_argument("--temp-root", default=None, help="Directorio base para clon y venv aislados")
    return parser


def main() -> int:
    script_path = Path(__file__).resolve()
    default_repo = script_path.parents[2]
    default_evidence = default_repo / "evidence" / "produccion" / "reproducibilidad"
    args = build_parser(default_repo, default_evidence).parse_args()
    args.evidence_dir = args.evidence_dir.resolve()
    args.evidence_dir.mkdir(parents=True, exist_ok=True)
    tag = args.tag or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    args.tag = tag
    log_path = args.evidence_dir / f"02_instalacion_limpia_{tag}.log"
    summary_path = args.evidence_dir / f"03_instalacion_limpia_{tag}.json"
    for path in (log_path, summary_path):
        if path.exists():
            print(f"ERROR: no se sobrescribira {path}", file=sys.stderr)
            return 2

    rec = Recorder(log_path)
    summary: dict[str, Any] = {
        "id": REPRO_ID,
        "resultado": "FAIL",
        "fecha_utc": datetime.now(timezone.utc).isoformat(),
        "log": str(log_path),
        "resumen": str(summary_path),
        "error": None,
    }
    try:
        details = verify(rec, args)
        summary.update(details)
    except Exception as exc:  # noqa: BLE001 - se registra y se reporta como fallo acotado
        summary["error"] = f"{type(exc).__name__}: {exc}"
        rec.note(f"[ERROR] {summary['error']}")
    finally:
        rec.write()
        summary["comprobaciones"] = rec.checks
        summary_path.write_text(
            json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
    print(f"resultado={summary['resultado']}")
    print(f"log={log_path}")
    print(f"resumen={summary_path}")
    if summary["error"]:
        print(f"error={summary['error']}", file=sys.stderr)
    return 0 if summary["resultado"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
