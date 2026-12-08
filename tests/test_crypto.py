import base64
import os

import pytest

from client.crypto import (
    SUPPORTED_ALGORITHMS,
    EncryptionResult,
    decrypt,
    encrypt,
)
from client.crypto import (
    kdf as _kdf,
)

pytestmark = pytest.mark.unit

AES_256_CBC_ESSIV = "AES-256-CBC-ESSIV"

_ALGORITHMS_STANDARD_ENCRYPT = tuple(
    a for a in SUPPORTED_ALGORITHMS if a != AES_256_CBC_ESSIV
)


def _make_key_b64(algo: str = "AES-256-GCM") -> str:
    """Generate a valid base64-encoded key for the given algorithm."""
    size = 64 if algo == "AES-256-XTS" else 32
    return base64.b64encode(os.urandom(size)).decode()


class TestEncryptAllAlgorithms:
    @pytest.mark.parametrize("algo", _ALGORITHMS_STANDARD_ENCRYPT)
    def test_returns_encryption_result(self, algo):
        result = encrypt(_make_key_b64(algo), b"hello world!", algo)
        assert isinstance(result, EncryptionResult)
        assert result.algorithm == algo

    @pytest.mark.parametrize("algo", _ALGORITHMS_STANDARD_ENCRYPT)
    def test_ciphertext_differs_from_plaintext(self, algo):
        pt = b"hello world test"
        result = encrypt(_make_key_b64(algo), pt, algo)
        assert result.ciphertext != pt

    @pytest.mark.parametrize("algo", _ALGORITHMS_STANDARD_ENCRYPT)
    def test_different_encryptions_produce_different_ivs(self, algo):
        key = _make_key_b64(algo)
        r1 = encrypt(key, b"same data here!!", algo)
        r2 = encrypt(key, b"same data here!!", algo)
        assert r1.iv != r2.iv

    @pytest.mark.parametrize("algo", _ALGORITHMS_STANDARD_ENCRYPT)
    def test_rejects_invalid_key_length(self, algo):
        bad_key = base64.b64encode(b"\x00" * 16).decode()
        with pytest.raises(ValueError):
            encrypt(bad_key, b"test data here!!", algo)


class TestDecryptAllAlgorithms:
    @pytest.mark.parametrize("algo", _ALGORITHMS_STANDARD_ENCRYPT)
    def test_roundtrip(self, algo):
        key = _make_key_b64(algo)
        plaintext = b"the quick brown fox jumps"
        enc = encrypt(key, plaintext, algo)
        result = decrypt(key, enc.ciphertext, enc.iv, algo)
        assert result == plaintext

    @pytest.mark.parametrize("algo", _ALGORITHMS_STANDARD_ENCRYPT)
    def test_roundtrip_large_data(self, algo):
        key = _make_key_b64(algo)
        plaintext = os.urandom(1024 * 100)
        enc = encrypt(key, plaintext, algo)
        result = decrypt(key, enc.ciphertext, enc.iv, algo)
        assert result == plaintext

    @pytest.mark.parametrize("algo", ["AES-256-GCM", "AES-256-CBC"])
    def test_wrong_key_fails(self, algo):
        key1 = _make_key_b64(algo)
        key2 = _make_key_b64(algo)
        enc = encrypt(key1, b"secret data here", algo)
        with pytest.raises(Exception):
            decrypt(key2, enc.ciphertext, enc.iv, algo)


class TestUnsupportedAlgorithm:
    def test_encrypt_rejects_unknown(self):
        with pytest.raises(ValueError, match="Unsupported"):
            encrypt(_make_key_b64(), b"test", "AES-128-ECB")

    def test_decrypt_rejects_unknown(self):
        with pytest.raises(ValueError, match="Unsupported"):
            decrypt(_make_key_b64(), b"test", b"iv", "AES-128-ECB")


class TestGCMSpecific:
    def test_nonce_is_12_bytes(self):
        result = encrypt(_make_key_b64(), b"test", "AES-256-GCM")
        assert len(result.iv) == 12

    def test_empty_plaintext(self):
        key = _make_key_b64()
        enc = encrypt(key, b"", "AES-256-GCM")
        assert decrypt(key, enc.ciphertext, enc.iv, "AES-256-GCM") == b""


class TestCBCSpecific:
    def test_iv_is_16_bytes(self):
        result = encrypt(_make_key_b64(), b"test", "AES-256-CBC")
        assert len(result.iv) == 16

    def test_handles_non_block_aligned_data(self):
        key = _make_key_b64()
        plaintext = b"13 bytes long"
        enc = encrypt(key, plaintext, "AES-256-CBC")
        result = decrypt(key, enc.ciphertext, enc.iv, "AES-256-CBC")
        assert result == plaintext


class TestCBCESSIVSpecific:
    def test_roundtrip(self):
        key = _make_key_b64()
        sector = os.urandom(16)
        plaintext = b"the quick brown fox jumps over the lazy dog"
        enc = encrypt(key, plaintext, AES_256_CBC_ESSIV, disk_sector_number=sector)
        assert enc.iv is None
        assert enc.algorithm == "AES-256-CBC"
        assert decrypt(key, enc.ciphertext, sector, AES_256_CBC_ESSIV) == plaintext

    def test_roundtrip_large_plaintext(self):
        key = _make_key_b64()
        sector = os.urandom(16)
        plaintext = os.urandom(50_000)
        enc = encrypt(key, plaintext, AES_256_CBC_ESSIV, disk_sector_number=sector)
        assert decrypt(key, enc.ciphertext, sector, AES_256_CBC_ESSIV) == plaintext

    def test_empty_plaintext_roundtrip(self):
        key = _make_key_b64()
        sector = os.urandom(16)
        enc = encrypt(key, b"", AES_256_CBC_ESSIV, disk_sector_number=sector)
        assert decrypt(key, enc.ciphertext, sector, AES_256_CBC_ESSIV) == b""

    def test_non_block_aligned_plaintext(self):
        key = _make_key_b64()
        sector = os.urandom(16)
        enc = encrypt(
            key, b"13 bytes long", AES_256_CBC_ESSIV, disk_sector_number=sector
        )
        assert (
            decrypt(key, enc.ciphertext, sector, AES_256_CBC_ESSIV) == b"13 bytes long"
        )

    def test_encrypt_without_disk_sector_number_raises(self):
        key = _make_key_b64()
        with pytest.raises((TypeError, ValueError)):
            encrypt(key, b"data", AES_256_CBC_ESSIV)

    def test_rejects_wrong_sector_length_on_encrypt(self):
        key = _make_key_b64()
        with pytest.raises(ValueError, match="16 bytes"):
            encrypt(
                key,
                b"data",
                AES_256_CBC_ESSIV,
                disk_sector_number=b"\x00" * 15,
            )

    def test_same_key_plaintext_sector_yields_identical_ciphertext(self):
        key = _make_key_b64()
        sector = os.urandom(16)
        pt = b"deterministic under ESSIV"
        e1 = encrypt(key, pt, AES_256_CBC_ESSIV, disk_sector_number=sector)
        e2 = encrypt(key, pt, AES_256_CBC_ESSIV, disk_sector_number=sector)
        assert e1.ciphertext == e2.ciphertext

    def test_wrong_sector_does_not_recover_plaintext(self):
        key = _make_key_b64()
        sector = os.urandom(16)
        wrong = os.urandom(16)
        enc = encrypt(
            key, b"secret payload", AES_256_CBC_ESSIV, disk_sector_number=sector
        )
        with pytest.raises(ValueError, match="Invalid padding"):
            decrypt(key, enc.ciphertext, wrong, AES_256_CBC_ESSIV)

    def test_wrong_key_fails(self):
        k1 = _make_key_b64()
        k2 = _make_key_b64()
        sector = os.urandom(16)
        enc = encrypt(
            k1, b"secret data here", AES_256_CBC_ESSIV, disk_sector_number=sector
        )
        with pytest.raises(Exception):
            decrypt(k2, enc.ciphertext, sector, AES_256_CBC_ESSIV)


class TestXTSSpecific:
    def test_tweak_is_16_bytes(self):
        key = _make_key_b64("AES-256-XTS")
        result = encrypt(key, b"test data here!!", "AES-256-XTS")
        assert len(result.iv) == 16

    def test_empty_plaintext_roundtrip(self):
        key = _make_key_b64("AES-256-XTS")
        enc = encrypt(key, b"", "AES-256-XTS")
        result = decrypt(key, enc.ciphertext, enc.iv, "AES-256-XTS")
        assert result == b""

    def test_plaintext_less_than_16_bytes_roundtrip(self):
        key = _make_key_b64("AES-256-XTS")
        plaintext = b"short payload"  # 13 bytes
        enc = encrypt(key, plaintext, "AES-256-XTS")
        assert decrypt(key, enc.ciphertext, enc.iv, "AES-256-XTS") == plaintext
        assert len(enc.ciphertext) % 16 == 0
        assert len(enc.ciphertext) == 16

    def test_plaintext_not_16_byte_aligned_roundtrip(self):
        key = _make_key_b64("AES-256-XTS")
        plaintext = os.urandom(31)  # not a multiple of 16
        enc = encrypt(key, plaintext, "AES-256-XTS")
        assert decrypt(key, enc.ciphertext, enc.iv, "AES-256-XTS") == plaintext
        assert len(enc.ciphertext) % 16 == 0
        assert len(enc.ciphertext) == 32


class TestKDF:
    def test_kdf_changes_with_different_nonce(self):
        shared_key = os.urandom(32)
        nonce1 = os.urandom(16)
        nonce2 = os.urandom(16)

        k1 = _kdf(shared_key, nonce1)
        k2 = _kdf(shared_key, nonce2)

        assert k1 != k2

    def test_kdf_changes_with_different_shared_key(self):
        shared_key1 = os.urandom(32)
        shared_key2 = os.urandom(32)
        nonce = os.urandom(16)
        k1 = _kdf(shared_key1, nonce)
        k2 = _kdf(shared_key2, nonce)

        assert k1 != k2

    @pytest.mark.parametrize("key_len", [32, 64])
    def test_kdf_output_length_matches_shared_key_length(self, key_len):
        shared_key = os.urandom(key_len)
        nonce = os.urandom(16)
        derived = _kdf(shared_key, nonce)

        assert isinstance(derived, bytes)
        assert len(derived) == key_len
