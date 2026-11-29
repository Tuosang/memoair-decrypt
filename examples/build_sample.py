#!/usr/bin/env python3
"""Generate examples/Sample.memo — a demo backup made of entirely fictional data.

    python3 examples/build_sample.py

Password of the generated file: memoair-demo
Salt and nonce are fixed so the output is reproducible (fine for a public demo
file; real backups use random values).
"""
from __future__ import annotations

import hashlib
import io
import json
import sys
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "tests"))
from memoair_writer import encrypt  # noqa: E402

PASSWORD = "memoair-demo"
TZ = timezone(timedelta(hours=8))  # Asia/Shanghai (no DST); avoids needing tzdata on Windows


def ms(day: int, hh: int, mm: int = 0) -> int:
    return int(datetime(2026, 11, day, hh, mm, tzinfo=TZ).timestamp() * 1000)


MEETINGS = [
    dict(id="m1", day=17, h=10, end=(11, 5), title="新品发布节奏对齐", cats=["work"], fav=True, worth=True,
         loc="公司 3F 会议室",
         kp=["发布会定在 12 月 9 日，预热从 11 月底开始", "官网与电商详情页 12 月 2 日前定稿", "小林负责发布会彩排排期"],
         md="## 背景\n\n团队需要在年底前完成新品发布，本次会议对齐各条线的时间节点。\n\n"
            "## 讨论要点\n\n- 预热内容分三波：悬念海报 → 功能短片 → 开箱直播\n"
            "- 电商页面需要提前一周提交审核\n- 发布会场地已锁定，容量 300 人\n\n"
            "## 结论\n\n1. 发布日期 **12 月 9 日** 不再变动\n2. 每周一上午同步进度"),
    dict(id="m2", day=18, h=15, end=(15, 40), title="和阿杰聊职业规划", cats=["life", "learning"], fav=False, worth=True,
         loc=None,
         kp=["阿杰建议先把一个方向做深，再横向扩展", "明年想系统学一下数据分析"],
         md="## 聊了什么\n\n和阿杰聊了接下来两年的方向。他的观点是：**先在一个领域做到别人想到你**，"
            "再考虑横向扩展。\n\n## 我的收获\n\n- 列一张“我真正擅长什么”的清单\n- 每季度复盘一次"),
    dict(id="m3", day=19, h=9, end=(9, 30), title="周会：用户反馈复盘", cats=["work"], fav=False, worth=False,
         loc="线上",
         kp=["本周 NPS 上升 4 分", "续航相关反馈占比最高，需排查"],
         md="## 数据\n\n- NPS：较上周 +4\n- 负面反馈 Top1：续航\n\n## 行动\n\n- 硬件组周五前给出续航排查结论"),
    dict(id="m4", day=20, h=20, end=(20, 25), title="读书会：《原则》第三章", cats=["learning", "inspiration"],
         fav=True, worth=True, loc="家里",
         kp=["“痛苦 + 反思 = 进步”", "把每次犯错都记录成一条原则"],
         md="## 摘录\n\n> 痛苦 + 反思 = 进步\n\n## 想法\n\n可以用「记得」把每次复盘自动沉淀下来，"
            "一个月后回看会很有意思。"),
    dict(id="m5", day=22, h=11, end=(12, 0), title="周末计划：带爸妈去杭州", cats=["life"], fav=False, worth=False,
         loc=None,
         kp=["高铁票提前两周买", "西湖边订一家能看景的餐厅"],
         md="## 安排\n\n- 周六上午出发，下午逛西湖\n- 周日去灵隐寺，傍晚返程\n\n## 待确认\n\n- 爸妈的身份证信息"),
]

TRANSCRIPTS = {
    "m1": [("me", "我们先把发布日期定下来，12 月 9 号大家有没有问题？"),
           ("other", "场地那边确认了，9 号可以，容量三百人。"),
           ("me", "好，那电商详情页最晚 12 月 2 号要定稿，审核需要一周。"),
           ("other", "预热我建议分三波，先悬念海报，再功能短片，最后开箱直播。"),
           ("me", "同意。彩排排期我来负责，周五前发出来。")],
    "m2": [("other", "我觉得你现在最该做的是挑一个方向做深。"),
           ("me", "但我对好几个方向都挺感兴趣的。"),
           ("other", "感兴趣很好，但先让别人一想到某件事就想到你。"),
           ("me", "有道理，我回去列个清单，看看自己真正擅长什么。")],
}


def rows() -> dict[str, list[dict]]:
    meetings, transcripts = [], []
    for m in MEETINGS:
        start, end = ms(m["day"], m["h"]), ms(m["day"], *m["end"])
        meetings.append({
            "id": m["id"], "title": m["title"], "markdown": m["md"], "createdAtEpochMs": end,
            "sourceStartMs": start, "sourceEndMs": end, "eventStartEpochMs": start, "eventEndEpochMs": end,
            "visualJson": json.dumps({"keyPoints": m["kp"], "topics": []}, ensure_ascii=False),
            "favorite": m["fav"], "worthNote": m["worth"], "locationLabel": m["loc"],
            "topicCategories": json.dumps(m["cats"])})
        for i, (role, text) in enumerate(TRANSCRIPTS.get(m["id"], [])):
            transcripts.append({"id": f"{m['id']}-t{i}", "segmentId": f"{m['id']}-s", "text": text,
                                "recordedAtEpochMs": start + i * 45_000, "speakerRole": role})

    memories = [
        ("fact", "小林在一家消费电子公司做产品经理", 3, True, 10),
        ("goal", "明年系统学习数据分析", 3, True, 18),
        ("belief", "痛苦 + 反思 = 进步", 2, False, 20),
        ("preference", "喜欢早上 9 点前处理最需要专注的事", 2, False, 14),
        ("event", "12 月 9 日新品发布会", 3, False, 17),
        ("fact", "阿杰是小林的大学室友，现在做咨询", 1, False, 18),
    ]
    todos = [
        ("发出发布会彩排排期", ms(21, 18), False, "彩排排期我来负责，周五前发出来。", "m1"),
        ("电商详情页提交审核", ms(25, 12), False, "电商详情页最晚 12 月 2 号要定稿。", "m1"),
        ("列一张「我真正擅长什么」清单", None, False, "我回去列个清单，看看自己真正擅长什么。", "m2"),
        ("买去杭州的高铁票", ms(23, 20), True, "高铁票提前两周买", "m5"),
        ("跟进续航排查结论", ms(21, 17), True, None, "m3"),
    ]
    chat_topics = [{"id": "c1", "title": "怎么准备发布会彩排", "startedAtMs": ms(18, 22),
                    "lastActiveMs": ms(18, 22, 6), "messageCount": 2}]
    chat = [
        {"id": "x1", "kind": "user", "topicId": "c1", "createdAtEpochMs": ms(18, 22),
         "text": "帮我想想发布会彩排要注意什么？"},
        {"id": "x2", "kind": "assistant", "topicId": "c1", "createdAtEpochMs": ms(18, 22, 1),
         "text": "根据你 17 日的会议，可以重点准备三件事：\n1. 按完整流程走两遍，计时\n"
                 "2. 提前测试开箱直播的网络\n3. 准备一份 Q&A 应急清单"},
        {"id": "x3", "kind": "proactive", "topicId": None, "createdAtEpochMs": ms(21, 8),
         "text": "早上好！今天 18:00 前要发出彩排排期，记得哦。"},
    ]
    return {
        "meetings": meetings, "transcripts": transcripts,
        "memories": [{"id": f"mem{i}", "kind": k, "text": t, "importance": imp, "pinned": pin,
                      "createdAtEpochMs": ms(d, 12), "supersededBy": None}
                     for i, (k, t, imp, pin, d) in enumerate(memories)],
        "todos": [{"id": f"td{i}", "title": t, "dueAtEpochMs": due, "done": done, "dismissed": False,
                   "doneAtEpochMs": ms(22, 9) if done else None, "sourceQuote": q, "sourceMeetingId": mid,
                   "createdAtEpochMs": ms(17, 12)} for i, (t, due, done, q, mid) in enumerate(todos)],
        "wishes": [{"id": "w1", "title": "带爸妈去一次日本", "emoji": "🗾", "done": False,
                    "sourceQuote": "等忙完这阵，想带爸妈去趟日本看枫叶。", "createdAtEpochMs": ms(22, 12)}],
        "choices": [{"id": "ch1", "summary": "要不要报名周末的数据分析课？", "createdAtEpochMs": ms(19, 21),
                     "narrative": "想学数据分析，但周末是陪家人的时间。", "optionA": "报名，周末上课",
                     "optionB": "先自学，用工作日晚上", "dimensionsJson": json.dumps(["时间", "学习效果", "家庭"],
                                                                         ensure_ascii=False), "hidden": False}],
        "timeline_cards": [{"id": "card1", "type": "daily", "createdAtEpochMs": ms(20, 23),
                            "title": "今天的微光", "body": "读书会上那句“痛苦 + 反思 = 进步”，你记了下来。",
                            "payloadJson": "{}"}],
        "people": [{"id": "p1", "name": "阿杰", "role": "大学室友 · 咨询顾问", "aliases": "杰哥",
                    "mentionCount": 6, "firstSeenEpochMs": ms(10, 12), "lastSeenEpochMs": ms(18, 15),
                    "note": "给过很实在的职业建议。"}],
        "chat_topics": chat_topics, "chat_messages": chat,
    }


def build_zip() -> bytes:
    files = {f"db/{name}.jsonl": "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in table).encode()
             for name, table in rows().items()}
    files["prefs/memoair_identity.json"] = b'{"displayName": "\xe5\xb0\x8f\xe6\x9e\x97"}'
    manifest = {
        "schema": 2, "exportedAtEpochMs": ms(29, 17), "app": "memoair-sample", "appVersion": "0.1.0",
        "device": "demo", "crypto": {"envelope": "MEMOAIR1", "envelopeVersion": 2,
                                     "kdf": "PBKDF2-HMAC-SHA256", "iterations": 150000, "aead": "AES-256-GCM"},
        "entries": [{"path": p, "size": len(b), "sha256": hashlib.sha256(b).hexdigest()}
                    for p, b in sorted(files.items())],
        "note": "Fictional demo data generated by memoair-decrypt/examples/build_sample.py",
    }
    buf = io.BytesIO()
    # Stored (uncompressed) entries + fixed timestamps: byte-identical output on every
    # OS, since deflate output can differ between zlib builds.
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as zf:
        stamp = (2026, 11, 29, 17, 0, 0)
        entries = [("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2).encode())]
        for path, data in entries + sorted(files.items()):
            info = zipfile.ZipInfo(path, stamp)
            info.create_system = 3  # zipfile writes 0 on Windows, 3 elsewhere; pin it
            zf.writestr(info, data)
    return buf.getvalue()


def main() -> None:
    seed = hashlib.sha256(b"memoair-decrypt sample v1").digest()
    blob = encrypt(build_zip(), PASSWORD, salt=seed[:16], file_nonce=seed[16:28])
    target = HERE / "Sample.memo"
    target.write_bytes(blob)
    print(f"wrote {target} ({len(blob):,} bytes), password: {PASSWORD}")


if __name__ == "__main__":
    main()
