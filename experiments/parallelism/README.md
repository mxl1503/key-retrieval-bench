# Experiment: Parallelism vs. Total Batch Time

## What we test
How wall-clock batch time changes as the number of parallel client workers increases.
One line per encryption algorithm (AES-256-GCM, AES-256-XTS, AES-256-CBC-ESSIV).

## What we vary
- `num_workers`: 1, 2, 4, 8, 16

## What we keep constant
- `latency_ms`: 0 (no injected network delay)
- `num_files`: 100
- `file_size_bytes`: 1 MB
- `key_mode`: unique
- `seed`: 42

## Expected result
Wall-clock time decreases as workers increase, with diminishing returns as the
server becomes the bottleneck (single-threaded key serving serialises requests).
GCM should show the steepest improvement due to its lighter per-file CPU cost.
