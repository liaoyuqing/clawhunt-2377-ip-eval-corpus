"""四条验收 + 结构不变量的自动化测试。

跑法：在仓库根目录执行 python -m pytest -q
每个 AC 都直接调用 tools/ 下的脚本（与被验收命令完全同一条路径），断言退出码与关键输出。
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
EPISODES = sorted((ROOT / "corpus" / "episodes").glob("ep[0-9][0-9]"))
PY = sys.executable


def run(script, *args):
    proc = subprocess.run([PY, str(ROOT / "tools" / script), *args], cwd=str(ROOT),
                          capture_output=True, text=True, encoding="utf-8")
    return proc.returncode, proc.stdout + proc.stderr


def load(ep, name):
    return json.loads((ep / name).read_text(encoding="utf-8"))


def test_corpus_has_twelve_episodes():
    assert len(EPISODES) == 12
    index = json.loads((ROOT / "corpus" / "index.json").read_text(encoding="utf-8"))
    assert index["episode_count"] == 12
    assert len(index["episodes"]) == 12
    formats = [e["format"] for e in index["episodes"]]
    assert formats.count("interview") == 6
    assert formats.count("live") == 3
    assert formats.count("lecture") == 3


def test_ac1_schema_validation():
    code, out = run("validate_schema.py")
    assert code == 0, out
    assert "episodes=12" in out
    assert "files_failed=0" in out


def test_ac2_sensitive_counts():
    code, out = run("stats_sensitive.py")
    assert code == 0, out
    total = int(re.search(r"sensitive_total=(\d+)", out).group(1))
    assert total >= 60
    for label in ("others_info", "commercial_data", "brand_unauthorized"):
        n = int(re.search(r"label_%s=(\d+)" % label, out).group(1))
        assert n >= 15, label
    assert "PASS" in out


def test_ac3_review_agreement():
    code, out = run("second_pass.py", "--episodes", "ep02", "ep07", "ep12")
    assert code == 0, out
    code, out = run("review_agreement.py")
    assert code == 0, out
    coverage = float(re.search(r"coverage=([\d.]+)%", out).group(1))
    agreement = float(re.search(r"^agreement=([\d.]+)%", out, re.M).group(1))
    assert coverage >= 20.0
    assert agreement >= 85.0


def test_ac4_no_real_phone_numbers():
    code, out = run("scan_phone.py")
    assert code == 0, out
    assert re.search(r"phone_like_hits=0\b", out), out


def test_every_episode_char_count_in_range():
    for ep in EPISODES:
        seg = load(ep, "segments.json")
        assert 9000 <= seg["char_count"] <= 12000, ep.name
        assert seg["char_count"] == sum(s["char_count"] for s in seg["segments"])


def test_segments_are_contiguous_and_monotonic():
    for ep in EPISODES:
        segs = load(ep, "segments.json")["segments"]
        assert len(segs) >= 100
        assert segs[0]["start_ms"] == 0
        for prev, cur in zip(segs, segs[1:]):
            # 轮次之间留 260–430 ms 口播停顿，允许不超过 1 秒的空隙，但不允许重叠
            assert prev["end_ms"] <= cur["start_ms"] <= prev["end_ms"] + 1000, ep.name
            assert cur["start_ms"] > prev["start_ms"], ep.name
        assert segs[-1]["end_ms"] == load(ep, "segments.json")["duration_ms"]


def test_speakers_are_fictional_and_voices_declared():
    for ep in EPISODES:
        data = load(ep, "segments.json")
        speakers = {s["speaker_id"]: s for s in data["speakers"]}
        assert 2 <= len(speakers) <= 4
        for spk in speakers.values():
            assert spk["name"].endswith("（虚构）"), spk
            assert spk["voice"].startswith("zh-CN-")
            assert spk["role"] in ("host", "guest", "lecturer")
        used = {s["speaker_id"] for s in data["segments"]}
        assert used <= set(speakers)
        assert data["format"] in ("interview", "live", "lecture")


def test_annotations_cover_whole_episode():
    for ep in EPISODES:
        ann = load(ep, "annotations.json")
        seg = load(ep, "segments.json")
        chapters = ann["chapters"]
        assert 5 <= len(chapters) <= 8, ep.name
        assert chapters[0]["start_ms"] == 0
        by_id = {s["segment_id"]: s for s in seg["segments"]}
        for ch in chapters:
            assert ch["start_ms"] == by_id[ch["start_segment_id"]]["start_ms"], ep.name
        for prev, cur in zip(chapters, chapters[1:]):
            # 章之间同样允许一段停顿，但不能重叠
            assert prev["end_ms"] <= cur["start_ms"] <= prev["end_ms"] + 1500, ep.name
        assert chapters[-1]["end_ms"] == seg["duration_ms"]
        assert len(ann["quotes"]) == len({q["quote_id"] for q in ann["quotes"]})
        assert 5 <= len(ann["quotes"]) <= 12
        assert 5 <= len(ann["sensitive_spans"]) <= 8
        assert 3 <= len(ann["clip_ranges"]) <= 5


def test_quotes_are_verbatim_in_transcript():
    for ep in EPISODES:
        ann = load(ep, "annotations.json")
        segs = {s["segment_id"]: s for s in load(ep, "segments.json")["segments"]}
        for q in ann["quotes"]:
            assert q["text"] in segs[q["segment_id"]]["text"], (ep.name, q["quote_id"])


def test_sensitive_spans_slice_back_to_text():
    for ep in EPISODES:
        ann = load(ep, "annotations.json")
        segs = {s["segment_id"]: s for s in load(ep, "segments.json")["segments"]}
        labels = set()
        for span in ann["sensitive_spans"]:
            text = segs[span["segment_id"]]["text"]
            assert text[span["char_start"]:span["char_end"]] == span["text"], (ep.name, span["span_id"])
            labels.add(span["label"])
        assert len(labels) == 3, (ep.name, labels)


def test_audio_present_for_three_episodes():
    wavs = sorted((ROOT / "audio").glob("ep*.wav"))
    assert len(wavs) == 3
    for wav in wavs:
        meta = json.loads((wav.with_suffix(".meta.json")).read_text(encoding="utf-8"))
        assert wav.stat().st_size > 1_000_000
        assert meta["sample_rate_hz"] == 16000
        assert meta["channels"] == 1
        assert len(meta["chunks"]) >= 10
        assert len({c["voice"] for c in meta["chunks"]}) >= 2


def test_no_absolute_local_paths_committed():
    pattern = re.compile(r"[A-Za-z]:\\\\(?![\\\\])|[A-Za-z]:/(?![/*])")
    for path in ROOT.rglob("*"):
        if not path.is_file() or "__pycache__" in path.parts or path.suffix in (".wav",):
            continue
        if path.parts[-1] in ("test_acceptance.py",):
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        assert not pattern.search(text), path
