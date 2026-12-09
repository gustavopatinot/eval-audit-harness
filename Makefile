.PHONY: install lint test smoke

install:
	pip install -e ".[dev]"

lint:
	ruff check src tests

test:
	pytest

smoke:
	python -m eval_harness.cli run --config configs/dev_smoke.yaml --output-dir artifacts/smoke
