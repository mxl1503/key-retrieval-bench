# Chart 3 Decryption Comparison Across Algorithms

This comparison covers the three algorithm subplots in Chart 3 under 100 ms one-way latency, 200 ms RTT, the default 400 keys/s server, and 1 MB files. Values are median wall-clock decryption times.

## Per-file key

| Algorithm | 1 file (s) | 10 files (s) | 100 files (s) | 1000 files (s) | 3000 files (s) |
|---|---:|---:|---:|---:|---:|
| CBC-ESSIV | 0.223 | 0.250 | 0.574 | 3.750 | 10.8 |
| XTS | 0.231 | 0.263 | 0.581 | 3.765 | 11.0 |
| GCM | 0.227 | 0.264 | 0.576 | 3.785 | 10.9 |

The per-file-key mode is almost identical across algorithms. At 3000 files, all three algorithms are around 10.8 to 11.0 seconds, showing that repeated retrieval and queueing dominate over cipher choice.

## Shared key + IV/tweak

| Algorithm | 1 file (s) | 10 files (s) | 100 files (s) | 1000 files (s) | 3000 files (s) |
|---|---:|---:|---:|---:|---:|
| CBC-ESSIV | 0.218 | 0.230 | 0.282 | 0.457 | 0.841 |
| XTS | 0.229 | 0.241 | 0.297 | 0.469 | 0.734 |
| GCM | 0.229 | 0.233 | 0.275 | 0.425 | 0.737 |

The shared-key mode keeps all algorithms below one second at 3000 files. GCM and XTS are close, with GCM slightly lower at some mid-range points, while CBC-ESSIV is similar but marginally higher at 3000 files. These differences are small compared with the per-file-key penalty.

## Shared key + KDF

| Algorithm | 1 file (s) | 10 files (s) | 100 files (s) | 1000 files (s) | 3000 files (s) |
|---|---:|---:|---:|---:|---:|
| CBC-ESSIV | 0.217 | 0.228 | 0.282 | 0.474 | 0.888 |
| XTS | 0.228 | 0.241 | 0.296 | 0.485 | 0.749 |
| GCM | 0.226 | 0.235 | 0.277 | 0.430 | 0.770 |

The KDF mode behaves similarly to the shared-key mode. KDF overhead does not reverse the architectural benefit of amortising server retrieval. GCM and XTS remain close, and neither algorithm shows a performance reason to prefer XTS over GCM.

## Overall Comparison

Chart 3 demonstrates that realistic latency compresses the low-concurrency results but amplifies the architectural difference at high concurrency. At one file, every algorithm and mode is close to the 200 ms RTT baseline. By 100 files, shared-key modes are about twice as fast as per-file keys. By 3000 files, shared-key modes are roughly 12x to 15x faster depending on algorithm and mode. AES-GCM and AES-XTS remain materially similar, so the result supports using GCM where authenticated encryption is desired.
