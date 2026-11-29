#!/usr/bin/env python3
"""Decrypt 极米记得 (com.memomind.ai.mnemosyne) MEMOAIR1 backup files.

Format (reverse-engineered from Runner BackupCryptoNative):
  [0:8]   magic "MEMOAIR1"
  [8]     version (1 or 2)
  [9:25]  salt (16 bytes)
  [25:37] fileNonce base (12 bytes)
  then repeated chunks:
    [4-byte big-endian length L][ciphertext L bytes][GCM tag 16 bytes]
  KDF : PBKDF2-HMAC-SHA256(password, salt, iterations=150000, dkLen=32)
  AEAD: AES-256-GCM, no AAD, 16-byte tag
  per-chunk nonce = fileNonce[0:8] || big-endian uint32(chunk_index)
"""
import sys, os, struct, hashlib
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

ITER = 150000

def decrypt(path, password, out=None, verify_only=False):
    with open(path, "rb") as f:
        data = f.read()
    assert data[:8] == b"MEMOAIR1", "not a MEMOAIR1 file"
    ver = data[8]
    salt = data[9:25]
    file_nonce = data[25:37]
    key = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, ITER, 32)
    aes = AESGCM(key)
    off = 37
    idx = 0
    out_parts = []
    n = len(data)
    while off < n:
        if off + 4 > n:
            raise ValueError(f"truncated length prefix at {off}")
        raw_len = struct.unpack(">I", data[off:off+4])[0]
        is_last = bool(raw_len & 0x40000000)   # bit 30 = final-chunk flag
        L = raw_len & 0xBFFFFFFF               # clear the flag bit (matches native: and #0xbfffffff)
        off += 4
        ct = data[off:off+L]; off += L
        tag = data[off:off+16]; off += 16
        if len(ct) != L or len(tag) != 16:
            raise ValueError(f"truncated chunk {idx} at {off}")
        nonce = file_nonce[:8] + struct.pack(">I", idx)
        pt = aes.decrypt(nonce, ct + tag, None)   # raises on auth failure
        out_parts.append(pt)
        idx += 1
        if verify_only:
            return ver, len(salt), idx, pt[:16]
        if is_last:
            break
    plain = b"".join(out_parts)
    if out:
        with open(out, "wb") as g:
            g.write(plain)
    return ver, idx, len(plain), plain[:16]

if __name__ == "__main__":
    path = sys.argv[1]
    pw = os.environ["MEMO_PW"]
    mode = sys.argv[2] if len(sys.argv) > 2 else "verify"
    out = sys.argv[3] if len(sys.argv) > 3 else None
    if mode == "verify":
        print(decrypt(path, pw, verify_only=True))
    else:
        ver, nchunks, size, head = decrypt(path, pw, out=out)
        print(f"version={ver} chunks={nchunks} plaintext_bytes={size} head={head!r} ({head.hex()})")
