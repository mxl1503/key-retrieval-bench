# Comprehensive Chart 3 Decryption Analysis

Source plot: `results/charts/chart3_decryption.png`

Chart 3 measures concurrent-file decryption under realistic network conditions: 100 ms one-way latency, represented as 200 ms round-trip latency. It uses the default single-threaded server at approximately 400 keys/s and 1 MB files. All quantitative values are median wall-clock decryption times, and plotted error bars represent p5-p95 ranges.

## Purpose And Experimental Setting

Chart 3 is the realistic-latency counterpart to Chart 1. Where Chart 1 removes network delay to isolate server throughput, Chart 3 includes the latency expected in a deployed client-server setting. This matters because all modes must pay at least one round trip before decryption can proceed. The key question is whether shared-key modes still outperform per-file keys once realistic latency is included.

The chart contains three algorithm subplots:

- AES-256-CBC-ESSIV;
- AES-256-XTS;
- AES-256-GCM.

Each subplot compares three key modes:

- per-file key retrieval;
- shared key with per-file IV/tweak material;
- shared key with per-file key derivation using KDF.

The displayed file counts are 1, 10, 100, 1000, and 3000 concurrent files.

## Executive Interpretation

Chart 3 shows that realistic latency delays the visible crossover point but does not remove the shared-key advantage. At one file, all modes are nearly identical because each mode pays one 200 ms round trip. At 10 files, shared-key modes are only modestly faster. At approximately 100 concurrent files, shared-key modes become clearly and materially faster, reaching about a 2x improvement over per-file keys. At 1000 and 3000 files, the shared-key advantage becomes decisive.

At 3000 files, per-file-key decryption takes approximately 10.8s to 11.0s across all algorithms. Shared-key modes remain below 0.9s. This corresponds to speedups of approximately 12x to 15x depending on algorithm and mode.

The chart also shows that AES-GCM and AES-XTS have very similar performance. The per-file-key lines are effectively indistinguishable across algorithms because repeated key retrieval and queueing dominate total time. In shared-key modes, GCM and XTS are close, with no performance evidence that XTS is required over GCM.

## AES-256-CBC-ESSIV Subplot

| Files | Per-file key (s) | Shared key + IV/tweak (s) | Shared key + KDF (s) | Per-file / shared | Per-file / KDF |
|---:|---:|---:|---:|---:|---:|
| 1 | 0.223 | 0.218 | 0.217 | 1.02x | 1.03x |
| 10 | 0.250 | 0.230 | 0.228 | 1.09x | 1.10x |
| 100 | 0.574 | 0.282 | 0.282 | 2.04x | 2.04x |
| 1000 | 3.750 | 0.457 | 0.474 | 8.21x | 7.90x |
| 3000 | 10.8 | 0.841 | 0.888 | 12.86x | 12.19x |

CBC-ESSIV shows the expected latency-driven pattern. At one file, all modes are close to the round-trip baseline: 0.223s for per-file keys, 0.218s for shared keys, and 0.217s for KDF. There is no meaningful shared-key advantage at this point because there is no retrieval cost to amortise.

At 10 files, shared-key modes begin to pull ahead, but only modestly. The per-file-key mode takes 0.250s, while shared and KDF take 0.230s and 0.228s. This is only around a 1.1x improvement.

At 100 files, the crossover becomes material. Per-file-key decryption takes 0.574s, while both shared-key modes take approximately 0.282s. This is about a 2x improvement. By 1000 files, the per-file-key mode reaches 3.750s, while shared and KDF remain below 0.5s. At 3000 files, per-file-key decryption reaches 10.8s, while shared and KDF remain at 0.841s and 0.888s.

The CBC-ESSIV subplot therefore shows that realistic latency compresses low-concurrency differences but does not change the high-concurrency conclusion: per-file retrieval becomes queue-bound, while shared-key modes amortise the retrieval cost.

## AES-256-XTS Subplot

| Files | Per-file key (s) | Shared key + IV/tweak (s) | Shared key + KDF (s) | Per-file / shared | Per-file / KDF |
|---:|---:|---:|---:|---:|---:|
| 1 | 0.231 | 0.229 | 0.228 | 1.01x | 1.01x |
| 10 | 0.263 | 0.241 | 0.241 | 1.09x | 1.09x |
| 100 | 0.581 | 0.297 | 0.296 | 1.96x | 1.96x |
| 1000 | 3.765 | 0.469 | 0.485 | 8.03x | 7.76x |
| 3000 | 11.0 | 0.734 | 0.749 | 14.95x | 14.65x |

XTS follows the same architecture-driven trend as CBC-ESSIV. At one file, all modes are essentially equal: 0.231s per-file, 0.229s shared, and 0.228s KDF. This is expected under a 200 ms RTT because each mode still performs one server retrieval.

At 10 files, the improvement remains small. Per-file-key decryption takes 0.263s, while shared and KDF both take approximately 0.241s. The shared-key modes are faster, but not yet by a large margin.

At 100 files, the shared-key modes become approximately twice as fast. Per-file-key decryption is 0.581s, while shared and KDF are 0.297s and 0.296s. At 1000 files, per-file-key decryption rises to 3.765s, while shared and KDF remain below 0.5s. At 3000 files, the per-file-key mode reaches 11.0s, while shared and KDF remain at 0.734s and 0.749s.

XTS has the strongest 3000-file shared-key speedup in Chart 3: approximately 14.95x for shared and 14.65x for KDF. This should not be read as XTS being fundamentally required for performance, because GCM is extremely close at the same point. Rather, it shows that XTS also benefits strongly from the shared-key architecture.

## AES-256-GCM Subplot

| Files | Per-file key (s) | Shared key + IV/tweak (s) | Shared key + KDF (s) | Per-file / shared | Per-file / KDF |
|---:|---:|---:|---:|---:|---:|
| 1 | 0.227 | 0.229 | 0.226 | 0.99x | 1.00x |
| 10 | 0.264 | 0.233 | 0.235 | 1.13x | 1.12x |
| 100 | 0.576 | 0.275 | 0.277 | 2.10x | 2.08x |
| 1000 | 3.785 | 0.425 | 0.430 | 8.90x | 8.81x |
| 3000 | 10.9 | 0.737 | 0.770 | 14.82x | 14.18x |

GCM again follows the same overall pattern. At one file, all modes sit near the round-trip baseline: 0.227s for per-file keys, 0.229s for shared keys, and 0.226s for KDF. The per-file/shared ratio is effectively 1x, so there is no meaningful architectural advantage at the single-file point.

At 10 files, GCM shared-key modes begin to separate slightly more than the other algorithms. Per-file-key decryption takes 0.264s, while shared and KDF take 0.233s and 0.235s. This is still only around a 1.1x improvement.

At 100 files, GCM shared-key modes become clearly faster. Per-file-key decryption is 0.576s, compared with 0.275s shared and 0.277s KDF. This is approximately a 2.1x speedup. At 1000 files, per-file-key decryption reaches 3.785s, while shared and KDF remain around 0.425s and 0.430s. At 3000 files, per-file-key decryption reaches 10.9s, while shared and KDF remain at 0.737s and 0.770s.

GCM therefore remains operationally viable under realistic latency. It is not materially slower than XTS in the displayed range, and it provides authenticated encryption, which is an important security advantage where nonce management can be handled correctly.

## Cross-Algorithm Comparison

The per-file-key results are almost identical across algorithms:

- at 100 files, all per-file-key modes are approximately 0.574s to 0.581s;
- at 1000 files, all are approximately 3.750s to 3.785s;
- at 3000 files, all are approximately 10.8s to 11.0s.

This similarity shows that per-file-key performance is dominated by repeated key retrieval and server queueing. The cipher is not the controlling variable.

In shared-key mode, all algorithms remain below one second at 3000 files:

- CBC-ESSIV: 0.841s shared, 0.888s KDF;
- XTS: 0.734s shared, 0.749s KDF;
- GCM: 0.737s shared, 0.770s KDF.

XTS and GCM are nearly identical at 3000 files. GCM is slightly faster at some mid-range points, especially around 100 and 1000 files, while XTS is marginally faster at the 3000-file shared-key point. These differences are small compared with the approximately 10-second per-file-key cost at the same concurrency.

The KDF mode remains close to the direct shared-key mode. This indicates that local derivation overhead is not the primary bottleneck for 1 MB files under these conditions. The key benefit comes from avoiding repeated server round trips, not from choosing one shared-key variant over the other.

## Crossover Interpretation

Chart 3's crossover behaviour differs from Chart 1 because of the 200 ms RTT. At one file, no mode can avoid the initial server retrieval, so all modes cluster around the same baseline. At 10 files, the repeated per-file retrieval cost has begun to appear, but the gap is still modest because the client can overlap some work and the number of files is still small.

At approximately 100 concurrent files, the shared-key systems begin to materially outperform per-file keys. Across all algorithms, the shared-key modes are about twice as fast at this point. By 1000 files, the speedup grows to roughly 8x to 9x. By 3000 files, the speedup reaches roughly 12x to 15x.

This is exactly the expected behaviour for an amortised-retrieval design. Mode A repeats the server path once per file. Modes B and C retrieve a shared key once and then perform local work for each file. As file count rises, Mode A accumulates network and server queueing cost while Modes B and C mostly avoid it.

## Anomalies And Caveats

There are no major qualitative anomalies in Chart 3. The curves behave consistently across all three algorithms. The low-concurrency similarity across modes is expected because of the 200 ms round trip. The high-concurrency divergence is expected because per-file keys repeat the server retrieval path.

The main caveat is that Chart 3 measures a finite local client and server implementation, not an ideal mathematical model. The client uses a finite worker pool, and the server has one worker in the default configuration. Therefore, the measured values include client scheduling, request handling, server queueing, and local crypto work in addition to the nominal network latency.

## Final Chart 3 Conclusion

Chart 3 demonstrates that under realistic latency, shared-key modes begin to show an advantage by 10 files and become materially faster at approximately 100 concurrent files. At 3000 files, shared-key modes are roughly 12x to 15x faster than per-file keys.

The chart directly supports the conclusion that shared-key architecture is preferable for high-concurrency decryption workloads. It also supports the conclusion that AES-GCM is acceptable from a performance perspective. XTS is not forced on performance grounds; the dominant performance factor is avoiding repeated key retrieval, not selecting XTS over GCM.
