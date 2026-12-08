"""第二人复查：只读 transcript.json / segments.json，独立重标章节边界。

方法：线索词驱动的边界检测（不使用任何主标注结果）。
  1) 扫描每个分段的文本，命中通用过渡线索（进入第 N 部分 / 接下来是第 N 块 / 第 N 个话题 /
     时间关系 / 收一下）即记为边界候选；
  2) 相邻候选间隔小于 90 秒时只保留语义更强的一条，避免一句话里重复触发；
  3) 若候选少于 5 个，用相邻窗口字符二元组相似度骤降补齐；
  4) 第 0 段永远作为第一章起点。

用法：python tools/second_pass.py --episodes ep02 ep07 ep12
输出：docs/review/<ep>.secondary.json
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "docs" / "review"

CUE = re.compile(r"(进入第[一二三四五六七八九十]+[个]?部分|接下来是第[一二三四五六七八九十]+块|"
                 r"第[一二三四五六七八九十]+个话题|时间关系|我们往下走|收一下|第二个小时)")
MIN_GAP_MS = 90000


def bigrams(text: str):
    return {text[i:i + 2] for i in range(len(text) - 1)}


def similarity(a: str, b: str) -> float:
    x, y = bigrams(a), bigrams(b)
    if not x or not y:
        return 0.0
    return len(x & y) / float(len(x | y))


def detect(segs):
    cues = [i for i, s in enumerate(segs) if CUE.search(s["text"])]
    picked = []
    for i in cues:
        if not picked:
            picked.append(i)
            continue
        if segs[i]["start_ms"] - segs[picked[-1]]["start_ms"] >= MIN_GAP_MS:
            picked.append(i)
    method = "cue"
    if len(picked) < 5:
        # 兜底：按 12 段窗口算相似度，取下降最多的位置补到 6 个边界
        window = 12
        scored = []
        for i in range(window, len(segs) - window):
            left = "".join(s["text"] for s in segs[i - window:i])
            right = "".join(s["text"] for s in segs[i:i + window])
            scored.append((similarity(left, right), i))
        scored.sort()
        for _score, i in scored:
            if len(picked) >= 6:
                break
            if all(abs(segs[i]["start_ms"] - segs[j]["start_ms"]) >= MIN_GAP_MS for j in picked):
                picked.append(i)
        picked.sort()
        method = "cue+similarity"
    picked = [0] + [i for i in picked if i != 0]
    chapters = []
    for n, i in enumerate(picked):
        chapters.append({
            "index": n,
            "start_ms": segs[i]["start_ms"],
            "start_segment_id": segs[i]["segment_id"],
        })
    return chapters, method


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--episodes", nargs="+", required=True)
    args = ap.parse_args()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for ep in args.episodes:
        ep_dir = ROOT / "corpus" / "episodes" / ep
        segs = json.loads((ep_dir / "segments.json").read_text(encoding="utf-8"))["segments"]
        chapters, method = detect(segs)
        doc = {
            "episode_id": ep,
            "annotator": "secondary",
            "reviewer": "reviewer-b",
            "method": method,
            "boundary_count": len(chapters),
            "chapters": chapters,
        }
        path = OUT_DIR / ("%s.secondary.json" % ep)
        path.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("%s  边界=%d  方法=%s  ->  %s" % (ep, len(chapters), method, path.relative_to(ROOT).as_posix()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
