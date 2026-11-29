#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Turn a decrypted 极米记得 backup (db/*.jsonl) into an Obsidian vault of Markdown notes."""
import json, os, re, sys, shutil, collections
from datetime import datetime
try:
    from zoneinfo import ZoneInfo
    TZ = ZoneInfo("Asia/Shanghai")
except Exception:
    TZ = None

SRC = sys.argv[1]          # .../MemoBackup-xxx  (extracted root)
OUT = sys.argv[2]          # output vault dir
DB = os.path.join(SRC, "db")

def rows(name):
    p = os.path.join(DB, name + ".jsonl")
    if not os.path.exists(p): return
    with open(p, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                try: yield json.loads(line)
                except Exception: pass

def ms2dt(ms):
    if not ms: return None
    try:
        return datetime.fromtimestamp(ms/1000, TZ) if TZ else datetime.fromtimestamp(ms/1000)
    except Exception: return None

def fdate(ms, fmt="%Y-%m-%d %H:%M"):
    d = ms2dt(ms); return d.strftime(fmt) if d else ""

def sanitize(s, maxlen=70):
    s = (s or "").replace("\n", " ").strip()
    s = re.sub(r'[\\/:*?"<>|#\[\]^]', " ", s)
    s = re.sub(r"\s+", " ", s).strip(" .")
    return (s[:maxlen].strip() or "无标题")

def oneline(s):
    return re.sub(r"\s*\n+\s*", " / ", (s or "").strip())

def jparse(v, default=None):
    if v is None: return default
    if isinstance(v, (list, dict)): return v
    try: return json.loads(v)
    except Exception: return default

def ensure(d): os.makedirs(d, exist_ok=True); return d

CAT = {"work":"工作","life":"生活","inspiration":"灵感","learning":"学习"}
KIND = {"fact":"事实","event":"事件","goal":"目标","belief":"信念","preference":"偏好","manual":"手动"}

if os.path.exists(OUT): shutil.rmtree(OUT)
ensure(OUT)
dir_meet = ensure(os.path.join(OUT, "会议"))
dir_tr = ensure(os.path.join(OUT, "逐字稿"))
dir_ppl = ensure(os.path.join(OUT, "人物"))
dir_att = ensure(os.path.join(OUT, "附件"))

# ---------- load transcripts, index by time ----------
tr_all = []
for t in rows("transcripts"):
    if t.get("llmExcluded"): pass
    tr_all.append(t)
tr_all.sort(key=lambda x: x.get("recordedAtEpochMs") or 0)
tr_ms = [x.get("recordedAtEpochMs") or 0 for x in tr_all]
import bisect
def transcripts_in(a, b):
    if not a or not b: return []
    lo = bisect.bisect_left(tr_ms, a); hi = bisect.bisect_right(tr_ms, b)
    return tr_all[lo:hi]
def spk(t):
    r = (t.get("speakerRole") or "").lower()
    if r in ("self","me"): return "我"
    if r == "other": return "他人"
    return "·"

# ---------- todos / wishes grouped by meeting ----------
todos = list(rows("todos"))
wishes = list(rows("wishes"))
todo_by_meet = collections.defaultdict(list)
for td in todos:
    if td.get("sourceMeetingId"): todo_by_meet[td["sourceMeetingId"]].append(td)

people = list(rows("people"))
pname = {p["id"]: p["name"] for p in people}

# ---------- meetings ----------
meetings = list(rows("meetings"))
meetings.sort(key=lambda m: m.get("eventStartEpochMs") or m.get("createdAtEpochMs") or 0)
meet_index = []
for m in meetings:
    start = m.get("eventStartEpochMs") or m.get("sourceStartMs") or m.get("createdAtEpochMs")
    cats = jparse(m.get("topicCategories"), []) or []
    tags = ["会议"] + [CAT.get(c, c) for c in cats]
    title = m.get("title") or "无标题会议"
    fav = bool(m.get("favorite")); worth = bool(m.get("worthNote"))
    fname = f"{fdate(start,'%Y-%m-%d %H%M')} {sanitize(title)}"
    mdpath = os.path.join(dir_meet, fname + ".md")
    # transcripts
    trs = transcripts_in(m.get("sourceStartMs"), m.get("sourceEndMs"))
    tr_link = ""
    if trs:
        trname = fname
        with open(os.path.join(dir_tr, trname + ".md"), "w", encoding="utf-8") as tf:
            tf.write(f"---\ntags: [逐字稿]\n会议: \"[[{fname}]]\"\n---\n\n")
            tf.write(f"# 逐字稿 · {title}\n\n> [[{fname}|← 返回会议纪要]] · 共 {len(trs)} 句\n\n")
            last = None
            for t in trs:
                txt = (t.get("text") or "").strip()
                if not txt: continue
                hm = fdate(t.get("recordedAtEpochMs"), "%H:%M")
                s = spk(t)
                tf.write(f"**[{hm}] {s}：** {txt}\n\n")
        tr_link = f"\n## 逐字稿\n> [[{trname}|▶ 打开完整逐字稿（{len(trs)} 句）]]\n"
    # body
    kp = (jparse(m.get("visualJson"), {}) or {}).get("keyPoints") or []
    out = []
    out.append("---")
    out.append(f"date: {fdate(start,'%Y-%m-%d')}")
    out.append(f"time: \"{fdate(start,'%H:%M')}\"")
    out.append(f"tags: [{', '.join(tags)}]")
    if fav: out.append("favorite: true")
    out.append(f"记得ID: {m.get('id')}")
    out.append("---\n")
    out.append(f"# {title}\n")
    badge = []
    if fav: badge.append("⭐ 收藏")
    if worth: badge.append("📌 值得记")
    if badge: out.append(" ".join(badge) + "\n")
    if kp:
        out.append("> [!summary] 要点")
        for k in kp: out.append(f"> - {k}")
        out.append("")
    body = (m.get("markdown") or "").strip()
    # drop a leading duplicated "## title" line
    body = re.sub(r"^#{1,6}\s*" + re.escape(title) + r"\s*\n", "", body)
    out.append(body + "\n")
    # related todos
    rts = todo_by_meet.get(m.get("id"), [])
    if rts:
        out.append("## 关联待办")
        for td in rts:
            box = "x" if td.get("done") else " "
            due = fdate(td.get("dueAtEpochMs")); due = f" (截止 {due})" if due else ""
            out.append(f"- [{box}] {td.get('title','')}{due}")
        out.append("")
    if tr_link: out.append(tr_link)
    with open(mdpath, "w", encoding="utf-8") as f:
        f.write("\n".join(out))
    meet_index.append((start, fname, title, fav, cats))

# ---------- memories ----------
mems = list(rows("memories"))
by_kind = collections.defaultdict(list)
for mm in mems:
    if mm.get("supersededBy"): continue
    by_kind[mm.get("kind","其他")].append(mm)
with open(os.path.join(OUT, "记忆.md"), "w", encoding="utf-8") as f:
    f.write("---\ntags: [记忆]\n---\n\n# 记忆\n\n")
    f.write(f"> 共 {sum(len(v) for v in by_kind.values())} 条\n\n")
    for k in ["fact","belief","goal","preference","event","manual"]:
        items = by_kind.get(k)
        if not items: continue
        f.write(f"## {KIND.get(k,k)}（{len(items)}）\n\n")
        items.sort(key=lambda x:(-(x.get('importance') or 0), x.get('createdAtEpochMs') or 0))
        for mm in items:
            star = "⭐" if mm.get("pinned") else ""
            imp = "●"*(mm.get("importance") or 0)
            d = fdate(mm.get("createdAtEpochMs"),"%Y-%m-%d")
            f.write(f"- {star}{mm.get('text','').strip()}  <small>`{imp}` {d}</small>\n")
        f.write("\n")

# ---------- todos ----------
with open(os.path.join(OUT, "待办.md"), "w", encoding="utf-8") as f:
    f.write("---\ntags: [待办]\n---\n\n# 待办\n\n")
    opents = [t for t in todos if not t.get("done") and not t.get("dismissed")]
    donets = [t for t in todos if t.get("done")]
    opents.sort(key=lambda x:(x.get("dueAtEpochMs") or 9e18, x.get("createdAtEpochMs") or 0))
    f.write(f"## 未完成（{len(opents)}）\n\n")
    for t in opents:
        due = fdate(t.get("dueAtEpochMs")); due=f" 📅 {due}" if due else ""
        f.write(f"- [ ] {t.get('title','')}{due}\n")
        q = oneline(t.get("sourceQuote"))
        if q: f.write(f"\t> {q}\n")
    f.write(f"\n## 已完成（{len(donets)}）\n\n")
    for t in sorted(donets, key=lambda x:-(x.get("doneAtEpochMs") or 0)):
        f.write(f"- [x] {t.get('title','')}\n")

# ---------- wishes ----------
with open(os.path.join(OUT, "愿望.md"), "w", encoding="utf-8") as f:
    f.write("---\ntags: [愿望]\n---\n\n# 愿望清单\n\n")
    for w in sorted(wishes, key=lambda x:-(x.get("createdAtEpochMs") or 0)):
        box="x" if w.get("done") else " "
        f.write(f"- [{box}] {w.get('emoji','')} **{w.get('title','')}**\n")
        q=oneline(w.get("sourceQuote"))
        if q: f.write(f"\t> {q}\n")

# ---------- choices ----------
choices = list(rows("choices"))
if choices:
    with open(os.path.join(OUT, "决策.md"), "w", encoding="utf-8") as f:
        f.write("---\ntags: [决策]\n---\n\n# 决策 / 纠结\n\n")
        for c in sorted(choices, key=lambda x:-(x.get("createdAtEpochMs") or 0)):
            if c.get("hidden"): continue
            f.write(f"## {c.get('summary','')}\n\n")
            d=fdate(c.get("createdAtEpochMs"),"%Y-%m-%d")
            if d: f.write(f"*{d}*\n\n")
            if c.get("narrative"): f.write(c["narrative"].strip()+"\n\n")
            f.write(f"- **A：** {c.get('optionA','')}\n- **B：** {c.get('optionB','')}\n\n")
            dims = jparse(c.get("dimensionsJson"), []) or []
            if dims:
                f.write("考量维度：\n")
                for dm in dims: f.write(f"> - {dm}\n")
                f.write("\n")

# ---------- timeline cards (每日微光) ----------
cards = list(rows("timeline_cards"))
imgdir = os.path.join(SRC, "files", "card_images")
copied_imgs = set()
with open(os.path.join(OUT, "每日微光.md"), "w", encoding="utf-8") as f:
    f.write("---\ntags: [卡片]\n---\n\n# 每日微光\n\n")
    byday = collections.defaultdict(list)
    for c in cards: byday[fdate(c.get("createdAtEpochMs"),"%Y-%m-%d")].append(c)
    for day in sorted(byday, reverse=True):
        if not day: continue
        f.write(f"## {day}\n\n")
        for c in byday[day]:
            f.write(f"### {c.get('title','')}\n\n")
            body=(c.get("body") or "").strip()
            if body: f.write(body+"\n\n")
            pj=jparse(c.get("payloadJson"),{}) or {}
            # try to find an image path reference
            for key in ("imagePath","image","coverImage"):
                v=pj.get(key)
                if isinstance(v,str) and v:
                    base=os.path.basename(v)
                    src=os.path.join(imgdir,base)
                    if os.path.exists(src):
                        shutil.copy(src,os.path.join(dir_att,base)); copied_imgs.add(base)
                        f.write(f"![[{base}]]\n\n")

# copy any remaining card images into 附件 so none are lost
if os.path.isdir(imgdir):
    for fn in os.listdir(imgdir):
        if fn not in copied_imgs:
            shutil.copy(os.path.join(imgdir,fn), os.path.join(dir_att,fn))

# ---------- people ----------
for p in people:
    nm = sanitize(p.get("name","人物"))
    with open(os.path.join(dir_ppl, nm+".md"),"w",encoding="utf-8") as f:
        f.write(f"---\ntags: [人物]\n---\n\n# {p.get('name','')}\n\n")
        if p.get("role"): f.write(f"- 角色：{p['role']}\n")
        if p.get("aliases"): f.write(f"- 别名：{p['aliases']}\n")
        f.write(f"- 提及次数：{p.get('mentionCount',0)}\n")
        fs=fdate(p.get("firstSeenEpochMs"),"%Y-%m-%d"); ls=fdate(p.get("lastSeenEpochMs"),"%Y-%m-%d")
        if fs: f.write(f"- 首次：{fs}　最近：{ls}\n")
        if p.get("note"): f.write(f"\n{p['note']}\n")

# ---------- chat topics ----------
topics=list(rows("chat_topics"))
if topics:
    with open(os.path.join(OUT,"对话主题.md"),"w",encoding="utf-8") as f:
        f.write("---\ntags: [对话]\n---\n\n# 与「记得」的对话主题\n\n")
        for t in sorted(topics,key=lambda x:-(x.get("lastActiveMs") or 0)):
            f.write(f"- **{t.get('title','')}** — {t.get('messageCount',0)} 条，"
                    f"{fdate(t.get('startedAtMs'),'%Y-%m-%d')} ~ {fdate(t.get('lastActiveMs'),'%Y-%m-%d')}\n")

# ---------- dashboard ----------
meet_index.sort(reverse=True)
favs = [mi for mi in meet_index if mi[3]]
with open(os.path.join(OUT, "首页.md"), "w", encoding="utf-8") as f:
    f.write("---\ntags: [首页]\n---\n\n# 📒 极米记得 · 知识库\n\n")
    f.write(f"> 来源备份：`{os.path.basename(SRC)}`　生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M')}\n\n")
    f.write("## 概览\n\n")
    f.write(f"- 🗂 会议纪要：**{len(meetings)}** 篇 → `会议/`\n")
    f.write(f"- 🧠 记忆：**{len(mems)}** 条 → [[记忆]]\n")
    f.write(f"- ✅ 待办：**{len(todos)}** 条 → [[待办]]\n")
    f.write(f"- 🌠 愿望：**{len(wishes)}** 个 → [[愿望]]\n")
    if choices: f.write(f"- 🔀 决策：**{len(choices)}** 条 → [[决策]]\n")
    f.write(f"- ✨ 每日微光：**{len(cards)}** 张 → [[每日微光]]\n")
    f.write(f"- 👤 人物：**{len(people)}** 位 → `人物/`\n")
    f.write(f"- 🎙 逐字稿：**{len(tr_all)}** 句（按会议归档于 `逐字稿/`）\n\n")
    if favs:
        f.write("## ⭐ 收藏的会议\n\n")
        for _,fname,title,_,_ in favs: f.write(f"- [[{fname}|{title}]]\n")
        f.write("\n")
    f.write("## 🕒 最近会议\n\n")
    for _,fname,title,fav,cats in meet_index[:25]:
        tagstr=" ".join(f"#{CAT.get(c,c)}" for c in cats)
        f.write(f"- [[{fname}|{title}]]　{tagstr}\n")

print("meetings:", len(meetings), "transcript-notes written, memories:", len(mems),
      "todos:", len(todos), "wishes:", len(wishes), "cards:", len(cards), "people:", len(people))
