"""
Supported algorithms:
    - AES-256-GCM  (authenticated, 12-byte nonce)
    - AES-256-CBC  (with PKCS7 padding, 16-byte IV)
    - AES-256-XTS  (with PKCS7 padding, 16-byte tweak)
"""

from __future__ import annotations

import base64
import os
from dataclasses import dataclass

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives import padding as sym_padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.hashes import Hash
from cryptography.hazmat.primitives.kdf.kbkdf import KBKDFHMAC, CounterLocation, Mode

SUPPORTED_ALGORITHMS = (
    "AES-256-GCM",
    "AES-256-CBC",
    "AES-256-XTS",
    "AES-256-CBC-ESSIV",
)


@dataclass(frozen=True)
class EncryptionResult:
    """Output of an encryption operation.

    Attributes:
        ciphertext: The encrypted data.
        iv:         The IV / nonce / tweak used for encryption (None for CBC-ESSIV).
        algorithm:  The algorithm that produced this result.
    """

    ciphertext: bytes
    iv: bytes | None
    algorithm: str


def _decode_key(key_b64: str, expected_size: int = 32) -> bytes:
    """Decode a base64 key and validate its length."""
    key = base64.b64decode(key_b64)
    if len(key) != expected_size:
        raise ValueError(f"Key must be {expected_size} bytes, got {len(key)}")
    return key


# ---- AES-256-GCM ----


def _encrypt_gcm(key: bytes, plaintext: bytes, *args) -> EncryptionResult:
    nonce = os.urandom(12)
    gcm = AESGCM(key)
    ciphertext = gcm.encrypt(nonce, plaintext, None)
    return EncryptionResult(ciphertext=ciphertext, iv=nonce, algorithm="AES-256-GCM")


def _decrypt_gcm(key: bytes, ciphertext: bytes, iv: bytes) -> bytes:
    gcm = AESGCM(key)
    return gcm.decrypt(iv, ciphertext, None)


# ---- AES-256-CBC ----


def generate_essiv(key: bytes, disk_sector_number: bytes) -> bytes:
    """Generates an ESSIV (16 bytes) for the given key and disk sector number
    using SHA-256 and AES-256-ECB mode.

    Args:
        key: The AES-256 key.
        disk_sector_number: The disk sector number to use for the ESSIV (16 bytes).
    Returns:
        The ESSIV bytes.
    """
    digest = Hash(hashes.SHA256())
    digest.update(key)
    hashed_key = digest.finalize()
    iv_cipher = Cipher(algorithms.AES(hashed_key), modes.ECB())
    iv_enc = iv_cipher.encryptor()
    return iv_enc.update(disk_sector_number) + iv_enc.finalize()


def _encrypt_cbc_essiv(key: bytes, plaintext: bytes, *args) -> EncryptionResult:
    """Encrypts plaintext using AES-256-CBC with ESSIV.

    Args:
        key: The AES-256 key.
        plaintext: The data to encrypt.
        disk_sector_number: The disk sector number to use for the ESSIV (16 bytes).
    """
    (disk_sector_number,) = args
    if len(disk_sector_number) != 16:
        raise ValueError("Disk sector number must be 16 bytes")
    iv = generate_essiv(key, disk_sector_number)

    padder = sym_padding.PKCS7(128).padder()
    padded = padder.update(plaintext) + padder.finalize()
    cipher = Cipher(algorithms.AES(key), modes.CBC(iv))
    enc = cipher.encryptor()
    ciphertext = enc.update(padded) + enc.finalize()
    return EncryptionResult(ciphertext=ciphertext, iv=None, algorithm="AES-256-CBC")


def _decrypt_cbc_essiv(
    key: bytes, ciphertext: bytes, disk_sector_number: bytes
) -> bytes:
    """Decrypts ciphertext using AES-256-CBC with ESSIV.

    Args:
        key: The AES-256 key.
        ciphertext: The data to decrypt.
        disk_sector_number: The disk sector number to use for the ESSIV (16 bytes).
    """
    if len(disk_sector_number) != 16:
        raise ValueError("Disk sector number must be 16 bytes")
    iv = generate_essiv(key, disk_sector_number)
    cipher = Cipher(algorithms.AES(key), modes.CBC(iv))
    dec = cipher.decryptor()
    padded = dec.update(ciphertext) + dec.finalize()
    unpadder = sym_padding.PKCS7(128).unpadder()
    return unpadder.update(padded) + unpadder.finalize()


def _encrypt_cbc(key: bytes, plaintext: bytes, *args) -> EncryptionResult:
    iv = os.urandom(16)
    padder = sym_padding.PKCS7(128).padder()
    padded = padder.update(plaintext) + padder.finalize()
    cipher = Cipher(algorithms.AES(key), modes.CBC(iv))
    enc = cipher.encryptor()
    ciphertext = enc.update(padded) + enc.finalize()
    return EncryptionResult(ciphertext=ciphertext, iv=iv, algorithm="AES-256-CBC")


def _decrypt_cbc(key: bytes, ciphertext: bytes, iv: bytes) -> bytes:
    cipher = Cipher(algorithms.AES(key), modes.CBC(iv))
    dec = cipher.decryptor()
    padded = dec.update(ciphertext) + dec.finalize()
    unpadder = sym_padding.PKCS7(128).unpadder()
    return unpadder.update(padded) + unpadder.finalize()


# ---- AES-256-XTS ----


def _encrypt_xts(key: bytes, plaintext: bytes, *args) -> EncryptionResult:
    tweak = os.urandom(16)
    padder = sym_padding.PKCS7(128).padder()
    padded = padder.update(plaintext) + padder.finalize()
    cipher = Cipher(algorithms.AES(key), modes.XTS(tweak))
    enc = cipher.encryptor()
    ciphertext = enc.update(padded) + enc.finalize()
    return EncryptionResult(ciphertext=ciphertext, iv=tweak, algorithm="AES-256-XTS")


def _decrypt_xts(key: bytes, ciphertext: bytes, iv: bytes) -> bytes:
    cipher = Cipher(algorithms.AES(key), modes.XTS(iv))
    dec = cipher.decryptor()
    padded = dec.update(ciphertext) + dec.finalize()
    unpadder = sym_padding.PKCS7(128).unpadder()
    return unpadder.update(padded) + unpadder.finalize()


# ---- Public API ----

_ENCRYPT_DISPATCH = {
    "AES-256-GCM": _encrypt_gcm,
    "AES-256-CBC": _encrypt_cbc,
    "AES-256-XTS": _encrypt_xts,
    "AES-256-CBC-ESSIV": _encrypt_cbc_essiv,
}

_DECRYPT_DISPATCH = {
    "AES-256-GCM": _decrypt_gcm,
    "AES-256-CBC": _decrypt_cbc,
    "AES-256-XTS": _decrypt_xts,
    "AES-256-CBC-ESSIV": _decrypt_cbc_essiv,
}


def encrypt(
    key_b64: str,
    plaintext: bytes,
    algorithm: str = "AES-256-GCM",
    disk_sector_number: bytes | None = None,
) -> EncryptionResult:
    """Encrypt plaintext using the specified algorithm.

    Args:
        key_b64:   Base64-encoded 32-byte AES-256 key.
        plaintext: Data to encrypt.
        algorithm: "AES-256-GCM", "AES-256-CBC", "AES-256-XTS", "AES-256-CBC-ESSIV".
        disk_sector_number: Required for ESSIV algorithms.
    Returns:
        EncryptionResult containing ciphertext, IV, and algorithm name.
    """
    if algorithm not in _ENCRYPT_DISPATCH:
        raise ValueError(
            f"Unsupported algorithm: {algorithm}. "
            f"Choose from: {', '.join(SUPPORTED_ALGORITHMS)}"
        )
    key_size = 64 if algorithm == "AES-256-XTS" else 32
    key = _decode_key(key_b64, key_size)

    return _ENCRYPT_DISPATCH[algorithm](key, plaintext, disk_sector_number)


def decrypt(
    key_b64: str,
    ciphertext: bytes,
    iv: bytes,
    algorithm: str = "AES-256-GCM",
) -> bytes:
    """Decrypt ciphertext using the specified algorithm.

    Args:
        key_b64:    Base64-encoded 32-byte AES-256 key.
        ciphertext: Data to decrypt.
        iv:         The IV / nonce / tweak / disk sector number used during encryption.
        algorithm:  "AES-256-GCM", "AES-256-CBC", "AES-256-XTS", "AES-256-CBC-ESSIV".
    Returns:
        The decrypted plaintext bytes.
    """
    if algorithm not in _DECRYPT_DISPATCH:
        raise ValueError(
            f"Unsupported algorithm: {algorithm}. "
            f"Choose from: {', '.join(SUPPORTED_ALGORITHMS)}"
        )
    key_size = 64 if algorithm == "AES-256-XTS" else 32
    key = _decode_key(key_b64, key_size)
    return _DECRYPT_DISPATCH[algorithm](key, ciphertext, iv)


def kdf(shared_key: bytes, nonce: bytes) -> bytes:
    """Derives a per-file key using NIST SP 800-108 KBKDF-HMAC-SHA256.

    Args:
        shared_key: The shared master key (raw bytes).
        nonce:      Random nonce (e.g. os.urandom(16)).
    Returns:
        Derived key of the same length as ``shared_key``.
    """
    kbkdf = KBKDFHMAC(
        algorithm=hashes.SHA256(),
        mode=Mode.CounterMode,
        length=len(shared_key),  # derived key length (64 if XTS, 32 otherwise)
        rlen=4,
        llen=4,
        location=CounterLocation.BeforeFixed,
        label=None,
        context=nonce,
        fixed=None,
    )

    return kbkdf.derive(shared_key)
