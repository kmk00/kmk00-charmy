#!/usr/bin/env python3
"""TTS bake-off harness: synthesize a fixed set of 8 Japanese sentences through each engine
and write WAVs + timings JSON + Markdown report to data/voice-bakeoff/.

Usage (from repo root; Qwen worker must already be running):
    python tools/voice/bakeoff.py \\
        --ref-audio data/voices/placeholder/ref_ja.wav \\
        --ref-text "こんにちは。わたしの名前はアンナです。" \\
        --engines qwen \\
        --worker-url http://127.0.0.1:8765

Currently implemented engines:
    qwen  — HTTP worker in services/tts-qwen (mode "clone" with ref_audio+ref_text; optional
            --mode custom to evaluate the built-in speaker instead).

Hooks (NOT implemented / NOT tested yet — do not report results for them):
    voxcpm2    — VoxCPM2 (2B, 30 languages, 48 kHz). TODO: load openbmb/VoxCPM2 locally, pass
                 reference clip + its transcript, write <out>/voxcpm2/<id>.wav, measure time/VRAM.
    cosyvoice  — Fun-CosyVoice3-0.5B-2512. TODO: zero-shot API with ref clip (and prompt text),
                 write <out>/cosyvoice/<id>.wav, measure time/VRAM.

Metrics collected per sentence: HTTP status, wall time, X-Synth-Ms (server-side generation),
audio duration, RTF = synth_seconds / audio_seconds, output bytes. Cold start (first request,
including lazy model load) is recorded separately as `cold_start`.

Listening criteria (manual, not automated here): timbre similarity to reference, naturalness /
Japanese accent, stability (no repeats/truncation), time-to-first-sound, RTF, VRAM (nvidia-smi).
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
import time
import urllib.error
import urllib.request
import wave
from pathlib import Path
from typing import Any, Callable

REPO_ROOT = Path(__file__).resolve().parents[2]

# Fixed bake-off sentences (neutral, question, teasing, angry, soft, excited, sad/shy, long).
SENTENCES: list[dict[str, str]] = [
    {"id": "01_neutral", "emotion": "neutral", "text": "おはよう。今日もいい天気だね。"},
    {"id": "02_question", "emotion": "neutral", "text": "ねえ、ちょっと聞いてもいい？"},
    {"id": "03_teasing", "emotion": "teasing", "text": "ふふん、また忘れちゃったの？本当にうっかりさんなんだから。"},
    {"id": "04_angry", "emotion": "angry", "text": "もう！何度言ったらわかるの？いい加減にしなさいよ！"},
    {"id": "05_soft", "emotion": "soft", "text": "大丈夫だよ。ゆっくりでいいから、隣にいるからね。"},
    {"id": "06_excited", "emotion": "excited", "text": "わあ！見て見て、すごいきれいな星空だよ！"},
    {"id": "07_sad", "emotion": "sad", "text": "……ごめんね。ちょっとだけ、寂しかったんだ。"},
    {
        "id": "08_long",
        "emotion": "long",
        "text": (
            "明日の朝は早く起きなきゃいけないのに、まだ宿題が終わってないの。"
            "数学のプリントが三枚も残ってるし、英語の単語も覚えなきゃいけないし、どうしよう……。"
            "ねえ、少しだけ手伝ってくれない？"
        ),
    },
]
assert len(SENTENCES) == 8

WARMUP_TEXT = "テストです。"


# --------------------------------------------------------------------------- #
# HTTP helpers
# --------------------------------------------------------------------------- #
def http_get_json(url: str, timeout: float = 10.0) -> dict[str, Any]:
    with urllib.request.urlopen(url, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def http_post_synth(url: str, payload: dict[str, Any], timeout: float) -> tuple[int, dict[str, str], bytes]:
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            headers = {k.lower(): v for k, v in resp.headers.items()}
            return resp.status, headers, resp.read()
    except urllib.error.HTTPError as e:
        headers = {k.lower(): v for k, v in e.headers.items()} if e.headers else {}
        return e.code, headers, e.read()


def wav_info(wav_bytes: bytes) -> dict[str, Any]:
    import io

    try:
        with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
            sr = wf.getframerate()
            frames = wf.getnframes()
            return {
                "sample_rate": sr,
                "channels": wf.getnchannels(),
                "sampwidth": wf.getsampwidth(),
                "duration_s": round(frames / sr, 3) if sr else 0.0,
            }
    except Exception as e:  # noqa: BLE001
        return {"error": f"invalid wav: {e}"}


# --------------------------------------------------------------------------- #
# Engine adapters
# Each adapter: (ctx, payload_base, sentence, out_wav_path) -> result dict
# result: {"status": int, "wall_ms": float, "synth_ms": float|None, "audio": {...}, "error": str|None}
# --------------------------------------------------------------------------- #
def run_qwen(ctx: argparse.Namespace, sentence: dict[str, str], out_wav: Path, warmup: bool = False) -> dict[str, Any]:
    text = WARMUP_TEXT if warmup else sentence["text"]
    payload: dict[str, Any] = {
        "text": text,
        "language": ctx.language,
        "mode": ctx.mode,
        "speaker": ctx.speaker,
        "instruct": None,
        "ref_audio": str(Path(ctx.ref_audio).resolve()) if ctx.ref_audio else None,
        "ref_text": ctx.ref_text,
    }
    t0 = time.perf_counter()
    try:
        status, headers, body = http_post_synth(f"{ctx.worker_url.rstrip('/')}/synthesize", payload, timeout=ctx.timeout)
    except Exception as e:  # noqa: BLE001
        return {"status": 0, "wall_ms": round((time.perf_counter() - t0) * 1000, 1), "synth_ms": None, "audio": {}, "error": f"{type(e).__name__}: {e}"}
    wall_ms = (time.perf_counter() - t0) * 1000.0
    res: dict[str, Any] = {
        "status": status,
        "wall_ms": round(wall_ms, 1),
        "synth_ms": None,
        "audio": {},
        "error": None,
    }
    if status == 200 and body[:4] == b"RIFF":
        out_wav.parent.mkdir(parents=True, exist_ok=True)
        out_wav.write_bytes(body)
        res["audio"] = wav_info(body)
        res["bytes"] = len(body)
        try:
            res["synth_ms"] = round(float(headers.get("x-synth-ms", "")), 1)
        except ValueError:
            res["synth_ms"] = None
        res["gen_ms"] = headers.get("x-gen-ms")
        res["clone_prompt_ms"] = headers.get("x-clone-prompt-ms")
    else:
        res["error"] = body.decode("utf-8", "replace")[:500]
    return res


# TODO(voxcpm2): implement local VoxCPM2 inference here. Not implemented / not tested.
def run_voxcpm2(ctx: argparse.Namespace, sentence: dict[str, str], out_wav: Path, warmup: bool = False) -> dict[str, Any]:
    raise NotImplementedError("voxcpm2 engine adapter is a TODO hook (not implemented, not tested)")


# TODO(cosyvoice): implement Fun-CosyVoice3-0.5B-2512 zero-shot inference here. Not implemented / not tested.
def run_cosyvoice(ctx: argparse.Namespace, sentence: dict[str, str], out_wav: Path, warmup: bool = False) -> dict[str, Any]:
    raise NotImplementedError("cosyvoice engine adapter is a TODO hook (not implemented, not tested)")


ENGINE_HOOKS: dict[str, Callable[..., dict[str, Any]]] = {
    "qwen": run_qwen,
    "voxcpm2": run_voxcpm2,
    "cosyvoice": run_cosyvoice,
}
IMPLEMENTED_ENGINES = {"qwen"}


# --------------------------------------------------------------------------- #
# Report
# --------------------------------------------------------------------------- #
def summarize(results: list[dict[str, Any]]) -> dict[str, Any]:
    ok = [r for r in results if r.get("status") == 200 and r.get("synth_ms") is not None and not r.get("error")]
    if not ok:
        return {"succeeded": 0, "total": len(results)}
    synth = [r["synth_ms"] for r in ok]
    wall = [r["wall_ms"] for r in ok]
    audio_total = sum(r["audio"].get("duration_s", 0.0) for r in ok)
    synth_total = sum(synth) / 1000.0
    return {
        "succeeded": len(ok),
        "total": len(results),
        "synth_ms_mean": round(sum(synth) / len(synth), 1),
        "synth_ms_min": round(min(synth), 1),
        "synth_ms_max": round(max(synth), 1),
        "wall_ms_mean": round(sum(wall) / len(wall), 1),
        "audio_total_s": round(audio_total, 2),
        "rtf_total": round(synth_total / audio_total, 3) if audio_total else None,
        "sample_rate": ok[0]["audio"].get("sample_rate"),
        "errors": len(results) - len(ok),
    }


def render_markdown(report: dict[str, Any]) -> str:
    lines: list[str] = []
    lines.append("# TTS bake-off report")
    lines.append("")
    lines.append(f"- Generated: {report['timestamp']}")
    lines.append(f"- Engines requested: {', '.join(report['engines_requested'])}")
    lines.append(f"- Mode: `{report['mode']}` (qwen: clone=Base model, custom=CustomVoice)")
    lines.append(f"- Language: {report['language']}")
    if report["mode"] == "custom":
        lines.append(f"- Speaker: {report['speaker']}")
    else:
        lines.append(f"- Reference audio: `{report['ref_audio']}`")
        lines.append(f"- Reference text: {report['ref_text']}")
    lines.append("")
    for eng in report["engines"]:
        name = eng["engine"]
        lines.append(f"## Engine: {name}")
        lines.append("")
        if not eng.get("implemented", True):
            lines.append("NOT IMPLEMENTED — hook only, no results. Do not treat as tested.")
            lines.append("")
            continue
        health = eng.get("health") or {}
        models = health.get("models", {}) if isinstance(health, dict) else {}
        if models:
            lines.append(
                f"- Worker models: size={models.get('size')} device={models.get('device')} "
                f"dtype={models.get('dtype')} attn={models.get('attn')} load_ms={models.get('load_ms')}"
            )
        cold = eng.get("cold_start")
        if cold:
            lines.append(f"- Cold start (first request incl. lazy load): {cold.get('wall_ms')} ms (status {cold.get('status')})")
        s = eng.get("summary", {})
        lines.append(
            f"- Summary: {s.get('succeeded')}/{s.get('total')} ok, synth mean {s.get('synth_ms_mean')} ms "
            f"(min {s.get('synth_ms_min')}, max {s.get('synth_ms_max')}), wall mean {s.get('wall_ms_mean')} ms, "
            f"audio {s.get('audio_total_s')} s, RTF {s.get('rtf_total')}, sample_rate {s.get('sample_rate')}"
        )
        lines.append("")
        lines.append("| id | emotion | text | status | synth ms | wall ms | audio s | RTF | sample rate | file |")
        lines.append("|---|---|---|---:|---:|---:|---:|---:|---:|---|")
        for r in eng["results"]:
            dur = r.get("audio", {}).get("duration_s")
            rtf = round((r["synth_ms"] / 1000.0) / dur, 3) if r.get("synth_ms") is not None and dur else None
            text = r["text"].replace("|", "\\|")
            lines.append(
                f"| {r['id']} | {r['emotion']} | {text} | {r['status']} | {r.get('synth_ms')} | {r.get('wall_ms')} | "
                f"{dur} | {rtf} | {r.get('audio', {}).get('sample_rate')} | {r.get('file') or ''} |"
            )
            if r.get("error"):
                lines.append(f"| | | ERROR: {str(r['error']).replace('|', '/')[:200]} | | | | | | | |")
        lines.append("")
    lines.append("## Manual evaluation checklist (fill after listening)")
    lines.append("")
    lines.append("- [ ] Timbre similarity to reference clip (blind A/B)")
    lines.append("- [ ] Naturalness and Japanese accent/prosody")
    lines.append("- [ ] Stability (no repetitions, truncation, or skipped sentences)")
    lines.append("- [ ] VRAM during run (`nvidia-smi`)")
    lines.append("")
    return "\n".join(lines)


# --------------------------------------------------------------------------- #
# Main
# --------------------------------------------------------------------------- #
def main() -> int:
    ap = argparse.ArgumentParser(description="Bake-off harness for Japanese TTS engines (qwen implemented; voxcpm2/cosyvoice hooks).")
    ap.add_argument("--ref-audio", default=None, help="reference clip for clone engines (e.g. data/voices/placeholder/ref_ja.wav)")
    ap.add_argument("--ref-text", default=None, help="exact transcript of --ref-audio")
    ap.add_argument("--engines", default="qwen", help="comma-separated list; implemented: qwen (voxcpm2/cosyvoice are TODO hooks)")
    ap.add_argument("--mode", choices=["clone", "custom"], default="clone", help="qwen mode (default clone)")
    ap.add_argument("--speaker", default="Ono_Anna", help="built-in speaker for --mode custom (default Ono_Anna)")
    ap.add_argument("--language", default="Japanese")
    ap.add_argument("--worker-url", default="http://127.0.0.1:8765", help="Qwen worker base URL")
    ap.add_argument("--out-dir", default=str(REPO_ROOT / "data" / "voice-bakeoff"), help="output directory (default data/voice-bakeoff)")
    ap.add_argument("--timeout", type=float, default=180.0, help="per-request HTTP timeout in seconds")
    ap.add_argument("--no-warmup", action="store_true", help="skip warmup request (cold start still recorded on first sentence)")
    ap.add_argument("--tag", default="", help="optional suffix for output files (e.g. '1.7B')")
    args = ap.parse_args()

    engines = [e.strip().lower() for e in args.engines.split(",") if e.strip()]
    if not engines:
        sys.exit("error: --engines is empty")
    unknown = [e for e in engines if e not in ENGINE_HOOKS]
    if unknown:
        sys.exit(f"error: unknown engine(s) {unknown}; known: {list(ENGINE_HOOKS)}")

    if args.mode == "clone" and "qwen" in engines:
        if not args.ref_audio or not args.ref_text:
            sys.exit("error: --ref-audio and --ref-text are required for --mode clone")
        if not Path(args.ref_audio).is_file():
            sys.exit(f"error: --ref-audio not found: {args.ref_audio}")

    out_dir = Path(args.out_dir)
    if not out_dir.is_absolute():
        out_dir = (REPO_ROOT / out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    tag_suffix = f"_{args.tag}" if args.tag else ""
    stamp = dt.datetime.now().astimezone().isoformat(timespec="seconds")

    report: dict[str, Any] = {
        "timestamp": stamp,
        "engines_requested": engines,
        "mode": args.mode,
        "language": args.language,
        "speaker": args.speaker,
        "ref_audio": str(Path(args.ref_audio).resolve()) if args.ref_audio else None,
        "ref_text": args.ref_text,
        "worker_url": args.worker_url,
        "sentences": SENTENCES,
        "engines": [],
    }

    any_ok = False
    for eng in engines:
        if eng not in IMPLEMENTED_ENGINES:
            print(f"[{eng}] NOT IMPLEMENTED (TODO hook only) — skipping", file=sys.stderr)
            report["engines"].append({"engine": eng, "implemented": False, "results": [], "summary": {"succeeded": 0, "total": len(SENTENCES)}})
            continue

        ctx = argparse.Namespace(**vars(args))
        eng_dir = out_dir / f"{eng}{tag_suffix}"
        eng_dir.mkdir(parents=True, exist_ok=True)
        eng_report: dict[str, Any] = {"engine": eng, "implemented": True, "results": []}

        if eng == "qwen":
            try:
                eng_report["health"] = http_get_json(f"{args.worker_url.rstrip('/')}/health")
            except Exception as e:  # noqa: BLE001
                sys.exit(f"error: cannot reach Qwen worker at {args.worker_url}: {e}")

        if not args.no_warmup:
            cold = run_qwen(ctx, SENTENCES[0], eng_dir / "_warmup.wav", warmup=True)
            eng_report["cold_start"] = cold
            print(f"[qwen] cold start (incl. lazy model load): status={cold['status']} wall={cold['wall_ms']} ms synth={cold.get('synth_ms')} ms", file=sys.stderr)

        for sent in SENTENCES:
            wav_path = eng_dir / f"{sent['id']}.wav"
            res = ENGINE_HOOKS[eng](ctx, sent, wav_path, warmup=False)
            res_out = {"id": sent["id"], "emotion": sent["emotion"], "text": sent["text"], "file": str(wav_path) if res.get("status") == 200 else None, **res}
            eng_report["results"].append(res_out)
            dur = res.get("audio", {}).get("duration_s")
            rtf = round((res["synth_ms"] / 1000.0) / dur, 2) if res.get("synth_ms") and dur else None
            print(
                f"[{eng}] {sent['id']}: status={res['status']} synth={res.get('synth_ms')} ms wall={res['wall_ms']} ms "
                f"audio={dur} s rtf={rtf}" + (f" error={res['error']}" if res.get("error") else ""),
                file=sys.stderr,
            )
            if res.get("status") == 200 and not res.get("error"):
                any_ok = True

        eng_report["summary"] = summarize(eng_report["results"])
        report["engines"].append(eng_report)

    json_path = out_dir / f"timings{tag_suffix}.json"
    md_path = out_dir / f"report{tag_suffix}.md"
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    md_path.write_text(render_markdown(report), encoding="utf-8")
    print(f"wrote {json_path}\nwrote {md_path}", file=sys.stderr)
    return 0 if any_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
