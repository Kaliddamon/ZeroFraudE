"""
src/experiment_lab/__main__.py
==============================
Command line interface.

    python -m src.experiment_lab run --config experiments/lab_configs/baseline.yaml
    python -m src.experiment_lab compare --runs-root experiments/lab_runs
    python -m src.experiment_lab ablate --spec experiments/lab_configs/ablation_velocity.yaml
    python -m src.experiment_lab oof --config experiments/lab_configs/baseline.yaml --folds 5
    python -m src.experiment_lab program --phase all
    python -m src.experiment_lab fusion --base-run e01_lgbm_production_reference__<hash>
    python -m src.experiment_lab fingerprint --version 3.0.0

Test set evaluation additionally requires ``--allow-test`` **and**
``ZFE_LAB_ALLOW_TEST=1`` **and** ``allow_test: true`` in the config.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

from src.experiment_lab import __version__
from src.experiment_lab.config import load_config
from src.experiment_lab.cost_analysis import (
    load_scenarios_from_yaml,
    analyze_runs,
    write_analysis,
)
from src.experiment_lab.guards import DEFAULT_RUNS_ROOT, production_artifacts_fingerprint
from src.experiment_lab.registry import compare_runs, write_json


def _cmd_run(args: argparse.Namespace) -> int:
    from src.experiment_lab.runner import run_experiment

    cfg = load_config(args.config)
    result = run_experiment(
        cfg,
        runs_root=args.runs_root,
        allow_test=args.allow_test,
        overwrite=args.overwrite,
        verbose=True,
    )
    print(f"\n[lab] artifacts : {result.run_dir}")
    print(f"[lab] metrics   : {result.run_dir / 'metrics.json'}")
    print(f"[lab] test      : {result.metrics['test'].get('status')}")
    return 0


def _cmd_compare(args: argparse.Namespace) -> int:
    frame = compare_runs(
        runs_root=args.runs_root,
        run_ids=args.run_id or None,
        output=args.output,
        sort_by=args.sort_by,
    )
    if frame.empty:
        print("[lab] no hay corridas registradas todavia.")
        return 0
    with pd.option_context("display.max_columns", None, "display.width", 200):
        print(frame.to_string(index=False))
    if args.output:
        print(f"\n[lab] comparison CSV: {args.output}")
    return 0


def _cmd_report(args: argparse.Namespace) -> int:
    from src.experiment_lab.report import write_markdown_report

    path = write_markdown_report(runs_root=args.runs_root, output=args.output)
    print(f"[lab] informe markdown: {path}")
    return 0


def _cmd_summary(args: argparse.Namespace) -> int:
    from src.experiment_lab.guards import DEFAULT_RUNS_ROOT
    from src.experiment_lab.program import build_global_comparison

    output = args.output or str(Path(args.runs_root or DEFAULT_RUNS_ROOT) / "comparison_all.csv")
    frame = build_global_comparison(runs_root=args.runs_root, output=output)
    columns = [
        "name",
        "model_kind",
        "selected_threshold",
        "val_confirm_pr_auc",
        "val_confirm_precision",
        "val_confirm_recall",
        "val_confirm_fpr",
        "val_confirm_brier",
        "val_confirm_tp",
        "val_confirm_fp",
        "val_confirm_fn",
        "val_confirm_cost",
        "delta_pr_auc",
        "delta_cost",
        "added_tp",
        "added_fp",
    ]
    displayed = [column for column in columns if column in frame.columns]
    with pd.option_context("display.max_columns", None, "display.width", 240):
        print(frame[displayed].to_string(index=False))
    print(f"\n[lab] comparison CSV: {output}")
    return 0


def _cmd_ablate(args: argparse.Namespace) -> int:
    from src.experiment_lab.ablation import run_ablation

    frame, _ = run_ablation(
        args.spec,
        runs_root=args.runs_root,
        allow_test=args.allow_test,
        overwrite=args.overwrite,
        verbose=True,
    )
    with pd.option_context("display.max_columns", None, "display.width", 200):
        print(frame.to_string(index=False))
    return 0


def _cmd_oof(args: argparse.Namespace) -> int:
    from src.experiment_lab.oof import generate_oof_predictions, split_oof_by_time

    cfg = load_config(args.config)
    raw = pd.read_csv(cfg.data.resolved_source())
    oof = generate_oof_predictions(raw, cfg, n_folds=args.folds)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    oof.to_csv(output, index=False)
    meta_train, meta_select = split_oof_by_time(oof, args.fraction)
    write_json(
        output.with_suffix(".json"),
        {
            "config": str(args.config),
            "config_hash": cfg.config_hash(),
            "n_folds": args.folds,
            "n_oof": int(len(oof)),
            "n_meta_train": int(len(meta_train)),
            "n_meta_select": int(len(meta_select)),
            "score_range": [float(oof["oof_score"].min()), float(oof["oof_score"].max())],
            "note": "OOF restricted to the training partition; validation/test excluded.",
        },
    )
    print(f"[lab] OOF predictions: {output} ({len(oof)} rows)")
    return 0


def _cmd_program(args: argparse.Namespace) -> int:
    from src.experiment_lab.program import (
        run_program,
        select_spec,
        select_specs,
        write_matrix,
    )

    if args.dry_run:
        specs = (
            [select_spec(i) for i in args.experiment_id]
            if args.experiment_id else select_specs(args.phase)
        )
        for spec in specs:
            print(f"{spec.experiment_id:40s} [{spec.group}] {spec.question}")
        return 0

    outcome = run_program(
        phase=args.phase,
        runs_root=args.runs_root,
        overwrite=args.overwrite,
        verbose=True,
        fail_fast=args.fail_fast,
        experiment_ids=args.experiment_id or None,
    )
    frame = outcome["comparison"]
    if frame is not None and len(frame):
        columns = [
            "experiment_id", "val_confirm_pr_auc", "val_confirm_precision",
            "val_confirm_recall", "val_confirm_fpr", "val_confirm_brier",
            "val_confirm_cost", "val_confirm_tp", "val_confirm_fp",
            "val_confirm_fn", "delta_cost", "delta_pr_auc",
        ]
        displayed = [c for c in columns if c in frame.columns]
        with pd.option_context("display.max_columns", None, "display.width", 220):
            print(frame[displayed].to_string(index=False))
    if outcome["failures"]:
        print(f"\n[lab] {len(outcome['failures'])} experimento(s) fallido(s):")
        for failure in outcome["failures"]:
            print(f"  - {failure['experiment_id']}: {failure['error_type']}: {failure['error']}")
    write_matrix(Path(args.runs_root or DEFAULT_RUNS_ROOT) / "program_matrix.json")
    return 0 if not outcome["failures"] else 3


def _cmd_fusion(args: argparse.Namespace) -> int:
    from src.experiment_lab.fusion import run_fusion_study

    status = 0
    for base_run in args.base_run:
        try:
            outcome = run_fusion_study(
                base_run,
                runs_root=args.runs_root,
                architectures=args.arch or None,
                overwrite=args.overwrite,
                verbose=True,
            )
        except Exception as exc:  # noqa: BLE001 - CLI boundary, record per base run
            print(
                f"[lab] fusion fallida para {base_run}: {type(exc).__name__}: {exc}",
                file=sys.stderr,
            )
            status = 2
            continue
        rows = []
        for result in outcome["results"]:
            if result.get("status") != "created":
                continue
            confirm = result["val_confirm"]
            rows.append(
                {
                    "architecture": result["architecture"],
                    "precision": confirm["precision"],
                    "recall": confirm["recall"],
                    "fpr": confirm["false_positive_rate"],
                    "cost": confirm["total_cost"],
                    "tp": confirm["true_positives"],
                    "fp": confirm["false_positives"],
                    "fn": confirm["false_negatives"],
                }
            )
        if rows:
            with pd.option_context("display.max_columns", None, "display.width", 200):
                print(pd.DataFrame(rows).to_string(index=False))
    return status


def _cmd_run_e18_fusion(args: argparse.Namespace) -> int:
    """Entrena E18 desde cero y ejecuta una arquitectura de fusion sobre la base recién entrenada.

    Reutiliza run_experiment y run_fusion_study; no duplica lógica de
    entrenamiento ni de fusion. Crea directorios nuevos e isolados: si el
    run_id ya existe y --overwrite no se pasa, falla con RunExistsError.
    """
    from src.experiment_lab.fusion import run_fusion_study
    from src.experiment_lab.runner import run_experiment

    cfg = load_config(args.config)
    result = run_experiment(
        cfg,
        runs_root=args.runs_root,
        allow_test=args.allow_test,
        overwrite=args.overwrite,
        verbose=True,
    )
    print(f"\n[lab] E18 entrenamiento completo : {result.run_dir}")
    print(f"[lab] run_id                    : {result.run_id}")
    print(f"[lab] test                      : {result.metrics['test'].get('status')}")

    fusion_outcome = run_fusion_study(
        result.run_dir,
        runs_root=args.runs_root,
        architectures=[args.arch],
        overwrite=args.overwrite,
        verbose=True,
    )
    print(f"\n[lab] E18+fusion completo. Base : {result.run_id}")
    for res in fusion_outcome["results"]:
        print(
            f"  arquitectura={res['architecture']} "
            f"estado={res['status']} run_id={res.get('run_id')}"
        )
    return 0


def _cmd_fingerprint(args: argparse.Namespace) -> int:
    fingerprint = production_artifacts_fingerprint(args.version)
    print(json.dumps(
        {
            "path": fingerprint["path"],
            "exists": fingerprint["exists"],
            "digest": fingerprint["digest"],
            "n_files": len(fingerprint["files"]),
        },
        indent=2,
    ))
    return 0


def _add_e18_fusion_parser(
    sub, name: str, help_text: str, default_arch: str
) -> argparse.ArgumentParser:
    """Registra un comando compuesto E18 + fusion.

    Ambos comandos comparten la misma orquestacion (run_experiment +
    run_fusion_study) y solo difieren en el nombre, la ayuda y la
    arquitectura de fusion por defecto.
    """
    cmd = sub.add_parser(name, help=help_text)
    cmd.add_argument("--config", required=True)
    cmd.add_argument("--runs-root", default=str(DEFAULT_RUNS_ROOT))
    cmd.add_argument("--arch", default=default_arch)
    cmd.add_argument("--allow-test", action="store_true")
    cmd.add_argument("--overwrite", action="store_true")
    cmd.set_defaults(func=_cmd_run_e18_fusion)
    return cmd


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m src.experiment_lab",
        description=f"ZeroFraudE experimentation lab v{__version__}",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="Run one experiment config.")
    run.add_argument("--config", required=True)
    run.add_argument("--runs-root", default=str(DEFAULT_RUNS_ROOT))
    run.add_argument("--allow-test", action="store_true")
    run.add_argument("--overwrite", action="store_true")
    run.set_defaults(func=_cmd_run)

    compare = sub.add_parser("compare", help="Compare registered runs.")
    compare.add_argument("--runs-root", default=str(DEFAULT_RUNS_ROOT))
    compare.add_argument("--run-id", action="append", default=[])
    compare.add_argument("--output", default=None)
    compare.add_argument("--sort-by", default="created_at")
    compare.set_defaults(func=_cmd_compare)

    report = sub.add_parser("report", help="Render the markdown draft of the study.")
    report.add_argument("--runs-root", default=str(DEFAULT_RUNS_ROOT))
    report.add_argument("--output", default=None)
    report.set_defaults(func=_cmd_report)

    summary = sub.add_parser("summary", help="Global comparison table with deltas.")
    summary.add_argument("--runs-root", default=str(DEFAULT_RUNS_ROOT))
    summary.add_argument("--output", default=None)
    summary.set_defaults(func=_cmd_summary)

    ablate = sub.add_parser("ablate", help="Run an ablation specification.")
    ablate.add_argument("--spec", required=True)
    ablate.add_argument("--runs-root", default=str(DEFAULT_RUNS_ROOT))
    ablate.add_argument("--allow-test", action="store_true")
    ablate.add_argument("--overwrite", action="store_true")
    ablate.set_defaults(func=_cmd_ablate)

    oof = sub.add_parser("oof", help="Generate temporal OOF predictions on train.")
    oof.add_argument("--config", required=True)
    oof.add_argument("--folds", type=int, default=5)
    oof.add_argument("--fraction", type=float, default=0.6)
    oof.add_argument("--output", default="experiments/lab_oof/oof_predictions.csv")
    oof.set_defaults(func=_cmd_oof)

    program = sub.add_parser("program", help="Run the curated experiment matrix.")
    program.add_argument("--phase", default="all")
    program.add_argument("--runs-root", default=str(DEFAULT_RUNS_ROOT))
    program.add_argument("--experiment-id", action="append", default=[])
    program.add_argument("--overwrite", action="store_true")
    program.add_argument("--fail-fast", action="store_true")
    program.add_argument("--dry-run", action="store_true")
    program.set_defaults(func=_cmd_program)

    fusion = sub.add_parser("fusion", help="Run fusion/meta-model architectures.")
    fusion.add_argument("--base-run", action="append", required=True)
    fusion.add_argument("--arch", action="append", default=[])
    fusion.add_argument("--runs-root", default=str(DEFAULT_RUNS_ROOT))
    fusion.add_argument("--overwrite", action="store_true")
    fusion.set_defaults(func=_cmd_fusion)

    _add_e18_fusion_parser(
        sub,
        "run-e18s06",
        "Train E18 from scratch and run S06 fusion on the new base.",
        "s06_fusion_cold_start_weights",
    )
    _add_e18_fusion_parser(
        sub,
        "run-e18s08",
        "Train E18 from scratch and run S08 meta-logistic OOF fusion on the new base.",
        "s08_meta_logistic_oof",
    )

    fingerprint = sub.add_parser("fingerprint", help="Fingerprint production artifacts.")
    fingerprint.add_argument("--version", default="3.0.0")
    fingerprint.set_defaults(func=_cmd_fingerprint)

    cost = sub.add_parser(
        "cost-analysis",
        help="Análisis reproducible de costo para corridas e18s08 existentes.",
    )
    cost.add_argument("--base-run", required=True, help="Run dir del modelo base E18.")
    cost.add_argument(
        "--fusion-run", required=True, help="Run dir de la fusión S08."
    )
    cost.add_argument(
        "--scenarios",
        required=True,
        help="YAML con especificación de escenarios de costo.",
    )
    cost.add_argument(
        "--output-root",
        required=True,
        help="Carpeta de salida independiente (no se sobreescribe si existe).",
    )
    cost.add_argument("--n-boot", type=int, default=300, help="Iteraciones de bootstrap.")
    cost.set_defaults(func=_cmd_cost_analysis)

    return parser


def _cmd_cost_analysis(args: argparse.Namespace) -> int:
    """Ejecuta el análisis reproducible de costo para e18s08."""
    from pathlib import Path

    scenarios = load_scenarios_from_yaml(Path(args.scenarios))

    base_dir = Path(args.base_run)
    fusion_dir = Path(args.fusion_run)

    analysis = analyze_runs(
        base_run_dir=base_dir,
        fusion_run_dir=fusion_dir,
        scenarios=scenarios,
        n_boot=int(args.n_boot),
    )

    output_root = Path(args.output_root)
    out_dir = write_analysis(analysis, output_root)

    print(f"\n[cost-analysis] análisis escrito en: {out_dir}")
    print(f"[cost-analysis] dataset SHA-256: {analysis['dataset_sha256']}")
    print(f"[cost-analysis] unidad: {analysis['unit']}")
    for label, m in analysis["models"].items():
        print(f"[cost-analysis] modelo {label}: {m['run_id']}")
        for part, pres in m["results"].items():
            for sname, sres in pres["scenarios"].items():
                print(
                    f"  {part}/{sname}: umbral={sres['threshold']:.6f} "
                    f"TP={sres['tp']} FP={sres['fp']} FN={sres['fn']} "
                    f"costo_total={sres['total_cost']} "
                    f"costo_por_1000={sres['cost_per_1000']}"
                )
    if analysis.get("comparison_e18_vs_s08"):
        c = analysis["comparison_e18_vs_s08"]
        print(
            f"[cost-analysis] comparación E18 vs S08 (val_confirm): "
            f"delta={c['delta_observed']} IC95=[{c['ci_low']}, {c['ci_high']}] "
            f"incluye_cero={c['includes_zero']}"
        )
    return 0


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except Exception as exc:  # noqa: BLE001 - CLI boundary
        print(f"[lab] ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
