# Charmy TTS worker — VoxCPM2 (zero-shot clone + streaming)

Second local Japanese TTS engine for Charmy: **[openbmb/VoxCPM2](https://huggingface.co/openbmb/VoxCPM2)**
(Apache-2.0, 2B params, 30 languages incl. Japanese & Polish, 48 kHz output, zero-shot voice cloning,
optional style prompt, streaming). It lives only in `services/tts-voxcpm/` with its own `uv` env
(Python 3.12, `.python-version`). Implemented as an alternative/augmentation to the Qwen3-TTS 0.6B
worker in `services/tts-qwen/` and compatible with `.docs/CONTRACT.md` §5.

| Endpoint | Description |
|---|---|
| `GET /health` | `{"ok": true, "engine": "voxcpm2", "loaded": bool, "models": {...}}` |
| `POST /synthesize` | JSON body → `200 audio/wav` (PCM16 mono, 48 kHz) + timing headers |
| `POST /synthesize_stream` | JSON body → `200` chunked `CHARMY_STREAM_V1` (header line + framed PCM16 chunks + end trailer) |
| `POST /unload` | Drops the model, clears the prompt cache, frees VRAM (returns `{"ok": true, "loaded": false}`) |

## TL;DR measured on this machine (RTX 5070 Ti 16 GB, driver 615, `optimize=True`, `timesteps=10`, `cfg_value=2.0`)

- Warm synthesis **RTF ≈ 0.33–0.36** (Qwen3-TTS 0.6B clone baseline: 0.75–0.81) — about **2.2× faster**.
- **Streaming works**: first audio chunk **~37–42 ms** after POST when the reference prompt is cached
  (default reference is pre-warmed on model load). Full line ends in 0.5–1.8 s for the 5 test lines.
- VRAM **~6.9 GB** (Qwen 0.6B: ~3 GB). Model download **~4.7 GB**. Output **48 kHz PCM16 mono** (Qwen: 24 kHz).
- Cold start: **~16 s** with a warm `torch.compile` disk cache (loader 14.5 s incl. compile-cache load,
  prompt warmup 0.43 s); **~80 s** the very first time (45 s Triton/inductor compile + model load);
  `CHARMY_VOXCPM_OPTIMIZE=0` loads in ~9 s but needs ~7 s extra on the first generation and is slower warm (RTF ~0.40).
- Listening quality (timbre similarity, naturalness, Japanese accent) has **not** been evaluated by ear yet.

## Setup

Requirements: Linux, NVIDIA GPU (tested on RTX 5070 Ti, compute capability 12.0), recent driver,
`uv`, ~10 GB free disk (venv ~7 GB + model 4.7 GB). No system `nvcc` is needed: PyTorch's CUDA 13.0
wheels and Triton ship their own toolchain.

```bash
# from repo root; creates services/tts-voxcpm/.venv with Python 3.12
uv sync --project services/tts-voxcpm
```

`pyproject.toml` pins `voxcpm==2.0.3`, `torch==2.11.0`, `torchaudio==2.11.0` (matched pair).
Why these pins:

- `torch 2.16` (latest on PyPI) **removed `torch.jit.script`**, which `voxcpm 2.0.3` imports at module
  import (`AttributeError: module 'torch.jit' has no attribute 'script'`). `torch 2.11.0+cu130` is the
  newest matched torch/torchaudio pair that still has it and works on Blackwell (sm_120).
- `torch`/`torchaudio` resolve from PyPI (CUDA 13.0 wheels bundled); in the tested env `uv.lock` locks
  `torch 2.11.0+cu130`, `torchaudio 2.11.0+cu130`, `transformers 5.27.1`, `triton 3.6.0`.
- The `voxcpm` package pulls large optional deps (gradio, funasr, modelscope, datasets, …) because its
  metadata requires them; they are unused by the worker. The worker only needs `voxcpm`, torch,
  torchaudio, transformers, librosa/soundfile, fastapi/uvicorn, numpy.

Models are downloaded on first load from Hugging Face into `~/.cache/huggingface/hub` (public repo,
no token). To pre-download:

```bash
uv run --project services/tts-voxcpm python -c "from huggingface_hub import snapshot_download; print(snapshot_download('openbmb/VoxCPM2'))"
```

## Run

> **Important about the contract command from the repo root.** `uv run --project <dir>` does not
> change the current directory. The repo root contains `worker.py -> services/tts-qwen/worker.py`
> (the Qwen worker symlink, outside this service's ownership), so the literal
> `uv run --project services/tts-voxcpm python worker.py …` from the repo root starts the **Qwen**
> worker script with the VoxCPM venv (and would fail on import). Use one of the forms below; if the
> integrator wants the literal root command to point at VoxCPM2, retarget the root symlink with
> `ln -sfn services/tts-voxcpm/worker.py worker.py` (Qwen then remains available via its explicit path).

```bash
# from repo root (recommended; verified)
uv run --project services/tts-voxcpm python services/tts-voxcpm/worker.py --host 127.0.0.1 --port 8766

# or from the service directory (verified equivalent)
cd services/tts-voxcpm && uv run python worker.py --host 127.0.0.1 --port 8766
```

Logs go to **stderr**. Startup is fast (<2 s) because the model is lazy-loaded on the first request
(unless `CHARMY_VOXCPM_PRELOAD=1`). A single lock serialises model loading and inference (streaming
holds it until the stream ends), so `/health` stays responsive while blocking calls run in a threadpool.

### Smoke test

```bash
curl -s http://127.0.0.1:8766/health

# Non-streaming; mode "custom" without ref_audio uses the placeholder reference
curl -sS -D - -o /tmp/out.wav http://127.0.0.1:8766/synthesize \
  -H 'Content-Type: application/json' \
  -d '{"text":"……はあ？","language":"Japanese","mode":"custom","speaker":null,"instruct":null,"ref_audio":null,"ref_text":null,"stream":false}'

# Clone with explicit reference + transcript
curl -sS -D - -o /tmp/clone.wav http://127.0.0.1:8766/synthesize \
  -H 'Content-Type: application/json' \
  -d "{\"text\":\"……しょうがないわね。\",\"language\":\"Japanese\",\"mode\":\"clone\",\"ref_audio\":\"$PWD/data/voices/placeholder/ref_ja.wav\",\"ref_text\":\"$(cat data/voices/placeholder/ref_ja.txt)\"}"

# Streaming with the style prefix
curl -sS -N -o /tmp/stream.bin http://127.0.0.1:8766/synthesize_stream \
  -H 'Content-Type: application/json' \
  -d '{"text":"今日はいい天気ね。どこかに出かけたくなるわ。","mode":"clone","instruct":"cheerful, slightly teasing tone"}'

curl -s -X POST http://127.0.0.1:8766/unload -H 'Content-Type: application/json' -d '{}'
```

## API

### `POST /synthesize` (non-streaming, full WAV)

Request JSON:

```json
{
  "text": "……はあ？",
  "language": "Japanese",
  "mode": "custom",
  "speaker": null,
  "instruct": null,
  "ref_audio": "data/voices/placeholder/ref_ja.wav",
  "ref_text": "こんにちは、…",
  "stream": false
}
```

| Field | Rules |
|---|---|
| `text` | required, non-empty string (whitespace-trimmed) |
| `language` | optional string, default `"Japanese"`. **Ignored** — VoxCPM2 infers the language from the text (30 languages supported). |
| `mode` | `"custom"` (default) or `"clone"`. VoxCPM2 has **no built-in speaker**, so both modes clone. `"custom"`/no `ref_audio` uses the default placeholder reference. |
| `speaker` | string or null — ignored (kept for contract compatibility). |
| `instruct` | optional style string. If non-empty it is prepended to the text as a VoxCPM2 style prompt: `(cheerful, slightly teasing tone)` + text (outer parentheses added if missing). |
| `ref_audio` | local path (absolute, relative to cwd or repo root), `file://`, or `http(s)://` URL (downloaded once to `/tmp/charmy-voxcpm-refs/`). `null`/empty → default placeholder `data/voices/placeholder/ref_ja.wav`. Missing file → `400`. |
| `ref_text` | transcript of `ref_audio`. When present → **“ultimate cloning”** (`prompt_wav_path` + `prompt_text` + `reference_wav_path`). When absent → reference-only cloning (timbre only, lower similarity). If `ref_audio` is the placeholder and `ref_text` is absent/empty, the worker automatically reads `data/voices/placeholder/ref_ja.txt`. |
| `stream` | accepted and ignored here; use `/synthesize_stream`. |

If no reference is given and the placeholder WAV is missing, the response is
`400 {"detail": "no 'ref_audio' provided and the default placeholder reference does not exist: …"}`.

Success: `200`, `Content-Type: audio/wav`, RIFF/WAVE PCM16 mono at the model's native rate (48 000 Hz
for VoxCPM2), `Cache-Control: no-store`, and headers:

| Header | Meaning |
|---|---|
| `X-Synth-Ms` | prompt-build (0 on cache hit) + generation time, excludes lazy model load |
| `X-Gen-Ms` | generation only |
| `X-Clone-Prompt-Ms` | reference prompt feature build time (`0.00` on cache hit) |
| `X-Total-Ms` | full time inside the engine lock incl. model load on first request |
| `X-Sample-Rate` | output sample rate (48000) |
| `X-Engine` | `voxcpm2` |
| `X-Audio-Seconds` | audio duration |
| `X-RTF` | `X-Synth-Ms/1000 / audio_seconds` |
| `X-Mode`, `X-Ref-Mode`, `X-Ref-Source`, `X-Timesteps`, `X-Cfg-Value` | informational (`X-Ref-Mode` = `ultimate` or `reference_only`; `X-Ref-Source` = `default`, `request`, `url`) |

Errors: `400` for invalid JSON / missing `text` / bad `mode` / missing `ref_audio` file / placeholder missing;
`500 {"detail": "synthesis failed: …"}` for model/inference failures (including CUDA OOM).

### `POST /synthesize_stream` (streaming, `CHARMY_STREAM_V1`)

Same JSON body and validation as `/synthesize`. The model is loaded **before** the `200` is committed, so a
model-load failure is a normal `500 {"detail": …}` JSON. Bad requests → `400` JSON as above.

On success: `200`, `Content-Type: application/octet-stream`, `Transfer-Encoding: chunked`,
headers `X-Charmy-Stream: v1`, `X-Stream-Protocol: charmy-stream-v1`, `X-Engine: voxcpm2`,
`X-Sample-Rate: 48000`, `X-Accel-Buffering: no`, `Cache-Control: no-store`. Body format:

```
CHARMY_STREAM_V1 {"charmy_stream":"v1","engine":"voxcpm2","format":"pcm16","channels":1,"sample_rate":48000,"mode":"clone","ref_mode":"ultimate","ref_source":"default","timesteps":10,"cfg_value":2.0}\n
<frame><frame>…<frame>
```

- The first bytes are one UTF-8 line starting with `CHARMY_STREAM_V1 ` followed by a JSON header object
  and `\n` (sent immediately, before synthesis starts).
- Every following unit is a binary frame: `type: u8` + `length: u32 big-endian` + `payload[length]`.

| Type | Payload | Meaning |
|---|---|---|
| `0x01` | PCM16 little-endian mono samples | audio chunk. VoxCPM2 yields one patch per sampling step ≈ **0.16 s / 7 680 samples / 15 360 bytes** per frame. Playable/concatenable as streaming audio; ~300–400 such frames max for long lines. |
| `0x02` | JSON (UTF-8) | end trailer: `{"event":"end","sample_rate":48000,"chunks":N,"audio_seconds":…,"first_chunk_ms":…,"gen_ms":…,"synth_ms":…,"clone_prompt_ms":…,"total_ms":…,"rtf":…,"timesteps":…,"cfg_value":…}` |
| `0x03` | JSON (UTF-8) | terminal error frame `{"detail":"streaming synthesis failed: …"}` (e.g. corrupt reference audio, CUDA OOM mid-stream). HTTP status is already 200 at this point. |

A stream always ends with either a `0x02` or a `0x03` frame. Client disconnect closes the generator,
which closes the model generator and releases the engine lock.

#### Minimal Python client (plays raw PCM progressively with `sounddevice` or `aplay`)

```python
import http.client, json, struct, subprocess

def stream_pcm(host="127.0.0.1", port=8766, payload=None, player_cmd=None):
    conn = http.client.HTTPConnection(host, port, timeout=180)
    body = json.dumps(payload, ensure_ascii=False).encode()
    conn.request("POST", "/synthesize_stream", body=body, headers={"Content-Type": "application/json"})
    resp = conn.getresponse()
    if resp.status != 200:
        raise RuntimeError(resp.read().decode())
    buf = bytearray()
    header = None
    player = subprocess.Popen(player_cmd, stdin=subprocess.PIPE) if player_cmd else None
    while True:
        data = resp.read1(65536)          # read1: returns as soon as bytes arrive
        if not data:
            break
        buf.extend(data)
        if header is None:
            nl = buf.find(b"\n")
            if nl < 0:
                continue
            magic, _, rest = bytes(buf[:nl]).decode().partition(" ")
            assert magic == "CHARMY_STREAM_V1"
            header = json.loads(rest)
            del buf[: nl + 1]
        while len(buf) >= 5:
            ftype, flen = struct.unpack(">BI", buf[:5])
            if len(buf) < 5 + flen:
                break
            payload_bytes = bytes(buf[5 : 5 + flen])
            del buf[: 5 + flen]
            if ftype == 0x01:
                if player:
                    player.stdin.write(payload_bytes); player.stdin.flush()
            elif ftype == 0x02:
                print("end", json.loads(payload_bytes))
            elif ftype == 0x03:
                raise RuntimeError(payload_bytes.decode())
    if player:
        player.stdin.close(); player.wait()
    conn.close()

# e.g. play through aplay (48 kHz, mono, s16le):
# stream_pcm(payload={"text": "……はあ？", "mode": "clone"}, player_cmd=["aplay", "-q", "-t", "raw", "-f", "S16_LE", "-r", "48000", "-c", "1"])
```

FastAPI/uvicorn moves the sync generator through a threadpool and flushes every `yield`; the client
sees the header line ~1 ms after POST and the first audio frame ~37–42 ms after POST (see measurements).
The stream can also be assembled into a WAV by concatenating all `0x01` payloads and wrapping with a
PCM16 mono header at `header["sample_rate"]` (that is what `bench.py` does for `*.stream.wav`).

## Configuration (environment variables)

| Variable | Default | Description |
|---|---|---|
| `CHARMY_VOXCPM_MODEL` | `openbmb/VoxCPM2` | HF repo id or local model directory |
| `CHARMY_VOXCPM_DEVICE` | auto (`cuda` if available) | `cuda`, `cuda:0`, `cpu`, `auto` |
| `CHARMY_VOXCPM_OPTIMIZE` | `1` | `torch.compile` (`reduce-overhead`) on LM/encoder/diffusion; `0` = eager (less VRAM, slower warm, slower first chunk) |
| `CHARMY_VOXCPM_LOAD_DENOISER` | `0` | VoxCPM2 denoiser (ZipEnhancer, downloads from ModelScope) — not needed for clean refs |
| `CHARMY_VOXCPM_CFG_VALUE` | `2.0` | classifier-free guidance (model default; no speed effect) |
| `CHARMY_VOXCPM_TIMESTEPS` | `10` | diffusion steps (fewer = faster at ~0.01 RTF/step below 8, quality effect not assessed) |
| `CHARMY_VOXCPM_MAX_LEN` | `4096` | max generated patches (0.16 s audio each) |
| `CHARMY_VOXCPM_NORMALIZE` | `0` | VoxCPM text normalization (would bypass the prompt-cache fast path and requires extra deps) |
| `CHARMY_VOXCPM_RETRY_BADCASE` | `1` | retry pathological long generations (non-streaming only; streaming forces it off) |
| `CHARMY_VOXCPM_STREAM_PREFIX_LEN` | `4` | VoxCPM2 streaming context patches |
| `CHARMY_VOXCPM_CACHE_PROMPT` | `1` | cache reference prompt features per (clip mtime/size, transcript, mode); max 4 entries |
| `CHARMY_VOXCPM_WARM_DEFAULT_PROMPT` | `1` | pre-build the placeholder reference prompt during model load so the first default-voice request streams in ~40 ms |
| `CHARMY_VOXCPM_PLACEHOLDER_AUDIO` | `<repo>/data/voices/placeholder/ref_ja.wav` | default reference when `ref_audio` is null |
| `CHARMY_VOXCPM_PLACEHOLDER_TEXT` | `<repo>/data/voices/placeholder/ref_ja.txt` | transcript for the placeholder |
| `CHARMY_VOXCPM_PRELOAD` | `0` | `1` loads the model during startup |
| `CHARMY_VOXCPM_LOCAL_ONLY` | `0` | `1` disables Hugging Face Hub network checks (`local_files_only=True`) |
| `CHARMY_VOXCPM_HF_HOME` / `CHARMY_TTS_HF_HOME` | unset | sets `HF_HOME` before importing HF libraries |
| `CHARMY_TTS_HOST`, `CHARMY_TTS_PORT`, `CHARMY_TTS_LOG_LEVEL` | `127.0.0.1`, `8766`, `info` | CLI defaults |

The worker also sets `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True` by default (before CUDA init) to
reduce allocator fragmentation.

## Benchmarks (real measurements, 2026-12-28)

Environment: RTX 5070 Ti 16 303 MiB, driver 615.71.09, `torch 2.11.0+cu130`, `torchaudio 2.11.0+cu130`,
`voxcpm 2.0.3`, `transformers 5.27.1`. Reference: `data/voices/placeholder/ref_ja.wav` (8.32 s, 24 kHz
mono, synthetic Japanese female from Qwen3-TTS Ono_Anna) + `data/voices/placeholder/ref_ja.txt`.
Default config: **clone mode (ultimate: prompt wav + transcript + reference wav), optimize=1, timesteps=10,
cfg=2.0, prompt cache on, warm default prompt on**. Two warm runs + two streaming runs per line; medians shown.

### Required Japanese lines — non-streaming `/synthesize`

| id | text | status | X-Synth-Ms | audio s | RTF | sample rate | file |
|---|---|---|---:|---:|---:|---:|---|
| r1_shortsurprise | ……はあ？ | 200 | 429.3 | 1.12 | 0.335 | 48000 | `r1_shortsurprise.wav` |
| r2_shortresign | ……しょうがないわね。 | 200 | 461.1 | 1.28 | 0.339 | 48000 | `r2_shortresign.wav` |
| r3_shorttease | ……お返事、遅いじゃない。 | 200 | 968.2 | 3.20 | 0.345 | 48000 | `r3_shorttease.wav` |
| r4_medium | そんなに机に向かってると、目も疲れるでしょ？ | 200 | 1354.4 | 4.00 | 0.352 | 48000 | `r4_medium.wav` |
| r5_medium2 | 今日はいい天気ね。どこかに出かけたくなるわ。 | 200 | 1604.4 | 4.96 | 0.364 | 48000 | `r5_medium2.wav` |

- Summary: 5/5 OK, RTF mean **0.347** (min 0.335, max 0.364), synth mean 963.5 ms, total audio 14.56 s.
- Prompt build (first request only, 8.3 s reference): 425 ms on the cold load; 0.00 ms afterwards (cache hit).
- Cold start (first request on fresh worker, includes lazy load + compile-cache load + prompt warmup):
  **16.1 s wall** (load 14.48 s + synth 0.55 s). Very first run on a machine without the compile cache:
  load 76.5 s (≈45 s compile) + prompt build 0.93 s + gen 0.54 s → **~80 s**.
- Output is stochastic: repeated runs of the same line produce different durations (e.g. r1: 1.12–3.20 s,
  r3: 2.24–3.20 s) and prosody. All WAVs are valid RIFF/WAVE PCM16 mono 48 kHz, non-silent, no clipping.

### Streaming `/synthesize_stream`

| id | status | stream TTFA (client, ms) | server first_chunk_ms | stream end (ms) | chunks | audio s | server synth ms |
|---|---|---:|---:|---:|---:|---:|---:|
| r1_shortsurprise | 200 | 39.7 | 38.7 | 936 | 12–20 | 1.92–3.20 | 693–1177 |
| r2_shortresign | 200 | 37.8 | 36.8 | 514 | 9 | 1.44 | 513–514 |
| r3_shorttease | 200 | 37.4 | 36.2 | 814 | 14 | 2.24 | 811–814 |
| r4_medium | 200 | 40.1 | 40.3 | 1462–1518 | 23–25 | 3.68–4.00 | 1404–1517 |
| r5_medium2 | 200 | 40.2 | 38.7 | 1467–1712 | 24–28 | 3.84–4.48 | 1466–1711 |

- **Time to first audio: mean 39.0 ms, min 37.4 ms, max 40.2 ms** (client wall clock from POST to first
  PCM16 frame; header line arrives at ~1 ms). This is with the prompt cache warm (built at load or by a
  previous request). For a *new* `ref_audio`/`ref_text` pair, the first streaming call additionally pays
  the prompt build (~0.35–0.9 s) before the first chunk.
- Streaming totals are slightly higher RTF (≈0.37–0.39) than non-streaming (≈0.33–0.36) because each
  chunk is decoded step-by-step; streaming also disables `retry_badcase`.
- `Transfer-Encoding: chunked` confirmed; `Content-Type: application/octet-stream`.

### VRAM, unload, cold reload

- Worker process VRAM (loaded, optimize=1): **6 968 MiB** (`nvidia-smi` by PID; required run) and
  **6 934 MiB** (8-sentence bake-off run). `optimize=0`: **6 268 MiB**.
- `POST /unload`: worker stays alive, model dropped; worker process goes from **6 934 MiB → 896 MiB**
  (residual CUDA context / compiled-kernel pool), total GPU usage dropped by ~6.0 GB. `/health` → `loaded: false`.
- Reload after unload (same process, compile cache warm): first request again 200, `X-Total-Ms` ≈ **10.9 s**
  (9.4 s in an earlier run).
- **VRAM contention matters**: during one bake-off attempt other local processes held ~8 GB (another TTS
  worker 2.7 GB, Ollama 4.5 GB, etc.); `08_long` failed with `torch.OutOfMemoryError` (worker had 6.7 GB,
  ~70 MB free). VoxCPM2 + Qwen worker (2.7 GB) + Ollama model (4.5 GB) + desktop on a 16 GB card is
  borderline; unload the idle TTS worker / Ollama model when running VoxCPM2 (or use `optimize=0` to save 0.7 GB).

### 8 shared bake-off sentences (`data/voice-bakeoff/voxcpm_report.md`)

See `data/voice-bakeoff/voxcpm_report.md` and `data/voice-bakeoff/voxcpm_clone_2B/timings.json`
(WAVs + `*.stream.wav` beside it). Same sentences as `tools/voice/bakeoff.py`, final code, default config:
8/8 OK, RTF mean **0.355** (min 0.349, max 0.365), synth mean 1 931 ms, audio total 43.52 s, stream TTFA
mean **42.3 ms** (min 40.3, max 47.3), VRAM 6 934 MiB, cold start 21.5 s (load 19.5 s; the GPU was
busier with other local processes during this run). `08_long` (15.2 s audio): 5 343 ms, RTF 0.357,
stream TTFA 47.3 ms. All 16 WAVs are valid 48 kHz PCM16 mono, non-silent, no clipping.

### Speed/quality knobs tried (see `data/voices/voxcpm-samples/experiments/`)

| Config | cold load of fresh worker | warm RTF mean (5 lines) | stream TTFA mean | VRAM | notes |
|---|---|---:|---:|---:|---|
| **default**: optimize=1, T=10, cfg=2.0 | 13.6–15.9 s (compile cache warm) | **0.347–0.390** | 39–43 ms | 6 968 MiB | recommended balance; first-ever compile +45 s |
| optimize=0, T=10, cfg=2.0 | 9.1 s (+6.1 s extra on very first gen) | 0.402 | 67 ms | 6 268 MiB | fallback if compile/Triton misbehaves or VRAM tight |
| optimize=1, T=8, cfg=2.0 | 14.4 s | 0.338 | 37.5 ms | 6 968 MiB | ~2–4% faster than T=10; quality unassessed |
| optimize=1, T=6, cfg=2.0 | 13.7 s | 0.328 | 36.1 ms | 6 968 MiB | ~5–8% faster; quality unassessed |
| optimize=1, T=4, cfg=2.0 | 13.6 s | 0.306 | 32.7 ms | 6 968 MiB | ~10–12% faster; diffusion steps reduced 60%, quality likely degraded — not recommended without listening tests |

Notes:
- `cfg_value` does not change compute cost in `voxcpm` 2.0.3 (CFG always runs a 2× batch), only the guidance mix.
- `load_denoiser=False` is used throughout (denoiser is for noisy references and would download another model).
- `normalize=False` (default). Text normalization is not needed for these lines and would skip the prompt-cache fast path.
- **Nano-vLLM** (`nano-vllm-voxcpm`, claims RTF ~0.13 on RTX 4090) was **not** installed: it requires
  `flash_attn` (compiled CUDA extension; no system `nvcc` on this machine) plus Triton and a different
  model layout. Not attempted — left as a future option.
- `torch.compile` gain: warm RTF 0.40 → 0.35 and TTFA 67 → 38 ms, for +0.7 GB VRAM and +5–7 s process cold start
  (plus one-time ~45 s compile on first ever load; cached in `~/.cache/torch/inductor` / Triton cache).

### Comparison with Qwen3-TTS 0.6B (baseline, `.docs/RESEARCH.md` §8.1 and `data/voice-bakeoff/report_clone_0.6B.md`)

| Metric | Qwen3-TTS 0.6B Base (clone) | VoxCPM2 (2B, clone) |
|---|---|---|
| Warm RTF | 0.75–0.81 (bake-off mean 0.762) | **0.33–0.36** (bake-off mean 0.355) |
| Bake-off 8 sentences: synth mean / audio total | 3 719 ms / 39.04 s | 1 931 ms / 43.52 s |
| Short 1-word line (`……はあ？`) | ~2.3–3.0 s synth, ≥3.2 s audio | 0.43–0.57 s synth, 1.1–1.6 s audio |
| First audio available | only after full synthesis (no worker streaming) → E2E ~4.2–4.7 s | **~40 ms** after POST via `/synthesize_stream` (prompt cached) |
| Cold start (first request) | 5.2 s clone / 8.8–19.8 s custom | 16.1–21.5 s (compile cache warm; varies with GPU load), ~80 s first ever, ~10.9 s reload after unload |
| VRAM | ~3.0 GB (both models ~4.9 GB) | ~6.9 GB (optimize=1) / 6.3 GB (optimize=0) |
| Output | 24 kHz PCM16 mono | 48 kHz PCM16 mono (2× bytes per second) |
| `instruct` | only 1.7B CustomVoice | any mode: style prefix `(…)` prepended to text |
| `mode: custom` without ref | built-in speaker `Ono_Anna` | default placeholder reference (currently derived from Ono_Anna) |
| `mode: unknown speaker` | validated | n/a |
| License | Apache-2.0 | Apache-2.0 |

**Recommendation**: VoxCPM2 is a strong candidate to **replace** Qwen3-TTS 0.6B for latency
(~2.2× faster synthesis, genuine ~40 ms first audio streaming, shorter natural line durations) at the
cost of ~4 GB more VRAM, a heavier cold start, and a reference clip even for the placeholder voice.
It should **augment** rather than silently replace until (a) the user has listened to the generated WAVs
(timbre similarity to `ref_ja.wav`, naturalness, Japanese accent) and (b) Core/Desktop implement a
streaming audio path (currently Core expects complete WAVs in `audio.line`). If VRAM is shared with Ollama
on the 16 GB card, keep Qwen3-TTS as the low-VRAM fallback and load only one TTS engine at a time.

## Troubleshooting

- **`AttributeError: module 'torch.jit' has no attribute 'script'`** at `from voxcpm import VoxCPM`:
  torch 2.16 removed `torch.jit.script`; the project pins `torch==2.11.0`/`torchaudio==2.11.0`. Run
  `uv sync --project services/tts-voxcpm` (do not upgrade torch).
- **`OSError: Could not load this library: …/torchaudio/lib/libtorchaudio.so`**: torch/torchaudio ABI
  mismatch (e.g. torchaudio 2.11.1 built for torch 2.16 with torch 2.12). Keep the matched 2.11.0 pair.
- **`CUDA out of memory`**: VoxCPM2 needs ~6.9 GB (6.3 GB with `CHARMY_VOXCPM_OPTIMIZE=0`). Check
  `nvidia-smi --query-compute-apps=pid,used_memory --format=csv`; stop/unload other TTS workers or Ollama
  models. Long lines grow KV/activation memory; the worker returns `500 {"detail": "synthesis failed: OutOfMemoryError…"}`
  (non-stream) or a `0x03` error frame (stream) and stays usable for shorter lines. The worker sets
  `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True` to reduce fragmentation.
- **Slow first request / very long load**: the very first `torch.compile` build takes ~45 s (one-time per
  torch/Triton version + GPU; cached afterwards). The next process starts load in ~14–16 s (or ~9 s with
  `CHARMY_VOXCPM_OPTIMIZE=0`, but the first generation then takes ~6–7 s extra and warm RTF is ~0.40).
  If Triton compilation fails (no compiler in environment), voxcpm prints a warning and continues eagerly.
- **Streaming first chunk is ~0.5–1 s instead of ~40 ms**: the reference prompt was not cached yet (new
  `ref_audio`/`ref_text` pair). Subsequent calls with the same clip hit the cache. For the default
  placeholder it is pre-built during load (`CHARMY_VOXCPM_WARM_DEFAULT_PROMPT=1`).
- **`Address already in use`**: another worker (e.g. Qwen) is on the port; pick another `--port` or stop it.
- **Model download failures / offline use**: pre-download with the snippet above; set
  `CHARMY_VOXCPM_LOCAL_ONLY=1` to suppress the Hugging Face Hub revision check on load (the loader calls
  `snapshot_download`, which otherwise performs one HTTPS metadata request to huggingface.co each load).
- **Streaming returns HTTP 200 then an error frame**: HTTP headers are sent before generation starts;
  parse frame type `0x03` for the `detail`. The stream generator closes the model generator and releases
  the lock on error or client disconnect (verified: after a corrupt-reference stream error the next
  `/synthesize` returns 200).

## Privacy & licensing

- **All text and audio stay local**: synthesis runs on the local GPU; nothing from `text`, `ref_audio`, or
  generated audio is sent anywhere. The only network access is (1) the one-time Hugging Face download of
  `openbmb/VoxCPM2` (and a small Hub revision check on each model load unless `CHARMY_VOXCPM_LOCAL_ONLY=1`),
  and (2) if the client passes an `http(s)` `ref_audio` URL, that download.
- Model weights and the `voxcpm` package are **Apache-2.0**. Cloning a real person's voice is a separate
  legal/consent issue — Charmy uses synthetic/sample references for local testing only.
- The placeholder reference `data/voices/placeholder/ref_ja.wav` is synthetic (generated with Qwen3-TTS
  `Ono_Anna`), safe to clone for tests.

## Files

- `services/tts-voxcpm/worker.py` — HTTP worker (`/health`, `/synthesize`, `/synthesize_stream`, `/unload`).
- `services/tts-voxcpm/bench.py` — benchmark/report harness (required lines or 8-sentence bake-off; cold start,
  warm RTF, streaming TTFA, VRAM by PID).
- `services/tts-voxcpm/pyproject.toml`, `uv.lock`, `.python-version` — reproducible env.
- `data/voices/voxcpm-samples/` — required-line WAVs, stream WAVs, `timings.json`, `report.md`,
  `experiments/<config>/` (knob comparisons).
- `data/voice-bakeoff/voxcpm_report.md`, `data/voice-bakeoff/voxcpm_clone_2B/` — comparable 8-sentence bake-off.

## Not tested / open items

- **Listening quality**: timbre similarity to the reference, naturalness, Japanese accent/prosody, stability
  of streaming vs non-streaming output, and the effect of `instruct` style prefixes or fewer diffusion steps
  (`timesteps` 4/6/8) — all unjudged by ear.
- Streaming end-to-end through Core/Desktop (Core currently uses non-streaming WAV responses; a streaming
  client like the snippet above is needed to exploit the ~40 ms first chunk).
- `http(s)` reference downloads (implemented, cached in `/tmp/charmy-voxcpm-refs/`, not exercised live),
  `CHARMY_VOXCPM_PRELOAD`, long-running stability, concurrent requests beyond lock serialisation.
- Nano-vLLM / vLLM-Omni acceleration and `flash-attn` (not installed; no `nvcc`).
