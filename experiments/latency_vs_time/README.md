# Experiment: Latency vs. Total Batch Time

## What we test
How wall-clock batch time scales with simulated network latency between client
and key server. One plot per algorithm, with one line per batch size (num_files).

## What we vary
- `latency_ms`: 0, 10, 25, 50, 100, 200
- `num_files`: 10, 50, 100

## What we keep constant
- `num_workers`: equal to `num_files` (fully parallel client)
- `file_size_bytes`: 1 MB
- `key_mode`: unique
- `seed`: 42
- Algorithms: AES-256-GCM, AES-256-CBC-ESSIV (separate plots)

## Expected result
Total time grows linearly with latency, scaled by num_files (since each file
needs its own key retrieval round trip). Higher file counts produce steeper
slopes. The gap between algorithms should be negligible compared to the
latency overhead.
