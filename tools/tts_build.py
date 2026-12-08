"""用本机离线 TTS（Windows WinRT 语音合成）生成节目音频片段。

不联网、不依赖云服务：调用 powershell.exe 的 Windows.Media.SpeechSynthesis，
逐说话人切换音色并用 prosody 调整语速/音高，输出 16kHz / 16-bit / 单声道 PCM WAV。

用法：
    python tools/tts_build.py --episode ep04 --minutes 4
    python tools/tts_build.py --episode ep04 --minutes 40 --out audio/ep04_full.wav

默认每期只合成开场连续片段（约 4 分钟），完整一期 40 分钟音频约 70MB，
不适合随仓库分发；需要完整音频时调大 --minutes。
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PS1 = Path(__file__).resolve().parent / "tts_synth.ps1"
GAP_MS = 320
CPS = 4.6
VOICE_KEYS = ("Huihui", "Yaoyao", "Kangkang")


def esc(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def voice_key(voice: str) -> str:
    for k in VOICE_KEYS:
        if k.lower() in voice.lower():
            return k
    raise SystemExit("未知音色：%s" % voice)


def build_ssml(texts, rate, pitch):
    body = '<break time="260ms"/>'.join(esc(t) for t in texts)
    return (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="zh-CN">'
        '<prosody rate="%s" pitch="%s">%s</prosody></speak>' % (rate, pitch, body)
    )


def group_chunks(segs, char_budget):
    chunks = []
    total = 0
    cur = None
    for s in segs:
        if total >= char_budget:
            break
        if cur is None or cur["speaker_id"] != s["speaker_id"]:
            cur = {"speaker_id": s["speaker_id"], "speaker_name": s["speaker_name"], "segments": []}
            chunks.append(cur)
        cur["segments"].append(s)
        total += s["char_count"]
    return chunks, total


def read_wav(path: Path):
    with wave.open(str(path), "rb") as w:
        params = (w.getnchannels(), w.getsampwidth(), w.getframerate())
        frames = w.readframes(w.getnframes())
    return params, frames


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", required=True)
    ap.add_argument("--minutes", type=float, default=4.0)
    ap.add_argument("--out", default=None)
    ap.add_argument("--gap-ms", type=int, default=GAP_MS)
    args = ap.parse_args()

    ep_dir = ROOT / "corpus" / "episodes" / args.episode
    seg_doc = json.loads((ep_dir / "segments.json").read_text(encoding="utf-8"))
    epi = json.loads((ep_dir / "episode.json").read_text(encoding="utf-8"))
    speakers = {s["speaker_id"]: s for s in epi["speakers"]}
    segs = seg_doc["segments"]

    char_budget = int(args.minutes * 60 * CPS)
    chunks, chars = group_chunks(segs, char_budget)
    if not chunks:
        raise SystemExit("没有可合成的片段")

    out_path = Path(args.out) if args.out else (ROOT / "audio" / (args.episode + ".wav"))
    out_path.parent.mkdir(parents=True, exist_ok=True)

    tmp = Path(tempfile.mkdtemp(prefix="tts_" + args.episode + "_"))
    try:
        wavs = []
        for i, ch in enumerate(chunks):
            spk = speakers[ch["speaker_id"]]
            ssml = build_ssml([s["text"] for s in ch["segments"]], spk["rate"], spk["pitch"])
            ssml_path = tmp / ("c%02d.ssml" % i)
            wav_path = tmp / ("c%02d.wav" % i)
            ssml_path.write_text(ssml, encoding="utf-8")
            cmd = ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(PS1),
                   "-SsmlPath", str(ssml_path), "-OutPath", str(wav_path),
                   "-VoiceMatch", voice_key(spk["voice"])]
            proc = subprocess.run(cmd, capture_output=True, text=True)
            if proc.returncode != 0 or not wav_path.exists():
                sys.stderr.write(proc.stdout + proc.stderr)
                raise SystemExit("TTS 合成失败：%s" % args.episode)
            wavs.append((ch, wav_path, spk))

        silence = b"\x00\x00" * (16000 * args.gap_ms // 1000)
        total_frames = 0
        chunk_meta = []
        with wave.open(str(out_path), "wb") as out:
            out.setnchannels(1)
            out.setsampwidth(2)
            out.setframerate(16000)
            for i, (ch, wav_path, spk) in enumerate(wavs):
                params, frames = read_wav(wav_path)
                if params != (1, 2, 16000):
                    raise SystemExit("非预期音频格式 %s：%s" % (wav_path.name, params))
                if i:
                    out.writeframes(silence)
                    total_frames += len(silence) // 2
                start_ms = total_frames * 1000 // 16000
                out.writeframes(frames)
                total_frames += len(frames) // 2
                chunk_meta.append({
                    "chunk_index": i,
                    "speaker_id": ch["speaker_id"],
                    "speaker_name": ch["speaker_name"],
                    "voice": spk["voice"],
                    "rate": spk["rate"],
                    "pitch": spk["pitch"],
                    "char_count": sum(s["char_count"] for s in ch["segments"]),
                    "start_ms": start_ms,
                    "end_ms": total_frames * 1000 // 16000,
                    "segment_ids": [s["segment_id"] for s in ch["segments"]],
                })
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    meta = {
        "episode_id": args.episode,
        "sample_rate_hz": 16000,
        "channels": 1,
        "sample_width_bytes": 2,
        "codec": "pcm_s16le",
        "engine": "Windows.Media.SpeechSynthesis (offline WinRT)",
        "requested_minutes": args.minutes,
        "duration_ms": total_frames * 1000 // 16000,
        "char_count": chars,
        "speaker_count": len({c["speaker_id"] for c in chunk_meta}),
        "chunks": chunk_meta,
        "note": "音频是节目开场的连续片段，用于转写与说话人分离评测；完整一期约 40 分钟、约 70MB。",
    }
    (out_path.parent / (out_path.stem + ".meta.json")).write_text(
        json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("%s -> %s  %.1fs  %d chunks  %.1f MB  speakers=%d" % (
        args.episode, out_path.name, meta["duration_ms"] / 1000.0, len(chunk_meta),
        out_path.stat().st_size / 1048576.0, meta["speaker_count"]))


if __name__ == "__main__":
    main()
