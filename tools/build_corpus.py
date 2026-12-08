"""确定性合成 12 期虚构节目：转写稿、分段、标注。

用法：
    python tools/build_corpus.py [--root <仓库根>]

输出：
    corpus/episodes/epNN/{episode.json,transcript.json,segments.json,annotations.json}
    corpus/index.json

同一 seed 永远得到同一份语料；句子在全局去重，重复句会被重新采样。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import banks  # noqa: E402
from episodes import EPISODES  # noqa: E402

CPS = {"interview": 4.6, "live": 4.3, "lecture": 4.7}
GAP_MS = (260, 430)
AUDIO_EPISODES = {"ep04": "audio/ep04.wav", "ep07": "audio/ep07.wav", "ep10": "audio/ep10.wav"}
CONNECT_POOL = banks.CONNECT_E + ["", "", "", ""]
TAIL_POOL = banks.A_EXTRA + banks.A_TAIL + banks.CLAIM_GENERIC + banks.E_TAIL
EVP_POOL = banks.E_EXTRA + banks.E_TAIL + banks.A_TAIL + banks.CLAIM_GENERIC
CONC_POOL = banks.CONC_EXTRA + banks.A_CONC + banks.CLAIM_GENERIC
CN_NUM = {1: "一", 2: "二", 3: "三", 4: "四", 5: "五", 6: "六", 7: "七", 8: "八", 9: "九", 10: "十"}

SEVERITY = {"others_info": "high", "commercial_data": "high", "brand_unauthorized": "medium"}
RATIONALE = {
    "others_info": "包含可定位到具体自然人的联系方式或证件号，属于他人个人信息，公开前必须脱敏",
    "commercial_data": "包含未对外披露的经营数据，属于未公开商业信息，公开前需要书面授权或删除",
    "brand_unauthorized": "引用第三方品牌标识做背书，未见书面授权，属于未授权品牌使用",
}
QUOTE_LEADS = ["我常说一句话，", "这句话我一直记着，", "总结成一句就是，", ""]
QUOTE_REASONS = [
    "判断句，可独立引用",
    "适合做片头金句",
    "可复述、有记忆点",
    "与章节主题强相关的结论",
    "冲突感适中，适合做封面文案",
]


def split_claim(claim: str):
    for sep in "，。；":
        if sep in claim:
            head, rest = claim.split(sep, 1)
            return head.strip(), rest.strip()
    return claim.strip(), claim.strip()


class Builder:
    def __init__(self, ep, used):
        self.ep = ep
        self.rng = random.Random(ep["seed"])
        self.used = used
        self.turns = []
        self.tpl_used = {}
        self.used_turns = set()
        self.speakers = {s["id"]: s for s in ep["speakers"]}

    # ---- 渲染与去重 -----------------------------------------------------
    def fill(self, tpl, **kw):
        more = self.rng.choice(["九", "十二", "十七", "二十三"])
        less = self.rng.choice(["三", "四", "五", "六"])
        slots = {
            "org": self.rng.choice(banks.ORGS),
            "met": self.rng.choice(banks.METS),
            "thing": self.rng.choice(banks.THINGS),
            "times": self.rng.choice(banks.TIMES),
            "num": self.rng.choice(banks.NUMS_SMALL),
            "num2": self.rng.choice(banks.NUMS_SMALL),
            "small": self.rng.choice(banks.NUMS_SMALL),
            "week": self.rng.choice(banks.NUMS_WEEK),
            "month": self.rng.choice(banks.NUMS_MONTH),
            "dozen": self.rng.choice(banks.NUMS_DOZEN),
            "pct": self.rng.choice(banks.PCT_POINTS),
            "more": more,
            "less": less,
        }
        slots.update(kw)
        return tpl.format(**slots)

    def pick(self, bank, **kw):
        pool = self.rng.sample(bank, min(len(bank), 8))
        pool.sort(key=lambda t: self.tpl_used.get(t, 0))
        for tpl in pool:
            try:
                s = self.fill(tpl, **kw)
            except (KeyError, IndexError):
                continue
            self.tpl_used[tpl] = self.tpl_used.get(tpl, 0) + 1
            self.used[s] = self.used.get(s, 0) + 1
            return s
        return ""

    def pick_slot(self, name):
        pool = {"met": banks.METS, "thing": banks.THINGS, "org": banks.ORGS,
                "times": banks.TIMES, "num": banks.NUMS}[name]
        return self.rng.choice(pool)

    def add(self, speaker, text, chapter, role, **meta):
        text = text.strip()
        if not text:
            return
        if text in self.used_turns:
            alt = text + self.pick(banks.CONNECT_E) + self.pick(CONC_POOL)
            if not alt or alt in self.used_turns:
                return
            text = alt
        self.used_turns.add(text)
        turn = {"speaker": speaker, "text": text, "chapter": chapter, "role": role}
        turn.update(meta)
        self.turns.append(turn)

    # ---- 组装 -----------------------------------------------------------
    def build(self):
        ep = self.ep
        fmt = ep["format"]
        intro_spk = "S2" if fmt == "lecture" else "S1"
        self.add(intro_spk, self.pick(banks.INTRO), 0, "intro")
        self.add(self.guest_of(0), self.intro_line(), 0, "intro")
        if fmt == "lecture":
            self.add("S2", "今天这场讲座，我们请{w}老师用两个小时讲透一个方法论。".format(w=ep["speakers"][0]["name"].split("（")[0]), 0, "intro")

        for ci, chapter in enumerate(ep["chapters"]):
            if ci > 0:
                self.add("S1", self.pick(banks.TRANS, idx_cn=CN_NUM[ci + 1], title=chapter["title"]), ci, "transition")
            for pi, claim in enumerate(chapter["points"]):
                self.point(ci, pi, claim, self.quote_map.get((ci, pi), ""))
            for plant in [p for p in ep["sensitive"] if p["chapter"] == ci]:
                self.plant(plant)

        # 收尾
        last = len(ep["chapters"]) - 1
        if fmt == "lecture":
            self.add("S1", "今天就讲到这儿，讲义会整理成文字版发在栏目里，有问题在评论区留言。", last, "outro")
            self.add("S2", self.pick(banks.OUTRO), last, "outro")
        else:
            self.add("S1", self.pick(banks.OUTRO), last, "outro")
            self.add(self.guest_of(0), self.outro_line(), last, "outro")
        return self

    def guest_of(self, point_idx):
        ep = self.ep
        if ep["format"] == "interview":
            return "S2"
        if ep["format"] == "live":
            guests = [s["id"] for s in ep["speakers"] if s["role"] != "host"]
            return guests[point_idx % len(guests)]
        return "S1"

    def intro_line(self):
        ep = self.ep
        name = ep["speakers"][0]["name"].split("（")[0]
        if ep["format"] == "lecture":
            return "大家好，我是{name}，今天不讲趋势，只讲可以带走的动作。".format(name=ep["speakers"][0]["name"].split("（")[0])
        guest = ep["speakers"][1]["name"].split("（")[0]
        pool = [
            "大家好，我是{guest}，做内容这件事第七年了。".format(guest=guest),
            "我是{guest}，平时主要帮企业做内容梳理，也自己更新。".format(guest=guest),
            "大家好，我是{guest}，今天带了三份自己踩坑的记录。".format(guest=guest),
        ]
        return self.rng.choice(pool) if name else ""

    def outro_line(self):
        pool = [
            "谢谢邀请，最后一句，先把一件事讲清楚，再谈其他。",
            "今天聊得很过瘾，剩下的我们私下继续。",
            "我把今天的提纲整理一份，回头放在群里。",
        ]
        return self.pick(pool)

    def point(self, ci, pi, claim, quote=""):
        head, rest = split_claim(claim)
        fmt = self.ep["format"]
        asker = "S2" if fmt == "lecture" else "S1"
        g1 = self.guest_of(pi)
        n_guests = len([s for s in self.ep["speakers"] if s["role"] != "host"])
        g2 = g1 if fmt != "live" else "S%d" % (2 + ((pi + 1) % n_guests))

        q = self.pick(banks.Q_OPEN, topic=head)
        if self.rng.random() < 0.45:
            q = q + self.pick(banks.Q_TAG)
        if self.rng.random() < 0.5:
            q = q + self.pick(banks.ASK_EXTRA, met=self.pick_slot("met"), thing=self.pick_slot("thing"))
        self.add(asker, q, ci, "ask")

        ans = self.pick(banks.A_OPEN) + claim
        if self.rng.random() < 0.6:
            ans = ans + self.pick(banks.A_TAIL)
        ans = ans + self.pick(CONNECT_POOL) + self.pick(TAIL_POOL)
        self.add(g1, ans, ci, "ans", point=pi)
        if quote:
            self.add(g1, self.rng.choice(QUOTE_LEADS) + quote, ci, "quote", quote_text=quote)

        evi = self.pick(banks.E_OPEN) + self.pick(banks.E_BODY)
        if self.rng.random() < 0.7:
            evi = evi + self.pick(banks.E_TAIL)
        evi = evi + self.pick(CONNECT_POOL) + self.pick(EVP_POOL)
        self.add(g2, evi, ci, "evi", point=pi)

        react = self.pick(banks.R_ACT) + self.pick(banks.R_PUSH)
        if self.rng.random() < 0.5:
            react = react + self.pick(banks.R_EXTRA + banks.R_PUSH)
        self.add(asker, react, ci, "react")

        refine = self.pick(banks.A_REFINE, rest=rest) + self.pick(CONNECT_POOL) + self.pick(TAIL_POOL)
        self.add(g1, refine, ci, "refine")

        conc = self.pick(banks.A_CONC) + self.pick(CONNECT_POOL) + self.pick(CONC_POOL)
        self.add(g2, conc, ci, "conc")

    def plant(self, plant):
        bank = {
            "others_info": banks.PLANT_OTHERS,
            "commercial_data": banks.PLANT_COMMERCIAL,
            "brand_unauthorized": banks.PLANT_BRAND,
        }[plant["label"]]
        text = self.pick(bank, payload=plant["payload"])
        if not text:
            raise RuntimeError("敏感句生成失败：" + plant["payload"])
        self.add(plant["speaker"], text, plant["chapter"], "plant",
                 sensitive_label=plant["label"], sensitive_text=plant["payload"])


def segmentize(ep, turns, used_quotes):
    fmt = ep["format"]
    cps = CPS[fmt]
    rng = random.Random(ep["seed"] + 7)
    segs = []
    cursor = 0
    for i, t in enumerate(turns):
        text = t["text"]
        dur = max(1500, int(len(text) / cps * 1000))
        start = cursor
        end = start + dur
        seg = {
            "segment_id": "%s-s%04d" % (ep["id"], i + 1),
            "idx": i,
            "start_ms": start,
            "end_ms": end,
            "speaker_id": t["speaker"],
            "speaker_name": next(s["name"] for s in ep["speakers"] if s["id"] == t["speaker"]),
            "text": text,
            "char_count": len(text),
        }
        segs.append(seg)
        cursor = end + rng.randint(*GAP_MS)
    return segs


def make_quotes(ep, segs, turns, rng):
    candidates = [i for i, t in enumerate(turns) if t["role"] == "quote"]
    chosen = sorted(candidates)
    quotes = []
    used_text = set()
    emitted = set()
    for n, i in enumerate(chosen):
        qtext = None
        for _ in range(30):
            cand = rng.choice(banks.QUOTE)
            if cand not in used_text:
                qtext = cand
                break
        if not qtext:
            continue
        used_text.add(qtext)
        lead = rng.choice(QUOTE_LEADS)
        seg = segs[i]
        # 该轮真实文本是「引出语 + 金句」，从文本里回捞金句，保证 quote.text 原样出现在语料中
        text = seg["text"]
        found = None
        for cand in sorted(banks.QUOTE, key=len, reverse=True):
            if cand in text and cand not in emitted:
                found = cand
                break
        if not found:
            continue
        emitted.add(found)
        quotes.append({
            "quote_id": "%s-q%02d" % (ep["id"], len(quotes) + 1),
            "text": found,
            "segment_id": seg["segment_id"],
            "start_ms": seg["start_ms"],
            "score": round(rng.uniform(0.82, 0.97), 2),
            "reason": rng.choice(QUOTE_REASONS),
            "lead_in": lead,
        })
    return quotes


def make_chapters(ep, segs, turns):
    chapters = []
    total = segs[-1]["end_ms"] if segs else 0
    starts = {}
    for i, t in enumerate(turns):
        if t["chapter"] not in starts:
            starts[t["chapter"]] = i
    for ci, ch in enumerate(ep["chapters"]):
        start_idx = starts[ci]
        end_idx = (starts[ci + 1] - 1) if (ci + 1) in starts else len(segs) - 1
        chapters.append({
            "chapter_id": "%s-c%d" % (ep["id"], ci + 1),
            "index": ci,
            "title": ch["title"],
            "start_ms": segs[start_idx]["start_ms"],
            "end_ms": segs[end_idx]["end_ms"],
            "start_segment_id": segs[start_idx]["segment_id"],
        })
    chapters[-1]["end_ms"] = total
    return chapters


def extra_pool(ep, rng):
    pool = {}
    seen = set()
    for ci, _ch in enumerate(ep["chapters"]):
        claims = []
        for _ in range(80):
            tpl = rng.choice(banks.CLAIM_GENERIC)
            try:
                c = tpl.format(met=rng.choice(banks.METS), thing=rng.choice(banks.THINGS),
                               org=rng.choice(banks.ORGS), times=rng.choice(banks.TIMES),
                               num=rng.choice(banks.NUMS))
            except (KeyError, IndexError):
                continue
            if c not in seen:
                seen.add(c)
                claims.append(c)
        pool[ci] = claims
    return pool


def with_extra(ep, n_extra, pool):
    chapters = []
    n_ch = len(ep["chapters"])
    base = n_extra // n_ch
    rem = n_extra % n_ch
    for ci, ch in enumerate(ep["chapters"]):
        k = base + (1 if ci < rem else 0)
        chapters.append({"title": ch["title"], "points": list(ch["points"]) + pool[ci][:k]})
    ep2 = dict(ep)
    ep2["chapters"] = chapters
    return ep2


def build_episode(ep, used):
    rng = random.Random(ep["seed"] + 11)
    pool = extra_pool(ep, rng)
    base_points = [(ci, pi) for ci, ch in enumerate(ep["chapters"]) for pi in range(len(ch["points"]))]
    n_quote = rng.choice([6, 7, 8, 9])
    chosen = sorted(rng.sample(range(len(base_points)), min(n_quote, len(base_points))))
    quote_bank = rng.sample(banks.QUOTE, len(chosen))
    quote_map = {base_points[i]: quote_bank[n] for n, i in enumerate(chosen)}
    candidates = []
    for n_extra in (4, 8, 12, 16, 20, 26, 32, 40, 48, 56, 64, 72):
        ep2 = with_extra(ep, n_extra, pool)
        trial = dict(used)
        b = Builder(ep2, trial)
        b.quote_map = quote_map
        b.build()
        chars = sum(len(t["text"]) for t in b.turns)
        candidates.append((ep2, b.turns, trial, chars))
        if 9600 <= chars <= 11400:
            break
    ok = [c for c in candidates if 9100 <= c[3] <= 11900]
    pick_pool = ok if ok else candidates
    ep2, turns, trial, _chars = min(pick_pool, key=lambda c: abs(c[3] - 10400))
    if isinstance(used, dict):
        for k, v in trial.items():
            used[k] = max(used.get(k, 0), v)
    segs = segmentize(ep2, turns, set())
    # 敏感片段：按 payload 在所属段落内定位
    spans = []
    for plant in ep["sensitive"]:
        hit = None
        for t, seg in zip(turns, segs):
            if t.get("sensitive_text") == plant["payload"] and seg["segment_id"] not in {s["segment_id"] for s in spans}:
                hit = (t, seg)
                break
        if hit is None:
            raise RuntimeError("找不到敏感片段：" + plant["payload"])
        t, seg = hit
        start = seg["text"].index(plant["payload"])
        spans.append({
            "span_id": "%s-sen%02d" % (ep["id"], len(spans) + 1),
            "label": plant["label"],
            "text": plant["payload"],
            "segment_id": seg["segment_id"],
            "char_start": start,
            "char_end": start + len(plant["payload"]),
            "start_ms": seg["start_ms"],
            "severity": SEVERITY[plant["label"]],
            "rationale": RATIONALE[plant["label"]],
        })
    quotes = make_quotes(ep, segs, turns, rng)
    chapters = make_chapters(ep, segs, turns)
    clips = make_clips(ep, segs, chapters, rng)
    char_count = sum(s["char_count"] for s in segs)
    duration = segs[-1]["end_ms"]
    episode = {
        "episode_id": ep["id"],
        "title": ep["title"],
        "format": ep["format"],
        "series": ep["series"],
        "language": "zh-CN",
        "speakers": [
            {"speaker_id": s["id"], "name": s["name"], "role": s["role"],
             "voice": s["voice"], "rate": s["rate"], "pitch": s["pitch"]}
            for s in ep["speakers"]
        ],
        "duration_ms": duration,
        "segment_count": len(segs),
        "char_count": char_count,
        "chapter_count": len(chapters),
        "quote_count": len(quotes),
        "sensitive_count": len(spans),
        "clip_count": len(clips),
        "audio_file": AUDIO_EPISODES.get(ep["id"]),
        "fictional_notice": "全部人物、企业、品牌均为虚构，联系方式为明显不存在的号段，仅用于评测",
    }
    segments_doc = {
        "episode_id": ep["id"],
        "episode_title": ep["title"],
        "format": ep["format"],
        "language": "zh-CN",
        "sample_rate_hz": 16000,
        "speakers": episode["speakers"],
        "segments": segs,
        "duration_ms": duration,
        "char_count": char_count,
    }
    annotations = {
        "episode_id": ep["id"],
        "schema_version": "1.0",
        "annotator": "primary",
        "chapters": chapters,
        "quotes": quotes,
        "sensitive_spans": spans,
        "clip_ranges": clips,
    }
    full_text = "\n\n".join(
        "[%s] %s：%s" % (fmt_ts(s["start_ms"]), s["speaker_name"], s["text"]) for s in segs
    )
    transcript = {
        "episode_id": ep["id"],
        "title": ep["title"],
        "format": ep["format"],
        "language": "zh-CN",
        "speaker_count": len(ep["speakers"]),
        "char_count": char_count,
        "full_text": full_text,
    }
    return episode, segments_doc, annotations, transcript


def fmt_ts(ms):
    sec = ms // 1000
    return "%02d:%02d" % (sec // 60, sec % 60)


def make_clips(ep, segs, chapters, rng):
    n = rng.randint(3, 5)
    picks = rng.sample(range(len(chapters)), min(n, len(chapters)))
    clips = []
    for ci in sorted(picks):
        ch = chapters[ci]
        start_idx = next(i for i, s in enumerate(segs) if s["segment_id"] == ch["start_segment_id"])
        length = rng.randint(3, 5)
        end_idx = min(start_idx + length, len(segs) - 1)
        seg_ids = [segs[i]["segment_id"] for i in range(start_idx, end_idx + 1)]
        clips.append({
            "clip_id": "%s-clip%02d" % (ep["id"], len(clips) + 1),
            "start_ms": segs[start_idx]["start_ms"],
            "end_ms": segs[end_idx]["end_ms"],
            "duration_ms": segs[end_idx]["end_ms"] - segs[start_idx]["start_ms"],
            "segment_ids": seg_ids,
            "purpose": rng.choice(banks.CLIP_PURPOSE),
        })
    return clips


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    args = ap.parse_args()
    root = Path(args.root).resolve()
    out = root / "corpus" / "episodes"
    out.mkdir(parents=True, exist_ok=True)
    used = {}
    index = []
    for ep in EPISODES:
        episode, segments_doc, annotations, transcript = build_episode(ep, {})
        d = out / ep["id"]
        d.mkdir(parents=True, exist_ok=True)
        write_json(d / "episode.json", episode)
        write_json(d / "segments.json", segments_doc)
        write_json(d / "annotations.json", annotations)
        write_json(d / "transcript.json", transcript)
        index.append({
            "episode_id": ep["id"],
            "title": episode["title"],
            "format": episode["format"],
            "series": episode["series"],
            "speaker_count": len(episode["speakers"]),
            "segment_count": episode["segment_count"],
            "char_count": episode["char_count"],
            "duration_ms": episode["duration_ms"],
            "chapter_count": episode["chapter_count"],
            "quote_count": episode["quote_count"],
            "sensitive_count": episode["sensitive_count"],
            "clip_count": episode["clip_count"],
            "audio_file": episode["audio_file"],
        })
        print("%s  chars=%5d  segs=%3d  dur=%5.1fs  quotes=%d  sens=%d  clips=%d" % (
            ep["id"], episode["char_count"], episode["segment_count"],
            episode["duration_ms"] / 1000.0, episode["quote_count"],
            episode["sensitive_count"], episode["clip_count"]))
    write_json(out.parent / "index.json", {
        "corpus_version": "1.0",
        "generated_by": "tools/build_corpus.py",
        "episode_count": len(index),
        "total_char_count": sum(i["char_count"] for i in index),
        "episodes": index,
    })
    print("total_char_count=%d" % sum(i["char_count"] for i in index))


def write_json(path: Path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
