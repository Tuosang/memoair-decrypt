<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/hero-dark.png">
  <img src="assets/hero-light.png" alt="memoair-decrypt：把极米记得的备份拿回自己手里——Backup.memo → memo_decrypt.py → Obsidian 知识库" width="100%">
</picture>

[![test](https://github.com/Tuosang/memoair-decrypt/actions/workflows/test.yml/badge.svg)](https://github.com/Tuosang/memoair-decrypt/actions/workflows/test.yml)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Claude Skill](https://img.shields.io/badge/Claude-Skill-8A2BE2)](SKILL.md)
[![完全离线](https://img.shields.io/badge/完全离线-100%25-1a7f37)](#安全与隐私)

[English](README.md) · **简体中文**

</div>

**memoair-decrypt** 能解密 **极米记得** 导出的加密备份（`.memo`），把里面的会议纪要、
逐字稿、记忆、待办、对话全部还原成你能直接打开的文件，还可以一键生成互相链接的
**Obsidian** 知识库。

App 只能把备份**恢复回 App 里**；这个工具让你在自己电脑上拿到一份真正属于你的副本。

> [!IMPORTANT]
> 需要你**自己的备份密码**——也就是在 App 里导出备份时设置的那个。
> 本工具不是密码破解器，这套加密也无法暴力破解。

## 目录

- [30 秒体验](#30-秒体验)
- [解密你自己的备份](#解密你自己的备份)
- [你会得到什么](#你会得到什么)
- [加密原理](#加密原理)
- [备份里有什么、没有什么](#备份里有什么没有什么)
- [命令参考](#命令参考)
- [作为 Claude Skill 使用](#作为-claude-skill-使用)
- [常见问题](#常见问题)
- [安全与隐私](#安全与隐私)
- [开发](#开发)

## 30 秒体验

仓库自带一份**全虚构数据**的示例备份（密码 `memoair-demo`），不用动你自己的数据就能先看完整流程：

```bash
git clone https://github.com/Tuosang/memoair-decrypt.git
cd memoair-decrypt
pip install -r requirements.txt

MEMO_PW=memoair-demo python3 scripts/memo_decrypt.py examples/Sample.memo
python3 scripts/build_vault.py Sample "Memo Vault"
```

<img src="assets/terminal.png" alt="终端：memo_decrypt.py 解密示例备份并按 manifest 校验 11 个文件；build_vault.py 生成知识库" width="100%">

## 解密你自己的备份

**第 1 步：从 App 导出备份。** 在极米记得里创建一个备份，按提示设置密码——记下来。
把生成的 `MemoBackup-….memo` 文件弄到电脑上（iCloud 云盘、隔空投送、数据线都行）。

**第 2 步：解密。** 运行后会提示输入密码（输入时不显示）：

```bash
python3 scripts/memo_decrypt.py ~/Downloads/MemoBackup-20261201-093000.memo
```

会在当前目录生成一个文件夹，**每个文件都会和 App 自己写进备份的 sha256 校验和逐一比对**。
原始数据在 `db/*.jsonl` 里。

**第 3 步：整理成笔记**（可选）：

```bash
python3 scripts/build_vault.py MemoBackup-20261201-093000 "Memo Vault"
```

用 [Obsidian](https://obsidian.md) 打开 `Memo Vault` 文件夹（“打开文件夹作为仓库”）即可。

<img src="assets/before-after.png" alt="之前：加密 .memo 文件的十六进制乱码；之后：一篇带要点、结论和关联待办的会议笔记" width="100%">

> [!TIP]
> 不确定密码记没记对？`--check` 一秒内就能验证，不写任何文件：
> `python3 scripts/memo_decrypt.py 备份.memo --check`

## 你会得到什么

| 知识库里 | 内容 |
| --- | --- |
| `首页.md` | 仪表盘：各类数量、收藏的会议、最近 25 场会议 |
| `会议/` | 每场会议一篇：日期、起止时间、地点、标签、要点 callout、App 生成的纪要正文、关联待办 |
| `逐字稿/` | 每场会议的逐字稿，带说话人和时间戳，与会议笔记双向链接 |
| `记忆.md` | App“记住”的关于你的一切，按类型和重要度分组 |
| `待办.md` · `愿望.md` · `决策.md` | 待办（附出处原话）· 愿望 · 纠结过的决策 |
| `对话.md` | 你和「记得」的对话，以及它主动发给你的消息 |
| `每日微光.md` · `人物/` · `附件/` | 每日卡片 · 每人一篇 · 全部卡片图片 |

重复运行 `build_vault.py` 会重新生成它自己建的库；其他文件夹一律拒绝覆盖。

## 加密原理

**用大白话讲：** 导出时，App 用 PBKDF2 把你的密码**反复“拉伸” 15 万次**，得到一把 256 位密钥，
再按每块 4 MiB 用 **AES-256-GCM** 加密整个备份——和 HTTPS 用的是同一类带认证的加密。
有密码，每一步都可逆；没有密码，没有捷径。

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/format-dark.png">
  <img src="assets/format-light.png" alt="MEMOAIR1 结构：37 字节文件头（魔数、版本、salt、fileNonce），之后是由长度、密文、标签组成的分块；密钥 = PBKDF2-HMAC-SHA256 ×150000；nonce = fileNonce[0:8] ‖ 块序号" width="100%">
</picture>

| | |
| --- | --- |
| 文件头 | `MEMOAIR1` · 版本字节（`02`）· 16 字节 salt · 12 字节 fileNonce，共 37 字节 |
| 分块 | 4 字节大端长度 · 密文 · 16 字节 GCM 标签；长度的 `0x40000000` 位标记最后一块 |
| 密钥 | `PBKDF2-HMAC-SHA256(密码, salt, 150000, 32)` |
| 加密 | AES-256-GCM，无附加数据（AAD） |
| Nonce | `fileNonce[0:8] ‖ uint32_be(块序号)` |
| 明文 | 一个 ZIP：`manifest.json`、`db/*.jsonl`、`prefs/*.json`、`files/…` |

这套设计挺讲究：密码错了第一块就会失败；块序号写进了 nonce，调换顺序会被识破；
只有最后一块带结束标志，文件被截断也能发现。

<details>
<summary><b>格式是怎么搞清楚的</b></summary>

<br>

这个格式没有任何公开文档，是从 App 本身还原出来的。备份逻辑写在 iOS 二进制里一个原生
Swift 类 `BackupCryptoNative` 中。反汇编后能看到它调用 CommonCrypto 的
`CCKeyDerivationPBKDF`（常量 `0x249f0` = 15 万次迭代）和 CryptoKit 的 `AES.GCM`，以及分块循环——
包括每次用 `and …, #0xbfffffff` 把末块标志从长度里去掉的那条指令。

有两个独立证据互相印证：每个备份自带的 `manifest.json` 里有一段 `crypto` 描述，写着
`MEMOAIR1 v2 · PBKDF2-HMAC-SHA256 · 150000 · AES-256-GCM`；解密出的每个文件也都和
manifest 里的 sha256 逐字节吻合。整个过程没有靠猜——GCM 认证决定了解密要么完全正确，要么直接被拒。

</details>

## 备份里有什么、没有什么

App 导出时**主动排除了**敏感信息：manifest 的排除清单里有登录令牌、你自己的 API Key、
自动备份口令、声纹，以及**原始录音片段**。所以 `.memo` 里是你的文字数据（会议、逐字稿、
记忆、待办、对话、卡片、人物）和卡片图片，**没有录音音频**——本工具也只能还原文件里有的东西。

## 命令参考

<details>
<summary><code>scripts/memo_decrypt.py</code></summary>

```text
python3 scripts/memo_decrypt.py 备份.memo [-x 目录 | -o ZIP | --check] [--force]

  （默认）       解密并解压到 ./<备份名>/，然后逐个校验文件
  -x, --extract  解压到指定目录
  -o, --output   只输出解密后的 .zip，不解压
  --check        只验证密码（只读第一块）
  -f, --force    允许写入非空目录 / 覆盖已有 zip

密码：优先读环境变量 MEMO_PW，否则在终端里隐藏输入。
退出码：0 成功 · 1 文件损坏或无效 · 2 密码错误
```

</details>

<details>
<summary><code>scripts/build_vault.py</code></summary>

```text
python3 scripts/build_vault.py 备份目录 知识库目录 [--tz 时区] [--force]

  备份目录   memo_decrypt.py 解压出的文件夹（也可以是解密后的 .zip）
  知识库目录 输出位置；本工具建的会重新生成，别的非空目录会拒绝
  --tz       日期使用的时区（默认 Asia/Shanghai）
  --force    强制替换不是本工具创建的非空目录
```

</details>

<details>
<summary><code>db/*.jsonl</code> 字段速查</summary>

| 表 | 主要字段 |
| --- | --- |
| `meetings` | `id, title, markdown, visualJson{keyPoints}, topicCategories, favorite, worthNote, eventStartEpochMs, eventEndEpochMs, locationLabel, sourceStartMs/sourceEndMs` |
| `transcripts` | `segmentId, text, recordedAtEpochMs, speakerRole`（`self`/`me`/`other`） |
| `memories` | `kind（fact/event/goal/belief/preference/manual）, text, importance, pinned, supersededBy` |
| `todos` | `title, done, dueAtEpochMs, sourceQuote, sourceMeetingId, dismissed` |
| `chat_messages` · `chat_topics` | `kind（user/assistant/proactive）, text, topicId` · `title, messageCount` |
| `wishes` · `choices` | `title, emoji, sourceQuote, done` · `summary, narrative, optionA/B, dimensionsJson` |
| `timeline_cards` · `people` | `type, title, body, payloadJson` · `name, role, aliases, note, mentionCount` |

时间戳均为 Unix 毫秒。

</details>

## 作为 Claude Skill 使用

```bash
git clone https://github.com/Tuosang/memoair-decrypt.git ~/.claude/skills/memoair-decrypt
```

之后直接跟 Claude 说“帮我解密极米记得的备份，整理成 Obsidian 知识库”就行。
Skill（[`SKILL.md`](SKILL.md)）会向你要密码，然后跑完两步。

## 常见问题

<details>
<summary><b>备份密码忘了，能找回吗？</b></summary>
<br>
不能。没有后门，15 万次 PBKDF2 让猜密码不现实。请在 App 里用记得住的密码重新导出一份。
</details>

<details>
<summary><b>Windows / Linux 能用吗？</b></summary>
<br>
能。纯 Python 3.9+，CI 在 macOS、Linux、Windows 上都有测试。Windows 上不用写
<code>MEMO_PW=…</code>，直接按提示输入密码即可。
</details>

<details>
<summary><b>整理好的知识库能导回 App 吗？</b></summary>
<br>
不能，这是单向导出。恢复数据请保留原始 <code>.memo</code> 文件。
</details>

<details>
<summary><b>提示“wrong password”，但我确定密码没错。</b></summary>
<br>
检查是否多了空格、输入法/键盘布局是否不同。如果备份来自更新的 App 版本（版本字节不是
<code>02</code>），欢迎提 issue。
</details>

## 安全与隐私

- 🔑 密码只从 `MEMO_PW` 或隐藏输入读取，绝不打印、记录或保存。
- 📴 完全不联网，不上传任何东西，没有遥测。
- 🧱 解压时防路径穿越和 zip 炸弹；解密临时文件只放在目标位置旁边，不进公共临时目录。
- 🙈 `.gitignore` 拦住 `*.memo`、解密目录和知识库，避免误提交。
- ⚖️ 这是用于**你自己创建的备份**的数据可携带工具，与极米（XGIMI）及 memomind.ai 无关联，
  提及名称仅为说明兼容性。

## 开发

```bash
python3 -m unittest discover -s tests -v   # 14 个测试：格式边界情况 + 端到端
python3 examples/build_sample.py           # 重新生成示例备份（结果可复现）
bash assets/src/render.sh                  # 重新渲染 README 配图（需要 Chrome）
```

`tests/memoair_writer.py` 能按同样格式写出 MEMOAIR1 文件，所以往返测试覆盖了精确的分块、
nonce 和末块标志。欢迎 Issue 和 PR——想移植到其他语言，上面那张表就够了。

## 许可协议

[MIT](LICENSE) © Kevin Yan
