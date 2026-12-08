"""统计敏感片段标注：总数、三类分布、逐期数量，并校验验收阈值。"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LABELS = ["others_info", "commercial_data", "brand_unauthorized"]


def main() -> int:
    eps = sorted((ROOT / "corpus" / "episodes").glob("ep[0-9][0-9]"))
    totals = Counter()
    per_episode = {}
    problems = []
    for ep in eps:
        doc = json.loads((ep / "annotations.json").read_text(encoding="utf-8"))
        spans = doc["sensitive_spans"]
        cnt = Counter(s["label"] for s in spans)
        per_episode[ep.name] = (len(spans), cnt)
        totals.update(cnt)
        n = len(spans)
        if not (5 <= n <= 8):
            problems.append("%s 敏感片段 %d 条，不在 5-8 之间" % (ep.name, n))
        for lab in LABELS:
            if cnt.get(lab, 0) < 1:
                problems.append("%s 缺少 %s 类标注" % (ep.name, lab))
        print("%s  spans=%d  others_info=%d  commercial_data=%d  brand_unauthorized=%d" % (
            ep.name, n, cnt.get("others_info", 0), cnt.get("commercial_data", 0), cnt.get("brand_unauthorized", 0)))

    total = sum(totals.values())
    print("")
    print("episodes=%d" % len(eps))
    print("sensitive_total=%d" % total)
    for lab in LABELS:
        print("label_%s=%d" % (lab, totals[lab]))
    smallest = min(totals[lab] for lab in LABELS) if totals else 0
    print("label_min=%d" % smallest)
    print("per_episode_min=%d per_episode_max=%d" % (
        min(v[0] for v in per_episode.values()), max(v[0] for v in per_episode.values())))

    checks = [
        ("sensitive_total >= 60", total >= 60, total),
        ("each label >= 15", smallest >= 15, smallest),
        ("per episode 5-8", not problems, len(problems)),
    ]
    print("")
    failed = 0
    for name, passed, value in checks:
        print("%s  %-24s value=%s" % ("PASS" if passed else "FAIL", name, value))
        if not passed:
            failed += 1
    for p in problems:
        print("PROBLEM " + p)
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
