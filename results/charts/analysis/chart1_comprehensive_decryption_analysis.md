# Comprehensive Chart 1 Decryption Analysis

Source plots: `results/charts/chart1_decryption_aes_256_cbc_essiv.png`, `results/charts/chart1_decryption_aes_256_xts.png`, and `results/charts/chart1_decryption_aes_256_gcm.png`.

This analysis excludes the 8000-file point because it is no longer displayed. Values are median wall-clock decryption times; error bars in the plots represent p5-p95 ranges.

## Overview

Chart 1 removes network latency to isolate server-throughput pressure. Each algorithm is plotted separately, with four server-profile subplots: high-capacity server, single-threaded approximately 400 keys/s, three-threaded approximately 1200 keys/s, and single-threaded approximately 25 keys/s.

The main trend is architectural rather than cipher-specific. Across CBC-ESSIV, XTS, and GCM, the per-file-key line rises steeply because every file requires a separate server-side key retrieval. The shared-key and KDF lines grow much more slowly because they amortise a single key retrieval across the file set.

The default 400 keys/s server shows a material shared-key advantage from approximately 10 concurrent files. By 100 files, shared-key modes are already around 12x to 16x faster depending on algorithm. By 3000 files, shared-key modes are roughly 16x to 21x faster under the default server profile.

## High-Capacity Server Subplot

This subplot has the smallest separation because server queueing is mostly removed. At 3000 files, per-file decryption is 1.410s for CBC-ESSIV, 3.112s for XTS, and 2.712s for GCM. The corresponding shared-key/KDF values are 0.576s/0.591s for CBC-ESSIV, 0.577s/0.720s for XTS, and 0.500s/0.489s for GCM.

The shared-key advantage remains visible, but it is less dramatic than in the constrained-server profiles: approximately 2.45x for CBC-ESSIV and about 5.4x for XTS/GCM at 3000 files. This indicates that once server delay is reduced, local client work, scheduling, memory movement, and crypto cost become more visible.

## Default 400 Keys/S Server Subplot

This is the key subplot for RQ1. At 10 files, shared-key modes are already materially faster: CBC-ESSIV is 0.033s per-file versus 0.0068s/0.0071s shared/KDF; XTS is 0.033s versus 0.0072s/0.0070s; GCM is 0.033s versus 0.0055s/0.0055s.

At 3000 files, the default-profile results are:

- CBC-ESSIV: 9.373s per-file, 0.582s shared, 0.600s KDF;
- XTS: 9.430s per-file, 0.457s shared, 0.475s KDF;
- GCM: 9.449s per-file, 0.467s shared, 0.495s KDF.

The per-file-key lines are almost identical across algorithms, showing that repeated server retrieval dominates over cipher choice. At 3000 files, shared-key modes are roughly 16x to 21x faster.

## Three-Threaded 1200 Keys/S Server Subplot

Increasing server capacity reduces the per-file-key penalty but does not remove it. At 3000 files:

- CBC-ESSIV: 2.685s per-file, 0.558s shared, 0.552s KDF;
- XTS: 3.219s per-file, 0.473s shared, 0.551s KDF;
- GCM: 2.654s per-file, 0.469s shared, 0.490s KDF.

The speedups at 3000 files range from approximately 4.8x to 6.8x. This is smaller than in the default 400 keys/s profile because the server has three workers instead of one. The important interpretation is that scaling server throughput improves the per-file-key design but does not change its underlying dependency on one key retrieval per file.

## 25 Keys/S Server Subplot

This profile makes the key-retrieval bottleneck most obvious. At 3000 files:

- CBC-ESSIV: 143.4s per-file, 0.593s shared, 0.604s KDF;
- XTS: 143.5s per-file, 0.502s shared, 0.517s KDF;
- GCM: 143.6s per-file, 0.506s shared, 0.519s KDF.

The per-file-key results are essentially identical across algorithms because the slow key server dominates. Shared-key modes remain below one second, producing approximately 238x to 286x speedups. This is the clearest evidence that per-file keys scale poorly when each file requires a slow remote unwrap.

## Algorithm Comparison

Chart 1 does not support choosing XTS for performance reasons. In per-file-key mode, CBC-ESSIV, XTS, and GCM are nearly identical under constrained server profiles because server retrieval dominates. In shared-key modes, GCM and XTS are close, with small point-by-point differences that are much smaller than the gap between per-file and shared-key retrieval.

## Anomalies And Caveats

Some high-concurrency per-file points have fewer successful runs than the shared-key points, so those values should be interpreted with slightly more caution. The high-capacity subplot is also affected by local benchmark limits because server delay is reduced. The excluded 8000-file point should not be discussed because it is no longer displayed.

## Final Chart 1 Conclusion

Chart 1 shows that shared-key modes begin to materially outperform per-file keys at approximately 10 concurrent files under the default 400 keys/s server. By 100 files, the advantage is already large; by 3000 files, shared-key modes are roughly 16x to 21x faster under the default server profile and more than 200x faster under the 25 keys/s profile.

The result directly supports the conclusion that key retrieval architecture matters more than cipher choice for 1 MB concurrent-file decryption. AES-GCM, AES-XTS, and AES-CBC-ESSIV all follow the same architecture-driven pattern. There is no evidence in Chart 1 that XTS is required on performance grounds.
