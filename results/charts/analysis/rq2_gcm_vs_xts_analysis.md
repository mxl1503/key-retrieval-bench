# RQ2 Analysis - AES-GCM vs AES-XTS

Research Question 2: Is there a measurable performance difference between AES-GCM and AES-XTS? Is XTS forced on us for performance reasons, or is GCM acceptable?

This answer draws on:

- `results/charts/chart1_decryption_aes_256_xts.png`
- `results/charts/chart1_decryption_aes_256_gcm.png`
- `results/charts/chart3_decryption.png`
- `results/charts/analysis/chart1_comprehensive_decryption_analysis.md`
- `results/charts/analysis/chart3_comprehensive_decryption_analysis.md`

The 8000-file point is excluded because it is no longer displayed.

## Direct Answer

There is no evidence that AES-XTS is required for performance. AES-GCM and AES-XTS are materially similar in the displayed Chart 1 and Chart 3 decryption results. Where differences exist, they are smaller than the performance difference caused by changing the key-management architecture from per-file key retrieval to shared-key retrieval.

In per-file-key mode, GCM and XTS are almost identical because total time is dominated by repeated server key retrieval. In shared-key modes, GCM is sometimes slightly faster at mid-range concurrency, while XTS is marginally faster at some high-concurrency points. These differences are not large enough to justify choosing XTS on performance grounds.

GCM remains operationally viable. Since GCM also provides authenticated encryption, it is a strong candidate where nonce management can be handled correctly and where the storage model does not require XTS's disk-sector-oriented tweak semantics.

## Evidence From Chart 1

Chart 1 removes network latency, so it is useful for comparing cipher behaviour under server-throughput pressure. The most relevant comparison is between the XTS and GCM plots at the same server profile, file count, and key mode.

## Chart 1 Default 400 Keys/S Server

The default 400 keys/s server subplot shows that per-file-key XTS and GCM are essentially indistinguishable at high concurrency.

Per-file-key decryption:

- 10 files: XTS 0.033s, GCM 0.033s;
- 100 files: XTS 0.326s, GCM 0.330s;
- 1000 files: XTS 3.151s, GCM 3.167s;
- 3000 files: XTS 9.430s, GCM 9.449s.

These values differ only trivially. The per-file-key line is controlled by the cost of repeated server retrieval, not by the AES mode.

In shared-key mode, GCM is slightly faster at some points:

- 100 files: XTS shared 0.028s, GCM shared 0.020s;
- 1000 files: XTS shared 0.194s, GCM shared 0.156s;
- 3000 files: XTS shared 0.457s, GCM shared 0.467s.

In KDF mode:

- 100 files: XTS KDF 0.027s, GCM KDF 0.021s;
- 1000 files: XTS KDF 0.191s, GCM KDF 0.161s;
- 3000 files: XTS KDF 0.475s, GCM KDF 0.495s.

The mid-range shared-key results slightly favour GCM, while the 3000-file result is effectively tied. The absolute differences are small compared with the approximately 9.4s per-file-key time at 3000 files. Therefore, the practical conclusion is that architecture dominates cipher choice.

## Chart 1 High-Capacity Server

The high-capacity server subplot reduces server queueing and therefore exposes more local crypto and client-side effects.

At 3000 files:

- XTS per-file: 3.112s;
- GCM per-file: 2.712s;
- XTS shared: 0.577s;
- GCM shared: 0.500s;
- XTS KDF: 0.720s;
- GCM KDF: 0.489s.

GCM is lower than XTS in this high-capacity profile, especially in KDF mode. However, this profile is also the least server-bound and most affected by local client scheduling, worker limits, memory movement, and implementation details. It should not be used alone to claim a general cipher-level superiority.

The important point is that both XTS and GCM still benefit far more from switching to shared-key retrieval than from switching between algorithms. At 3000 files, XTS shared is about 5.39x faster than XTS per-file, and GCM shared is about 5.42x faster than GCM per-file.

## Chart 1 Three-Threaded 1200 Keys/S Server

The three-threaded server profile again shows that GCM and XTS are close relative to the architecture-level gap.

At 3000 files:

- XTS per-file: 3.219s;
- GCM per-file: 2.654s;
- XTS shared: 0.473s;
- GCM shared: 0.469s;
- XTS KDF: 0.551s;
- GCM KDF: 0.490s.

GCM is somewhat faster in per-file and KDF mode here, while shared mode is essentially tied. However, both algorithms show the same qualitative behaviour: the per-file line rises much faster than the shared-key lines.

## Chart 1 25 Keys/S Server

The 25 keys/s profile makes the cipher comparison almost irrelevant because the slow key server dominates.

At 3000 files:

- XTS per-file: 143.5s;
- GCM per-file: 143.6s;
- XTS shared: 0.502s;
- GCM shared: 0.506s;
- XTS KDF: 0.517s;
- GCM KDF: 0.519s.

These values are effectively identical. This subplot strongly supports the conclusion that when key retrieval is the bottleneck, AES-GCM and AES-XTS performance differences are negligible.

## Evidence From Chart 3

Chart 3 includes realistic latency: 100 ms one-way, or 200 ms round trip. It is the most operationally relevant comparison between XTS and GCM.

## Chart 3 Per-File-Key Mode

In per-file-key mode, XTS and GCM remain almost identical:

- 1 file: XTS 0.231s, GCM 0.227s;
- 10 files: XTS 0.263s, GCM 0.264s;
- 100 files: XTS 0.581s, GCM 0.576s;
- 1000 files: XTS 3.765s, GCM 3.785s;
- 3000 files: XTS 11.0s, GCM 10.9s.

The lines are visually and quantitatively overlapping. This shows that in Mode A, repeated key retrieval and server queueing dominate the total decryption time.

## Chart 3 Shared-Key Mode

In shared-key mode:

- 1 file: XTS 0.229s, GCM 0.229s;
- 10 files: XTS 0.241s, GCM 0.233s;
- 100 files: XTS 0.297s, GCM 0.275s;
- 1000 files: XTS 0.469s, GCM 0.425s;
- 3000 files: XTS 0.734s, GCM 0.737s.

GCM is slightly faster at 10, 100, and 1000 files. At 3000 files, XTS and GCM are effectively tied. The largest visible differences are still small compared with the gap between per-file and shared-key modes.

## Chart 3 KDF Mode

In KDF mode:

- 1 file: XTS 0.228s, GCM 0.226s;
- 10 files: XTS 0.241s, GCM 0.235s;
- 100 files: XTS 0.296s, GCM 0.277s;
- 1000 files: XTS 0.485s, GCM 0.430s;
- 3000 files: XTS 0.749s, GCM 0.770s.

Again, GCM is slightly faster in the mid-range, while XTS is marginally faster at 3000 files. This is not a consistent or large enough difference to justify XTS as a performance requirement.

## Relative Importance Of Cipher Choice

The measured XTS-GCM differences are much smaller than the mode differences.

For example, in Chart 3 at 3000 files:

- XTS per-file is 11.0s, while XTS shared is 0.734s;
- GCM per-file is 10.9s, while GCM shared is 0.737s.

Changing from per-file retrieval to shared-key retrieval improves performance by approximately 15x for both algorithms. Changing between XTS and GCM at the same key mode changes performance only marginally.

Similarly, in Chart 1's default 400 keys/s profile at 3000 files:

- XTS per-file is 9.430s, while XTS shared is 0.457s;
- GCM per-file is 9.449s, while GCM shared is 0.467s.

The architecture-level improvement is about 20x, while the XTS-GCM difference within the same mode is only around hundredths of a second.

## Security And Design Implication

AES-GCM provides authenticated encryption, which is a meaningful security advantage over unauthenticated encryption modes. The charts do not show a performance penalty large enough to reject GCM. Therefore, if the system can enforce correct nonce usage and the storage model does not specifically require XTS-style disk-sector tweak semantics, GCM is acceptable and arguably preferable from a security engineering perspective.

XTS may still be appropriate for disk-encryption-style designs where sector-level tweakable encryption is required. However, the reason to choose XTS would be semantic fit for the storage model, not decryption performance in these results.

## Final RQ2 Answer

There is a measurable but small performance difference between AES-GCM and AES-XTS in some shared-key points. GCM is slightly faster in several mid-range shared-key and KDF cases, while XTS is marginally faster at some 3000-file shared-key points. In per-file-key mode, the two algorithms are effectively identical.

These differences are secondary relative to key-management architecture. The charts provide no evidence that XTS is forced on performance grounds. GCM remains operationally viable, and its authenticated-encryption property makes it a strong option where nonce management and application semantics permit it.
