PYTHON ?= python3
VENV := .venv
PY := $(VENV)/bin/python
PIP := $(VENV)/bin/pip
NOTEBOOK := books_recommender_system_using_Collaborative_filtering.ipynb

.PHONY: help setup data models notebook dev build serve test lint clean

help:
	@echo "MyRead — available targets"
	@echo "  make setup     Create .venv, install Python + frontend dependencies"
	@echo "  make data      Restore datasets/Books.csv if it is a Git LFS pointer"
	@echo "  make models    Rebuild models/*.json from datasets/"
	@echo "  make notebook  Regenerate and execute the analysis notebook"
	@echo "  make dev       FastAPI (:8000) + Vite (:5173) with hot reload"
	@echo "  make build     Type-check and build the frontend"
	@echo "  make serve     Build the frontend and serve everything on :8000"
	@echo "  make test      Run backend and frontend tests"
	@echo "  make lint      Ruff + TypeScript checks"
	@echo "  make clean     Remove caches and build output"

setup:
	$(PYTHON) -m venv $(VENV)
	$(PIP) install --upgrade pip
	$(PIP) install -r requirements.txt -r requirements-dev.txt
	cd frontend && npm ci

data:
	$(PY) scripts/prepare_data.py

models: data
	$(PY) scripts/build_models.py

notebook:
	$(PY) scripts/build_notebook.py
	$(PY) -m jupyter nbconvert --to notebook --execute --inplace \
		--ExecutePreprocessor.timeout=900 $(NOTEBOOK)

dev:
	bash scripts/dev.sh

build:
	cd frontend && npm run build

serve: build
	$(VENV)/bin/uvicorn app:app --host 0.0.0.0 --port 8000

test:
	$(PY) -m pytest -q
	cd frontend && npm test

lint:
	$(VENV)/bin/ruff check app.py backend scripts tests
	cd frontend && npm run typecheck

clean:
	rm -rf __pycache__ backend/__pycache__ scripts/__pycache__ tests/__pycache__ \
		.pytest_cache .ruff_cache frontend/dist
	find . -name '*.pyc' -not -path './.venv/*' -delete
