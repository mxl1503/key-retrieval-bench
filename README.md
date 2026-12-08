# Key Retrieval Benchmark

This UNSW capstone investigates how much fetching keys from a remote server
adds to the time it takes to encrypt and decrypt batches of files. The
benchmark compares three key retrieval strategies.

- Fetch a separate key from the server for each file.
- Cache one shared key per phase and use a fresh nonce, IV, or tweak for each file.
- Cache one master key per phase and derive a distinct key locally for each file.

The Python benchmark varies network latency and key-server capacity independently.
It measures the total time to process a batch using AES-GCM, AES-XTS, or
AES-CBC-ESSIV, including the time spent fetching keys.

## Prerequisites

For **local development** (running the server or tests on your machine with `make`):

- [uv](https://docs.astral.sh/uv/getting-started/installation/) (Python package manager)

```bash
# macOS
brew install uv

# otherwise
curl -LsSf https://astral.sh/uv/install.sh | sh
```

If you only want to **run the server in Docker**, you don’t need uv or Python installed—just Docker. See [Docker](#docker) below.

## Getting started

```bash
make dev
```

## Common commands

```bash
make dev                # install/sync dependencies via uv
make test               # run tests
make test-unit          # run unit tests only (fast, no live servers)
make test-integration   # run integration tests only (starts live servers)
make lint               # ruff lint (with autofix)
make format             # ruff format
make check              # lint + format check (CI-style)
make run-server         # run the key-server locally
make run-server-latency # run key-server + latency middleware (manual mode)
```

## Docker

Run the key-server, latency middleware, and optionally the experiment
orchestrator in containers for a reproducible setup. All three services run
from a single image (`capstone:dev`) built from [src/server/Dockerfile](src/server/Dockerfile).

### Prerequisites

- [Docker](https://docs.docker.com/get-docker/) (and Docker Compose)

### Setup

1. Copy the example env file and edit if needed:

   ```bash
   cp .env_example .env
   ```

2. Build and start the long-lived services (server + middleware):

   ```bash
   docker compose up --build
   ```

   To run in the background and keep your terminal free:

   ```bash
   docker compose up --build -d
   ```

3. Check both services are running:

   ```bash
   curl -s http://127.0.0.1:8000/health | jq
   curl -s http://127.0.0.1:8080/health | jq
   ```

To stop the container: `docker compose down`.

### Configure at runtime (docker)

Defaults live in `.env`. You can also override on the command line:

```bash
KEY_SERVER_MAX_WORKERS=4 \
KEY_SERVER_REQUEST_DELAY_MS=300 \
MIDDLEWARE_DELAY_REQUEST_MS=250 \
MIDDLEWARE_DELAY_RESPONSE_MS=300 \
docker compose up --build
```

When using the middleware endpoint (`http://127.0.0.1:8080`) as your client/orchestrator
`server_url`, set orchestrator `latency_ms: 0` to avoid double-delay.

### Run experiments inside compose

The orchestrator service is gated behind the `experiment` profile, so plain
`docker compose up` only starts the long-lived services. Experiments can be run with

```bash
docker compose --profile experiment run --rm orchestrator
```

Override the config on the command line by running:

```bash
docker compose --profile experiment run --rm orchestrator \
  python -m orchestrator --config /app/experiments/configs.yaml::latency
```

Results are written to `./results/` on the host, and `./experiments/` is mounted read-only.

## Run the key-server (local)

```bash
make run-server
```

### Optional environment variables

- `KEY_SERVER_SERVICE` (default: `key-server`)
- `KEY_SERVER_VERSION` (default: `0.1.0`)
- `KEY_SERVER_MAX_WORKERS` (default: unset, unlimited) — number of TPMs available for parallel key unwrapping. When set, a semaphore-based WSGI middleware queues requests beyond this limit. Also available as `--max-workers` CLI flag.
- `KEY_SERVER_REQUEST_DELAY_MS` (default: `0` when unset) — per-request delay in milliseconds, simulating TPM processing time. Applied only to key-retrieval endpoints (`GET /keys/<id>`, `GET /keys/shared/<id>`). Also available as `--request-delay-ms` CLI flag.

### Server parallelism model 

Our server parallelism model simulates the number of TPMs and their latency.  
 
A real KMS delegates key-unwrapping to a TPM, which takes 200-500ms per operation. Our server simulates this with two knobs: `max_workers` (number of TPMs) and `request_delay_ms` (per-operation TPM time).

Non-TPM server work (request parsing, auth, key lookup) is negligible compared to TPM operation time (~200-500ms), so the TPM count alone determines server-side throughput. Core count is irrelevant when CPU work per request is effectively zero. `time.sleep()` releases the Python GIL, so N threads sleeping inside the semaphore genuinely overlap, matching the behavior of N real TPMs doing blocking I/O in parallel.  

Recommended baseline for experiments: `max_workers=1, request_delay_ms=300` (single TPM, ~3.3 keys/sec). Code defaults are `max_workers=unset` (unlimited) and `request_delay_ms=0`.

### Protocol endpoints

```bash
# Health check
curl -s http://127.0.0.1:8000/health | jq

# Create keys (server generates them via CSPRNG)
curl -s -X POST http://127.0.0.1:8000/keys/create \
  -H "Content-Type: application/json" \
  -d '{"key_size": 32, "keys": ["file-abc"], "shared_keys": ["master"]}' | jq

# Retrieve per-file key
curl -s http://127.0.0.1:8000/keys/file-abc | jq

# Retrieve shared key
curl -s http://127.0.0.1:8000/keys/shared/master | jq

# Reset all keys
curl -s -X DELETE http://127.0.0.1:8000/keys/reset | jq
```

## API contract

### `GET /health`

Returns the operational status of the key server.

**Response (200):**
```json
{ "status": "ok", "service": "key-server", "version": "0.1.0" }
```

### `POST /keys/create`

Generate cryptographically secure keys for the given identifiers. Returns 409 if any identifier already exists.

**Request body:**
```json
{
  "key_size": 32,
  "keys": ["file_0", "file_1"],
  "shared_keys": ["master"]
}
```

- `key_size` (required): `32` or `64` bytes.
- `keys` (optional): list of unique-key identifiers.
- `shared_keys` (optional): list of shared-key identifiers.

**Response (201):**
```json
{ "created_keys": 2, "created_shared_keys": 1, "key_size_bytes": 32 }
```

**Error (400):** missing/invalid `key_size`, malformed body.
**Error (409):** one or more key IDs already exist.

### `DELETE /keys/reset`

Clear all keys from the server.

**Response (200):**
```json
{ "status": "ok" }
```

### `GET /keys/<file_id>`

Retrieve a per-file symmetric key.

- `file_id` (path, required): string, max 1024 chars.

**Response (200):**
```json
{ "file_id": "file-abc", "key": "<base64>", "key_size": 32 }
```

**Error (404):** `file_id` not found.
**Error (400):** `file_id` empty or too long.

### `GET /keys/shared/<shared_file_id>`

Retrieve a shared key.

- `shared_file_id` (path, required): string, max 1024 chars.

**Response (200):**
```json
{ "key_name": "master", "key": "<base64>", "key_size": 32 }
```

**Error (404):** `shared_file_id` not found.
**Error (400):** `shared_file_id` empty or too long.

### Error responses

All errors return a JSON body with an `error` field:

```json
{ "error": "<human-readable message>" }
```

| Status | Meaning |
|--------|---------|
| 400 | Validation error (missing/invalid field, malformed body) |
| 404 | Identifier not found |
| 409 | Key identifier already exists |
| 500 | Unexpected server error |


## Orchestrator

The orchestrator is the experiment runner that coordinates the key server and client to execute benchmark runs. It reads a YAML config, sets up the experiment, times key retrieval and encryption, and writes structured results.

### Current design

Modules in `src/orchestrator/` and `src/client/`:

| Module | Responsibility |
|---|---|
| `orchestrator/config.py` | `ExperimentConfig` dataclass and YAML loader with validation. |
| `orchestrator/generate.py` | Deterministic generation of file IDs and keys from a seed. |
| `orchestrator/runner.py` | Core experiment loop. Health-checks server, loads keys, encrypts/decrypts with timing. |
| `orchestrator/results.py` | Writes `<run_id>_results.csv` and `<run_id>_config.json` per run. |
| `orchestrator/plot.py` | Reads result pairs and generates decryption-time-vs-latency plots with matplotlib. |
| `orchestrator/__main__.py` | CLI entry point. |
| `client/crypto.py` | AES-256-GCM, AES-256-CBC, AES-256-XTS encrypt/decrypt. |

### Config fields

| Field | Type | Default | Description |
|---|---|---|---|
| `server_url` | string | `http://localhost:8000` | Key server base URL |
| `key_mode` | `"unique"` or `"shared"` | `"unique"` | Key management mode |
| `num_files` | int | `10` | Number of file IDs to generate |
| `file_size_bytes` | int | `1024` | Size of plaintext per file |
| `algorithm` | string | `"AES-256-GCM"` | `AES-256-GCM`, `AES-256-CBC`, or `AES-256-XTS` |
| `shared_key_name` | string | `"master"` | Shared key identifier (shared mode only) |
| `key_size` | int | `32` | Key size in bytes (32 or 64) |
| `output_dir` | string | `"results"` | Output directory |

**Config fields (Sprint 2):**

| Field | Type | Default | Description |
|---|---|---|---|
| `algorithm` | string | `"AES-256-GCM"` | Cipher for encryption/decryption |
| `num_workers` | int | `1` | Client-side parallel workers |
| `latency_ms` | int | `0` | Total round-trip delay injected by middleware (ms) |

### Usage

Start the key server in one terminal:
```bash
make run-server
```

Then run an experiment:
```bash
uv run python -m orchestrator --config experiments/example_config.yaml
```

When `latency_ms > 0`, the orchestrator starts a local latency middleware and rewires
all orchestrator HTTP calls through it:

`orchestrator/client -> middleware -> key-server -> middleware -> orchestrator/client`

`server_url` remains the real key-server upstream URL in the YAML config.

You can also run the middleware standalone:

```bash
uv run python -m middleware \
  --upstream http://127.0.0.1:8000 \
  --delay-request-ms 50 \
  --delay-response-ms 50 \
  --port 8080
```

Example output:
```
Loaded config: 100 files, mode=unique, key_size=32
Run complete: 100 succeeded, 0 failed
Avg key retrieval: 2.65 ms
Avg encrypt: 0.2303 ms
Avg decrypt: 0.0105 ms
Results written to: results/20260318T235422Z_results.csv
```

### Plotting results

After running experiments at multiple latency values, generate decryption-time-vs-latency plots:

```bash
uv run python -m orchestrator --plot results/
```

This reads all `*_results.csv` + `*_config.json` pairs in `results/` and writes one PNG per key mode:

- `results/decrypt_vs_latency_unique.png`
- `results/decrypt_vs_latency_shared.png`

Each plot has one line per cipher. To save plots to a different directory:

```bash
uv run python -m orchestrator --plot results/ --plot-output plots/
```

To get a meaningful curve, run the same config at several `latency_ms` values (e.g. 0, 10, 50, 100) before plotting. To compare ciphers, run each `algorithm` variant at each latency — all pointing at the same `output_dir`.

> **Note:** AES-256-XTS requires `key_size: 64` in the config (two 256-bit subkeys).
