# RQ1 Analysis - Shared-Key vs Per-File Key Crossover

Research Question 1: At what number of concurrent files does the shared-key system significantly outperform per-file keys in terms of decryption time?

This answer draws on:

- `results/charts/chart1_decryption_aes_256_cbc_essiv.png`
- `results/charts/chart1_decryption_aes_256_xts.png`
- `results/charts/chart1_decryption_aes_256_gcm.png`
- `results/charts/chart3_decryption.png`
- `results/charts/analysis/chart1_comprehensive_decryption_analysis.md`
- `results/charts/analysis/chart3_comprehensive_decryption_analysis.md`

The 8000-file point is excluded because it is no longer displayed.

## Direct Answer

There is no single universal crossover point. The crossover depends on server capacity and network latency.

Under Chart 1's server-bound default condition, shared-key begins to materially outperform per-file keys at approximately 10 concurrent files. This is visible in the single-threaded approximately 400 keys/s subplot for all three algorithms. At 10 files, the per-file-key line is already several times above the shared-key and KDF lines.

Under Chart 3's realistic-latency condition, shared-key modes begin to separate at 10 files but become clearly and materially faster at approximately 100 concurrent files. At 100 files, the shared-key and KDF lines are approximately half the per-file-key time for all three algorithms.

At high concurrency, the result is decisive. At 3000 files, shared-key modes are roughly 16x to 21x faster than per-file keys in Chart 1's default 400 keys/s server profile, and roughly 12x to 15x faster in Chart 3 under 200 ms RTT latency.

## Evidence From Chart 1

Chart 1 removes network latency and therefore isolates server-throughput pressure. The relevant lines are:

- per-file key line: `unique`;
- shared-key line: `IV`;
- shared-key plus local derivation line: `IV+KDF`.

The most important subplot for answering RQ1 is the single-threaded approximately 400 keys/s subplot, because it is the default server-bound configuration.

## Chart 1 Default 400 Keys/S Server

In the Chart 1 default-server subplot, the shared-key advantage appears very early.

At 10 concurrent files:

- CBC-ESSIV: per-file 0.033s, shared 0.0068s, KDF 0.0071s;
- XTS: per-file 0.033s, shared 0.0072s, KDF 0.0070s;
- GCM: per-file 0.033s, shared 0.0055s, KDF 0.0055s.

This means shared-key modes are already approximately 4.6x to 6.0x faster by 10 files.

At 100 concurrent files:

- CBC-ESSIV: per-file 0.323s, shared 0.027s, KDF 0.028s;
- XTS: per-file 0.326s, shared 0.028s, KDF 0.027s;
- GCM: per-file 0.330s, shared 0.020s, KDF 0.021s.

At this point, shared-key modes are approximately 12x to 16x faster. The crossover is no longer marginal; it is architecturally significant.

At 3000 concurrent files:

- CBC-ESSIV: per-file 9.373s, shared 0.582s, KDF 0.600s;
- XTS: per-file 9.430s, shared 0.457s, KDF 0.475s;
- GCM: per-file 9.449s, shared 0.467s, KDF 0.495s.

The shared-key modes are approximately 16x to 21x faster at 3000 files. The per-file-key lines continue rising steeply because Mode A requires one server key retrieval per file. The shared-key lines remain much flatter because Modes B and C perform a one-off retrieval and amortise it across the file set.

## Chart 1 Server Capacity Dependence

The other Chart 1 subplots show that the crossover point depends strongly on server capacity.

In the high-capacity server subplot, the gap is smaller because server queueing is mostly removed. At 3000 files:

- CBC-ESSIV: per-file 1.410s, shared 0.576s, KDF 0.591s;
- XTS: per-file 3.112s, shared 0.577s, KDF 0.720s;
- GCM: per-file 2.712s, shared 0.500s, KDF 0.489s.

The shared-key advantage still exists, but it is less dramatic because the benchmark is no longer dominated by server retrieval. Local client work, scheduling, memory movement, and crypto cost become more visible.

In the three-threaded approximately 1200 keys/s subplot, increasing server workers delays the bottleneck but does not remove it. At 3000 files:

- CBC-ESSIV: per-file 2.685s, shared 0.558s, KDF 0.552s;
- XTS: per-file 3.219s, shared 0.473s, KDF 0.551s;
- GCM: per-file 2.654s, shared 0.469s, KDF 0.490s.

The speedup is approximately 4.8x to 6.8x. This is smaller than in the 400 keys/s case, but the shared-key lines still remain clearly below the per-file-key line.

In the 25 keys/s subplot, the per-file-key architecture becomes overwhelmingly worse. At 3000 files:

- CBC-ESSIV: per-file 143.4s, shared 0.593s, KDF 0.604s;
- XTS: per-file 143.5s, shared 0.502s, KDF 0.517s;
- GCM: per-file 143.6s, shared 0.506s, KDF 0.519s.

Here, shared-key modes are roughly 238x to 286x faster. This confirms that when server-side key retrieval is slow, the per-file-key mode scales poorly regardless of cipher.

## Evidence From Chart 3

Chart 3 includes realistic latency: 100 ms one-way, or 200 ms round trip. It uses the default single-threaded 400 keys/s server. This changes the visible crossover because every mode pays at least one round trip.

At one file, all lines are close together:

- CBC-ESSIV: per-file 0.223s, shared 0.218s, KDF 0.217s;
- XTS: per-file 0.231s, shared 0.229s, KDF 0.228s;
- GCM: per-file 0.227s, shared 0.229s, KDF 0.226s.

There is no meaningful shared-key advantage at one file because there is no retrieval cost to amortise.

At 10 files, shared-key modes begin to separate, but only modestly:

- CBC-ESSIV: per-file 0.250s, shared 0.230s, KDF 0.228s;
- XTS: per-file 0.263s, shared 0.241s, KDF 0.241s;
- GCM: per-file 0.264s, shared 0.233s, KDF 0.235s.

This is visible in Chart 3 as the `IV` and `IV+KDF` lines beginning to sit below the `unique` line, but the gap is still small.

At 100 files, the crossover becomes materially significant:

- CBC-ESSIV: per-file 0.574s, shared 0.282s, KDF 0.282s;
- XTS: per-file 0.581s, shared 0.297s, KDF 0.296s;
- GCM: per-file 0.576s, shared 0.275s, KDF 0.277s.

The shared-key modes are about 2x faster across all algorithms. Therefore, under realistic latency, the most defensible crossover point is approximately 100 concurrent files.

At 3000 files, the separation is decisive:

- CBC-ESSIV: per-file 10.8s, shared 0.841s, KDF 0.888s;
- XTS: per-file 11.0s, shared 0.734s, KDF 0.749s;
- GCM: per-file 10.9s, shared 0.737s, KDF 0.770s.

The shared-key modes are roughly 12x to 15x faster than per-file keys.

## Why The Crossover Occurs

The crossover occurs because Mode A and Modes B/C scale differently.

Mode A, the per-file-key mode, performs one server key retrieval per file. As concurrent file count increases, the client sends more requests to a server with finite worker capacity. These requests queue, and the total wall-clock time increases rapidly.

Mode B, shared key with per-file IV or tweak material, performs one shared-key retrieval and then uses local per-file IV/tweak values.

Mode C, shared key with local KDF derivation, also performs one shared-key retrieval and then derives file-specific keys locally. The KDF adds local computation, but this cost is small compared with repeated remote retrieval.

The shared-key modes therefore amortise key retrieval across the file set. The per-file mode repeats the expensive remote dependency for every file.

## Final RQ1 Answer

Shared-key begins to materially outperform per-file keys at approximately 10 concurrent files in the server-bound default Chart 1 condition. Under realistic latency in Chart 3, the shared-key advantage appears by 10 files but becomes clearly material at approximately 100 concurrent files.

There is no universal crossover point. The crossover depends on server throughput and network latency. With a slow 25 keys/s key server, shared-key modes dominate very early and by large margins. With a high-capacity server, the crossover is less dramatic because local client and crypto costs become more visible.

For the final report, the most precise answer is:

Shared-key begins to materially outperform per-file keys at approximately 10 concurrent files in the no-latency server-bound experiment, and at approximately 100 concurrent files under realistic 100 ms one-way latency. At 1000 to 3000 files, shared-key modes are decisively faster, with order-of-magnitude improvements in both Chart 1 and Chart 3.
