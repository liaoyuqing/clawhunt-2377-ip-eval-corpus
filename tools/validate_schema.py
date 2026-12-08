"""用 schema/ 下的 JSON Schema 校验语料：segments / annotations / lexicon。

用法：python tools/validate_schema.py
退出码 0 表示全部通过，1 表示存在不通过的文件。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_DIR = ROOT / "schema"


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def check(schema_file: str, data_path: Path, label: str) -> bool:
    schema = load(SCHEMA_DIR / schema_file)
    validator = Draft202012Validator(schema)
    data = load(data_path)
    errors = sorted(validator.iter_errors(data), key=lambda e: list(e.path))
    if errors:
        print("FAIL %-28s %s" % (label, data_path.relative_to(ROOT).as_posix()))
        for err in errors[:5]:
            where = "/".join(str(p) for p in err.path) or "<root>"
            print("     - %s: %s" % (where, err.message))
        return False
    print("OK   %-28s %s" % (label, data_path.relative_to(ROOT).as_posix()))
    return True


def main() -> int:
    ok = 0
    bad = 0
    episodes = sorted((ROOT / "corpus" / "episodes").glob("ep[0-9][0-9]"))
    for ep in episodes:
        for schema_file, data_file, label in (
            ("segments.schema.json", "segments.json", "segments"),
            ("annotations.schema.json", "annotations.json", "annotations"),
        ):
            if check(schema_file, ep / data_file, label):
                ok += 1
            else:
                bad += 1
    if check("lexicon.schema.json", ROOT / "corpus" / "lexicon.json", "lexicon"):
        ok += 1
    else:
        bad += 1
    print("episodes=%d files_ok=%d files_failed=%d" % (len(episodes), ok, bad))
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
