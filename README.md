# memoair-decrypt

Decrypt **极米记得 / Memo AI** (`com.memomind.ai.mnemosyne`) encrypted backup files
(`*.memo`, magic `MEMOAIR1`) locally, and optionally rebuild them as a readable
**Obsidian** vault of Markdown notes.

Packaged as a [Claude](https://claude.com/claude-code) **Skill** (`SKILL.md`), but the
two scripts work standalone — it's just Python.

> ⚠️ You need **your own backup password** — the one you set in the app when exporting.
> There is no password cracking here; AES-256-GCM is not brute-forceable.

[中文说明见下方 ↓](#中文说明)

---

## Why

极米记得 only lets you *restore* a `.memo` backup back into the app. If you want to
read, archive, or migrate your own data — meetings, transcripts, memories, todos — this
decrypts the backup and turns it into plain files you own.

## Install

```bash
pip install cryptography        # the only hard dependency (Python 3.9+)
```

## Usage

### 1. Decrypt

```bash
# check the password is right (fast)
MEMO_PW='your-backup-password' python3 scripts/memo_decrypt.py Backup.memo verify

# full decrypt -> a .zip of the backup payload
MEMO_PW='your-backup-password' python3 scripts/memo_decrypt.py Backup.memo full out.zip
unzip -o out.zip -d backup/
```

`backup/` then contains `manifest.json`, `db/*.jsonl` (all your data), `prefs/`, and
`files/card_images/`.

The password lives in `MEMO_PW` so it stays out of shell history. A wrong password makes
the GCM tag check fail and the script raises — it never returns garbage.

### 2. (Optional) Build an Obsidian vault

```bash
python3 scripts/build_vault.py backup/ "Memo Vault/"
```

Open `Memo Vault/` in Obsidian. You get:

| File / folder | Contents |
|---|---|
| `首页.md` | Dashboard: counts, favourites, recent meetings |
| `会议/` | One note per meeting — summary callout, the app's write-up, linked todos, transcript link |
| `逐字稿/` | Per-meeting verbatim transcripts (speaker + time) |
| `记忆.md` `待办.md` `愿望.md` `决策.md` `每日微光.md` | Memories / todos / wishes / decisions / daily cards |
| `人物/` | A note per person · `附件/` all card images |

> `build_vault.py` **wipes and recreates** its output dir each run. Give it a fresh path.

## File format (`MEMOAIR1`)

Reverse-engineered from the app's native Swift `BackupCryptoNative`
(`CCKeyDerivationPBKDF` + CryptoKit `AES.GCM`):

```
[0:8]   magic  "MEMOAIR1"
[8]     version (1 | 2)
[9:25]  salt       (16 bytes)
[25:37] fileNonce  (12 bytes; first 8 used)
repeated chunks until EOF:
  [4]  big-endian length prefix   (bit 0x40000000 = final-chunk flag)
  [L]  ciphertext                 (L = prefix & 0xBFFFFFFF)
  [16] AES-GCM tag
```

- **KDF:** PBKDF2-HMAC-SHA256(password, salt, **150000** iterations, 32-byte key)
- **Cipher:** AES-256-GCM, no AAD, 16-byte tag
- **Nonce per chunk:** `fileNonce[0:8] || uint32_be(chunk_index)`

## Using it as a Claude skill

Drop the whole folder into your Claude skills directory (e.g.
`~/.claude/skills/memoair-decrypt/`). Claude will trigger it when you mention a `.memo`
backup, 极米记得, or exporting your memos to Markdown.

## Safety & privacy

- The backup password is **your** secret. These scripts only ever read it from the
  `MEMO_PW` environment variable; nothing is logged, printed, or sent anywhere.
- Decrypted content is personal data. It stays on your machine — nothing talks to the
  network.
- Interoperability / personal-data-portability tool for backups **you created**. Don't
  use it on data that isn't yours.

## License

MIT — see [LICENSE](LICENSE).

---

## 中文说明

**极米记得 / Memo AI**（`com.memomind.ai.mnemosyne`）的 `.memo` 加密备份解密工具，
全程本地运行，并可把解密后的数据整理成可直接用 **Obsidian** 打开的 Markdown 知识库。

> ⚠️ 需要你自己在 App 里导出备份时设置的**备份密码**。本工具不破解密码，
> AES-256-GCM 也无法暴力破解。

### 安装
```bash
pip install cryptography        # 唯一依赖，Python 3.9+
```

### 1. 解密
```bash
# 先验证密码是否正确（很快）
MEMO_PW='你的备份密码' python3 scripts/memo_decrypt.py 备份.memo verify

# 完整解密 -> 得到一个 zip
MEMO_PW='你的备份密码' python3 scripts/memo_decrypt.py 备份.memo full out.zip
unzip -o out.zip -d backup/
```
解压后 `backup/` 里就是 `manifest.json`、`db/*.jsonl`（全部数据）、`prefs/`、
`files/card_images/`。密码放在环境变量 `MEMO_PW`，不会进命令历史；密码错误时
GCM 校验失败会直接报错，不会输出乱码。

### 2.（可选）生成 Obsidian 知识库
```bash
python3 scripts/build_vault.py backup/ "极米记得 Obsidian库/"
```
用 Obsidian 打开输出目录即可，包含：首页仪表盘、每场会议纪要（要点 + 正文 +
关联待办 + 逐字稿链接）、逐字稿、记忆、待办、愿望、决策、每日微光、人物、附件图片。

> `build_vault.py` 每次运行会**清空并重建**输出目录，请指向一个全新的路径。

### 文件格式
见上方英文 “File format” 一节：magic `MEMOAIR1`，PBKDF2-HMAC-SHA256（15 万次迭代）
派生 AES-256-GCM 密钥，分块加密，每块 nonce = `fileNonce[0:8] + 大端块序号`。

### 作为 Claude 技能使用
把整个文件夹放进 `~/.claude/skills/memoair-decrypt/`，当你提到 `.memo` 备份、
极米记得、或想把 memo 导出成 Markdown 时，Claude 会自动调用。

### 隐私
密码是你的秘密，脚本只从 `MEMO_PW` 读取，不记录、不打印、不上传；解密内容全部留在
本地，不联网。请只对**你自己创建的备份**使用。
