"""计算第二人复查覆盖率与章节边界一致率。

一致判定：以黄金边界为基准，复查边界落在 ±TOLERANCE_MS 内即算一致（一对一贪心匹配）。
一致率 = 命中边界数 / 黄金边界数；同时报告 F1（把多余边界算作误报）。
门槛：覆盖率 >= 20%，一致率 >= 85%。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REVIEW_DIR = ROOT / "docs" / "review"
TOLERANCE_MS = 10000


def match(golden, secondary, tol):
    used = set()
    hits = 0
    for g in golden:
        best = None
        for j, s in enumerate(secondary):
            if j in used:
                continue
            delta = abs(s["start_ms"] - g["start_ms"])
            if delta <= tol and (best is None or delta < best[0]):
                best = (delta, j)
        if best:
            used.add(best[1])
            hits += 1
    return hits, len(golden), len(secondary)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tolerance-ms", type=int, default=TOLERANCE_MS)
    args = ap.parse_args()
    episodes = sorted((ROOT / "corpus" / "episodes").glob("ep[0-9][0-9]"))
    reviewed = sorted(REVIEW_DIR.glob("ep[0-9][0-9].secondary.json"))
    coverage = len(reviewed) / float(len(episodes)) if episodes else 0.0
    total_g = total_s = total_hit = 0
    print("tolerance_ms=%d" % args.tolerance_ms)
    for path in reviewed:
        ep = path.name.split(".")[0]
        golden = json.loads((ROOT / "corpus" / "episodes" / ep / "annotations.json").read_text(encoding="utf-8"))["chapters"]
        secondary = json.loads(path.read_text(encoding="utf-8"))["chapters"]
        hits, ng, ns = match(golden, secondary, args.tolerance_ms)
        total_g += ng
        total_s += ns
        total_hit += hits
        print("%s  黄金=%d  复查=%d  命中=%d  一致率=%.1f%%" % (ep, ng, ns, hits, 100.0 * hits / max(1, ng)))
    agreement = total_hit / float(total_g) if total_g else 0.0
    precision = total_hit / float(total_s) if total_s else 0.0
    f1 = 2 * precision * agreement / (precision + agreement) if (precision + agreement) else 0.0
    print("")
    print("reviewed_episodes=%d  total_episodes=%d  coverage=%.1f%%" % (len(reviewed), len(episodes), 100.0 * coverage))
    print("golden_boundaries=%d  secondary_boundaries=%d  matched=%d" % (total_g, total_s, total_hit))
    print("agreement=%.1f%%" % (100.0 * agreement))
    print("precision=%.1f%%  f1=%.1f%%" % (100.0 * precision, 100.0 * f1))
    ok = coverage >= 0.20 and agreement >= 0.85
    print("%s  coverage>=20%% and agreement>=85%%" % ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
