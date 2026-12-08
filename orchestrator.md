# Orchestrator

The orchestrator is the experiment runner - the single entry point that coordinates the key server and client to execute benchmark runs. It reads a config, sets up the experiment, times key retrieval and encryption operations, and writes structured results.

## Role

The orchestrator is the coordinator that drives the client and server through a controlled experiment and captures timing data. Its job is to make experiments reproducible, configurable, and automated.

```mermaid
flowchart LR
    Config["YAML Config"] --> Orch["Orchestrator"]
    Orch -->|"starts/configures"| MW["Latency Middleware"]
    Orch -->|"drives"| Client["KeyClient"]
    Orch -->|"POST /keys/load"| MW
    Client -->|"GET /keys/{id}"| MW
    Client -->|"GET /keys/shared/{id}"| MW
    MW -->|"relay"| Server["Key Server"]
    Orch -->|"encrypt / decrypt"| Crypto["Crypto Module"]
    Orch -->|"writes"| CSV["results CSV"]
    Orch -->|"writes"| JSON["config snapshot JSON"]
```

## How it works

A single experiment run follows this sequence:

```mermaid
sequenceDiagram
    participant CLI as CLI (__main__.py)
    participant Orch as Orchestrator (runner.py)
    participant MW as Latency Middleware
    participant Gen as Generator (generate.py)
    participant KS as Key Server
    participant Crypto as Crypto (crypto.py)
    participant Out as Results (results.py)

    CLI->>Orch: load_config(path) → ExperimentConfig
    Orch->>MW: GET /health
    MW->>KS: relay
    KS-->>MW: 200 OK
    MW-->>Orch: 200 OK
    Orch->>Gen: generate_experiment_data(config)
    Gen-->>Orch: file_ids + load_payload
    Orch->>MW: POST /keys/load {keys, shared_keys}
    MW->>KS: relay
    KS-->>MW: 200 OK
    MW-->>Orch: 200 OK

    loop For each file_id
        Orch->>KS: GET /keys/{file_id} or /keys/shared/{name}
        KS-->>Orch: key response
        Orch->>Crypto: encrypt(key, plaintext, algorithm)
        Crypto-->>Orch: ciphertext + IV
        Orch->>Crypto: decrypt(key, ciphertext, IV, algorithm)
        Crypto-->>Orch: plaintext
        Orch->>Orch: record TimingRecord (key_retrieval_ms, encrypt_ms, decrypt_ms)
    end

    Orch->>Out: write_results(result)
    Out-->>CLI: CSV path
```

## Current design

The orchestrator is split across modules in `src/orchestrator/` and `src/client/`:

| Module | Responsibility |
|---|---|
| `orchestrator/config.py` | `ExperimentConfig` dataclass and YAML loader. Defines all experiment parameters with validation. |
| `orchestrator/generate.py` | Deterministic generation of file IDs and keys from a seed. Produces a payload ready for `POST /keys/load`. |
| `orchestrator/runner.py` | Core experiment loop. Health-checks the server, loads keys, encrypts/decrypts with timing, returns an `ExperimentResult`. |
| `orchestrator/results.py` | Writes `<run_id>_results.csv` (one row per file) and `<run_id>_config.json` (full config snapshot for reproducibility). |
| `orchestrator/__main__.py` | CLI entry point. Parses `--config`, runs the experiment, prints a summary. |
| `client/crypto.py` | AES-256-GCM, AES-256-CBC, and AES-256-XTS encrypt/decrypt behind a common interface. |

**Config fields:**

| Field | Type | Default | Description |
|---|---|---|---|
| `server_url` | string | `http://localhost:8000` | Key server base URL |
| `key_mode` | `"unique"` or `"shared"` | `"unique"` | Key management mode |
| `num_files` | int | `10` | Number of file IDs to generate |
| `file_size_bytes` | int | `1024` | Size of plaintext to encrypt per file |
| `algorithm` | string | `"AES-256-GCM"` | Cipher: `AES-256-GCM`, `AES-256-CBC`, or `AES-256-XTS` |
| `shared_key_name` | string | `"master"` | Shared key identifier (shared mode only) |
| `seed` | int | `42` | Seed for deterministic generation |
| `output_dir` | string | `"results"` | Output directory for CSV and config JSON |

**Config fields to be implemented:**

| Field | Type | Default | Description |
|---|---|---|---|
| `num_workers` | int | `1` | Client-side parallel workers |
| `latency_ms` | int | `0` | Total round-trip delay injected by middleware (ms) |

### Usage

Start the key server in one terminal:
```bash
make run-server
```

Then in a separate terminal, run an experiment:
```bash
uv run python -m orchestrator --config experiments/example_config.yaml
```

When `latency_ms > 0`, orchestrator starts a local middleware and rewires all HTTP via:
`orchestrator/client -> middleware -> key-server -> middleware -> orchestrator/client`.

Example output:

```
Loaded config: 100 files, mode=unique, seed=42
Run complete: 100 succeeded, 0 failed
Avg key retrieval: 2.65 ms
Avg encrypt: 0.2303 ms
Avg decrypt: 0.0105 ms
Results written to: results/20260318T235422Z_results.csv
```

## Supported algorithms

| Algorithm | Auth | IV size | Notes |
|---|---|---|---|
| AES-256-GCM | Yes | 12 bytes | Authenticated encryption. Detects tampered ciphertext and wrong keys. |
| AES-256-CBC | No | 16 bytes | Uses PKCS7 padding. Detects wrong keys via padding validation. |
| AES-256-XTS | No | 16 bytes (tweak) | No authentication. Designed for disk encryption. Wrong key produces silent garbage. |

Select via config:
```yaml
algorithm: "AES-256-GCM"
```
