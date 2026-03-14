.PHONY: help sync sync-dev install reinstall run chat gateway config-sync config-path config-open data-dump test fmt lint

help: ## Show available targets
	@/usr/bin/awk 'BEGIN {FS = ":.*## "; print "Memnixa Make Targets\n"} /^[a-zA-Z0-9_-]+:.*## / {printf "  \033[36m%-14s\033[0m %s\n", $$1, $$2}' /home/mcallzbl/File2/Workshop/Projects/Memnixa/Makefile

sync: ## Sync runtime dependencies with uv
	uv sync

sync-dev: ## Sync runtime and dev dependencies with uv
	uv sync --group dev

install: ## Install memnixa into the local user environment
	uv tool install --editable .

reinstall: ## Reinstall memnixa into the local user environment
	uv tool install --editable . --reinstall

run: ## Start the interactive Memnixa CLI
	uv run memnixa

chat: ## Run one CLI message, pass MESSAGE='...'
	uv run memnixa --message "$(MESSAGE)"

gateway: ## Start the standalone gateway
	uv run memnixa gateway

config-sync: ## Sync the default user config into ~/.memnixa
	uv run memnixa config sync

config-path: ## Print the default user config path
	uv run memnixa config path

config-open: ## Open the default user config file
	uv run memnixa config open

data-dump: ## Dump stored SQLite data, optional SESSION_ID=... LIMIT=...
	uv run memnixa data dump $(if $(SESSION_ID),--session-id "$(SESSION_ID)") $(if $(LIMIT),--limit "$(LIMIT)")

test: ## Run the unit test suite
	uv run python -m unittest discover -s tests

fmt: ## Format the codebase with Ruff
	uv run --group dev ruff format src tests

lint: ## Run Ruff checks
	uv run --group dev ruff check
