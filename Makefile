# ============================================================================
# Academic Paper Finder & Downloader - Makefile
# Author / Creator: Hamid Yarali (حمید یارعلی)
#
# Convenience targets for Linux/macOS (bash/zsh + make).
# Windows users: please use the scripts\*.bat files instead of this Makefile.
# ============================================================================

SHELL := /bin/bash
ROOT_DIR := $(shell pwd)
BACKEND_DIR := $(ROOT_DIR)/backend
FRONTEND_DIR := $(ROOT_DIR)/frontend
VENV_DIR := $(BACKEND_DIR)/.venv
PY := $(VENV_DIR)/bin/python
PIP := $(VENV_DIR)/bin/pip

.PHONY: help install run update stop test build-frontend lint

help:
	@echo "Academic Paper Finder & Downloader - available targets:"
	@echo "  make install        - run scripts/install_linux.sh (or install_macos.command logic)"
	@echo "  make run            - run scripts/run_linux.sh"
	@echo "  make update         - run scripts/update_linux.sh"
	@echo "  make stop           - run scripts/stop_linux.sh"
	@echo "  make test           - run backend pytest suite"
	@echo "  make build-frontend - build the production frontend only"
	@echo "  make lint           - run basic linters on backend and frontend"
	@echo "  (Windows users: use the scripts\\*.bat files instead of make)"

install:
	bash scripts/install_linux.sh

run:
	bash scripts/run_linux.sh

update:
	bash scripts/update_linux.sh

stop:
	bash scripts/stop_linux.sh

test:
	@if [ -x "$(PY)" ]; then \
		cd $(ROOT_DIR) && $(PY) -m pytest backend/tests -v; \
	else \
		echo "Virtual environment not found. Run 'make install' first."; \
		exit 1; \
	fi

build-frontend:
	cd $(FRONTEND_DIR) && npm install && npm run build

lint:
	@if [ -x "$(VENV_DIR)/bin/ruff" ]; then \
		$(VENV_DIR)/bin/ruff check $(BACKEND_DIR)/app $(BACKEND_DIR)/tests; \
	else \
		echo "ruff not installed in venv, skipping backend lint."; \
	fi
	@if [ -f "$(FRONTEND_DIR)/package.json" ]; then \
		cd $(FRONTEND_DIR) && npm run lint --if-present; \
	fi
