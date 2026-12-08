# Chart 1 Decryption Analysis - AES-256-GCM

Source plot: `results/charts/chart1_decryption_aes_256_gcm.png`

This analysis excludes the 8000-file data point because it is no longer displayed. Quantitative values are medians of measured decryption wall-clock time. Error bars in the plot represent p5-p95 ranges.

## Overall Behaviour

GCM shows strong shared-key scaling across all server profiles. In the default 400 keys/s profile, shared-key modes are already materially faster by 10 files and remain around an order of magnitude faster at 1000 to 3000 files. GCM also has one of the lower shared-key curves among the algorithms, but this difference is secondary to the key-retrieval architecture.

## High-capacity / unlimited-parallelism server

| Files | Per-file key (s) | Shared key + IV/tweak (s) | Shared key + KDF (s) | Per-file / shared | Per-file / KDF | Runs |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0.0010 | 0.0007 | 0.0007 | 1.52x | 1.40x | 10/10/10 |
| 10 | 0.0058 | 0.0026 | 0.0026 | 2.25x | 2.21x | 10/10/10 |
| 100 | 0.048 | 0.018 | 0.018 | 2.69x | 2.61x | 7/10/10 |
| 1000 | 0.549 | 0.164 | 0.181 | 3.36x | 3.04x | 9/10/10 |
| 3000 | 2.712 | 0.500 | 0.489 | 5.42x | 5.55x | 9/10/10 |

Qualitatively, this subplot is the least server-bound. At one file, the modes are effectively indistinguishable (0.0010s, 0.0007s, 0.0007s). By 100 files, shared-key modes are faster, but the improvement is limited compared with the constrained-server profiles. At 3000 files, per-file decryption is 2.712s, while shared and KDF are 0.500s and 0.489s. This indicates that once server queueing is mostly removed, local client work and cryptographic processing become more visible.

## Single-threaded server, approximately 400 keys/s

| Files | Per-file key (s) | Shared key + IV/tweak (s) | Shared key + KDF (s) | Per-file / shared | Per-file / KDF | Runs |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0.0039 | 0.0038 | 0.0038 | 1.02x | 1.02x | 10/10/10 |
| 10 | 0.033 | 0.0055 | 0.0055 | 5.99x | 5.99x | 10/10/10 |
| 100 | 0.330 | 0.020 | 0.021 | 16.16x | 15.74x | 10/10/10 |
| 1000 | 3.167 | 0.156 | 0.161 | 20.27x | 19.70x | 10/10/10 |
| 3000 | 9.449 | 0.467 | 0.495 | 20.25x | 19.10x | 10/10/10 |

This is the default server-bound condition. The crossover is material by approximately 10 files. At 100 files, per-file decryption is 0.330s compared with 0.020s and 0.021s for shared modes. At 3000 files, the shared-key approaches are approximately 20.25x to 19.10x faster. This is the clearest evidence that repeated key retrieval dominates Mode A under normal server capacity.

## Three-threaded server, approximately 1200 keys/s

| Files | Per-file key (s) | Shared key + IV/tweak (s) | Shared key + KDF (s) | Per-file / shared | Per-file / KDF | Runs |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0.0034 | 0.0034 | 0.0033 | 1.00x | 1.02x | 10/10/10 |
| 10 | 0.012 | 0.0051 | 0.0052 | 2.44x | 2.40x | 10/10/10 |
| 100 | 0.090 | 0.020 | 0.021 | 4.54x | 4.29x | 8/10/10 |
| 1000 | 0.892 | 0.157 | 0.165 | 5.68x | 5.42x | 8/10/10 |
| 3000 | 2.654 | 0.469 | 0.490 | 5.66x | 5.42x | 5/10/10 |

The three-threaded server delays but does not remove the bottleneck. By 100 files, shared modes are already materially faster; by 3000 files, per-file decryption is 2.654s compared with 0.469s and 0.490s. More server workers reduce queueing but do not change the fact that Mode A performs one retrieval per file.

## Single-threaded server, approximately 25 keys/s

| Files | Per-file key (s) | Shared key + IV/tweak (s) | Shared key + KDF (s) | Per-file / shared | Per-file / KDF | Runs |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0.052 | 0.053 | 0.053 | 0.99x | 0.98x | 10/10/10 |
| 10 | 0.487 | 0.055 | 0.055 | 8.79x | 8.79x | 10/10/10 |
| 100 | 4.791 | 0.073 | 0.073 | 65.54x | 65.24x | 10/10/10 |
| 1000 | 47.8 | 0.208 | 0.212 | 229.78x | 225.55x | 10/10/10 |
| 3000 | 143.6 | 0.506 | 0.519 | 283.64x | 276.67x | 10/10/10 |

This subplot deliberately stresses key retrieval. At 100 files, per-file decryption is 4.791s while shared modes are only 0.073s and 0.073s. By 3000 files, per-file decryption reaches 143.6s, while shared and KDF remain near 0.506s and 0.519s. This profile produces the largest architectural gap, peaking around 283.64x at 3000 files.

## Interpretation

Across the displayed points, the governing behaviour is the number of remote key retrievals. Per-file keys require one server retrieval per file, so their wall-clock time grows rapidly as concurrency increases and server workers queue. Shared-key modes perform a one-off retrieval and then reuse or locally derive file-specific material, so their growth is much slower. The differences between shared and KDF are generally small compared with the difference between per-file and shared-key architecture.
