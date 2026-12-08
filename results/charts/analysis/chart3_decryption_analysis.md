# Chart 3 Decryption Analysis - Concurrent Files With Realistic Latency

Source plot: `results/charts/chart3_decryption.png`

Chart 3 uses the default single-threaded server at approximately 400 keys/s, 1 MB files, and 100 ms one-way latency, stored as 200 ms round-trip latency. Quantitative values are median decryption wall-clock times.

## Overall Behaviour

The plot shows that latency makes all modes similar at one file, because every mode pays one round trip. As concurrency increases, per-file keys repeatedly pay the server and network path, while shared-key modes amortise a single key retrieval across the file set. The material crossover is therefore later than in Chart 1: visible by 10 files, clearly material around 100 files, and decisive by 1000 to 3000 files.

## AES-256-CBC-ESSIV

| Files | Per-file key (s) | Shared key + IV/tweak (s) | Shared key + KDF (s) | Per-file / shared | Per-file / KDF | Runs |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0.223 | 0.218 | 0.217 | 1.02x | 1.03x | 20/20/20 |
| 10 | 0.250 | 0.230 | 0.228 | 1.09x | 1.10x | 20/20/20 |
| 100 | 0.574 | 0.282 | 0.282 | 2.04x | 2.04x | 20/20/20 |
| 1000 | 3.750 | 0.457 | 0.474 | 8.21x | 7.90x | 20/20/20 |
| 3000 | 10.8 | 0.841 | 0.888 | 12.86x | 12.19x | 20/20/20 |

At one file, all modes are nearly identical: 0.223s for per-file, 0.218s for shared, and 0.217s for KDF. This is expected because no amortisation is possible. At 100 files, shared-key modes become materially faster: per-file is 0.574s, compared with 0.282s and 0.282s. At 3000 files, per-file reaches 10.8s, while shared and KDF remain at 0.841s and 0.888s, giving approximately 12.86x to 12.19x speedup.

## AES-256-XTS

| Files | Per-file key (s) | Shared key + IV/tweak (s) | Shared key + KDF (s) | Per-file / shared | Per-file / KDF | Runs |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0.231 | 0.229 | 0.228 | 1.01x | 1.01x | 20/20/20 |
| 10 | 0.263 | 0.241 | 0.241 | 1.09x | 1.09x | 20/20/20 |
| 100 | 0.581 | 0.297 | 0.296 | 1.96x | 1.96x | 20/20/20 |
| 1000 | 3.765 | 0.469 | 0.485 | 8.03x | 7.76x | 20/20/20 |
| 3000 | 11.0 | 0.734 | 0.749 | 14.95x | 14.65x | 20/20/20 |

At one file, all modes are nearly identical: 0.231s for per-file, 0.229s for shared, and 0.228s for KDF. This is expected because no amortisation is possible. At 100 files, shared-key modes become materially faster: per-file is 0.581s, compared with 0.297s and 0.296s. At 3000 files, per-file reaches 11.0s, while shared and KDF remain at 0.734s and 0.749s, giving approximately 14.95x to 14.65x speedup.

## AES-256-GCM

| Files | Per-file key (s) | Shared key + IV/tweak (s) | Shared key + KDF (s) | Per-file / shared | Per-file / KDF | Runs |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0.227 | 0.229 | 0.226 | 0.99x | 1.00x | 20/20/20 |
| 10 | 0.264 | 0.233 | 0.235 | 1.13x | 1.12x | 20/20/20 |
| 100 | 0.576 | 0.275 | 0.277 | 2.10x | 2.08x | 20/20/20 |
| 1000 | 3.785 | 0.425 | 0.430 | 8.90x | 8.81x | 20/20/20 |
| 3000 | 10.9 | 0.737 | 0.770 | 14.82x | 14.18x | 20/20/20 |

At one file, all modes are nearly identical: 0.227s for per-file, 0.229s for shared, and 0.226s for KDF. This is expected because no amortisation is possible. At 100 files, shared-key modes become materially faster: per-file is 0.576s, compared with 0.275s and 0.277s. At 3000 files, per-file reaches 10.9s, while shared and KDF remain at 0.737s and 0.770s, giving approximately 14.82x to 14.18x speedup.

## Interpretation

Chart 3 confirms that realistic network latency does not remove the shared-key advantage; it changes where the advantage becomes obvious. The low-concurrency region is dominated by the unavoidable 200 ms RTT. The high-concurrency region is dominated by the repeated retrieval behaviour of per-file keys. Shared-key and KDF modes remain close to each other, indicating that local derivation cost is secondary to avoiding repeated server round trips.
