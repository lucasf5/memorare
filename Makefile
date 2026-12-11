.PHONY: install api web test lint typecheck check build migrate seed up down

VENV := .venv
PY := $(VENV)/bin/python

install: ## Cria o ambiente Python e instala as dependências do front
	python3 -m venv $(VENV)
	$(PY) -m pip install -e "./api[dev]"
	cd web && npm ci

api: migrate ## API em modo de desenvolvimento, na porta 8000
	cd api && ../$(PY) -m uvicorn --factory memorare.main:create_app --reload

web: ## Front com Vite na porta 5173, com proxy para a API
	cd web && npm run dev

migrate: ## Aplica as migrações
	cd api && ../$(PY) -m alembic upgrade head

seed: migrate ## Cria a conta de demonstração
	cd api && ../$(PY) -m memorare.seed

lint: ## Ruff na API
	cd api && ../$(PY) -m ruff check . && ../$(PY) -m ruff format --check .

typecheck: ## mypy --strict na API e tsc no front
	cd api && ../$(PY) -m mypy
	cd web && npm run typecheck

test: ## pytest e Vitest
	cd api && ../$(PY) -m pytest
	cd web && npm test

check: lint typecheck test ## Tudo o que a CI roda

build: ## Build do front em web/dist
	cd web && npm run build

up: ## Sobe Postgres e a aplicação com Docker
	docker compose up --build -d

down: ## Derruba os containers
	docker compose down
