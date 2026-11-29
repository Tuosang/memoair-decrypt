"""Write MEMOAIR1 files — the mirror image of scripts/memo_decrypt.py.

Used by the tests and by examples/build_sample.py to produce a demo backup.
It follows exactly the layout the app uses, so a round trip through
memo_decrypt.py proves the decryptor's framing, nonces and final-chunk flag.
"""
from __future__ import annotations

import hashlib
import os
import struct

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

MAGIC = b"MEMOAIR1"
ITERATIONS = 150_000
FINAL_FLAG = 0x40000000
CHUNK = 4 << 20  # the app writes 4 MiB chunks


def encrypt(plain: bytes, password: str, *, chunk_size: int = CHUNK, version: int = 2,
            salt: bytes | None = None, file_nonce: bytes | None = None) -> bytes:
    salt = salt if salt is not None else os.urandom(16)
    file_nonce = file_nonce if file_nonce is not None else os.urandom(12)
    key = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, ITERATIONS, 32)
    aes = AESGCM(key)
    out = [MAGIC, bytes([version]), salt, file_nonce]
    pieces = [plain[i:i + chunk_size] for i in range(0, len(plain), chunk_size)] or [b""]
    for index, piece in enumerate(pieces):
        sealed = aes.encrypt(file_nonce[:8] + struct.pack(">I", index), piece, None)
        flag = FINAL_FLAG if index == len(pieces) - 1 else 0
        out += [struct.pack(">I", len(piece) | flag), sealed]  # sealed = ciphertext || tag
    return b"".join(out)
