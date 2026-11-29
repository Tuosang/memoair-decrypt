<div align="center">

# 🔓 memoair-decrypt

**Decrypt 极米记得 / Memo AI (`MEMOAIR1`) backups locally — then turn them into an Obsidian vault.**

[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-blue.svg)](https://www.python.org/)
[![Claude Skill](https://img.shields.io/badge/Claude-Skill-8A2BE2.svg)](SKILL.md)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](https://github.com/Tuosang/memoair-decrypt/pulls)
[![Stars](https://img.shields.io/github/stars/Tuosang/memoair-decrypt?style=social)](https://github.com/Tuosang/memoair-decrypt/stargazers)

**English** · [简体中文](README.zh-CN.md)

<br>

<img src="assets/diagram.png" alt="How memoair-decrypt works: your password → PBKDF2 → AES-256-GCM → .memo, and .memo → decrypt → db/*.jsonl → Obsidian vault" width="900">

</div>

---

极米记得 (Memo AI) only lets you *restore* a `.memo` backup back into the app. This tool
decrypts the backup **entirely on your own machine** and turns your data — meetings,
transcripts, memories, todos, wishes — into plain files you own, optionally as a
cross-linked **Obsidian** vault.

Ships as a [Claude](https://claude.com/claude-code) **Skill**, but the scripts are plain
Python and work on their own.

> [!IMPORTANT]
> You need **your own backup password** — the one you set in the app when exporting.
> This is not a password cracker; AES-256-GCM cannot be brute-forced.

**How the backup is protected, in plain words:** when you export, the app stretches your
password through PBKDF2 **150,000 times** into a 256-bit key, then encrypts your data in
chunks with **AES-256-GCM** — the same authenticated encryption that secures HTTPS. Every
chunk carries a tamper-proof tag, so a wrong password fails cleanly instead of leaking
anything. With the password, that whole process is reversible — which is exactly what this
tool does. See [How It Works](#how-it-works) for the byte-level format.

## Table of Contents

- [First Time? Start Here](#first-time-start-here)
- [Features](#features)
- [Install](#install)
- [Quick Start](#quick-start)
- [Usage](#usage)
- [What You Get](#what-you-get)
- [How It Works](#how-it-works)
- [Data Schema](#data-schema)
- [Use as a Claude Skill](#use-as-a-claude-skill)
- [Security & Privacy](#security--privacy)
- [Contributing](#contributing)
- [License](#license)

## First Time? Start Here

New here with a `.memo` file in hand? Three steps, all local.

**1 · Get a backup onto your computer.**
Inside the 极米记得 app, create/export a backup. The app asks you to **set a password** —
remember it, you'll need it below. Then get the resulting `MemoBackup-*.memo` file onto
your computer (iCloud Drive, AirDrop, a cable — whatever you use).

**2 · Decrypt it.**
Open a terminal in this folder and run:

```bash
pip install cryptography        # one-time

MEMO_PW='the-password-you-set' python3 scripts/memo_decrypt.py /path/to/Backup.memo full out.zip
unzip -o out.zip -d backup/
```

Your raw data is now in `backup/db/*.jsonl` (plus images and prefs). Done — you own your
data again.

**3 · (Optional) Read it as nice notes.**

```bash
python3 scripts/build_vault.py backup/ "Memo Vault/"
```

Open the `Memo Vault/` folder in [Obsidian](https://obsidian.md) and browse your meetings,
transcripts, memories and todos as linked Markdown.

> [!TIP]
> Not sure the password is right? Run the fast check first — it only decrypts one chunk:
> `MEMO_PW='...' python3 scripts/memo_decrypt.py Backup.memo verify`

## Features

- 🔐 **Self-verifying decrypt** — AES-256-GCM tag authentication; a wrong password fails
  loudly instead of returning garbage.
- 📦 **Full export** — recovers the complete backup tree (`db/*.jsonl`, prefs, card images).
- 📝 **Obsidian vault builder** — meetings, per-meeting transcripts, memories, todos,
  wishes, decisions, daily cards and people, all cross-linked.
- 🧩 **Drop-in Claude Skill** — triggers automatically when you mention a `.memo` backup.
- 🔒 **100% local** — no network, password only read from an env var, nothing logged.
- 📖 **Documented format** — the reverse-engineered `MEMOAIR1` spec is in this README.

## Install

```bash
pip install cryptography        # the only dependency (Python 3.9+)
```

## Quick Start

```bash
MEMO_PW='your-backup-password' python3 scripts/memo_decrypt.py Backup.memo full out.zip
unzip -o out.zip -d backup/
python3 scripts/build_vault.py backup/ "Memo Vault/"
# open "Memo Vault/" in Obsidian
```

## Usage

### 1 · Decrypt

```bash
# Verify the password is correct (fast — decrypts only the first chunk)
MEMO_PW='your-backup-password' python3 scripts/memo_decrypt.py Backup.memo verify

# Full decrypt → a .zip of the backup payload
MEMO_PW='your-backup-password' python3 scripts/memo_decrypt.py Backup.memo full out.zip
unzip -o out.zip -d backup/
```

The password is read from the `MEMO_PW` environment variable so it never enters your
shell history or `argv`. `verify` prints `(version, salt_len, chunks, first16bytes)`;
a wrong password raises instead of printing anything useful.

### 2 · Build an Obsidian vault (optional)

```bash
python3 scripts/build_vault.py backup/ "Memo Vault/"
```

> [!WARNING]
> `build_vault.py` **deletes and recreates** its output directory on every run. Point it
> at a fresh path, never at an existing vault you care about.

## What You Get

| File / folder | Contents |
| --- | --- |
| `首页.md` | Dashboard — counts, favourites, recent meetings |
| `会议/` | One note per meeting: summary callout, the app's write-up, linked todos, transcript link |
| `逐字稿/` | Per-meeting verbatim transcripts (speaker + timestamp) |
| `记忆.md` | Memories, grouped by kind and importance |
| `待办.md` · `愿望.md` · `决策.md` | Todos · wishes · decisions |
| `每日微光.md` | Daily "glimmer" cards |
| `人物/` | A note per person · `附件/` holds all card images |

## How It Works

Recovered by disassembling the app's native Swift `BackupCryptoNative`
(`CCKeyDerivationPBKDF` + CryptoKit `AES.GCM`). A `.memo` file is:

```text
┌─────────┬──────────────────────────────────────────────┐
│ [0:8]   │ magic  "MEMOAIR1"                             │
│ [8]     │ version byte (1 | 2)                          │
│ [9:25]  │ salt            (16 bytes)                    │
│ [25:37] │ fileNonce       (12 bytes; first 8 used)      │
├─────────┼──────────────────────────────────────────────┤
│  repeated chunks until EOF:                             │
│   [4]   │ big-endian length prefix                      │
│         │   bit 0x40000000 = final-chunk flag           │
│   [L]   │ ciphertext   (L = prefix & 0xBFFFFFFF)        │
│   [16]  │ AES-GCM tag                                   │
└─────────┴──────────────────────────────────────────────┘
```

| Stage | Scheme |
| --- | --- |
| Key derivation | PBKDF2-HMAC-SHA256(password, salt, **150 000** iterations, 32-byte key) |
| Cipher | AES-256-GCM, **no AAD**, 16-byte tag |
| Per-chunk nonce | `fileNonce[0:8] ‖ uint32_be(chunk_index)` |

Because GCM authenticates every chunk, a correct decrypt is self-verifying.

## Data Schema

<details>
<summary><code>db/*.jsonl</code> field cheat-sheet</summary>

| Table | Key fields |
| --- | --- |
| `meetings` | `id, title, markdown, visualJson{keyPoints,topics}, topicCategories, favorite, worthNote, eventStartEpochMs, sourceStartMs/sourceEndMs` |
| `transcripts` | `segmentId, text, recordedAtEpochMs, speakerRole` (self/me/other) |
| `memories` | `kind (fact/event/goal/belief/preference/manual), text, importance, pinned, createdAtEpochMs, supersededBy` |
| `todos` | `title, done, dueAtEpochMs, sourceQuote, sourceMeetingId, dismissed` |
| `wishes` | `title, emoji, sourceQuote, done` |
| `choices` | `summary, narrative, optionA/B, dimensionsJson` |
| `timeline_cards` | `type, title, body, payloadJson` |
| `people` | `name, role, aliases, note, mentionCount` |
| `chat_topics` | `title, messageCount, startedAtMs, lastActiveMs` |

</details>

## Use as a Claude Skill

Drop the whole folder into your Claude skills directory:

```bash
git clone https://github.com/Tuosang/memoair-decrypt.git ~/.claude/skills/memoair-decrypt
```

Claude triggers it automatically when you mention a `.memo` backup, 极米记得, or exporting
your memos to Markdown — see [`SKILL.md`](SKILL.md).

## Security & Privacy

- 🔑 The backup password is **yours**. The scripts only read it from `MEMO_PW`; it is
  never printed, logged, or written anywhere.
- 📴 Everything runs offline. No telemetry, no network calls.
- 🙈 `.gitignore` excludes `*.memo`, `*.zip`, and any decrypted output so you can't commit
  your data by accident.
- ⚖️ A personal **data-portability** tool for backups **you created**. Only use it on your
  own data.

## Contributing

Issues and PRs welcome. The `MEMOAIR1` format spec above should make it easy to port the
decryptor to another language, or to extend the vault builder with more tables.

## License

[MIT](LICENSE) © Kevin Yan
