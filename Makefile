.PHONY: install dev test migrate build start stop backup

install:
	./scripts/install.sh

dev:
	./scripts/dev.sh

test:
	cd backend && AI_PROVIDER=mock .venv/bin/python -m pytest tests

migrate:
	cd backend && .venv/bin/alembic upgrade head

build:
	cd frontend && npm run build

start:
	./scripts/start.sh

stop:
	./scripts/stop.sh

backup:
	cd backend && .venv/bin/python -m app.backup
