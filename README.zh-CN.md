<div align="center">

# 🔓 memoair-decrypt

**本地解密 极米记得 / Memo AI（`MEMOAIR1`）加密备份，并整理成 Obsidian 知识库。**

[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-blue.svg)](https://www.python.org/)
[![Claude Skill](https://img.shields.io/badge/Claude-Skill-8A2BE2.svg)](SKILL.md)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](https://github.com/Tuosang/memoair-decrypt/pulls)
[![Stars](https://img.shields.io/github/stars/Tuosang/memoair-decrypt?style=social)](https://github.com/Tuosang/memoair-decrypt/stargazers)

[English](README.md) · **简体中文**

<br>

<img src="assets/diagram.png" alt="memoair-decrypt 工作原理：密码 → PBKDF2 → AES-256-GCM → .memo，以及 .memo → 解密 → db/*.jsonl → Obsidian 知识库" width="900">

</div>

---

极米记得只能把 `.memo` 备份**恢复**回 App 里。本工具在**你自己的电脑上**完整解密备份，
把你的数据——会议、逐字稿、记忆、待办、愿望——变成你自己掌握的纯文件，还能可选地生成
一个互相链接的 **Obsidian** 知识库。

以 [Claude](https://claude.com/claude-code) **Skill** 形式打包，但脚本本身是纯 Python，
可独立运行。

> [!IMPORTANT]
> 需要你**自己的备份密码**——也就是在 App 里导出备份时设置的那个。
> 本工具不破解密码，AES-256-GCM 无法暴力破解。

**用大白话讲它是怎么加密的：** 导出时，App 把你的密码用 PBKDF2 **拉伸 15 万次**得到一把
256 位密钥，再用 **AES-256-GCM** 分块加密你的数据——和 HTTPS 用的是同一套带认证的加密。
每个分块都带防篡改标签，所以密码错误会直接失败，不会泄露任何内容。有了密码，整个过程是
可逆的——这正是本工具做的事。字节级格式见 [原理](#原理)。

## 目录

- [新手从这里开始](#新手从这里开始)
- [功能特性](#功能特性)
- [安装](#安装)
- [快速开始](#快速开始)
- [使用](#使用)
- [输出内容](#输出内容)
- [原理](#原理)
- [数据结构](#数据结构)
- [作为 Claude Skill 使用](#作为-claude-skill-使用)
- [安全与隐私](#安全与隐私)
- [贡献](#贡献)
- [许可协议](#许可协议)

## 新手从这里开始

第一次用、手里有个 `.memo` 文件?三步,全程本地。

**1 · 把备份弄到电脑上。**
在极米记得 App 里导出一个备份。App 会让你**设置一个密码**——记住它,下面要用。然后把生成的
`MemoBackup-*.memo` 文件弄到电脑上(iCloud 云盘、隔空投送、数据线,怎么方便怎么来)。

**2 · 解密。**
在本文件夹里打开终端,运行:

```bash
pip install cryptography        # 只需一次

MEMO_PW='你刚设置的密码' python3 scripts/memo_decrypt.py /path/to/备份.memo full out.zip
unzip -o out.zip -d backup/
```

你的原始数据现在就在 `backup/db/*.jsonl`(外加图片和偏好设置)。搞定——数据重新归你自己。

**3 ·(可选)整理成好看的笔记。**

```bash
python3 scripts/build_vault.py backup/ "极米记得知识库/"
```

用 [Obsidian](https://obsidian.md) 打开 `极米记得知识库/` 文件夹,就能以互相链接的 Markdown
浏览你的会议、逐字稿、记忆和待办。

> [!TIP]
> 不确定密码对不对?先跑快速校验,它只解密一个分块:
> `MEMO_PW='...' python3 scripts/memo_decrypt.py 备份.memo verify`

## 功能特性

- 🔐 **自校验解密**——AES-256-GCM 标签认证，密码错误会直接报错，不会输出乱码。
- 📦 **完整导出**——还原整个备份目录（`db/*.jsonl`、偏好设置、卡片图片）。
- 📝 **Obsidian 知识库生成**——会议、逐字稿、记忆、待办、愿望、决策、每日微光、人物，
  全部互相链接。
- 🧩 **即插即用的 Claude Skill**——提到 `.memo` 备份时自动触发。
- 🔒 **100% 本地**——不联网，密码只从环境变量读取，不记录任何内容。
- 📖 **格式公开**——逆向得到的 `MEMOAIR1` 格式规范就写在本文档里。

## 安装

```bash
pip install cryptography        # 唯一依赖（Python 3.9+）
```

## 快速开始

```bash
MEMO_PW='你的备份密码' python3 scripts/memo_decrypt.py 备份.memo full out.zip
unzip -o out.zip -d backup/
python3 scripts/build_vault.py backup/ "极米记得知识库/"
# 用 Obsidian 打开 “极米记得知识库/”
```

## 使用

### 1 · 解密

```bash
# 先验证密码是否正确（很快，只解密第一个分块）
MEMO_PW='你的备份密码' python3 scripts/memo_decrypt.py 备份.memo verify

# 完整解密 → 得到一个 .zip
MEMO_PW='你的备份密码' python3 scripts/memo_decrypt.py 备份.memo full out.zip
unzip -o out.zip -d backup/
```

密码从环境变量 `MEMO_PW` 读取，不会进入命令历史或 `argv`。`verify` 会打印
`(版本, salt 长度, 分块数, 前 16 字节)`；密码错误时直接抛错。

### 2 · 生成 Obsidian 知识库（可选）

```bash
python3 scripts/build_vault.py backup/ "极米记得知识库/"
```

> [!WARNING]
> `build_vault.py` 每次运行都会**清空并重建**输出目录。请指向一个全新路径，
> 不要指向你在意的已有知识库。

## 输出内容

| 文件 / 目录 | 内容 |
| --- | --- |
| `首页.md` | 仪表盘——统计、收藏、最近会议 |
| `会议/` | 每场会议一篇：要点 callout、App 正文、关联待办、逐字稿链接 |
| `逐字稿/` | 每场会议的逐字稿（说话人 + 时间戳） |
| `记忆.md` | 记忆，按类型和重要度分组 |
| `待办.md` · `愿望.md` · `决策.md` | 待办 · 愿望 · 决策 |
| `每日微光.md` | 每日微光卡片 |
| `人物/` | 每人一篇 · `附件/` 存放所有卡片图片 |

## 原理

通过反汇编 App 原生 Swift 类 `BackupCryptoNative`（`CCKeyDerivationPBKDF` +
CryptoKit `AES.GCM`）还原得到。一个 `.memo` 文件的结构：

```text
┌─────────┬──────────────────────────────────────────────┐
│ [0:8]   │ 魔数  "MEMOAIR1"                              │
│ [8]     │ 版本字节 (1 | 2)                              │
│ [9:25]  │ salt            (16 字节)                     │
│ [25:37] │ fileNonce       (12 字节；只用前 8 字节)      │
├─────────┼──────────────────────────────────────────────┤
│  重复分块直到文件末尾：                                 │
│   [4]   │ 大端长度前缀                                  │
│         │   bit 0x40000000 = 末块标志                   │
│   [L]   │ 密文   (L = 前缀 & 0xBFFFFFFF)                │
│   [16]  │ AES-GCM 标签                                  │
└─────────┴──────────────────────────────────────────────┘
```

| 环节 | 方案 |
| --- | --- |
| 密钥派生 | PBKDF2-HMAC-SHA256(密码, salt, **150000** 次迭代, 32 字节密钥) |
| 加密 | AES-256-GCM，**无 AAD**，16 字节标签 |
| 每块 nonce | `fileNonce[0:8] ‖ uint32_be(块序号)` |

由于 GCM 对每个分块都做认证，解密成功即等于密码正确。

## 数据结构

<details>
<summary><code>db/*.jsonl</code> 字段速查</summary>

| 表 | 主要字段 |
| --- | --- |
| `meetings` | `id, title, markdown, visualJson{keyPoints,topics}, topicCategories, favorite, worthNote, eventStartEpochMs, sourceStartMs/sourceEndMs` |
| `transcripts` | `segmentId, text, recordedAtEpochMs, speakerRole`（self/me/other） |
| `memories` | `kind (fact/event/goal/belief/preference/manual), text, importance, pinned, createdAtEpochMs, supersededBy` |
| `todos` | `title, done, dueAtEpochMs, sourceQuote, sourceMeetingId, dismissed` |
| `wishes` | `title, emoji, sourceQuote, done` |
| `choices` | `summary, narrative, optionA/B, dimensionsJson` |
| `timeline_cards` | `type, title, body, payloadJson` |
| `people` | `name, role, aliases, note, mentionCount` |
| `chat_topics` | `title, messageCount, startedAtMs, lastActiveMs` |

</details>

## 作为 Claude Skill 使用

把整个文件夹放进 Claude 的技能目录：

```bash
git clone https://github.com/Tuosang/memoair-decrypt.git ~/.claude/skills/memoair-decrypt
```

当你提到 `.memo` 备份、极米记得、或想把 memo 导出成 Markdown 时，Claude 会自动调用——
详见 [`SKILL.md`](SKILL.md)。

## 安全与隐私

- 🔑 备份密码是**你的**。脚本只从 `MEMO_PW` 读取，绝不打印、记录或写入任何地方。
- 📴 全程离线，无遥测、无网络请求。
- 🙈 `.gitignore` 已排除 `*.memo`、`*.zip` 和所有解密产物，避免误把数据提交上去。
- ⚖️ 这是一个个人**数据可携带性**工具，仅用于**你自己创建的**备份。

## 贡献

欢迎 Issue 和 PR。上面的 `MEMOAIR1` 格式规范足以让你把解密器移植到其他语言，
或为知识库生成器扩展更多数据表。

## 许可协议

[MIT](LICENSE) © Kevin Yan
