from __future__ import annotations

from pathlib import Path

import duckdb
import pandas as pd


def audit_and_pair_logs(
    raw_logs: pd.DataFrame,
    sql_path: Path | str,
    baseline_model: str,
    candidate_model: str,
) -> pd.DataFrame:
    """Ejecuta el contrato SQL en DuckDB para deduplicar y emparejar ambos modelos."""
    query = Path(sql_path).read_text(encoding="utf-8")
    with duckdb.connect(database=":memory:") as conn:
        conn.register("eval_logs", raw_logs)
        paired_df = conn.execute(
            query,
            {"baseline": baseline_model, "candidate": candidate_model},
        ).df()
    return paired_df
