"""扫描全部文本，检查是否存在符合真实手机号格式的数字串。

判定口径：
  1) 中国大陆手机号 1[3-9] 开头 + 9 位数字（前后不能再接数字）；
  2) 带 +86 / 86 前缀的同一形态；
  3) 连续 11 位以 1 开头的数字串（更宽松的兜底形态）。
允许的虚构号段：000 开头（如 000-1234-5678），这类号码不可能被真实拨通。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATTERNS = [
    ("cn_mobile", re.compile(r"(?<![0-9])1[3-9][0-9]{9}(?![0-9])")),
    ("cn_mobile_intl", re.compile(r"(?<![0-9])(?:\+?86[\s-]?)1[3-9][0-9]{9}(?![0-9])")),
    ("digits_11", re.compile(r"(?<![0-9])1[0-9]{10}(?![0-9])")),
]


def iter_text_files():
    for pattern in ("corpus/**/*.json", "docs/**/*.md", "README.md", "*.md"):
        for path in sorted(ROOT.glob(pattern)):
            if path.is_file() and "audio" not in path.parts:
                yield path


def main() -> int:
    hits = []
    scanned = 0
    for path in iter_text_files():
        text = path.read_text(encoding="utf-8", errors="ignore")
        scanned += 1
        for name, rx in PATTERNS:
            for m in rx.finditer(text):
                line = text.count("\n", 0, m.start()) + 1
                hits.append((path.relative_to(ROOT).as_posix(), line, name, m.group(0)))
    for path, line, name, value in hits[:20]:
        print("HIT %s:%d %s=%s" % (path, line, name, value))
    print("files_scanned=%d" % scanned)
    print("phone_like_hits=%d" % len(hits))
    return 0 if not hits else 1


if __name__ == "__main__":
    sys.exit(main())
