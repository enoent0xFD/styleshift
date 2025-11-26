.PHONY: dev serve test typecheck build deploy deploy-dev deploy-prod logs setup

# Load .env file if it exists (for API keys, etc.)
-include .env
export

# =============================================================================
# Setup
# =============================================================================

# Install all tools via mise and sync Python deps via uv
setup:
	mise install
	uv sync

# =============================================================================
# Local Development
# =============================================================================

# Start development server with hot reload
dev:
	uv run uvicorn src.entrypoints.api:app --reload --host 0.0.0.0 --port 8000

# Start production server
serve:
	uv run uvicorn src.entrypoints.api:app --host 0.0.0.0 --port 8000

# Run tests
test:
	uv run pytest

# Type checking
typecheck:
	uv run mypy src

# =============================================================================
# AWS SAM Build (called by `sam build`)
# =============================================================================

# SAM calls this target with ARTIFACTS_DIR set to the output directory
# We unset VIRTUAL_ENV to prevent SAM's temp venv from confusing uv
build-StyleShiftFunction:
	@echo "Building Lambda with uv..."
	unset VIRTUAL_ENV && uv export --no-dev --no-hashes --frozen -o $(ARTIFACTS_DIR)/requirements.txt
	pip install -r $(ARTIFACTS_DIR)/requirements.txt --target $(ARTIFACTS_DIR) --quiet --disable-pip-version-check
	cp -r src $(ARTIFACTS_DIR)/
	rm $(ARTIFACTS_DIR)/requirements.txt
	@echo "Build complete: $(ARTIFACTS_DIR)"

# =============================================================================
# AWS SAM Deployment
# =============================================================================

# Build the Lambda package (uses Docker to match Lambda's Linux environment)
build:
	sam build --use-container

# Validate the SAM template
validate:
	sam validate --lint

# Deploy to AWS (interactive - prompts for API key)
deploy: build
	sam deploy

# Deploy to dev environment
deploy-dev: build
	sam deploy --config-env dev --parameter-overrides "OpenRouterApiKey=$(OPENROUTER_API_KEY)"

# Deploy to prod environment
deploy-prod: build
	sam deploy --config-env prod --parameter-overrides "OpenRouterApiKey=$(OPENROUTER_API_KEY)"

# View Lambda logs (tail mode)
logs:
	sam logs -n StyleShiftFunction --stack-name styleshift-dev --tail

# Delete the stack
destroy:
	sam delete --stack-name styleshift-dev
