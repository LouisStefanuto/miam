#################################################################################
# GLOBALS                                                                       #
#################################################################################

PYTHON_VERSION = 3.13

# Local commands: single root .env (see .env.template) + dev overlay that builds from source
COMPOSE := docker compose --env-file .env -f docker-compose.yml -f docker-compose.dev.yml

# Colors
GREEN  := \033[0;32m
YELLOW := \033[0;33m
BLUE   := \033[0;34m
RESET  := \033[0m

#################################################################################
# HELP                                                                          #
#################################################################################

.PHONY: help
help: ## Show this help message
	@echo "$(BLUE)Available commands:$(RESET)"
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; \
		{printf "  $(GREEN)%-22s$(RESET) %s\n", $$1, $$2}'

#################################################################################
# COMMANDS                                                                      #
#################################################################################

.PHONY: env
env: ## Create .env from .env.template (if missing)
	@test -f .env && echo ".env already exists" || (cp .env.template .env && echo "Created .env: edit it before running make start")

.PHONY: install
install: ## Setup your project by installing dependencies and venv
	cd backend
	uv sync --all-extras
	cd ..

.PHONY: start
start: ## Start all containers
	$(COMPOSE) up --build

.PHONY: stop
stop: ## Stop all containers
	$(COMPOSE) stop

.PHONY: pre-commit
pre-commit: ## Run pre-commit
	pre-commit run --all-files

.PHONY: clean
clean: ## Kill all containers and remove pgdata volume
	$(COMPOSE) down -v
	rm -rf ./backend/images

.PHONY: db-dump
db-dump: ## Dump the database to a SQL file
	$(COMPOSE) exec db sh -c 'pg_dump -U "$$POSTGRES_USER" "$$POSTGRES_DB"' > dump_$(shell date +%Y%m%d_%H%M%S).sql
	@echo "$(GREEN)Database dumped to dump_$$(date +%Y%m%d_%H%M%S).sql$(RESET)"

.PHONY: docs
docs: ## Serve documentation locally
	uv --directory docs run mkdocs serve -a 0.0.0.0:8001 -w ../backend/src/

.PHONY: loadtest
loadtest: ## Run load tests with Locust web UI (http://localhost:8089)
	cd locust && uv run locust -f locustfile.py --host http://localhost:8000

.PHONY: loadtest-headless
loadtest-headless: ## Run headless load test (50 users, 5/s ramp, 2 min)
	cd locust && uv run locust -f locustfile.py --headless -u 50 -r 5 --run-time 2m --host http://localhost:8000

.PHONY: dozzle
dozzle: ## Monitor container resource usage with Dozzle
	$(COMPOSE) up dozzle

.PHONY: amd
amd: ## Build Docker images for linux/amd64
	docker buildx build --platform linux/amd64 -t miam-backend:latest ./backend
	docker buildx build --platform linux/amd64 -t miam-frontend:latest ./frontend

.PHONY: arm
arm: ## Build Docker images for linux/arm64
	docker buildx build --platform linux/arm64 -t miam-backend:latest ./backend
	docker buildx build --platform linux/arm64 -t miam-frontend:latest ./frontend
