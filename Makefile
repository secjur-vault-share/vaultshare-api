.PHONY: up down test test-coverage seed verify check format logs shell createsuperuser

COMPOSE_FILE = ../vaultshare-infra/docker-compose.yml

shell:
	docker compose -f $(COMPOSE_FILE) exec api python manage.py shell

createsuperuser:
	docker compose -f $(COMPOSE_FILE) exec api python manage.py createsuperuser

up:
	docker compose -f $(COMPOSE_FILE) up -d --build

down:
	docker compose -f $(COMPOSE_FILE) down

test:
	docker compose -f $(COMPOSE_FILE) exec -T api pytest --ignore=tests/acceptance

test-coverage:
	docker compose -f $(COMPOSE_FILE) exec -T api pytest --cov=. --cov-report=html

seed:
	docker compose -f $(COMPOSE_FILE) exec -T api python manage.py seed_db

verify:
	docker compose -f $(COMPOSE_FILE) exec -T api pytest tests/acceptance -q

check:
	docker compose -f $(COMPOSE_FILE) exec -T api ruff check .
	docker compose -f $(COMPOSE_FILE) exec -T api mypy .

format:
	docker compose -f $(COMPOSE_FILE) exec -T api ruff check --fix .
	docker compose -f $(COMPOSE_FILE) exec -T api ruff format .

logs:
	docker compose -f $(COMPOSE_FILE) logs -f
