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

actions: ## Lint workflows locally when available, otherwise use Docker
	if command -v actionlint >/dev/null && command -v shellcheck >/dev/null; then \
		actionlint -color -ignore=unexpected.key..queue..for..concurrency..section; \
	else \
		docker run --rm -v "$(CURDIR):/repo:ro" -w /repo $(ACTIONLINT_IMAGE) -color -ignore=unexpected.key..queue..for..concurrency..section; \
	fi

check: lint actions test validate ## Run every CI check locally

clean: ## Remove local caches
	rm -rf .pytest_cache .ruff_cache
	find plugins .github/scripts desktop -name target -prune -o -name node_modules -prune -o -name __pycache__ -type d -prune -exec rm -rf {} +

# Keep a fallback toolchain out of the sources and the user's shell profile.
ifeq ($(shell command -v cargo 2>/dev/null),)
export CARGO_HOME := $(CURDIR)/desktop/src-tauri/target/tools/cargo
export RUSTUP_HOME := $(CURDIR)/desktop/src-tauri/target/tools/rustup
export PATH := $(CARGO_HOME)/bin:$(PATH)
endif

.PHONY: desktop-check
desktop-check: ## Check the macOS app after npm ci in desktop/
	cd desktop && npm test && npm run build
	cargo fmt --manifest-path desktop/src-tauri/Cargo.toml --check
	cargo test --locked --manifest-path desktop/src-tauri/Cargo.toml -- --test-threads=2

.PHONY: desktop-setup desktop-dev desktop-build desktop-open desktop-package desktop-clean clean-all check-all

desktop-setup: ## Check Rust and install locked desktop dependencies
	bash desktop/setup_rust.sh
	cd desktop && npm ci

desktop-dev: desktop-setup ## Start the native development window
	cd desktop && npm run tauri dev

desktop-build: desktop-setup ## Build and smoke-test the self-contained Mac app in dist/
	cd desktop && npm run package:mac
	python3 .github/scripts/release_assets.py export

desktop-open: ## Open the exported app in Finder
	open "dist/Mobile Optimizer.app"

desktop-package: desktop-build ## Build and verify the desktop ZIP and SHA256SUMS
	python3 .github/scripts/release_assets.py zip
	cd dist && shasum -a 256 -c SHA256SUMS

desktop-clean: ## Remove desktop debug builds and local test caches
	rm -rf desktop/src-tauri/target/debug desktop/node_modules/.vite desktop/__pycache__
	rm -rf .pytest_cache .ruff_cache

clean-all: clean desktop-clean ## Remove generated builds, exports and project dependencies
	rm -rf desktop/src-tauri/target desktop/src-tauri/gen desktop/dist desktop/node_modules
	rm -rf dist .venv

check-all: check desktop-setup ## Run plugin checks, native tests and macOS packaging
	$(MAKE) desktop-check
	cd desktop && npm run package:mac
	python3 -B desktop/compare_engines.py
