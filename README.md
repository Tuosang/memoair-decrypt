<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/hero-dark.png">
  <img src="assets/hero-light.png" alt="memoair-decrypt — your 极米记得 backup, back in your hands: Backup.memo → memo_decrypt.py → an Obsidian vault of Markdown notes" width="100%">
</picture>

[![test](https://github.com/Tuosang/memoair-decrypt/actions/workflows/test.yml/badge.svg)](https://github.com/Tuosang/memoair-decrypt/actions/workflows/test.yml)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Claude Skill](https://img.shields.io/badge/Claude-Skill-8A2BE2)](SKILL.md)
[![Runs offline](https://img.shields.io/badge/runs-100%25%20offline-1a7f37)](#security--privacy)

**English** · [简体中文](README.zh-CN.md)

</div>

**memoair-decrypt** decrypts the encrypted backups (`.memo`) made by **极米记得 / Memo AI**
and turns them back into files you can actually open — every meeting summary, transcript,
memory, todo and chat — optionally as a cross-linked **Obsidian** vault.

The app can only *restore* a backup into itself. This tool gives you a copy you own,
entirely on your own computer.

> [!IMPORTANT]
> You need **your own backup password** — the one you chose when exporting from the app.
> This is not a password cracker, and the encryption cannot be brute-forced.

## Contents

- [Try it in 30 seconds](#try-it-in-30-seconds)
- [Use your own backup](#use-your-own-backup)
- [What you get](#what-you-get)
- [How the encryption works](#how-the-encryption-works)
- [What's in a backup — and what isn't](#whats-in-a-backup--and-what-isnt)
- [Command reference](#command-reference)
- [Use as a Claude Skill](#use-as-a-claude-skill)
- [FAQ](#faq)
- [Security & privacy](#security--privacy)
- [Development](#development)

## Try it in 30 seconds

The repo ships a demo backup made of **fictional data** (password `memoair-demo`), so you can
see the whole flow before touching your own:

```bash
git clone https://github.com/Tuosang/memoair-decrypt.git
cd memoair-decrypt
pip install -r requirements.txt

MEMO_PW=memoair-demo python3 scripts/memo_decrypt.py examples/Sample.memo
python3 scripts/build_vault.py Sample "Memo Vault"
```

<img src="assets/terminal.png" alt="Terminal: memo_decrypt.py decrypts Sample.memo and verifies 11 files against the manifest; build_vault.py writes the vault" width="100%">

## Use your own backup

**1. Export a backup from the app.** In 极米记得, create a backup and set a password when
asked — write it down. Move the `MemoBackup-….memo` file to your computer (iCloud Drive,
AirDrop, cable…).

**2. Decrypt it.** You'll be prompted for the password (typing is hidden):

```bash
python3 scripts/memo_decrypt.py ~/Downloads/MemoBackup-20261201-093000.memo
```

You get a folder next to where you ran the command, with every file **checked against the
sha256 checksums the app itself wrote into the backup**. Your raw data is in `db/*.jsonl`.

**3. Turn it into notes** (optional):

```bash
python3 scripts/build_vault.py MemoBackup-20261201-093000 "Memo Vault"
```

Open the `Memo Vault` folder in [Obsidian](https://obsidian.md) → *Open folder as vault*.

<img src="assets/before-after.png" alt="Before: unreadable hex bytes of an encrypted .memo file. After: a meeting note with key points, conclusions and linked todos" width="100%">

> [!TIP]
> Not sure you remember the password? `--check` tests it in under a second without
> writing anything: `python3 scripts/memo_decrypt.py Backup.memo --check`

## What you get

| In the vault | What's in it |
| --- | --- |
| `首页.md` | Dashboard — counts, favourite meetings, the 25 most recent |
| `会议/` | One note per meeting: date, time range, place, tags, a key-points callout, the app's write-up, linked todos |
| `逐字稿/` | The verbatim transcript of each meeting, with speaker and timestamp, linked both ways |
| `记忆.md` | Everything the app "remembers" about you, grouped by kind and importance |
| `待办.md` · `愿望.md` · `决策.md` | Todos (with the quote they came from) · wishes · decisions you weighed up |
| `对话.md` | Your conversations with 记得, plus the messages it sent you on its own |
| `每日微光.md` · `人物/` · `附件/` | Daily cards · one note per person · all card images |

Re-running `build_vault.py` regenerates a vault it created; it refuses to touch any other
folder.

## How the encryption works

**In plain words:** when you export, the app stretches your password **150,000 times** with
PBKDF2 into a 256-bit key, then encrypts the backup in 4 MiB chunks with **AES-256-GCM** —
the same authenticated encryption that protects HTTPS. With the password, every step is
reversible; without it, there is no shortcut.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/format-dark.png">
  <img src="assets/format-light.png" alt="MEMOAIR1 layout: 37-byte header (magic, version, salt, fileNonce) then chunks of length, ciphertext and tag; key from PBKDF2-HMAC-SHA256 ×150,000; nonce = fileNonce[0:8] ‖ chunk index" width="100%">
</picture>

| | |
| --- | --- |
| Header | `MEMOAIR1` · version byte (`02`) · 16-byte salt · 12-byte file nonce — 37 bytes |
| Chunk | 4-byte big-endian length · ciphertext · 16-byte GCM tag; bit `0x40000000` of the length marks the last chunk |
| Key | `PBKDF2-HMAC-SHA256(password, salt, 150000, 32)` |
| Cipher | AES-256-GCM, no associated data |
| Nonce | `fileNonce[0:8] ‖ uint32_be(chunk_index)` |
| Plaintext | a ZIP: `manifest.json`, `db/*.jsonl`, `prefs/*.json`, `files/…` |

It's a careful design: a wrong password fails on the first chunk, chunks can't be reordered
(the index is in the nonce), and a cut-off file is detected (only the last chunk carries
the final flag).

<details>
<summary><b>How this was figured out</b></summary>

<br>

No documentation exists, so the format was recovered from the app itself. Its backup code
is a native Swift class, `BackupCryptoNative`, inside the iOS binary. Disassembling it
showed calls to CommonCrypto's `CCKeyDerivationPBKDF` (with the constant `0x249f0` =
150,000 rounds) and CryptoKit's `AES.GCM`, plus the chunk loop — including the
`and …, #0xbfffffff` that masks the final-chunk flag out of each length.

Two independent checks confirm it: every backup's own `manifest.json` carries a `crypto`
block reading `MEMOAIR1 v2 · PBKDF2-HMAC-SHA256 · 150000 · AES-256-GCM`, and the decrypted
files match the per-file sha256 checksums in that manifest byte for byte. Guessing was
never involved — GCM authentication means a decryption is either exactly right or rejected.

</details>

## What's in a backup — and what isn't

The app deliberately leaves secrets out of backups. Its manifest lists exclusions such as
session tokens, your own API keys, the auto-backup passphrase, voiceprints and **raw audio
segments** — so a `.memo` file holds your text data (meetings, transcripts, memories,
todos, chats, cards, people) and card images, but **no audio recordings**. This tool can
only recover what's in the file.

## Command reference

<details>
<summary><code>scripts/memo_decrypt.py</code></summary>

```text
python3 scripts/memo_decrypt.py BACKUP.memo [-x DIR | -o ZIP | --check] [--force]

  (default)      decrypt and extract to ./<backup name>/, then verify every file
  -x, --extract  extract into DIR instead
  -o, --output   keep the decrypted archive as a .zip, don't extract
  --check        only test the password (reads one chunk)
  -f, --force    allow a non-empty target folder / overwriting the zip

Password: $MEMO_PW if set, otherwise an interactive hidden prompt.
Exit codes: 0 ok · 1 damaged or invalid file · 2 wrong password
```

</details>

<details>
<summary><code>scripts/build_vault.py</code></summary>

```text
python3 scripts/build_vault.py BACKUP VAULT [--tz ZONE] [--force]

  BACKUP    the folder memo_decrypt.py extracted (or a decrypted .zip)
  VAULT     output folder; regenerated if this tool made it, otherwise refused
  --tz      time zone for dates (default Asia/Shanghai)
  --force   replace a non-empty folder this tool didn't create
```

</details>

<details>
<summary><code>db/*.jsonl</code> field cheat-sheet</summary>

| Table | Key fields |
| --- | --- |
| `meetings` | `id, title, markdown, visualJson{keyPoints}, topicCategories, favorite, worthNote, eventStartEpochMs, eventEndEpochMs, locationLabel, sourceStartMs/sourceEndMs` |
| `transcripts` | `segmentId, text, recordedAtEpochMs, speakerRole` (`self`/`me`/`other`) |
| `memories` | `kind (fact/event/goal/belief/preference/manual), text, importance, pinned, supersededBy` |
| `todos` | `title, done, dueAtEpochMs, sourceQuote, sourceMeetingId, dismissed` |
| `chat_messages` · `chat_topics` | `kind (user/assistant/proactive), text, topicId` · `title, messageCount` |
| `wishes` · `choices` | `title, emoji, sourceQuote, done` · `summary, narrative, optionA/B, dimensionsJson` |
| `timeline_cards` · `people` | `type, title, body, payloadJson` · `name, role, aliases, note, mentionCount` |

Timestamps are Unix epoch milliseconds.

</details>

## Use as a Claude Skill

```bash
git clone https://github.com/Tuosang/memoair-decrypt.git ~/.claude/skills/memoair-decrypt
```

Then just tell Claude something like *"decrypt my 极米记得 backup and make it an Obsidian
vault"*. The skill ([`SKILL.md`](SKILL.md)) asks you for the password and runs both steps.

## FAQ

<details>
<summary><b>I forgot my backup password. Can you recover it?</b></summary>
<br>
No. There is no backdoor, and 150,000 PBKDF2 rounds make guessing impractical. Export a
new backup from the app with a password you'll remember.
</details>

<details>
<summary><b>Does it work on Windows / Linux?</b></summary>
<br>
Yes — it's plain Python 3.9+, tested on macOS, Linux and Windows in CI. Skip the
<code>MEMO_PW=…</code> prefix and just type the password when prompted.
</details>

<details>
<summary><b>Can I import the vault back into the app?</b></summary>
<br>
No, this is a one-way export. Keep the original <code>.memo</code> file for restoring.
</details>

<details>
<summary><b>It says "wrong password" but I'm sure it's right.</b></summary>
<br>
Check for a trailing space or a different keyboard layout. If the file came from a much
newer app version (envelope version other than <code>02</code>), please open an issue.
</details>

## Security & privacy

- 🔑 The password is read from `MEMO_PW` or a hidden prompt — never printed, logged or saved.
- 📴 No network access at all. Nothing is uploaded, no telemetry.
- 🧱 Extraction is guarded against path traversal and zip bombs; decrypted temp files stay
  next to their destination, never in a shared temp folder.
- 🙈 `.gitignore` blocks `*.memo`, decrypted folders and vaults from being committed.
- ⚖️ A data-portability tool for backups **you created**. Not affiliated with XGIMI (极米)
  or memomind.ai; names are used only to describe compatibility.

## Development

```bash
python3 -m unittest discover -s tests -v   # 14 tests: format edge cases + end-to-end
python3 examples/build_sample.py           # regenerate the demo backup (reproducible)
bash assets/src/render.sh                  # re-render README images (needs Chrome)
```

`tests/memoair_writer.py` writes MEMOAIR1 files, so the round-trip tests exercise the exact
framing, nonces and final flag. Issues and PRs are welcome — a port to another language
should only need the table above.

## License

[MIT](LICENSE) © Kevin Yan
