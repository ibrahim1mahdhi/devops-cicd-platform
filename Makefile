.PHONY: install up down db test lint format migrate logs

install:            ## Create the virtualenv and install dev dependencies
	python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt

up:                 ## Build and start API + PostgreSQL
	docker compose up -d --build

down:               ## Stop the stack
	docker compose down

db:                 ## Start PostgreSQL only (for tests / local dev)
	docker compose up -d db

test: db            ## Run the test suite with coverage
	.venv/bin/pytest

lint:               ## Lint and check formatting
	.venv/bin/ruff check . && .venv/bin/ruff format --check .

format:             ## Auto-format the code
	.venv/bin/ruff check --fix . && .venv/bin/ruff format .

migrate:            ## Create a new migration: make migrate m="add field"
	DATABASE_URL=postgresql+psycopg://taskflow:taskflow@localhost:5440/taskflow .venv/bin/alembic revision --autogenerate -m "$(m)"

logs:               ## Follow API logs
	docker compose logs -f api
