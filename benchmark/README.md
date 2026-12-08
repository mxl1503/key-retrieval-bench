# Benchmarks (AES-GCM vs AES-XTS)

This folder contains a small, self-contained benchmark for comparing **AES-256-GCM** and **AES-256-XTS** encryption/decryption time as input size grows.

It produces:
- `benchmark_results.csv`: raw timing results (seconds)
- `benchmark_results.png`: log–log plots for encryption and decryption

## What is being measured

- **In-memory cipher-only cost**: plaintext is generated in memory (`os.urandom`) and encrypted/decrypted in memory.
- **Median time per size**: each size is repeated multiple times; the script reports the **median** of the per-run timings.
- **Correctness is verified**: every run checks that decrypt(encrypt(plaintext)) equals the original plaintext.

This benchmark **does not** include network overhead, disk IO, framing/protocol overhead, or KDF cost (unless you add those explicitly).

## Algorithms compared

### AES-GCM (two implementations)

This benchmark times two ways of doing AES-GCM in `cryptography`:

1) **GCM via `AESGCM` (recommended for in-memory data)**
   - Implemented using `cryptography.hazmat.primitives.ciphers.aead.AESGCM`
   - Column prefix: `gcm_aesgcm_*`
   - Uses a 96-bit nonce (`os.urandom(12)`), which is the typical/fast path for AES-GCM.

**Important**: `AESGCM` is conditional on the workload shape.  
If you are encrypting data that can fit into memory you should strongly consider using `AESGCM` instead of this.

2) **GCM via the low-level `Cipher(..., modes.GCM)` API**
   - Implemented using `cryptography.hazmat.primitives.ciphers.Cipher` + `modes.GCM`
   - Column prefix: `gcm_cipher_*`
   - This is closer to a “streaming” interface (`update()`/`finalize()`), and is useful when you are wiring encryption into chunked IO pipelines.

Both variants are AES-GCM; they should be functionally equivalent when used correctly (nonce uniqueness, tag handling, etc.), but their Python-level overhead can differ.

### AES-XTS

- Implemented using `Cipher(algorithms.AES(key), modes.XTS(tweak))`
- Column prefix: `xts_*`
- **Key size note**: “AES-256-XTS” requires **64 bytes** of key material (two 256-bit AES keys).
- **Security note**: XTS is not an AEAD mode (no authentication/integrity). This benchmark compares **performance only**.

## How to run

From the repository root (with your existing venv):

```bash
.venv/bin/python benchmark/benchmark.py
```

Outputs are written to:
- `benchmark/benchmark_results.csv`
- `benchmark/benchmark_results.png`

## Reading the CSV

Header fields:
- `size_bytes`
- `gcm_aesgcm_enc_s`, `gcm_aesgcm_dec_s`
- `gcm_cipher_enc_s`, `gcm_cipher_dec_s`
- `xts_enc_s`, `xts_dec_s`

## Notes / knobs you may want to change

- **Sizes**: edit `SIZES` in `benchmark.py`.
- **Repetitions**: edit the `reps` logic in `main()`.
- **AAD**: `AESGCM` calls currently use `aad = None`. If your application uses AAD, set it to a bytes value to benchmark that path.

