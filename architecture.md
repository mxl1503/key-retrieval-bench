## Architure 1
```mermaid
flowchart LR

subgraph UNIVERSE[" "]
  direction LR

  subgraph RUN["experiment-runner (CLI)"]
    R1["Experiment Config"]
    R2["Experiment Orchestrator"]
  end

  subgraph CLIENT["client"]
    direction TB
    C0["Concurrent workers"]
    C1["File source"]
    C2["Header Builder/Parser
    (file_id, iv, nonce etc)"]
    C3{"Key Mode
    Mode1: per-file
    Mode2: shared + KDF"}
    C3a["Key Cache"]
    C4["KDF Module"]
    C5["Cipher Module"]
    C6["Network Client"]
    C7["Metrics Collector"]
  end

  subgraph MIDDLEWARE["latency-middleware"]
    N1["Latency profile simulator"]
  end

  subgraph SERVER["key-server"]
    direction TB
    S1["API Handler"]
    S3["Key Access Layer"]
    S4["Concurrent workers"]
  end
end

  subgraph KSTORE["key-store"]
    K1[("Key Table ")]
  end

%% Artifacts storage
subgraph ART["Artifacts"]
  V1[("Results + Logs
  CSV/JSON")]
  V2[("Run Snapshot
  config + versions + seeds")]
end

%% Orchestrator doing the orchestration
R1 --> R2
R2 -->|"configure concurrency
 + key mode"| C0
R2 -->|"configure concurrency"| S4
R2 -->|"configure latency profile"| N1
R2 -->|"write run snapshot"| V2

%% Client data path
C0 --> C1 --> C2 --> C3a
C3a -->|"cache miss"| C6
C3a -->|"cache hit"| C3
C3 -->|"Mode1"| C5
C3 -->|"Mode2"| C4 --> C5
C5 --> C7 -->|"write metrics"| V1

%% Key fetch path
C6 -->|"key request"| N1 -->|"forward"| S1 --> S3 --> S4 -->|"lookup"| K1
K1 -->|"key"| S1 --> N1 -->|"key response"| C6
C6 -->|"cache populate"| C3a
C6 --> C3
```



# Architecture 2

```mermaid
flowchart TB
  Config["Experiment Config (YAML)"] --> Orch["Experiment Orchestrator"]
  Orch -->|"configure delay + upstream"| Middleware["Latency Middleware"]
  Orch -->|"run loop"| Client["KeyClient"]

  Client -->|"GET /keys/*"| Middleware
  Orch -->|"POST /keys/load"| Middleware
  Orch -->|"GET /health"| Middleware

  Middleware -->|"relay request/response"| Server["Key Server"]
  Server --> Store[("Key Store")]

  Orch --> Results[("Results CSV + config snapshot")]
```

```mermaid
sequenceDiagram
  participant Orch as Orchestrator/Client
  participant Mid as LatencyMiddleware
  participant Srv as KeyServer

  Orch->>Mid: request
  Note over Mid: sleep delay_request
  Mid->>Srv: forward request
  Srv-->>Mid: response
  Note over Mid: sleep delay_response
  Mid-->>Orch: response
```

`latency_ms` is configured in orchestrator config and split between request/response
delay inside middleware, so all inter-application HTTP follows the same path:
`orchestrator/client -> middleware -> server -> middleware -> orchestrator/client`.