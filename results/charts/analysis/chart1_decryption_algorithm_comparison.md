# Chart 1 Decryption Comparison Across Algorithms

This comparison covers the three Chart 1 decryption plots and excludes the 8000-file data point because it is no longer displayed. Values are median wall-clock decryption times.

## High-capacity / unlimited-parallelism server

| Algorithm | Mode | 1 file (s) | 10 files (s) | 100 files (s) | 1000 files (s) | 3000 files (s) | 3000 per-file/shared ratio |
|---|---|---:|---:|---:|---:|---:|---:|
| CBC-ESSIV | Per-file key | 0.0010 | 0.0070 | 0.060 | 0.693 | 1.410 | - |
| CBC-ESSIV | Shared key + IV/tweak | 0.0009 | 0.0050 | 0.028 | 0.227 | 0.576 | 2.45x |
| CBC-ESSIV | Shared key + KDF | 0.0015 | 0.0059 | 0.039 | 0.249 | 0.591 | 2.39x |
| XTS | Per-file key | 0.0013 | 0.0061 | 0.058 | 0.629 | 3.112 | - |
| XTS | Shared key + IV/tweak | 0.0012 | 0.0060 | 0.034 | 0.227 | 0.577 | 5.39x |
| XTS | Shared key + KDF | 0.0016 | 0.0061 | 0.030 | 0.200 | 0.720 | 4.32x |
| GCM | Per-file key | 0.0010 | 0.0058 | 0.048 | 0.549 | 2.712 | - |
| GCM | Shared key + IV/tweak | 0.0007 | 0.0026 | 0.018 | 0.164 | 0.500 | 5.42x |
| GCM | Shared key + KDF | 0.0007 | 0.0026 | 0.018 | 0.181 | 0.489 | 5.55x |

Qualitatively, all algorithms show the smallest separation between per-file and shared modes in this subplot. CBC-ESSIV and GCM shared modes remain below their per-file lines, while XTS is somewhat more variable at high displayed concurrency. Since server queueing is minimised, the remaining differences are mainly local crypto cost, key size, client scheduling, and memory pressure.

## Single-threaded server, approximately 400 keys/s

| Algorithm | Mode | 1 file (s) | 10 files (s) | 100 files (s) | 1000 files (s) | 3000 files (s) | 3000 per-file/shared ratio |
|---|---|---:|---:|---:|---:|---:|---:|
| CBC-ESSIV | Per-file key | 0.0044 | 0.033 | 0.323 | 3.128 | 9.373 | - |
| CBC-ESSIV | Shared key + IV/tweak | 0.0039 | 0.0068 | 0.027 | 0.195 | 0.582 | 16.12x |
| CBC-ESSIV | Shared key + KDF | 0.0039 | 0.0071 | 0.028 | 0.189 | 0.600 | 15.62x |
| XTS | Per-file key | 0.0044 | 0.033 | 0.326 | 3.151 | 9.430 | - |
| XTS | Shared key + IV/tweak | 0.0041 | 0.0072 | 0.028 | 0.194 | 0.457 | 20.64x |
| XTS | Shared key + KDF | 0.0042 | 0.0070 | 0.027 | 0.191 | 0.475 | 19.86x |
| GCM | Per-file key | 0.0039 | 0.033 | 0.330 | 3.167 | 9.449 | - |
| GCM | Shared key + IV/tweak | 0.0038 | 0.0055 | 0.020 | 0.156 | 0.467 | 20.25x |
| GCM | Shared key + KDF | 0.0038 | 0.0055 | 0.021 | 0.161 | 0.495 | 19.10x |

This profile shows the cleanest cross-algorithm result. Per-file-key CBC-ESSIV, XTS, and GCM are almost identical at high concurrency because server retrieval dominates. Shared-key GCM and XTS are close, with GCM often slightly lower, but the difference is much smaller than the per-file versus shared-key gap.

## Three-threaded server, approximately 1200 keys/s

| Algorithm | Mode | 1 file (s) | 10 files (s) | 100 files (s) | 1000 files (s) | 3000 files (s) | 3000 per-file/shared ratio |
|---|---|---:|---:|---:|---:|---:|---:|
| CBC-ESSIV | Per-file key | 0.0034 | 0.012 | 0.093 | 0.895 | 2.685 | - |
| CBC-ESSIV | Shared key + IV/tweak | 0.0043 | 0.0089 | 0.041 | 0.315 | 0.558 | 4.81x |
| CBC-ESSIV | Shared key + KDF | 0.0039 | 0.0080 | 0.031 | 0.220 | 0.552 | 4.86x |
| XTS | Per-file key | 0.0039 | 0.014 | 0.111 | 1.064 | 3.219 | - |
| XTS | Shared key + IV/tweak | 0.0042 | 0.0078 | 0.029 | 0.190 | 0.473 | 6.80x |
| XTS | Shared key + KDF | 0.0058 | 0.012 | 0.053 | 0.258 | 0.551 | 5.84x |
| GCM | Per-file key | 0.0034 | 0.012 | 0.090 | 0.892 | 2.654 | - |
| GCM | Shared key + IV/tweak | 0.0034 | 0.0051 | 0.020 | 0.157 | 0.469 | 5.66x |
| GCM | Shared key + KDF | 0.0033 | 0.0052 | 0.021 | 0.165 | 0.490 | 5.42x |

With three server workers, all per-file-key curves improve relative to the 400 keys/s profile, but the ordering remains architecture-driven. The per-file lines still rise much faster than shared-key lines, and the algorithms remain closer to each other than the key modes are.

## Single-threaded server, approximately 25 keys/s

| Algorithm | Mode | 1 file (s) | 10 files (s) | 100 files (s) | 1000 files (s) | 3000 files (s) | 3000 per-file/shared ratio |
|---|---|---:|---:|---:|---:|---:|---:|
| CBC-ESSIV | Per-file key | 0.054 | 0.486 | 4.802 | 47.8 | 143.4 | - |
| CBC-ESSIV | Shared key + IV/tweak | 0.052 | 0.058 | 0.081 | 0.282 | 0.593 | 241.81x |
| CBC-ESSIV | Shared key + KDF | 0.052 | 0.058 | 0.080 | 0.281 | 0.604 | 237.52x |
| XTS | Per-file key | 0.055 | 0.484 | 4.776 | 47.8 | 143.5 | - |
| XTS | Shared key + IV/tweak | 0.054 | 0.058 | 0.079 | 0.259 | 0.502 | 285.70x |
| XTS | Shared key + KDF | 0.053 | 0.057 | 0.081 | 0.247 | 0.517 | 277.42x |
| GCM | Per-file key | 0.052 | 0.487 | 4.791 | 47.8 | 143.6 | - |
| GCM | Shared key + IV/tweak | 0.053 | 0.055 | 0.073 | 0.208 | 0.506 | 283.64x |
| GCM | Shared key + KDF | 0.053 | 0.055 | 0.073 | 0.212 | 0.519 | 276.67x |

The 25 keys/s profile makes the per-file-key penalty overwhelming for every algorithm. CBC-ESSIV, XTS, and GCM all reach roughly the same per-file wall-clock time at high concurrency because the slow key server dominates. Shared-key modes stay below one second at 3000 files for all algorithms, so the algorithm choice is not the decisive factor.

## Overall Comparison

Across Chart 1, the strongest pattern is not AES-CBC-ESSIV versus AES-XTS versus AES-GCM. It is per-file key retrieval versus shared-key retrieval. Algorithm-level differences are visible mostly in shared-key modes where server cost has been amortised, but even there they are smaller than the architectural gap. No displayed Chart 1 subplot provides evidence that XTS is required for decryption performance over GCM.
