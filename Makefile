.DEFAULT_GOAL := help
RUN := uv run --locked
PY := $(RUN) python
COMPOSE ?= docker compose
SOURCES := aegis_runtime contracts tests scripts

.PHONY: docs help setup sync hooks smoke check lint format typecheck contracts test integration benchmark dev up migrate seed status down ci
help:
	@echo 'make setup | dev | docs | check | integration | benchmark | format | migrate | status | down'
sync:
	uv sync --locked
	uv pip check
setup: sync
	$(MAKE) hooks smoke
hooks:
	$(RUN) pre-commit install --install-hooks
smoke:
	$(RUN) adk --version
	$(PY) -m aegis_runtime check
	$(PY) -m unittest discover -s tests -p test_adk_a2a.py -v
docs:
	$(PY) scripts/check_docs.py
lint: docs
	$(PY) scripts/check_project.py
	uv lock --check
	$(RUN) ruff check $(SOURCES)
	$(RUN) ruff format --check $(SOURCES)
format:
	$(RUN) ruff check --fix $(SOURCES)
	$(RUN) ruff format $(SOURCES)
typecheck:
	$(RUN) mypy
contracts:
	$(PY) -m contracts.export
	git diff --exit-code -- contracts/generated
	$(PY) -m unittest contracts.test_contracts -v
test:
	$(PY) -m unittest discover -s tests -p '*.py' -v
check: lint typecheck contracts test
integration:
	@test -n "$$AEGIS_TEST_ADMIN_DSN" || (echo 'Set AEGIS_TEST_ADMIN_DSN for a disposable PostgreSQL cluster'; exit 1)
	AEGIS_BENCHMARK=1 $(PY) scripts/integration.py
benchmark:
	@test -n "$$AEGIS_TEST_ADMIN_DSN" || (echo 'Set a disposable AEGIS_TEST_ADMIN_DSN'; exit 1)
	AEGIS_BENCHMARK=1 $(PY) -m unittest discover -s tests -p benchmark_callbacks.py -v
dev: setup
	$(MAKE) up
	$(MAKE) migrate
	$(MAKE) seed
	$(MAKE) status
up:
	$(PY) -m aegis_runtime init
	$(COMPOSE) up --detach --wait
migrate seed status:
	$(PY) -m aegis_runtime $@ --zone operations
	$(PY) -m aegis_runtime $@ --zone lab
down:
	$(COMPOSE) down
ci: sync
	$(MAKE) lint typecheck contracts smoke integration
	$(RUN) pre-commit run --all-files
