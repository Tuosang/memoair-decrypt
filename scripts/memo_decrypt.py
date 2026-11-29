#!/usr/bin/env python3
"""memo_decrypt — decrypt 极米记得 / Memo AI ``.memo`` backups (format ``MEMOAIR1``).

Usage:
    python3 memo_decrypt.py Backup.memo              # prompt for password, extract to ./Backup/
    python3 memo_decrypt.py Backup.memo -x out/      # extract to a chosen folder
    python3 memo_decrypt.py Backup.memo -o out.zip   # keep the decrypted archive as a .zip
    python3 memo_decrypt.py Backup.memo --check      # only test the password (fast)

The password is read from the MEMO_PW environment variable if set, otherwise you
are prompted for it (input hidden). It is never printed, logged or written to disk.

File format (recovered from the app's native BackupCryptoNative, and confirmed by
the "crypto" block inside every backup's manifest.json):

    [0:8]    magic "MEMOAIR1"
    [8]      envelope version (2 in current builds)
    [9:25]   salt       16 bytes
    [25:37]  fileNonce  12 bytes (first 8 used)
    then chunks until the one flagged final:
      [4]    big-endian length; bit 0x40000000 marks the final chunk
      [L]    ciphertext (L = prefix & 0xBFFFFFFF, 4 MiB per full chunk)
      [16]   AES-GCM tag

    key   = PBKDF2-HMAC-SHA256(password, salt, 150000 iterations, 32 bytes)
    nonce = fileNonce[0:8] || uint32_be(chunk_index)      AES-256-GCM, no AAD

The plaintext is a ZIP: manifest.json, db/*.jsonl, prefs/*.json, files/...
"""
from __future__ import annotations

import argparse
import getpass
import hashlib
import json
import os
import struct
import sys
import tempfile
import zipfile
from pathlib import Path

MAGIC = b"MEMOAIR1"
HEADER_LEN = 37
ITERATIONS = 150_000
TAG_LEN = 16
FINAL_FLAG = 0x40000000
LEN_MASK = 0xBFFFFFFF          # same mask the app uses: `and x9, x20, #0xffffffffbfffffff`
MAX_CHUNK = 64 << 20           # sanity cap; real chunks are 4 MiB
MAX_COMPRESSION_RATIO = 200    # the app's own manifest limit; guards against zip bombs


class MemoError(Exception):
    """A problem with the backup file (bad format, truncated, corrupted)."""


class WrongPassword(MemoError):
    """The first chunk failed authentication: wrong password."""


# --------------------------------------------------------------------------- crypto

def derive_key(password: str, salt: bytes) -> bytes:
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, ITERATIONS, 32)


def read_header(src) -> tuple[int, bytes, bytes]:
    head = src.read(HEADER_LEN)
    if len(head) < HEADER_LEN or head[:8] != MAGIC:
        raise MemoError("not a MEMOAIR1 backup (wrong magic bytes)")
    return head[8], head[9:25], head[25:37]


def decrypt_stream(src, dst, password: str, *, check_only: bool = False, progress=None) -> dict:
    """Decrypt ``src`` (binary file object) into ``dst``. Returns a summary dict.

    Raises WrongPassword if the password is wrong, MemoError if the file is damaged.
    With ``check_only`` it stops after authenticating the first chunk.
    """
    try:
        from cryptography.exceptions import InvalidTag
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    except ImportError:  # pragma: no cover
        sys.exit("Missing dependency: run  pip install cryptography")

    version, salt, file_nonce = read_header(src)
    aes = AESGCM(derive_key(password, salt))
    index = total = 0
    while True:
        prefix = src.read(4)
        if len(prefix) < 4:
            raise MemoError("the file ends before its final chunk — the backup is truncated")
        raw = struct.unpack(">I", prefix)[0]
        final, length = bool(raw & FINAL_FLAG), raw & LEN_MASK
        if length > MAX_CHUNK:
            raise MemoError(f"chunk {index} claims {length} bytes — the file is corrupted")
        body = src.read(length + TAG_LEN)
        if len(body) != length + TAG_LEN:
            raise MemoError(f"chunk {index} is truncated")
        nonce = file_nonce[:8] + struct.pack(">I", index)
        try:
            plain = aes.decrypt(nonce, body, None)
        except InvalidTag:
            if index == 0:
                raise WrongPassword("wrong password") from None
            raise MemoError(f"chunk {index} failed authentication — the file is corrupted") from None
        index += 1
        total += len(plain)
        if check_only:
            return {"version": version, "chunks": index, "bytes": total}
        dst.write(plain)
        if progress:
            progress(src.tell())
        if final:
            break
    if src.read(1):
        raise MemoError("unexpected data after the final chunk")
    return {"version": version, "chunks": index, "bytes": total}


# --------------------------------------------------------------------------- archive

def safe_extract(zip_path: Path, out_dir: Path) -> None:
    """Extract with zip-slip and zip-bomb protection."""
    out_dir = out_dir.resolve()
    with zipfile.ZipFile(zip_path) as zf:
        infos = zf.infolist()
        unpacked = sum(i.file_size for i in infos)
        packed = max(zip_path.stat().st_size, 1)
        if unpacked / packed > MAX_COMPRESSION_RATIO:
            raise MemoError("archive expands suspiciously far (possible zip bomb); refusing")
        for info in infos:
            if not (out_dir / info.filename).resolve().is_relative_to(out_dir):
                raise MemoError(f"unsafe path inside archive: {info.filename!r}")
        zf.extractall(out_dir)


def verify_manifest(root: Path) -> tuple[int, list[str]]:
    """Check every file listed in manifest.json against its size and sha256."""
    manifest = root / "manifest.json"
    if not manifest.exists():
        return 0, ["manifest.json missing"]
    entries = json.loads(manifest.read_text("utf-8")).get("entries", [])
    problems = []
    for entry in entries:
        path = root / entry["path"]
        if not path.is_file():
            problems.append(f"missing: {entry['path']}")
            continue
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if path.stat().st_size != entry.get("size") or digest != entry.get("sha256"):
            problems.append(f"mismatch: {entry['path']}")
    return len(entries), problems


def summarize(root: Path) -> list[tuple[str, int]]:
    labels = [("meetings", "会议 meetings"), ("transcripts", "逐字稿 transcripts"),
              ("memories", "记忆 memories"), ("todos", "待办 todos"),
              ("chat_messages", "对话 chat"), ("timeline_cards", "卡片 cards"),
              ("wishes", "愿望 wishes"), ("people", "人物 people")]
    rows = []
    for table, label in labels:
        path = root / "db" / f"{table}.jsonl"
        if path.exists():
            with path.open("rb") as fh:
                rows.append((label, sum(1 for line in fh if line.strip())))
    return rows


# --------------------------------------------------------------------------- CLI

def get_password() -> str:
    pw = os.environ.get("MEMO_PW")
    if pw:
        return pw
    if not sys.stdin.isatty():
        sys.exit("No password: set MEMO_PW or run in an interactive terminal.")
    return getpass.getpass("Backup password (hidden): ")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="memo_decrypt.py",
        description="Decrypt a 极米记得 / Memo AI .memo backup (MEMOAIR1).",
        epilog="Password: taken from $MEMO_PW, otherwise prompted (hidden).")
    ap.add_argument("backup", type=Path, help="the .memo backup file")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("-x", "--extract", type=Path, metavar="DIR",
                      help="extract into DIR (default: a folder named after the backup)")
    mode.add_argument("-o", "--output", type=Path, metavar="ZIP",
                      help="write the decrypted archive to ZIP instead of extracting")
    mode.add_argument("--check", action="store_true", help="only verify the password")
    ap.add_argument("-f", "--force", action="store_true",
                    help="allow writing into an existing non-empty folder / overwriting the zip")
    args = ap.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):  # Windows pipes may default to a legacy code page
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    src_path: Path = args.backup
    if not src_path.is_file():
        ap.error(f"no such file: {src_path}")
    password = get_password()
    size = src_path.stat().st_size

    def progress(pos: int) -> None:
        if sys.stderr.isatty():
            print(f"\r  decrypting… {pos * 100 // size:3d}%", end="", file=sys.stderr, flush=True)

    try:
        with src_path.open("rb") as src:
            if args.check:
                info = decrypt_stream(src, None, password, check_only=True)
                print(f"✓ Password is correct (MEMOAIR1 v{info['version']}).")
                return 0

            if args.output:
                zip_path = args.output
                if zip_path.exists() and not args.force:
                    ap.error(f"{zip_path} exists (use --force to overwrite)")
                out_dir = None
            else:
                out_dir = args.extract or Path.cwd() / src_path.stem
                if out_dir.exists() and any(out_dir.iterdir()) and not args.force:
                    ap.error(f"{out_dir} is not empty (use --force, or pick another folder with -x)")
                zip_path = None

            # keep the decrypted temp file next to its destination, never in a shared /tmp
            target_dir = (zip_path or out_dir.resolve()).parent
            target_dir.mkdir(parents=True, exist_ok=True)
            fd, tmp_name = tempfile.mkstemp(suffix=".zip.part", dir=target_dir)
            tmp = Path(tmp_name)
            try:
                with os.fdopen(fd, "wb") as dst:
                    info = decrypt_stream(src, dst, password, progress=progress)
                if sys.stderr.isatty():
                    print("\r" + " " * 30 + "\r", end="", file=sys.stderr)
                if zip_path:
                    tmp.replace(zip_path)
                    print(f"✓ Decrypted {plural(info['chunks'], 'chunk')}, {info['bytes']:,} bytes → {shown(zip_path)}")
                    return 0
                out_dir.mkdir(parents=True, exist_ok=True)
                safe_extract(tmp, out_dir)
            finally:
                tmp.unlink(missing_ok=True)
    except WrongPassword:
        print("✗ Wrong password. (A wrong password can never produce output — "
              "AES-GCM authentication fails on the very first chunk.)", file=sys.stderr)
        return 2
    except MemoError as exc:
        print(f"✗ {exc}", file=sys.stderr)
        return 1

    checked, problems = verify_manifest(out_dir)
    print(f"✓ Decrypted {plural(info['chunks'], 'chunk')}, {info['bytes']:,} bytes → {shown(out_dir)}")
    if problems:
        print(f"⚠ Integrity check: {len(problems)} problem(s): " + "; ".join(problems[:5]))
    else:
        print(f"✓ Integrity: all {checked} files match the backup's manifest (sha256)")
    for label, count in summarize(out_dir):
        print(f"    {pad(label, 20)}{count:>8,}")
    builder = shown(Path(__file__).resolve().parent / "build_vault.py")
    print(f"\nNext: python3 {builder} \"{shown(out_dir)}\" \"Memo Vault\"")
    return 0


def shown(path: Path) -> str:
    """Short path for messages: relative when it is under the current folder."""
    try:
        rel = os.path.relpath(path)
    except ValueError:  # Windows: path on a different drive than the current folder
        return str(path)
    return str(path) if rel.startswith("..") else rel


def plural(n: int, word: str) -> str:
    return f"{n} {word}" + ("" if n == 1 else "s")


def pad(text: str, width: int) -> str:
    """Left-align by terminal display width (CJK characters take two columns)."""
    import unicodedata
    shown = sum(2 if unicodedata.east_asian_width(ch) in "WF" else 1 for ch in text)
    return text + " " * max(width - shown, 0)


if __name__ == "__main__":
    sys.exit(main())
