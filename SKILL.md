---
name: memoair-decrypt
description: Decrypt 极米记得 / Memo AI (com.memomind.ai.mnemosyne) encrypted backup files (".memo", magic bytes "MEMOAIR1") with the user's own backup password, verify them against the backup's checksums, and optionally turn the data into an Obsidian vault of Markdown notes (meetings, transcripts, memories, todos, chats, people). Use when the user has a .memo / MemoBackup-*.memo file, mentions exporting or reading 极米记得 data outside the app, or wants their memos as Markdown or Obsidian.
---

# memoair-decrypt

Two scripts, both in `scripts/` next to this file:

- `memo_decrypt.py` — decrypts a `.memo` backup, extracts it, verifies every file against
  the sha256 checksums in the backup's own `manifest.json`.
- `build_vault.py` — turns the extracted backup into an Obsidian vault.

Only dependency: `cryptography` (Python 3.9+). If `python3 -c "import cryptography"` fails,
install it (`pip install -r requirements.txt`, or into a venv if the system Python is
externally managed).

## Workflow

1. **Locate the backup.** Usually `MemoBackup-YYYYMMDD-HHMMSS.memo` (Downloads, iCloud
   Drive, Desktop). Confirm the first 8 bytes are `MEMOAIR1` if unsure.
2. **Get the password from the user.** It is the one they set when exporting in the app.
   Never guess, brute-force, or look for it in the keychain or app data — ask.
3. **Check it** (fast, writes nothing):
   ```bash
   MEMO_PW='<password>' python3 scripts/memo_decrypt.py <backup.memo> --check
   ```
   Pass the password only through `MEMO_PW` — the interactive prompt needs a TTY.
4. **Decrypt + extract** into a new folder:
   ```bash
   MEMO_PW='<password>' python3 scripts/memo_decrypt.py <backup.memo> -x <backup-dir>
   ```
   The output ends with the integrity result and row counts per table. Report those.
5. **Build the vault** (if the user wants readable notes) into a new folder:
   ```bash
   python3 scripts/build_vault.py <backup-dir> <vault-dir>
   ```
   Tell the user to open `<vault-dir>` in Obsidian (*Open folder as vault*).

Pick output locations the user can find (e.g. a folder on their Desktop), not a hidden
temp directory.

## Exit codes and what to do

| Code | Meaning | Action |
| --- | --- | --- |
| 0 | success | report counts / location |
| 2 | wrong password | tell the user, ask them to re-enter it (check spaces, keyboard layout) |
| 1 | damaged or unsupported file | show the message; a version byte other than `02` → suggest an issue |

`memo_decrypt.py` refuses a non-empty extract folder and `build_vault.py` refuses any
non-empty folder it did not create. Choose a fresh path rather than reaching for
`--force`, and never point either at an existing vault or notes folder.

## Format (for debugging or porting)

```
[0:8] "MEMOAIR1" · [8] version (2) · [9:25] salt · [25:37] fileNonce
chunks: [4] BE length (bit 0x40000000 = final) · [L] ciphertext (4 MiB) · [16] GCM tag
key   = PBKDF2-HMAC-SHA256(password, salt, 150000, 32)
nonce = fileNonce[0:8] || uint32_be(chunk_index)      AES-256-GCM, no AAD
plaintext = ZIP: manifest.json, db/*.jsonl, prefs/*.json, files/card_images/*
```

Backups contain text data and card images, **not audio** (the app excludes raw audio
segments, voiceprints, tokens and API keys).

## Privacy rules

- The password is the user's secret: keep it in `MEMO_PW` for the command only; never echo
  it back, write it to a file, or commit it.
- Decrypted content is personal (meetings, contacts, memories). Keep it local, don't upload
  it or paste large parts of it into chat; summarize counts unless the user asks for content.
- Test or demo with `examples/Sample.memo` (password `memoair-demo`, fictional data).
