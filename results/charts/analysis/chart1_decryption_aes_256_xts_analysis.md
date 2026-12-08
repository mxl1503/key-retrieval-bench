# Chart 1 Decryption Analysis - AES-256-XTS

Source plot: `results/charts/chart1_decryption_aes_256_xts.png`

This analysis excludes the 8000-file data point because it is no longer displayed. Quantitative values are medians of measured decryption wall-clock time. Error bars in the plot represent p5-p95 ranges.

## Overall Behaviour

XTS shows the same key-management trend as the other algorithms: per-file keys scale poorly with finite server capacity, while shared-key modes amortise retrieval cost. Up to the displayed 3000-file point, the shared and KDF modes remain well below per-file-key decryption in every constrained-server profile. The previously observed 8000-file surge is intentionally excluded from this analysis.

## High-capacity / unlimited-parallelism server

| Files | Per-file key (s) | Shared key + IV/tweak (s) | Shared key + KDF (s) | Per-file / shared | Per-file / KDF | Runs |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0.0013 | 0.0012 | 0.0016 | 1.09x | 0.79x | 10/10/10 |
| 10 | 0.0061 | 0.0060 | 0.0061 | 1.01x | 1.00x | 9/10/10 |
| 100 | 0.058 | 0.034 | 0.030 | 1.70x | 1.93x | 7/10/10 |
| 1000 | 0.629 | 0.227 | 0.200 | 2.77x | 3.15x | 10/10/10 |
| 3000 | 3.112 | 0.577 | 0.720 | 5.39x | 4.32x | 7/10/10 |

Qualitatively, this subplot is the least server-bound. At one file, the modes are effectively indistinguishable (0.0013s, 0.0012s, 0.0016s). By 100 files, shared-key modes are faster, but the improvement is limited compared with the constrained-server profiles. At 3000 files, per-file decryption is 3.112s, while shared and KDF are 0.577s and 0.720s. This indicates that once server queueing is mostly removed, local client work and cryptographic processing become more visible.

## Single-threaded server, approximately 400 keys/s

| Files | Per-file key (s) | Shared key + IV/tweak (s) | Shared key + KDF (s) | Per-file / shared | Per-file / KDF | Runs |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0.0044 | 0.0041 | 0.0042 | 1.07x | 1.03x | 10/10/10 |
| 10 | 0.033 | 0.0072 | 0.0070 | 4.64x | 4.74x | 10/10/10 |
| 100 | 0.326 | 0.028 | 0.027 | 11.80x | 11.92x | 10/10/10 |
| 1000 | 3.151 | 0.194 | 0.191 | 16.24x | 16.46x | 10/10/10 |
| 3000 | 9.430 | 0.457 | 0.475 | 20.64x | 19.86x | 10/10/10 |

This is the default server-bound condition. The crossover is material by approximately 10 files. At 100 files, per-file decryption is 0.326s compared with 0.028s and 0.027s for shared modes. At 3000 files, the shared-key approaches are approximately 20.64x to 19.86x faster. This is the clearest evidence that repeated key retrieval dominates Mode A under normal server capacity.

## Three-threaded server, approximately 1200 keys/s

| Files | Per-file key (s) | Shared key + IV/tweak (s) | Shared key + KDF (s) | Per-file / shared | Per-file / KDF | Runs |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0.0039 | 0.0042 | 0.0058 | 0.93x | 0.67x | 10/10/10 |
| 10 | 0.014 | 0.0078 | 0.012 | 1.84x | 1.22x | 9/10/10 |
| 100 | 0.111 | 0.029 | 0.053 | 3.85x | 2.08x | 10/10/10 |
| 1000 | 1.064 | 0.190 | 0.258 | 5.59x | 4.13x | 8/10/10 |
| 3000 | 3.219 | 0.473 | 0.551 | 6.80x | 5.84x | 6/10/10 |

The three-threaded server delays but does not remove the bottleneck. By 100 files, shared modes are already materially faster; by 3000 files, per-file decryption is 3.219s compared with 0.473s and 0.551s. More server workers reduce queueing but do not change the fact that Mode A performs one retrieval per file.

## Single-threaded server, approximately 25 keys/s

| Files | Per-file key (s) | Shared key + IV/tweak (s) | Shared key + KDF (s) | Per-file / shared | Per-file / KDF | Runs |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0.055 | 0.054 | 0.053 | 1.00x | 1.04x | 10/10/10 |
| 10 | 0.484 | 0.058 | 0.057 | 8.42x | 8.46x | 10/10/10 |
| 100 | 4.776 | 0.079 | 0.081 | 60.73x | 59.30x | 10/10/10 |
| 1000 | 47.8 | 0.259 | 0.247 | 184.78x | 193.61x | 10/10/10 |
| 3000 | 143.5 | 0.502 | 0.517 | 285.70x | 277.42x | 10/10/10 |

This subplot deliberately stresses key retrieval. At 100 files, per-file decryption is 4.776s while shared modes are only 0.079s and 0.081s. By 3000 files, per-file decryption reaches 143.5s, while shared and KDF remain near 0.502s and 0.517s. This profile produces the largest architectural gap, peaking around 285.70x at 3000 files.

## Interpretation

Across the displayed points, the governing behaviour is the number of remote key retrievals. Per-file keys require one server retrieval per file, so their wall-clock time grows rapidly as concurrency increases and server workers queue. Shared-key modes perform a one-off retrieval and then reuse or locally derive file-specific material, so their growth is much slower. The differences between shared and KDF are generally small compared with the difference between per-file and shared-key architecture.
