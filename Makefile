# Local mirror of .github/workflows/ci.yml: run `make check` before committing.

.DEFAULT_GOAL := help
SHELL := /bin/bash

PLUGIN_ROOT := plugins/mobile-optimizer
ACTIONLINT_IMAGE := rhysd/actionlint:1.7.7

.PHONY: help hooks lint test codex validate actions check clean

help: ## Show this help
	@grep -hE '^[a-z-]+:.*?## ' $(MAKEFILE_LIST) \
		| awk -F':.*?## ' '{printf "  \033[36m%-10s\033[0m %s\n", $$1, $$2}'

hooks: ## Install pre-commit and register the git hooks (one-time setup)
	@command -v pre-commit >/dev/null || uv tool install pre-commit
	pre-commit install

lint: ## Run pre-commit on all files (ruff, markdownlint, JSON/YAML checks)
	pre-commit run --all-files

test: ## Run the plugin test suite
	uv run $(PLUGIN_ROOT)/tests/run_tests.py

codex: ## Regenerate the Codex skills from the Claude commands and skill
	python3 .github/scripts/build_codex.py

validate: ## Validate both hosts, resources, READMEs and generated freshness
	python3 .github/scripts/build_codex.py --check
	python3 .github/scripts/validate_plugin.py

actions: ## Run actionlint with shellcheck in Docker
	docker run --rm -v "$(CURDIR):/repo:ro" -w /repo $(ACTIONLINT_IMAGE) -color -ignore=unexpected.key..queue..for..concurrency..section

check: lint actions test validate ## Run every CI check locally

clean: ## Remove local caches
	rm -rf .pytest_cache .ruff_cache
	find . -name __pycache__ -type d -prune -exec rm -rf {} +

.PHONY: desktop-check
desktop-check: ## Check the macOS app after npm ci in desktop/
	cd desktop && npm test && npm run build
	cargo fmt --manifest-path desktop/src-tauri/Cargo.toml --check
	cargo test --locked --manifest-path desktop/src-tauri/Cargo.toml -- --test-threads=2
