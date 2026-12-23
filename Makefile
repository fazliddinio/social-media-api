.PHONY: setup check

setup: ## Install everything and run the checks before each push
	uv sync --locked
	git config core.hooksPath .githooks

check: ## Lint and test
	@scripts/check.sh
