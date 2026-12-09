from __future__ import annotations

import json
from dataclasses import FrozenInstanceError
from pathlib import Path

import pandas as pd
import pytest

from eval_harness.cli import run_audit
from eval_harness.config import AuditConfig
from eval_harness.data_audit import audit_and_pair_logs


def test_config_loads_and_is_immutable() -> None:
    cfg = AuditConfig.from_yaml("configs/dev_smoke.yaml")
    assert cfg.seed == 42
    assert len(cfg.fingerprint()) == 12
    with pytest.raises(FrozenInstanceError):
        cfg.seed = 99  # type: ignore[misc]


def test_sql_contract_deduplicates_keeps_latest_and_pairs() -> None:
    raw = pd.DataFrame(
        [
            # p_001 tiene un reintento más reciente para agent_v2 (debe ganar is_correct=1)
            {
                "run_id": 1,
                "prompt_id": "p_001",
                "task_type": "factual",
                "model_name": "baseline_v1",
                "is_correct": 1,
                "confidence": 0.8,
                "latency_ms": 400.0,
                "created_at": 100,
            },
            {
                "run_id": 2,
                "prompt_id": "p_001",
                "task_type": "factual",
                "model_name": "agent_v2",
                "is_correct": 0,
                "confidence": 0.9,
                "latency_ms": None,
                "created_at": 100,
            },
            {
                "run_id": 3,
                "prompt_id": "p_001",
                "task_type": "factual",
                "model_name": "agent_v2",
                "is_correct": 1,
                "confidence": 0.85,
                "latency_ms": 380.0,
                "created_at": 200,
            },
            # p_002 solo tiene baseline_v1 (huérfano: debe quedar fuera del INNER JOIN)
            {
                "run_id": 4,
                "prompt_id": "p_002",
                "task_type": "factual",
                "model_name": "baseline_v1",
                "is_correct": 1,
                "confidence": 0.7,
                "latency_ms": 410.0,
                "created_at": 100,
            },
        ]
    )

    paired = audit_and_pair_logs(raw, "sql/01_dedup_and_pair.sql", "baseline_v1", "agent_v2")

    assert list(paired["prompt_id"]) == ["p_001"]
    assert int(paired.loc[0, "b_correct"]) == 1
    assert int(paired.loc[0, "b_timeout"]) == 0


def test_cli_smoke_run_writes_parquet_and_manifest(tmp_path: Path) -> None:
    manifest_path = run_audit(
        config_path=Path("configs/dev_smoke.yaml"),
        output_dir=tmp_path,
        raw_parquet=None,
    )
    assert (tmp_path / "paired_clean.parquet").exists()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["paired_unique_prompts"] == 40
    assert manifest["raw_rows"] == 85  # 40*2 + 5 duplicados eliminados por SQL
