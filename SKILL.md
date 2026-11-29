---
name: memoair-decrypt
description: Decrypt 极米记得 / Memo AI (com.memomind.ai.mnemosyne) encrypted backup files (".memo", magic "MEMOAIR1") given the user's backup password, then optionally turn the decrypted database into a human-readable Obsidian vault of Markdown notes (meetings, transcripts, memories, todos, wishes, decisions, people, daily cards). Use when a user has a .memo backup, mentions 极米记得 / Memo backup export, wants to read or migrate their memo/meeting data outside the app, or wants it as Markdown/Obsidian.
---

# MemoAIR backup decryptor + Obsidian exporter

Decrypt a 极米记得 (Memo AI, bundle id `com.memomind.ai.mnemosyne`) backup and,
optionally, rebuild it as a readable Obsidian vault. Everything runs locally; the
only secret needed is the **backup password the user set in the app** (ask them for
it — never guess or brute-force).

## When to use
- The user has a `.memo` file (or `MemoBackup-*.memo`) and wants its contents.
- They want to export their memos/meetings to standalone files or Markdown/Obsidian.
- They cannot restore into the app and want the raw data instead.

## Prerequisites
```bash
pip install cryptography          # only hard dependency for decryption
# zoneinfo (vault builder, Asia/Shanghai timestamps) ships with Python 3.9+
```
Python 3.9+.

## Step 1 — Decrypt the `.memo` file

The backup password goes in the `MEMO_PW` environment variable so it never lands in
shell history or argv.

```bash
# verify the password / header is correct (fast, decrypts only chunk 0)
MEMO_PW='<backup-password>' python3 scripts/memo_decrypt.py <backup.memo> verify

# full decrypt -> a .zip archive of the original backup payload
MEMO_PW='<backup-password>' python3 scripts/memo_decrypt.py <backup.memo> full <out.zip>
```

`verify` returns `(version, salt_len, chunks, first16bytes)` and raises on a wrong
password (AES-GCM tag authentication fails). `full` writes the decrypted payload —
which is a ZIP — to `<out.zip>`. Unzip it to get the backup tree:

```bash
unzip -o <out.zip> -d <backup-dir>
# <backup-dir>/
#   manifest.json
#   db/*.jsonl        <- meetings, transcripts, memories, todos, wishes, people ...
#   prefs/            <- app preferences
#   files/card_images/*.jpg
```

If `verify` raises, the password is wrong — stop and ask the user again. Do not
attempt to brute-force.

## Step 2 (optional) — Build an Obsidian vault

Turn `db/*.jsonl` into cross-linked Markdown notes:

```bash
python3 scripts/build_vault.py <backup-dir> <vault-output-dir>
```

Produces (Chinese headings, since the app is Chinese):
- `首页.md` — dashboard with counts, favourites, recent meetings
- `会议/` — one note per meeting: frontmatter, `> [!summary]` key points, the app's
  own Markdown write-up, linked todos, link to its transcript
- `逐字稿/` — per-meeting verbatim transcripts (speaker + timestamp), time-sliced from
  the global transcript table and back-linked to the meeting note
- `记忆.md`, `待办.md`, `愿望.md`, `决策.md`, `每日微光.md`
- `人物/` — one note per person; `附件/` — all card images
Open `<vault-output-dir>` as an Obsidian vault.

> **Note:** `build_vault.py` **deletes and recreates** the output dir each run
> (`shutil.rmtree(OUT)`). Point it at a fresh/throwaway path, not an existing vault.

## The format (reverse-engineered, so you can adapt)

Recovered by disassembling the app's native Swift class `BackupCryptoNative`
(`CCKeyDerivationPBKDF` + CryptoKit `AES.GCM`). Layout of a `.memo` file:

```
[0:8]   magic  "MEMOAIR1"
[8]     version byte (1 or 2)
[9:25]  salt         (16 bytes)
[25:37] fileNonce    (12 bytes; only first 8 used)
then repeated chunks until EOF:
  [4] big-endian length prefix  (bit 0x40000000 = "final chunk" flag)
  [L] ciphertext                (L = prefix & 0xBFFFFFFF)
  [16] AES-GCM tag
```
- **KDF:** PBKDF2-HMAC-SHA256(password_utf8, salt, iterations = **150000**, dkLen = 32)
- **AEAD:** AES-256-GCM, **no AAD**, 16-byte tag
- **Per-chunk nonce:** `fileNonce[0:8] || big_endian_uint32(chunk_index)`
- Stop after the chunk whose length prefix has bit `0x40000000` set.

The GCM tag means a correct decrypt is self-verifying: if the password or scheme is
wrong, `AESGCM.decrypt` raises instead of returning garbage.

## jsonl schema cheat-sheet (`db/`)
- `meetings`: `id, title, markdown, visualJson{keyPoints,topics}, topicCategories,
  favorite, worthNote, eventStartEpochMs, sourceStartMs/sourceEndMs`
- `transcripts`: `segmentId, text, recordedAtEpochMs, speakerRole` (self/me/other)
- `memories`: `kind (fact/event/goal/belief/preference/manual), text, importance,
  pinned, createdAtEpochMs, supersededBy`
- `todos`: `title, done, dueAtEpochMs, sourceQuote, sourceMeetingId, dismissed`
- `wishes`: `title, emoji, sourceQuote, done` · `choices`: `summary, narrative,
  optionA/B, dimensionsJson` · `timeline_cards`: `type, title, body, payloadJson`
- `people`: `name, role, aliases, note, mentionCount` · `chat_topics`

## Safety
- The decryption password is the user's secret: take it from the user, keep it in
  `MEMO_PW`, never log it, never print it back, never commit it.
- All decrypted content is personal data. Keep it local; do not upload it anywhere.
