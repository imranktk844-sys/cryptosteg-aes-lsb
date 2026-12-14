"""Authenticated AES-256-GCM encryption with PBKDF2-HMAC-SHA256 key derivation."""

from __future__ import annotations

import hashlib
import os
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

MAGIC = b"CSTG"
SALT_LEN = 16
NONCE_LEN = 12
KEY_LEN = 32
DEFAULT_ITERATIONS = 200_000
AAD = b"CRYPTOSTEG_V1"


def derive_key(password: str, salt: bytes, iterations: int = DEFAULT_ITERATIONS) -> bytes:
    """Derive a 256-bit AES key from a user password and random salt."""
    if not password:
        raise ValueError("Password must not be empty.")
    if len(salt) != SALT_LEN:
        raise ValueError(f"Salt must be {SALT_LEN} bytes.")
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations, dklen=KEY_LEN)


def encrypt_message(plaintext: str | bytes, password: str, iterations: int = DEFAULT_ITERATIONS) -> bytes:
    """Encrypt plaintext using PBKDF2-derived AES-256-GCM."""
    data = plaintext.encode("utf-8") if isinstance(plaintext, str) else plaintext
    salt = os.urandom(SALT_LEN)
    nonce = os.urandom(NONCE_LEN)
    key = derive_key(password, salt, iterations=iterations)
    ciphertext = AESGCM(key).encrypt(nonce, data, AAD)
    return MAGIC + salt + nonce + ciphertext


def decrypt_message(blob: bytes, password: str, iterations: int = DEFAULT_ITERATIONS) -> bytes:
    """Decrypt a CryptoSteg payload and verify AES-GCM authentication tag."""
    header_len = len(MAGIC) + SALT_LEN + NONCE_LEN
    if len(blob) <= header_len:
        raise ValueError("Encrypted payload is too short or corrupted.")
    if blob[: len(MAGIC)] != MAGIC:
        raise ValueError("Invalid payload header; no CryptoSteg message found.")

    salt_start = len(MAGIC)
    nonce_start = salt_start + SALT_LEN
    ct_start = nonce_start + NONCE_LEN

    salt = blob[salt_start:nonce_start]
    nonce = blob[nonce_start:ct_start]
    ciphertext = blob[ct_start:]

    key = derive_key(password, salt, iterations=iterations)
    return AESGCM(key).decrypt(nonce, ciphertext, AAD)
