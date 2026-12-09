from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from eval_harness.config import AuditConfig
from eval_harness.data_audit import audit_and_pair_logs


def _build_smoke_logs(cfg: AuditConfig, n_prompts: int = 40) -> pd.DataFrame:
    """Genera registros sintéticos mínimos con duplicados intencionales para smoke test."""
    rng = np.random.default_rng(cfg.seed)
    rows: list[dict[str, object]] = []
    run_id = 1
    for i in range(n_prompts):
        pid = f"p_{i:04d}"
        task = "factual_lookup" if i % 2 == 0 else "multi_step_reasoning"
        for model in (cfg.baseline_model, cfg.candidate_model):
            rows.append(
                {
                    "run_id": run_id,
                    "prompt_id": pid,
                    "task_type": task,
                    "model_name": model,
                    "is_correct": int(rng.random() < 0.75),
                    "confidence": float(np.clip(rng.normal(0.78, 0.10), 0.05, 0.99)),
                    "latency_ms": float(rng.normal(450, 40)),
                    "created_at": 1000 + i,
                }
            )
            run_id += 1
        # Inyectamos un duplicado de reintento para validar el contrato SQL
        if i < 5:
            dup = dict(rows[-1])
            dup["run_id"] = run_id
            dup["created_at"] = 2000 + i
            rows.append(dup)
            run_id += 1
    return pd.DataFrame(rows)


def run_audit(config_path: Path, output_dir: Path, raw_parquet: Path | None) -> Path:
    cfg = AuditConfig.from_yaml(config_path)
    output_dir.mkdir(parents=True, exist_ok=True)

    raw_df = pd.read_parquet(raw_parquet) if raw_parquet else _build_smoke_logs(cfg)
    paired_df = audit_and_pair_logs(
        raw_logs=raw_df,
        sql_path=cfg.sql_contract,
        baseline_model=cfg.baseline_model,
        candidate_model=cfg.candidate_model,
    )

    out_parquet = output_dir / "paired_clean.parquet"
    paired_df.to_parquet(out_parquet, index=False)

    manifest = {
        "experiment_name": cfg.experiment_name,
        "config_fingerprint": cfg.fingerprint(),
        "timestamp_utc": datetime.now(UTC).isoformat(),
        "raw_rows": int(len(raw_df)),
        "paired_unique_prompts": int(len(paired_df)),
        "acc_baseline": round(float(paired_df["a_correct"].mean()), 4),
        "acc_candidate": round(float(paired_df["b_correct"].mean()), 4),
    }
    manifest_path = output_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps(manifest, indent=2))
    return manifest_path


def main() -> None:
    parser = argparse.ArgumentParser(prog="eval-harness")
    sub = parser.add_subparsers(dest="command", required=True)

    run_cmd = sub.add_parser("run", help="Ejecuta auditoría SQL y genera artefactos Parquet.")
    run_cmd.add_argument("--config", type=Path, required=True)
    run_cmd.add_argument("--output-dir", type=Path, required=True)
    run_cmd.add_argument("--raw-parquet", type=Path, default=None)

    args = parser.parse_args()
    if args.command == "run":
        run_audit(args.config, args.output_dir, args.raw_parquet)


if __name__ == "__main__":
    main()
