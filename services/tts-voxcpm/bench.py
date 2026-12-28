#!/usr/bin/env python3
"""Benchmark harness for the Charmy VoxCPM2 worker (services/tts-voxcpm).

Talks to a running worker over HTTP, measures cold start, warm synth latency, RTF,
streaming time-to-first-audio-frame, and records nvidia-smi VRAM for the worker PID.
Writes WAVs + timings.json + a Markdown report into an output directory.

Example (worker already running on port 8766):

    uv run --project services/tts-voxcpm python services/tts-voxcpm/bench.py \
        --worker-url http://127.0.0.1:8766 --worker-pid <pid> \
        --out-dir data/voices/voxcpm-samples --suite required

Suites:
    required — the 5 Japanese lines requested for the VoxCPM2 evaluation (clone mode)
    bakeoff  — the 8 shared bake-off sentences from tools/voice/bakeoff.py (comparable with Qwen)
"""
from __future__ import annotations

import argparse
import datetime as dt
import http.client
import json
import statistics
import struct
import subprocess
import sys
import time
import urllib.error
import urllib.request
import wave
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]

REQUIRED_SENTENCES: list[dict[str, str]] = [
    {"id": "r1_shortsurprise", "label": "short: surprise", "text": "……はあ？"},
    {"id": "r2_shortresign", "label": "short: resigned", "text": "……しょうがないわね。"},
    {"id": "r3_shorttease", "label": "short: teasing", "text": "……お返事、遅いじゃない。"},
    {"id": "r4_medium", "label": "medium", "text": "そんなに机に向かってると、目も疲れるでしょ？"},
    {"id": "r5_medium2", "label": "medium 2", "text": "今日はいい天気ね。どこかに出かけたくなるわ。"},
]

BAKEOFF_SENTENCES: list[dict[str, str]] = [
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

WARMUP_TEXT = "……しょうがないわね。"


# --------------------------------------------------------------------------- #
# HTTP helpers
# --------------------------------------------------------------------------- #
def http_get_json(url: str, timeout: float = 10.0) -> dict[str, Any]:
    with urllib.request.urlopen(url, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def http_post_json(url: str, payload: dict[str, Any], timeout: float) -> tuple[int, dict[str, str], bytes]:
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, {k.lower(): v for k, v in resp.headers.items()}, resp.read()
    except urllib.error.HTTPError as e:
        return e.code, {k.lower(): v for k, v in e.headers.items()}, e.read()


def wav_info(wav_bytes: bytes) -> tuple[float, int, int]:
    """Returns (duration_s, sample_rate, channels) from RIFF/WAVE bytes."""
    import io

    with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
        sr = wf.getframerate()
        n = wf.getnframes()
        ch = wf.getnchannels()
        return n / float(sr), sr, ch


def stream_request(
    host: str, port: int, path: str, payload: dict[str, Any], timeout: float = 180.0
) -> dict[str, Any]:
    """POST payload and parse a CHARMY_STREAM_V1 response, timing first audio frame."""
    conn = http.client.HTTPConnection(host, port, timeout=timeout)
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    t0 = time.perf_counter()
    conn.request("POST", path, body=body, headers={"Content-Type": "application/json"})
    resp = conn.getresponse()
    result: dict[str, Any] = {
        "status": resp.status,
        "headers": {k.lower(): v for k, v in resp.getheaders()},
        "ttfb_ms": None,
        "ttfa_ms": None,
        "done_ms": None,
        "header": None,
        "chunks": 0,
        "pcm": bytearray(),
        "meta": None,
        "error": None,
    }
    if resp.status != 200:
        result["error"] = resp.read().decode("utf-8", "replace")
        result["done_ms"] = (time.perf_counter() - t0) * 1000.0
        conn.close()
        return result

    buf = bytearray()
    header_parsed = False
    first_byte = True
    while True:
        # read1() returns as soon as any bytes of the current HTTP chunk arrive
        # (resp.read(n) would block until n bytes accumulated and hide the true TTFA).
        data = resp.read1(65536)
        now = time.perf_counter()
        if not data:
            break
        if first_byte:
            result["ttfb_ms"] = (now - t0) * 1000.0
            first_byte = False
        buf.extend(data)
        if not header_parsed:
            nl = buf.find(b"\n")
            if nl < 0:
                continue
            line = bytes(buf[:nl]).decode("utf-8", "replace")
            del buf[: nl + 1]
            magic, _, rest = line.partition(" ")
            if magic != "CHARMY_STREAM_V1":
                result["error"] = f"unexpected stream magic: {line!r}"
                break
            result["header"] = json.loads(rest)
            header_parsed = True
        while len(buf) >= 5:
            ftype, flen = struct.unpack(">BI", buf[:5])
            if len(buf) < 5 + flen:
                break
            payload_bytes = bytes(buf[5 : 5 + flen])
            del buf[: 5 + flen]
            if ftype == 0x01:
                if result["ttfa_ms"] is None:
                    result["ttfa_ms"] = (now - t0) * 1000.0
                result["chunks"] += 1
                result["pcm"].extend(payload_bytes)
            elif ftype == 0x02:
                result["meta"] = json.loads(payload_bytes.decode("utf-8"))
            elif ftype == 0x03:
                result["error"] = payload_bytes.decode("utf-8", "replace")
    result["done_ms"] = (time.perf_counter() - t0) * 1000.0
    conn.close()
    return result


def pcm16_to_wav(pcm: bytes, sr: int) -> bytes:
    import io

    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm)
    return buf.getvalue()


def worker_vram_mib(worker_pid: int | None) -> dict[str, Any]:
    out: dict[str, Any] = {"worker_pid": worker_pid, "worker_mib": None, "gpu_used_mib": None, "gpu_total_mib": None}
    try:
        r = subprocess.run(
            ["nvidia-smi", "--query-compute-apps=pid,used_memory", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=10,
        )
        if r.returncode == 0:
            for line in r.stdout.strip().splitlines():
                parts = [p.strip() for p in line.split(",")]
                if len(parts) >= 2 and worker_pid is not None and parts[0] == str(worker_pid):
                    out["worker_mib"] = float(parts[1])
    except Exception as e:  # noqa: BLE001
        out["error"] = str(e)
    try:
        r = subprocess.run(
            ["nvidia-smi", "--query-gpu=memory.used,memory.total", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=10,
        )
        if r.returncode == 0:
            used, total = [float(x.strip()) for x in r.stdout.strip().splitlines()[0].split(",")]
            out["gpu_used_mib"] = used
            out["gpu_total_mib"] = total
    except Exception:  # noqa: BLE001
        pass
    return out


# --------------------------------------------------------------------------- #
# Benchmark runner
# --------------------------------------------------------------------------- #
def run_suite(args: argparse.Namespace, sentences: list[dict[str, str]], out_dir: Path, ref: dict[str, Any]) -> dict[str, Any]:
    url = args.worker_url.rstrip("/")
    from urllib.parse import urlparse

    parsed = urlparse(url)
    host = parsed.hostname or "127.0.0.1"
    port = parsed.port or 80
    out_dir.mkdir(parents=True, exist_ok=True)
    payload_base: dict[str, Any] = {"language": "Japanese", "mode": "clone"}
    if ref.get("audio"):
        payload_base["ref_audio"] = ref["audio"]
    if ref.get("text"):
        payload_base["ref_text"] = ref["text"]

    health_before = http_get_json(f"{url}/health")
    result: dict[str, Any] = {
        "generated_at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "engine": "voxcpm2",
        "worker_url": url,
        "reference": ref,
        "health_before": health_before,
        "vram_before": worker_vram_mib(args.worker_pid),
        "cold_start": None,
        "warmup": None,
        "items": [],
    }
    timeouts = args.timeout

    # --- cold start (includes lazy model load on a freshly started worker) --- #
    if args.cold_start:
        payload = {**payload_base, "text": args.cold_text}
        t0 = time.perf_counter()
        status, headers, body = http_post_json(f"{url}/synthesize", payload, timeout=timeouts)
        wall_ms = (time.perf_counter() - t0) * 1000.0
        cold: dict[str, Any] = {"status": status, "wall_ms": round(wall_ms, 1)}
        if status == 200:
            dur, sr, ch = wav_info(body)
            cold.update(
                {
                    "synth_ms": float(headers.get("x-synth-ms", "nan")),
                    "gen_ms": float(headers.get("x-gen-ms", "nan")),
                    "prompt_ms": float(headers.get("x-clone-prompt-ms", "nan")),
                    "total_ms": float(headers.get("x-total-ms", "nan")),
                    "audio_s": round(dur, 3),
                    "sample_rate": sr,
                    "channels": ch,
                    "bytes": len(body),
                    "rtf_synth_incl_load": round(float(headers.get("x-synth-ms", "nan")) / 1000.0 / dur, 3) if dur else None,
                    "rtf_total_wall": round(wall_ms / 1000.0 / dur, 3) if dur else None,
                }
            )
            (out_dir / "cold_start.wav").write_bytes(body)
        else:
            cold["detail"] = body.decode("utf-8", "replace")[:2000]
        result["cold_start"] = cold
        result["vram_after_cold"] = worker_vram_mib(args.worker_pid)
        if status != 200:
            result["health_after"] = http_get_json(f"{url}/health")
            return result

    # --- warmup --- #
    wpayload = {**payload_base, "text": WARMUP_TEXT}
    t0 = time.perf_counter()
    status, headers, body = http_post_json(f"{url}/synthesize", wpayload, timeout=timeouts)
    wall_ms = (time.perf_counter() - t0) * 1000.0
    warm: dict[str, Any] = {"status": status, "wall_ms": round(wall_ms, 1)}
    if status == 200:
        dur, sr, _ = wav_info(body)
        warm.update(
            {
                "synth_ms": float(headers.get("x-synth-ms", "nan")),
                "gen_ms": float(headers.get("x-gen-ms", "nan")),
                "prompt_ms": float(headers.get("x-clone-prompt-ms", "nan")),
                "audio_s": round(dur, 3),
                "sample_rate": sr,
                "rtf": round(float(headers.get("x-synth-ms", "nan")) / 1000.0 / dur, 3) if dur else None,
            }
        )
        (out_dir / "warmup.wav").write_bytes(body)
    else:
        warm["detail"] = body.decode("utf-8", "replace")[:2000]
    result["warmup"] = warm
    if status != 200:
        result["health_after"] = http_get_json(f"{url}/health")
        return result

    # --- sentences --- #
    for s in sentences:
        payload = {**payload_base, "text": s["text"]}
        entry: dict[str, Any] = {
            "id": s["id"],
            "label": s.get("label", s.get("emotion", "")),
            "text": s["text"],
            "runs": [],
            "stream_runs": [],
        }
        wav_path = out_dir / f"{s['id']}.wav"
        for r in range(args.runs):
            t0 = time.perf_counter()
            status, headers, body = http_post_json(f"{url}/synthesize", payload, timeout=timeouts)
            wall_ms = (time.perf_counter() - t0) * 1000.0
            run: dict[str, Any] = {"run": r, "status": status, "wall_ms": round(wall_ms, 1)}
            if status == 200:
                dur, sr, ch = wav_info(body)
                synth_ms = float(headers.get("x-synth-ms", "nan"))
                gen_ms = float(headers.get("x-gen-ms", "nan"))
                prompt_ms = float(headers.get("x-clone-prompt-ms", "nan"))
                run.update(
                    {
                        "synth_ms": round(synth_ms, 2),
                        "gen_ms": round(gen_ms, 2),
                        "prompt_ms": round(prompt_ms, 2),
                        "total_ms": round(float(headers.get("x-total-ms", "nan")), 2),
                        "audio_s": round(dur, 3),
                        "sample_rate": sr,
                        "channels": ch,
                        "bytes": len(body),
                        "rtf": round(synth_ms / 1000.0 / dur, 3) if dur else None,
                        "server_rtf": headers.get("x-rtf"),
                        "engine": headers.get("x-engine"),
                    }
                )
                if r == args.runs - 1:
                    wav_path.write_bytes(body)
                    entry["file"] = str(wav_path)
            else:
                run["detail"] = body.decode("utf-8", "replace")[:2000]
            entry["runs"].append(run)

        # streaming runs
        if args.stream_runs > 0:
            for r in range(args.stream_runs):
                sr_res = stream_request(host, port, "/synthesize_stream", payload, timeout=timeouts)
                srun: dict[str, Any] = {
                    "run": r,
                    "status": sr_res["status"],
                    "ttfb_ms": round(sr_res["ttfb_ms"], 2) if sr_res["ttfb_ms"] is not None else None,
                    "ttfa_ms": round(sr_res["ttfa_ms"], 2) if sr_res["ttfa_ms"] is not None else None,
                    "done_ms": round(sr_res["done_ms"], 2) if sr_res["done_ms"] is not None else None,
                    "chunks": sr_res["chunks"],
                    "meta": sr_res["meta"],
                    "error": sr_res["error"],
                    "content_type": sr_res["headers"].get("content-type"),
                    "transfer_encoding": sr_res["headers"].get("transfer-encoding"),
                }
                sr_val = None
                if sr_res["header"]:
                    sr_val = int(sr_res["header"].get("sample_rate", 48000))
                    srun["header"] = sr_res["header"]
                if sr_res["pcm"] and sr_val:
                    pcm_dur = len(sr_res["pcm"]) / 2.0 / sr_val
                    srun["audio_s"] = round(pcm_dur, 3)
                    if sr_res["ttfa_ms"] is not None and sr_res["meta"]:
                        srun["rtf_after_first_chunk"] = round(
                            (sr_res["done_ms"] - sr_res["ttfa_ms"]) / 1000.0 / max(pcm_dur - (sr_res["ttfa_ms"] / 1000.0), 0.001), 3
                        )
                    if r == args.stream_runs - 1:
                        spath = out_dir / f"{s['id']}.stream.wav"
                        spath.write_bytes(pcm16_to_wav(bytes(sr_res["pcm"]), sr_val))
                        srun["file"] = str(spath)
                entry["stream_runs"].append(srun)

        # summarise (median of warm runs; first run singled out too)
        ok_runs = [r for r in entry["runs"] if r["status"] == 200]
        if ok_runs:
            last = ok_runs[-1]
            entry["summary"] = {
                "status": 200,
                "synth_ms": statistics.median([r["synth_ms"] for r in ok_runs]),
                "gen_ms": statistics.median([r["gen_ms"] for r in ok_runs]),
                "prompt_ms": statistics.median([r["prompt_ms"] for r in ok_runs]),
                "wall_ms": statistics.median([r["wall_ms"] for r in ok_runs]),
                "audio_s": last["audio_s"],
                "sample_rate": last["sample_rate"],
                "rtf": round(statistics.median([r["rtf"] for r in ok_runs]), 3),
                "rtf_min": min(r["rtf"] for r in ok_runs),
                "rtf_max": max(r["rtf"] for r in ok_runs),
                "first_run_wall_ms": entry["runs"][0]["wall_ms"],
                "first_run_rtf": entry["runs"][0]["rtf"],
            }
        else:
            entry["summary"] = {"status": entry["runs"][0]["status"], "detail": entry["runs"][0].get("detail")}
        ok_stream = [r for r in entry["stream_runs"] if r["status"] == 200 and r["error"] is None and r["ttfa_ms"] is not None]
        if ok_stream:
            entry["stream_summary"] = {
                "ttfa_ms": statistics.median([r["ttfa_ms"] for r in ok_stream]),
                "done_ms": statistics.median([r["done_ms"] for r in ok_stream]),
                "audio_s": ok_stream[-1].get("audio_s"),
                "chunks": ok_stream[-1].get("chunks"),
                "server_first_chunk_ms": (ok_stream[-1].get("meta") or {}).get("first_chunk_ms"),
                "server_synth_ms": (ok_stream[-1].get("meta") or {}).get("synth_ms"),
                "server_rtf": (ok_stream[-1].get("meta") or {}).get("rtf"),
            }
        result["items"].append(entry)

    result["vram_after"] = worker_vram_mib(args.worker_pid)
    result["health_after"] = http_get_json(f"{url}/health")
    # keep timings.json compact: drop huge pcm/bytes fields (already not stored)
    (out_dir / "timings.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result


def summarize(result: dict[str, Any]) -> dict[str, Any]:
    items = result["items"]
    ok = [i for i in items if i.get("summary", {}).get("status") == 200]
    s = {"n": len(items), "ok": len(ok)}
    if ok:
        s["rtf_mean"] = round(statistics.mean(i["summary"]["rtf"] for i in ok), 3)
        s["rtf_min"] = min(i["summary"]["rtf"] for i in ok)
        s["rtf_max"] = max(i["summary"]["rtf"] for i in ok)
        s["synth_ms_mean"] = round(statistics.mean(i["summary"]["synth_ms"] for i in ok), 1)
        s["audio_s_sum"] = round(sum(i["summary"]["audio_s"] for i in ok), 2)
        streams = [i["stream_summary"]["ttfa_ms"] for i in ok if "stream_summary" in i]
        if streams:
            s["ttfa_ms_mean"] = round(statistics.mean(streams), 1)
            s["ttfa_ms_min"] = min(streams)
            s["ttfa_ms_max"] = max(streams)
        s["sample_rate"] = ok[0]["summary"]["sample_rate"]
    return s


def write_report(result: dict[str, Any], path: Path, title: str) -> None:
    s = summarize(result)
    items = result["items"]
    lines = [f"# {title}", ""]
    lines.append(f"- Generated: {result['generated_at']}")
    lines.append(f"- Worker: {result['worker_url']} (engine `voxcpm2`)")
    m = result["health_before"].get("models", {})
    m_after = (result.get("health_after") or {}).get("models", {})
    if m_after.get("dtype"):
        m = {**m, "dtype": m_after["dtype"], "device": m_after.get("device", m.get("device"))}
    lines.append(
        f"- Config: repo={m.get('repo')} device={m.get('device')} dtype={m.get('dtype')} "
        f"sample_rate={m.get('sample_rate')} optimize={m.get('optimize')} "
        f"timesteps={m.get('inference_timesteps')} cfg_value={m.get('cfg_value')} "
        f"load_denoiser={m.get('load_denoiser')} cache_prompt={m.get('cache_prompt')}"
    )
    ref = result.get("reference", {})
    lines.append(f"- Reference audio: `{ref.get('audio')}`")
    lines.append(f"- Reference text: {ref.get('text')}")
    cold = result.get("cold_start")
    if cold:
        lines.append(
            f"- Cold start (first request incl. lazy load/compile/warmup): status {cold.get('status')}, "
            f"wall {cold.get('wall_ms')} ms, X-Total-Ms {cold.get('total_ms')} ms, X-Synth-Ms {cold.get('synth_ms')} ms, "
            f"audio {cold.get('audio_s')} s"
        )
    else:
        lines.append("- Cold start: (not measured in this run — worker was already loaded)")
        if m_after.get("load_ms"):
            lines.append(f"  - model load_ms reported by /health: {m_after.get('load_ms')} (includes torch.compile warmup + default prompt cache warmup)")
    w = result.get("warmup") or {}
    if w:
        lines.append(f"- Warmup request: status {w.get('status')}, X-Synth-Ms {w.get('synth_ms')} ms, audio {w.get('audio_s')} s, RTF {w.get('rtf')}")
    vb, va = result.get("vram_before") or {}, result.get("vram_after") or result.get("vram_after_cold") or {}
    lines.append(
        f"- VRAM (nvidia-smi): before worker {vb.get('worker_mib')} MiB / GPU used {vb.get('gpu_used_mib')} MiB; "
        f"after worker {va.get('worker_mib')} MiB / GPU used {va.get('gpu_used_mib')} MiB (total {va.get('gpu_total_mib')} MiB)"
    )
    lines.append(
        f"- Summary: {s.get('ok', 0)}/{s.get('n', 0)} ok, RTF mean {s.get('rtf_mean')} "
        f"(min {s.get('rtf_min')}, max {s.get('rtf_max')}), synth mean {s.get('synth_ms_mean')} ms, "
        f"audio total {s.get('audio_s_sum')} s, sample rate {s.get('sample_rate')}"
    )
    if "ttfa_ms_mean" in s:
        lines.append(
            f"- Streaming time-to-first-audio (client, from request start): mean {s['ttfa_ms_mean']} ms "
            f"(min {s['ttfa_ms_min']}, max {s['ttfa_ms_max']})"
        )
    lines += ["", "## Non-streaming `/synthesize`", ""]
    lines.append("| id | text | status | synth ms | gen ms | prompt ms | wall ms | audio s | RTF | stream TTFA ms | stream end ms | file |")
    lines.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|")
    for i in items:
        sm = i.get("summary", {})
        ss = i.get("stream_summary", {})
        text = i["text"].replace("|", "\\|")
        if sm.get("status") == 200:
            lines.append(
                f"| {i['id']} | {text} | 200 | {sm['synth_ms']:.1f} | {sm['gen_ms']:.1f} | {sm['prompt_ms']:.1f} | "
                f"{sm['wall_ms']:.1f} | {sm['audio_s']:.2f} | {sm['rtf']:.3f} | "
                f"{ss.get('ttfa_ms', '—') if ss else '—'} | {round(ss['done_ms'], 1) if ss else '—'} | "
                f"`{Path(i.get('file', '')).name}` |"
            )
        else:
            lines.append(f"| {i['id']} | {text} | {sm.get('status')} | — | — | — | — | — | — | — | — | error: {str(sm.get('detail', ''))[:120]} |")
    lines += ["", "Notes:", "- RTF = synth seconds / audio seconds (`X-Synth-Ms` excludes lazy model load; warm runs median).", "- `stream TTFA` is client-measured wall time from POST to first audio frame of `/synthesize_stream` (includes network + prompt-cache hit).", "- Listening quality (timbre similarity, naturalness) has NOT been judged automatically."]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description="Benchmark the Charmy VoxCPM2 worker")
    ap.add_argument("--worker-url", default="http://127.0.0.1:8766")
    ap.add_argument("--worker-pid", type=int, default=None)
    ap.add_argument("--out-dir", default=str(REPO_ROOT / "data" / "voices" / "voxcpm-samples"))
    ap.add_argument("--suite", choices=["required", "bakeoff"], default="required")
    ap.add_argument("--runs", type=int, default=2, help="warm non-streaming runs per sentence (median reported)")
    ap.add_argument("--stream-runs", type=int, default=2, help="streaming runs per sentence (0 disables)")
    ap.add_argument("--cold-start", action="store_true", help="first request on a freshly started worker (no cold-start request sent before)")
    ap.add_argument("--cold-text", default="……しょうがないわね。")
    ap.add_argument("--ref-audio", default=None, help="reference wav (default: omit -> worker placeholder)")
    ap.add_argument("--ref-text", default=None, help="reference transcript (default: read placeholder ref_ja.txt)")
    ap.add_argument("--timeout", type=float, default=600.0)
    ap.add_argument("--report", default=None)
    args = ap.parse_args()

    out_dir = Path(args.out_dir)
    ref: dict[str, Any] = {}
    if args.ref_audio:
        ref["audio"] = args.ref_audio
        if args.ref_text is not None:
            ref["text"] = args.ref_text
    else:
        placeholder_dir = REPO_ROOT / "data" / "voices" / "placeholder"
        ref["audio"] = str(placeholder_dir / "ref_ja.wav")
        ref["text"] = (placeholder_dir / "ref_ja.txt").read_text(encoding="utf-8").strip()
        ref["note"] = "placeholder passed explicitly (or omit ref_audio to test worker default)"

    sentences = REQUIRED_SENTENCES if args.suite == "required" else BAKEOFF_SENTENCES
    result = run_suite(args, sentences, out_dir, ref)
    write_report(result, Path(args.report) if args.report else out_dir / "report.md", f"VoxCPM2 {args.suite} benchmark")
    print(json.dumps({"suite": args.suite, "summary": summarize(result), "cold_start": result.get("cold_start"), "warmup": result.get("warmup"), "vram_before": result.get("vram_before"), "vram_after": result.get("vram_after") or result.get("vram_after_cold")}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
