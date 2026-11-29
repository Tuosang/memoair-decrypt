"""Tests for memo_decrypt.py and build_vault.py.   Run:  python3 -m unittest discover -s tests"""
from __future__ import annotations

import io
import os
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

import memo_decrypt as md  # noqa: E402
from memoair_writer import encrypt  # noqa: E402

SAMPLE = ROOT / "examples" / "Sample.memo"
SAMPLE_PW = "memoair-demo"


def decrypt_bytes(blob: bytes, password: str) -> bytes:
    out = io.BytesIO()
    md.decrypt_stream(io.BytesIO(blob), out, password)
    return out.getvalue()


class FormatTests(unittest.TestCase):
    data = os.urandom(10_000)

    def test_round_trip_multi_chunk(self):
        blob = encrypt(self.data, "pw", chunk_size=3_000)          # 4 chunks, last one partial
        self.assertEqual(decrypt_bytes(blob, "pw"), self.data)

    def test_round_trip_exact_chunk_boundary(self):
        blob = encrypt(self.data[:9_000], "pw", chunk_size=3_000)
        self.assertEqual(decrypt_bytes(blob, "pw"), self.data[:9_000])

    def test_unicode_password(self):
        blob = encrypt(b"hello", "密码Pässwörd!")
        self.assertEqual(decrypt_bytes(blob, "密码Pässwörd!"), b"hello")

    def test_wrong_password(self):
        with self.assertRaises(md.WrongPassword):
            decrypt_bytes(encrypt(self.data, "right"), "wrong")

    def test_check_only_reads_one_chunk(self):
        blob = encrypt(self.data, "pw", chunk_size=1_000)
        info = md.decrypt_stream(io.BytesIO(blob), None, "pw", check_only=True)
        self.assertEqual(info["chunks"], 1)

    def test_truncated_file(self):
        blob = encrypt(self.data, "pw", chunk_size=3_000)
        with self.assertRaises(md.MemoError):
            decrypt_bytes(blob[:-10], "pw")

    def test_dropped_final_chunk_is_detected(self):
        blob = encrypt(self.data, "pw", chunk_size=3_000)
        last = blob.rfind(struct.pack(">I", (10_000 - 9_000) | md.FINAL_FLAG))
        with self.assertRaises(md.MemoError):
            decrypt_bytes(blob[:last], "pw")

    def test_tampered_later_chunk_is_corruption_not_password(self):
        blob = bytearray(encrypt(self.data, "pw", chunk_size=3_000))
        blob[37 + 4 + 3_000 + 16 + 4 + 10] ^= 1                   # a byte inside chunk 1
        with self.assertRaises(md.MemoError) as ctx:
            decrypt_bytes(bytes(blob), "pw")
        self.assertNotIsInstance(ctx.exception, md.WrongPassword)

    def test_swapped_chunks_are_rejected(self):
        blob = encrypt(self.data[:6_000], "pw", chunk_size=3_000)
        size = 4 + 3_000 + 16
        first, second = blob[37:37 + size], blob[37 + size:37 + 2 * size]
        # swap the bodies but keep the length prefixes (the 2nd carries the final flag)
        swapped = blob[:37] + first[:4] + second[4:] + second[:4] + first[4:]
        with self.assertRaises(md.MemoError):
            decrypt_bytes(swapped, "pw")

    def test_trailing_garbage(self):
        with self.assertRaises(md.MemoError):
            decrypt_bytes(encrypt(b"x", "pw") + b"junk", "pw")

    def test_bad_magic(self):
        with self.assertRaises(md.MemoError):
            decrypt_bytes(b"NOTAMEMO" + bytes(64), "pw")


@unittest.skipUnless(SAMPLE.exists(), "run examples/build_sample.py first")
class SampleEndToEnd(unittest.TestCase):
    def run_cli(self, *args, password=SAMPLE_PW):
        env = dict(os.environ, MEMO_PW=password)
        return subprocess.run([sys.executable, *args], env=env, capture_output=True,
                              text=True, encoding="utf-8")

    def test_cli_check(self):
        ok = self.run_cli(str(ROOT / "scripts/memo_decrypt.py"), str(SAMPLE), "--check")
        self.assertEqual(ok.returncode, 0, ok.stderr)
        bad = self.run_cli(str(ROOT / "scripts/memo_decrypt.py"), str(SAMPLE), "--check", password="nope")
        self.assertEqual(bad.returncode, 2)

    def test_decrypt_extract_verify_and_build_vault(self):
        with tempfile.TemporaryDirectory() as tmp:
            backup, vault = Path(tmp) / "backup", Path(tmp) / "vault"
            r = self.run_cli(str(ROOT / "scripts/memo_decrypt.py"), str(SAMPLE), "-x", str(backup))
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("match the backup's manifest", r.stdout)
            self.assertTrue((backup / "db" / "meetings.jsonl").exists())

            r = self.run_cli(str(ROOT / "scripts/build_vault.py"), str(backup), str(vault))
            self.assertEqual(r.returncode, 0, r.stderr)
            for name in ("首页.md", "记忆.md", "待办.md", "愿望.md", "决策.md", "对话.md", "每日微光.md"):
                self.assertTrue((vault / name).exists(), name)
            meetings = sorted((vault / "会议").glob("*.md"))
            self.assertEqual(len(meetings), 5)
            note = (vault / "会议" / "2026-11-17 1000 新品发布节奏对齐.md").read_text("utf-8")
            self.assertIn("> [!summary] 要点", note)
            self.assertIn('location: "公司 3F 会议室"', note)
            self.assertIn("- [ ] 发出发布会彩排排期", note)
            self.assertTrue((vault / "逐字稿" / "2026-11-17 1000 新品发布节奏对齐.md").exists())
            self.assertIn("记得 · 主动", (vault / "对话.md").read_text("utf-8"))

            # re-running regenerates its own vault ...
            r = self.run_cli(str(ROOT / "scripts/build_vault.py"), str(backup), str(vault))
            self.assertEqual(r.returncode, 0, r.stderr)
            # ... but refuses to wipe an unrelated folder
            other = Path(tmp) / "my-notes"
            other.mkdir()
            (other / "keep.md").write_text("important")
            r = self.run_cli(str(ROOT / "scripts/build_vault.py"), str(backup), str(other))
            self.assertNotEqual(r.returncode, 0)
            self.assertTrue((other / "keep.md").exists())

    def test_refuses_non_empty_extract_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "x.txt").write_text("x")
            r = self.run_cli(str(ROOT / "scripts/memo_decrypt.py"), str(SAMPLE), "-x", tmp)
            self.assertNotEqual(r.returncode, 0)


if __name__ == "__main__":
    unittest.main()
