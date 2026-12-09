from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import json
from pathlib import Path
import yaml


@dataclass(frozen=True)
class AuditConfig:
    """Configuración inmutable y trazable de una corrida de auditoría."""

    experiment_name: str
    seed: int
    baseline_model: str
    candidate_model: str
    n_bootstrap: int
    alpha: float
    sql_contract: str

    def __post_init__(self) -> None:
        if self.seed < 0:
            raise ValueError("seed debe ser no negativo.")
        if not (0.0 < self.alpha < 1.0):
            raise ValueError("alpha debe estar estrictamente entre 0 y 1.")
        if self.n_bootstrap < 100:
            raise ValueError("n_bootstrap debe ser al menos 100.")
        if self.baseline_model == self.candidate_model:
            raise ValueError("baseline_model y candidate_model deben ser distintos.")

    def fingerprint(self) -> str:
        """Hash determinista de los parámetros para trazabilidad de artefactos."""
        payload = json.dumps(asdict(self), sort_keys=True).encode("utf-8")
        return hashlib.sha256(payload).hexdigest()[:12]

    @classmethod
    def from_yaml(cls, path: Path | str) -> AuditConfig:
        raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
        return cls(**raw)
data_audit.py