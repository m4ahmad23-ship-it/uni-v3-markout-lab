PYTHON ?= python3
DB ?= data/markouts.db
RPC_URL ?= https://ethereum-rpc.publicnode.com
BLOCKS ?= 600

.PHONY: install test lint typecheck check demo ingest analyze memo verify clean

install:
	$(PYTHON) -m pip install -e ".[dev]"

test:
	PYTHONPATH=src $(PYTHON) -m pytest -q

lint:
	$(PYTHON) -m ruff check src tests

typecheck:
	$(PYTHON) -m mypy src

check: lint typecheck test

demo:
	PYTHONPATH=src $(PYTHON) -m markout_lab.cli demo-fixture --db data/fixture.db --out reports/fixture
	PYTHONPATH=src $(PYTHON) -m markout_lab.cli verify --metrics reports/fixture/metrics.json --memo reports/fixture/lp_brief.md

ingest:
	PYTHONPATH=src $(PYTHON) -m markout_lab.cli ingest --rpc $(RPC_URL) --blocks $(BLOCKS) --db $(DB)

analyze:
	PYTHONPATH=src $(PYTHON) -m markout_lab.cli analyze --db $(DB) --out reports/live

memo:
	PYTHONPATH=src $(PYTHON) -m markout_lab.cli memo --metrics reports/live/metrics.json --out reports/live/lp_brief.md

verify:
	PYTHONPATH=src $(PYTHON) -m markout_lab.cli verify --metrics reports/live/metrics.json --memo reports/live/lp_brief.md

clean:
	rm -rf data/*.db reports/fixture .pytest_cache .mypy_cache .ruff_cache
