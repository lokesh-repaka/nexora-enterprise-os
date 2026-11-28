# ==============================================================================
# TechOps Corp — Enterprise Autonomous Operations & Agentic DevOps Platform
# Makefile — Primary automation entrypoint
# ==============================================================================

SHELL := /bin/bash
PYTHON ?= python3
HOST ?= 0.0.0.0
PORT ?= 8000

.PHONY: help setup demo ingest backend frontend test eval lint format clean

help:
	@echo "Available commands:"
	@echo "  make setup            - Initialize environment, copy .env.example, install dependencies"
	@echo "  make demo             - Run canonical end-to-end scenario with fake provider"
	@echo "  make demo BODY=\"...\"  - Run canonical scenario with custom email body"
	@echo "  make ingest           - (Re)index knowledge documents into vector store"
	@echo "  make backend          - Launch FastAPI development server on :$(PORT)"
	@echo "  make frontend         - Launch Next.js Operations Control Center on :3001"
	@echo "  make test             - Execute all offline pytest test suites"
	@echo "  make eval             - Run evaluation harness and print metrics table"
	@echo "  make lint             - Run ruff linter and mypy type checks"
	@echo "  make format           - Auto-format codebase using ruff"
	@echo "  make clean            - Remove cache directories, build artifacts, and coverage data"

setup:
	@test -f .env || (echo "Creating .env from .env.example" && cp .env.example .env)
	@if [ -f requirements.txt ]; then $(PYTHON) -m pip install -r requirements.txt; fi
	@echo "Setup completed successfully."

demo:
	$(PYTHON) -m scripts.demo $(if $(BODY),--body "$(BODY)",)

ingest:
	$(PYTHON) -m rag.ingest

backend:
	uvicorn backend.app.main:app --host $(HOST) --port $(PORT) --reload

frontend:
	cd frontend && npm run dev

test:
	pytest tests/ -v

eval:
	$(PYTHON) -m tests.evaluation.evaluate

lint:
	ruff check .
	mypy backend tests

format:
	ruff format .
	ruff check --fix .

clean:
	find . -type d -name "__pycache__" -exec rm -rf {} +
	find . -type d -name ".pytest_cache" -exec rm -rf {} +
	find . -type d -name ".mypy_cache" -exec rm -rf {} +
	find . -type d -name ".ruff_cache" -exec rm -rf {} +
	rm -f .coverage
	rm -rf .coverage.* htmlcov
	@echo "Clean completed."
