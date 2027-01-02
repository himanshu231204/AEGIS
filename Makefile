.DEFAULT_GOAL := help
RUN := uv run --locked
PY := $(RUN) python
COMPOSE ?= docker compose
SOURCES := mutex_ai tests scripts

.PHONY: audit changelog docs agent-config ide-config site site-data site-docs help setup sync hooks smoke check lint format typecheck contracts test package integration benchmark qa dev up migrate seed status down ci
help:
	@echo 'make setup | dev | docs | agent-config | ide-config | check | qa | package | audit | changelog | site | integration | benchmark | format | migrate | status | down'
sync:
	uv sync --locked
	uv pip check
setup: sync
	$(MAKE) hooks smoke
hooks:
	$(RUN) pre-commit install --install-hooks
smoke:
	$(RUN) adk --version
	$(PY) -m mutex_ai check
	$(PY) -m unittest tests.adk.test_adk_a2a -v
docs:
	$(PY) scripts/check_docs.py
agent-config:
	$(PY) scripts/check_agent_config.py
ide-config:
	$(PY) scripts/check_ide_config.py
lint: docs agent-config ide-config
	$(PY) scripts/check_project.py
	$(PY) scripts/check_changelog.py
	uv lock --check
	$(RUN) ruff check $(SOURCES)
	$(RUN) ruff format --check $(SOURCES)
format:
	$(RUN) ruff check --fix $(SOURCES)
	$(RUN) ruff format $(SOURCES)
typecheck:
	$(RUN) mypy
contracts:
	$(PY) -m mutex_ai.contracts.export
	git diff --exit-code -- mutex_ai/contracts/generated
	$(PY) -m unittest mutex_ai.contracts.test_contracts -v
test:
	$(PY) -m unittest discover -s tests -t . -p "test_*.py" -v
package:
	rm -rf dist
	uv build
	$(PY) scripts/check_package.py $(TAG)
audit:
	@mkdir -p dist
	uv export --locked --no-emit-project --quiet --output-file dist/audit-requirements.txt
	uvx pip-audit@2.10.1 --strict --disable-pip --require-hashes -r dist/audit-requirements.txt
changelog:
	$(RUN) towncrier build --draft --version preview
site-data:
	mkdir -p site/data
	cp docs/agent-registry.json site/data/
site-docs:
	$(PY) scripts/build_site_docs.py
site: site-data site-docs
	$(PY) -m http.server 4173 --bind 127.0.0.1 --directory site
check: lint typecheck contracts test
qa:
	@UV_OFFLINE=1 $(PY) scripts/qa.py
integration:
	@test -n "$$MUTEX_AI_TEST_ADMIN_DSN" || (echo 'Set MUTEX_AI_TEST_ADMIN_DSN for a disposable PostgreSQL cluster'; exit 1)
	MUTEX_AI_BENCHMARK=1 $(PY) scripts/integration.py
benchmark:
	@test -n "$$MUTEX_AI_TEST_ADMIN_DSN" || (echo 'Set a disposable MUTEX_AI_TEST_ADMIN_DSN'; exit 1)
	MUTEX_AI_BENCHMARK=1 $(PY) -m unittest tests.benchmarks.test_callbacks -v
dev: setup
	$(MAKE) up
	$(MAKE) migrate
	$(MAKE) seed
	$(MAKE) status
up:
	$(PY) -m mutex_ai init
	$(COMPOSE) up --detach --wait
migrate seed status:
	$(PY) -m mutex_ai $@ --zone operations
	$(PY) -m mutex_ai $@ --zone lab
down:
	$(COMPOSE) down
ci: sync
	$(MAKE) lint typecheck contracts smoke integration
	$(RUN) pre-commit run --all-files
