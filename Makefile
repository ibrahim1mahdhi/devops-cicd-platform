.PHONY: install lock up down db test lint format migrate logs

install:            ## Create the virtualenv and install dev dependencies
	python3 -m venv .venv && .venv/bin/pip install --require-hashes --only-binary :all: --no-deps -r requirements-dev.txt

lock:               ## Re-generate hash-locked requirements after editing the .in files
	.venv/bin/pip-compile -q --generate-hashes --strip-extras --allow-unsafe -o requirements.txt requirements.in
	.venv/bin/pip-compile -q --generate-hashes --strip-extras --allow-unsafe -o requirements-dev.txt requirements.in requirements-dev.in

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
	set -a && . ./.env && set +a && DATABASE_URL=postgresql+psycopg://$$POSTGRES_USER:$$POSTGRES_PASSWORD@localhost:5440/$$POSTGRES_DB .venv/bin/alembic revision --autogenerate -m "$(m)"

logs:               ## Follow API logs
	docker compose logs -f api
