# Chart 1 Decryption Analysis - AES-256-CBC-ESSIV

Source plot: `results/charts/chart1_decryption_aes_256_cbc_essiv.png`

This analysis excludes the 8000-file data point because it is no longer displayed. Quantitative values are medians of measured decryption wall-clock time. Error bars in the plot represent p5-p95 ranges.

## Overall Behaviour

CBC-ESSIV follows the expected architecture-driven trend: per-file keys become increasingly expensive as concurrency rises, while shared-key modes remain much flatter. The gap is modest when the server is high-capacity, larger under the 400 keys/s and 1200 keys/s profiles, and extreme under the 25 keys/s profile. The cipher itself is not the dominant factor; repeated key retrieval is.

## High-capacity / unlimited-parallelism server

| Files | Per-file key (s) | Shared key + IV/tweak (s) | Shared key + KDF (s) | Per-file / shared | Per-file / KDF | Runs |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0.0010 | 0.0009 | 0.0015 | 1.11x | 0.64x | 10/10/10 |
| 10 | 0.0070 | 0.0050 | 0.0059 | 1.40x | 1.19x | 10/10/10 |
| 100 | 0.060 | 0.028 | 0.039 | 2.15x | 1.53x | 10/10/10 |
| 1000 | 0.693 | 0.227 | 0.249 | 3.06x | 2.78x | 10/10/10 |
| 3000 | 1.410 | 0.576 | 0.591 | 2.45x | 2.39x | 7/10/10 |

Qualitatively, this subplot is the least server-bound. At one file, the modes are effectively indistinguishable (0.0010s, 0.0009s, 0.0015s). By 100 files, shared-key modes are faster, but the improvement is limited compared with the constrained-server profiles. At 3000 files, per-file decryption is 1.410s, while shared and KDF are 0.576s and 0.591s. This indicates that once server queueing is mostly removed, local client work and cryptographic processing become more visible.

## Single-threaded server, approximately 400 keys/s

| Files | Per-file key (s) | Shared key + IV/tweak (s) | Shared key + KDF (s) | Per-file / shared | Per-file / KDF | Runs |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0.0044 | 0.0039 | 0.0039 | 1.13x | 1.13x | 10/10/10 |
| 10 | 0.033 | 0.0068 | 0.0071 | 4.92x | 4.72x | 10/10/10 |
| 100 | 0.323 | 0.027 | 0.028 | 11.90x | 11.55x | 10/10/10 |
| 1000 | 3.128 | 0.195 | 0.189 | 16.06x | 16.52x | 10/10/10 |
| 3000 | 9.373 | 0.582 | 0.600 | 16.12x | 15.62x | 10/10/10 |

This is the default server-bound condition. The crossover is material by approximately 10 files. At 100 files, per-file decryption is 0.323s compared with 0.027s and 0.028s for shared modes. At 3000 files, the shared-key approaches are approximately 16.12x to 15.62x faster. This is the clearest evidence that repeated key retrieval dominates Mode A under normal server capacity.

## Three-threaded server, approximately 1200 keys/s

| Files | Per-file key (s) | Shared key + IV/tweak (s) | Shared key + KDF (s) | Per-file / shared | Per-file / KDF | Runs |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0.0034 | 0.0043 | 0.0039 | 0.78x | 0.85x | 10/10/10 |
| 10 | 0.012 | 0.0089 | 0.0080 | 1.37x | 1.52x | 10/10/10 |
| 100 | 0.093 | 0.041 | 0.031 | 2.27x | 2.98x | 10/10/10 |
| 1000 | 0.895 | 0.315 | 0.220 | 2.84x | 4.07x | 8/10/10 |
| 3000 | 2.685 | 0.558 | 0.552 | 4.81x | 4.86x | 6/10/10 |

The three-threaded server delays but does not remove the bottleneck. By 100 files, shared modes are already materially faster; by 3000 files, per-file decryption is 2.685s compared with 0.558s and 0.552s. More server workers reduce queueing but do not change the fact that Mode A performs one retrieval per file.

## Single-threaded server, approximately 25 keys/s

| Files | Per-file key (s) | Shared key + IV/tweak (s) | Shared key + KDF (s) | Per-file / shared | Per-file / KDF | Runs |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0.054 | 0.052 | 0.052 | 1.03x | 1.02x | 10/10/10 |
| 10 | 0.486 | 0.058 | 0.058 | 8.44x | 8.44x | 10/10/10 |
| 100 | 4.802 | 0.081 | 0.080 | 59.09x | 59.84x | 10/10/10 |
| 1000 | 47.8 | 0.282 | 0.281 | 169.92x | 170.07x | 10/10/10 |
| 3000 | 143.4 | 0.593 | 0.604 | 241.81x | 237.52x | 10/10/10 |

This subplot deliberately stresses key retrieval. At 100 files, per-file decryption is 4.802s while shared modes are only 0.081s and 0.080s. By 3000 files, per-file decryption reaches 143.4s, while shared and KDF remain near 0.593s and 0.604s. This profile produces the largest architectural gap, peaking around 241.81x at 3000 files.

## Interpretation

Across the displayed points, the governing behaviour is the number of remote key retrievals. Per-file keys require one server retrieval per file, so their wall-clock time grows rapidly as concurrency increases and server workers queue. Shared-key modes perform a one-off retrieval and then reuse or locally derive file-specific material, so their growth is much slower. The differences between shared and KDF are generally small compared with the difference between per-file and shared-key architecture.
