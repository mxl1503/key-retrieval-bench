import csv
import os
import statistics
import time

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

SIZES = [
    4 * 1024,
    16 * 1024,
    64 * 1024,
    256 * 1024,
    1 * 1024 * 1024,
    4 * 1024 * 1024,
    16 * 1024 * 1024,
]


def bench_gcm_aesgcm_enc_dec(data: bytes, reps: int = 30) -> tuple[float, float]:
    key = AESGCM.generate_key(bit_length=256)
    aesgcm = AESGCM(key)
    enc_timings: list[float] = []
    dec_timings: list[float] = []
    for _ in range(reps):
        nonce = os.urandom(12)
        aad = None  # set to bytes to benchmark with AAD
        t0 = time.perf_counter()
        ct = aesgcm.encrypt(nonce, data, aad)
        t1 = time.perf_counter()
        enc_timings.append(t1 - t0)

        t2 = time.perf_counter()
        pt = aesgcm.decrypt(nonce, ct, aad)
        t3 = time.perf_counter()
        dec_timings.append(t3 - t2)

        if pt != data:
            raise RuntimeError("gcm round-trip failed")

    return statistics.median(enc_timings), statistics.median(dec_timings)


def bench_gcm_cipher_enc_dec(data: bytes, reps: int = 30) -> tuple[float, float]:
    key = os.urandom(32)
    enc_timings: list[float] = []
    dec_timings: list[float] = []
    for _ in range(reps):
        nonce = os.urandom(12)

        enc_cipher = Cipher(algorithms.AES(key), modes.GCM(nonce))
        enc = enc_cipher.encryptor()
        t0 = time.perf_counter()
        ct = enc.update(data) + enc.finalize()
        tag = enc.tag
        t1 = time.perf_counter()
        enc_timings.append(t1 - t0)

        dec_cipher = Cipher(algorithms.AES(key), modes.GCM(nonce, tag))
        dec = dec_cipher.decryptor()
        t2 = time.perf_counter()
        pt = dec.update(ct) + dec.finalize()
        t3 = time.perf_counter()
        dec_timings.append(t3 - t2)

        if pt != data:
            raise RuntimeError("gcm round-trip failed")

    return statistics.median(enc_timings), statistics.median(dec_timings)


def bench_xts_enc_dec(data: bytes, reps: int = 30) -> tuple[float, float]:
    # AES-256-XTS requires 64-byte key (two 32-byte AES keys)
    key = os.urandom(64)
    enc_timings: list[float] = []
    dec_timings: list[float] = []
    for i in range(reps):
        # 16-byte tweak; in real XTS this maps to a sector/data-unit number
        tweak = i.to_bytes(16, "little")  # deterministic + unique per rep
        enc_cipher = Cipher(algorithms.AES(key), modes.XTS(tweak))
        enc = enc_cipher.encryptor()
        t0 = time.perf_counter()
        ct = enc.update(data) + enc.finalize()
        t1 = time.perf_counter()
        enc_timings.append(t1 - t0)

        dec_cipher = Cipher(algorithms.AES(key), modes.XTS(tweak))
        dec = dec_cipher.decryptor()
        t2 = time.perf_counter()
        pt = dec.update(ct) + dec.finalize()
        t3 = time.perf_counter()
        dec_timings.append(t3 - t2)

        if pt != data:
            raise RuntimeError("xts round-trip failed")

    return statistics.median(enc_timings), statistics.median(dec_timings)


def plot_results(rows: list[dict], out_png: str) -> None:
    # Ensure matplotlib/fontconfig caches are writable in this environment
    mpl_cache_dir = os.path.join(os.path.dirname(__file__), ".mplconfig")
    os.makedirs(mpl_cache_dir, exist_ok=True)
    os.environ.setdefault("MPLCONFIGDIR", mpl_cache_dir)

    import matplotlib

    matplotlib.use("Agg", force=True)
    import matplotlib.pyplot as plt

    sizes = [r["size_bytes"] for r in rows]

    def series(key: str) -> list[float]:
        return [r[key] for r in rows]

    fig, (ax_enc, ax_dec) = plt.subplots(1, 2, figsize=(12, 4.5), dpi=150)

    # Encryption panel
    ax_enc.plot(sizes, series("gcm_aesgcm_enc_s"), marker="o", label="GCM (AESGCM) enc")
    ax_enc.plot(sizes, series("gcm_cipher_enc_s"), marker="o", label="GCM (Cipher) enc")
    ax_enc.plot(sizes, series("xts_enc_s"), marker="o", label="XTS enc")
    ax_enc.set_xscale("log")
    ax_enc.set_yscale("log")
    ax_enc.set_xlabel("file size (bytes)")
    ax_enc.set_ylabel("time (s)")
    ax_enc.set_title("Encryption time vs file size")
    ax_enc.grid(True, which="both", alpha=0.25)
    ax_enc.legend(fontsize=8)

    # Decryption panel
    ax_dec.plot(sizes, series("gcm_aesgcm_dec_s"), marker="o", label="GCM (AESGCM) dec")
    ax_dec.plot(sizes, series("gcm_cipher_dec_s"), marker="o", label="GCM (Cipher) dec")
    ax_dec.plot(sizes, series("xts_dec_s"), marker="o", label="XTS dec")
    ax_dec.set_xscale("log")
    ax_dec.set_yscale("log")
    ax_dec.set_xlabel("file size (bytes)")
    ax_dec.set_ylabel("time (s)")
    ax_dec.set_title("Decryption time vs file size")
    ax_dec.grid(True, which="both", alpha=0.25)
    ax_dec.legend(fontsize=8)

    fig.tight_layout()
    fig.savefig(out_png, bbox_inches="tight")
    plt.close(fig)


def main():
    # warmup (helps stabilize CPU frequency / caches)
    warm = os.urandom(1024 * 1024)
    bench_gcm_aesgcm_enc_dec(warm, reps=5)
    bench_gcm_cipher_enc_dec(warm, reps=5)
    bench_xts_enc_dec(warm, reps=5)

    header = [
        "size_bytes",
        "gcm_aesgcm_enc_s",
        "gcm_aesgcm_dec_s",
        "gcm_cipher_enc_s",
        "gcm_cipher_dec_s",
        "xts_enc_s",
        "xts_dec_s",
    ]
    out_csv = os.path.join(os.path.dirname(__file__), "benchmark_results.csv")
    out_png = os.path.join(os.path.dirname(__file__), "benchmark_results.png")

    print(",".join(header))
    rows: list[dict] = []
    for n in SIZES:
        data = os.urandom(n)
        reps = 15 if n >= 16 * 1024 * 1024 else 30
        gcm_aesgcm_enc_s, gcm_aesgcm_dec_s = bench_gcm_aesgcm_enc_dec(data, reps=reps)
        gcm_cipher_enc_s, gcm_cipher_dec_s = bench_gcm_cipher_enc_dec(data, reps=reps)
        xts_enc_s, xts_dec_s = bench_xts_enc_dec(data, reps=reps)
        row = {
            "size_bytes": n,
            "gcm_aesgcm_enc_s": gcm_aesgcm_enc_s,
            "gcm_aesgcm_dec_s": gcm_aesgcm_dec_s,
            "gcm_cipher_enc_s": gcm_cipher_enc_s,
            "gcm_cipher_dec_s": gcm_cipher_dec_s,
            "xts_enc_s": xts_enc_s,
            "xts_dec_s": xts_dec_s,
        }
        rows.append(row)

        print(
            f"{n},"
            f"{gcm_aesgcm_enc_s:.6f},{gcm_aesgcm_dec_s:.6f},"
            f"{gcm_cipher_enc_s:.6f},{gcm_cipher_dec_s:.6f},"
            f"{xts_enc_s:.6f},{xts_dec_s:.6f}"
        )

    with open(out_csv, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=header)
        w.writeheader()
        w.writerows(rows)

    plot_results(rows, out_png)
    print(f"Wrote {out_csv}")
    print(f"Wrote {out_png}")


if __name__ == "__main__":
    main()
