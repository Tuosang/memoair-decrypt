#!/usr/bin/env python3
"""Keep the top N rows of a PNG, in place.   crop_png.py <file.png> <height_px>

Pure stdlib: PNG row filters only look at the row above, so dropping rows from the
bottom needs no pixel decoding — just truncate the inflated scanlines and re-deflate.
(macOS `sips --cropOffset` is ignored on some versions and always crops centred.)
"""
import struct
import sys
import zlib

path, height = sys.argv[1], int(sys.argv[2])
data = open(path, "rb").read()
assert data[:8] == b"\x89PNG\r\n\x1a\n", "not a PNG"

chunks, pos = [], 8
while pos < len(data):
    length, kind = struct.unpack(">I4s", data[pos:pos + 8])
    chunks.append((kind, data[pos + 8:pos + 8 + length]))
    pos += 12 + length

ihdr = chunks[0][1]
width, old_h, depth, color, _, _, interlace = struct.unpack(">IIBBBBB", ihdr)
assert interlace == 0 and depth == 8, "only 8-bit non-interlaced PNGs"
channels = {0: 1, 2: 3, 4: 2, 6: 4}[color]
if height >= old_h:
    sys.exit(0)
raw = zlib.decompress(b"".join(body for kind, body in chunks if kind == b"IDAT"))
raw = raw[:height * (1 + width * channels)]


def chunk(kind: bytes, body: bytes) -> bytes:
    return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))


out = [data[:8], chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, depth, color, 0, 0, 0))]
out += [chunk(k, b) for k, b in chunks[1:] if k not in (b"IHDR", b"IDAT", b"IEND")]
out += [chunk(b"IDAT", zlib.compress(raw, 9)), chunk(b"IEND", b"")]
open(path, "wb").write(b"".join(out))
