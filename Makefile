.PHONY: dev test test-unit test-integration lint format check \
        run-server run-experiment run-server-latency \
        docker-build docker-up docker-down docker-logs docker-experiment

MIDDLEWARE_PORT ?= 8080
MIDDLEWARE_UPSTREAM ?= http://127.0.0.1:8000
MIDDLEWARE_DELAY_REQUEST_MS ?= 100
MIDDLEWARE_DELAY_RESPONSE_MS ?= 100

dev:
	uv sync

test:
	uv run pytest

test-unit:
	uv run pytest -m unit

test-integration:
	uv run pytest -m integration

lint:
	uv run ruff check . --fix

format:
	uv run ruff format .

check:
	uv run ruff check .
	uv run ruff format --check .

run-server:
	uv run python -m server

run-experiment:
	uv run python -m orchestrator --config experiments/example_config.yaml

run-experiment-latency:
	uv run python -m orchestrator --config experiments/latency_config.yaml

# runs both the key server and the latency middleware. 
# the server runs on port 8000 and the middleware runs on port 8080. The request and response delays are configureable
run-server-latency:
	KEY_SERVER_STATIC_KEY_B64="$${KEY_SERVER_STATIC_KEY_B64:-$$(uv run python -c 'import os,base64; print(base64.b64encode(os.urandom(32)).decode())')}" \
	sh -c '\
		set -e; \
		KEY_SERVER_STATIC_KEY_B64="$$KEY_SERVER_STATIC_KEY_B64" uv run python -m server --host 127.0.0.1 --port 8000 & \
		server_pid=$$!; \
		trap "kill $$server_pid 2>/dev/null || true" EXIT INT TERM; \
		until curl -sSf http://127.0.0.1:8000/health >/dev/null 2>&1; do sleep 0.1; done; \
		echo "Server running at: http://127.0.0.1:8000"; \
		echo "Middleware running at: http://127.0.0.1:$(MIDDLEWARE_PORT)"; \
		echo "Middleware upstream (key server): $(MIDDLEWARE_UPSTREAM)"; \
		echo "delays: request=$(MIDDLEWARE_DELAY_REQUEST_MS)ms, response=$(MIDDLEWARE_DELAY_RESPONSE_MS)ms"; \
		uv run python -m middleware \
			--upstream "$(MIDDLEWARE_UPSTREAM)" \
			--delay-request-ms "$(MIDDLEWARE_DELAY_REQUEST_MS)" \
			--delay-response-ms "$(MIDDLEWARE_DELAY_RESPONSE_MS)" \
			--port "$(MIDDLEWARE_PORT)"; \
	'

# See README.md "Docker" section for more details on usage

# Build the capstone:dev image. Only the server service has `build:`; middleware
# and orchestrator reuse the resulting image
docker-build:
	docker compose build

# Start the server + middleware
docker-up:
	docker compose up -d --build

# Teardown
docker-down:
	docker compose down -v

# Tail logs from all running services.
docker-logs:
	docker compose logs -f

# Run an experiment inside the compose network. The config can be overrided using
# the DOCKER_EXPERIMENT_CONFIG environment variable, e.g.
#   make docker-experiment DOCKER_EXPERIMENT_CONFIG=/app/experiments/configs.yaml::latency
DOCKER_EXPERIMENT_CONFIG ?= /app/experiments/configs.yaml::example
docker-experiment:
	docker compose --profile experiment run --rm orchestrator \
		python -m orchestrator --config $(DOCKER_EXPERIMENT_CONFIG)
