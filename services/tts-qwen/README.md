# Charmy TTS worker — Qwen3-TTS (CustomVoice + Base zero-shot clone)

Local HTTP worker for Japanese TTS on the user's RTX 5070 Ti (16 GB, CUDA).
Implements `.docs/CONTRACT.md` §5:

| Endpoint | Description |
|---|---|
| `GET /health` | `{"ok": true, "engine": "qwen3-tts", "loaded": bool, "models": {...}}` |
| `POST /synthesize` | JSON body → `200 audio/wav` (PCM16 mono, 24 kHz) + `X-Synth-Ms` header |
| `POST /unload` | Drops loaded models, clears clone-prompt cache and frees VRAM |

- `mode: "custom"` → **Qwen3-TTS-…-CustomVoice** with a built-in speaker (`Ono_Anna` = playful Japanese female voice).
- `mode: "clone"` → **Qwen3-TTS-…-Base** zero-shot voice clone from `ref_audio` (local path or http(s) URL) + `ref_text`.
- Models are **lazy-loaded on first request** (startup takes < 1 s). Models are loaded independently:
  custom requests only load CustomVoice, clone requests only load Base. Both can be resident
  (~4.9 GB VRAM in total for 0.6B pair); use `POST /unload` to release them.
- Clone prompts are cached per `(ref_audio, ref_text, x_vector_only)` (local files keyed by
  path + mtime + size, max 8 entries) so repeated lines with the same voice skip the prompt build
  (~0.9 s for an 8 s reference).

## Setup

Requirements: Linux, NVIDIA GPU with a recent driver, `uv` ≥ 0.12, ~20 GB free disk
(venv ~6.2 GB + models).

```bash
# from repo root; creates services/tts-qwen/.venv with Python 3.12 (see .python-version)
uv sync --project services/tts-qwen
```

`pyproject.toml` pins `qwen-tts==0.1.1` (pulls `transformers==4.57.3`, `accelerate==1.12.0`, etc.)
and resolves `torch`/`torchaudio` from the PyTorch CUDA wheel index. In the tested environment
this installed `torch 2.16.0+cu132`, which reports CUDA available and runs on the RTX 5070 Ti
(compute capability 12.0 / Blackwell). `uv.lock` is committed for reproducibility.

Models are downloaded on first load from Hugging Face into `~/.cache/huggingface/hub`
(public repos, no token needed). To pre-download before starting the worker:

```bash
uv run --project services/tts-qwen python -c "
from huggingface_hub import snapshot_download
for r in ['Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice', 'Qwen/Qwen3-TTS-12Hz-0.6B-Base']:
    print(snapshot_download(r))"
```

## Run

```bash
# from repo root (contract command; root worker.py is a symlink to services/tts-qwen/worker.py)
uv run --project services/tts-qwen python worker.py --host 127.0.0.1 --port 8765

# equivalent explicit forms (no root symlink needed)
uv run --project services/tts-qwen python services/tts-qwen/worker.py --host 127.0.0.1 --port 8765
cd services/tts-qwen && uv run python worker.py --host 127.0.0.1 --port 8765
```

> Note: `uv run --project <dir>` does **not** change the working directory, so `python worker.py`
> from the repo root only resolves through the root `worker.py` symlink. The explicit
> `python services/tts-qwen/worker.py` form always works. Logs go to stderr.

### Smoke test

```bash
curl -s http://127.0.0.1:8765/health

curl -sS -D - -o /tmp/out.wav http://127.0.0.1:8765/synthesize \
  -H 'Content-Type: application/json' \
  -d '{"text":"おはよう。今日もいい天気だね。","language":"Japanese","mode":"custom","speaker":"Ono_Anna"}'

curl -sS -D - -o /tmp/clone.wav http://127.0.0.1:8765/synthesize \
  -H 'Content-Type: application/json' \
  -d "{\"text\":\"おはよう。今日もいい天気だね。\",\"language\":\"Japanese\",\"mode\":\"clone\",\"ref_audio\":\"$PWD/data/voices/placeholder/ref_ja.wav\",\"ref_text\":\"$(cat data/voices/placeholder/ref_ja.txt)\"}"
```

### Request / response

```json
{
  "text": "おはよう。今日もいい天気だね。",
  "language": "Japanese",
  "mode": "custom",
  "speaker": "Ono_Anna",
  "instruct": null,
  "ref_audio": null,
  "ref_text": null
}
```

- `text` (required, non-empty string), `language` (default `"Japanese"`; `"Auto"` allowed;
  supported: Chinese, English, French, German, Italian, Japanese, Korean, Portuguese, Russian, Spanish).
- `mode`: `"custom"` (default) or `"clone"`.
- `speaker` (custom): default `"Ono_Anna"`; supported: `aiden, dylan, eric, ono_anna, ryan, serena, sohee, uncle_fu, vivian`.
- `instruct` (custom): optional natural-language style instruction — **only honored by 1.7B CustomVoice**;
  the 0.6B model ignores it (`qwen-tts` drops it; the worker logs a warning).
- `ref_audio` (clone, required): local file path or http(s) URL; wav/flac/mp3/etc. (decoded by soundfile/librosa).
- `ref_text` (clone): exact transcript of the reference audio. If omitted/empty the worker falls back
  to `x_vector_only_mode` (speaker embedding only, lower similarity) and logs a warning.
  `x_vector_only: true` can also be passed explicitly.
- Unknown fields are ignored.

Success: `200`, `Content-Type: audio/wav`, RIFF/WAVE PCM16 mono 24 kHz, headers:

| Header | Meaning |
|---|---|
| `X-Synth-Ms` | synthesis time (ms) as used by Core: model call only (generation; in clone mode includes prompt build on cache miss, excludes lazy model load) |
| `X-Gen-Ms` | generation part only |
| `X-Clone-Prompt-Ms` | clone prompt build time (`0.00` on cache hit or custom mode) |
| `X-Total-Ms` | wall time inside the worker lock (includes model load on first request) |
| `X-Sample-Rate`, `X-Mode`, `X-Model-Size` | informational |

Errors: `400`/`500` with JSON `{"detail": "..."}` — bad JSON, empty text, bad mode, missing
`ref_audio`, nonexistent local `ref_audio`, unknown speaker/language, model load/inference failure.
Requests are serialized by a single lock (one synthesis at a time; safe for concurrent HTTP clients).

## Configuration (environment)

| Variable | Default | Description |
|---|---|---|
| `CHARMY_TTS_MODEL` | `0.6B` | `0.6B` (fast) or `1.7B` (quality; honors `instruct`, better Japanese WER per model card) |
| `CHARMY_TTS_DEVICE` | `cuda:0` if CUDA available, else `cpu` | torch device string |
| `CHARMY_TTS_DTYPE` | `bfloat16` on CUDA, `float32` on CPU | `bfloat16` / `float16` / `float32` |
| `CHARMY_TTS_ATTN` | `sdpa` | `sdpa`, `eager`, or `flash_attention_2` (falls back to `sdpa` if `flash_attn` is not installed; `sdpa` falls back to `eager` if unsupported) |
| `CHARMY_TTS_MODELS_DIR` | unset | optional local directory with `Qwen3-TTS-12Hz-<size>-CustomVoice/` and `...-Base/` subfolders; if present they are used instead of HF repo ids |
| `CHARMY_TTS_HF_HOME` | unset | sets `HF_HOME` (HF cache location) before HF libraries import |
| `CHARMY_TTS_MAX_NEW_TOKENS` | model default (2048) | cap on generated codec tokens (each ~83 ms of audio at 12 Hz) |
| `CHARMY_TTS_CLONE_NON_STREAMING` | `1` | `non_streaming_mode` for clone generation |
| `CHARMY_TTS_HOST` / `CHARMY_TTS_PORT` / `CHARMY_TTS_LOG_LEVEL` | `127.0.0.1` / `8765` / `info` | defaults for CLI args |

CLI flags `--host`, `--port`, `--log-level` override host/port/log level.

## Measured results (RTX 5070 Ti 16 GB, driver 615.71.09, 2026-12-28)

### Model sizes / disk

| Model | HF repo | Disk in HF cache | Notes |
|---|---|---|---|
| 0.6B CustomVoice | `Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice` | ~2.4 GB | built-in speakers, no instruct |
| 0.6B Base | `Qwen/Qwen3-TTS-12Hz-0.6B-Base` | ~2.4 GB | zero-shot clone (ICL with `ref_text`) |
| 1.7B CustomVoice | `Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice` | ~4.3 GB | built-in speakers + instruct |
| 1.7B Base | `Qwen/Qwen3-TTS-12Hz-1.7B-Base` | ~4.3 GB | zero-shot clone |
| Python env (`.venv`) | — | ~6.2 GB | torch 2.16.0+cu132, triton, transformers, qwen-tts, gradio, etc. |

All four model repos (~13.4 GB total in the HF cache) were downloaded and exercised (0.6B and 1.7B,
custom and clone) on 2026-12-28.

### 0.6B, custom mode (`Ono_Anna`, `bfloat16`, `sdpa`)

First-ever request (lazy load of CustomVoice: ~5.2 s + CUDA warmup): ~19.8 s wall for a 5.5 s clip.
Subsequent requests (warm):

| clip (`data/voices/samples/custom_0.6B_*.wav`) | emotion | audio s | synth ms | RTF |
|---|---|---:|---:|---:|
| `01_neutral` | neutral | 5.12 | 3842 | 0.75 |
| `02_teasing` | teasing | 6.00 | 4419 | 0.74 |
| `03_angry` | angry | 5.12 | 3768 | 0.74 |
| `04_soft` | soft | 5.60 | 4133 | 0.74 |
| `05_excited` | excited | 6.48 | 4806 | 0.74 |
| `06_long` | long | 16.72 | 12406 | 0.74 |

All 24 kHz mono PCM16, valid RIFF/WAVE. `instruct` is ignored by 0.6B (as documented by the model card).

### 0.6B, clone mode (Base, `bfloat16`, `sdpa`, reference `data/voices/placeholder/ref_ja.wav`)

Reference: 8.32 s mono 24 kHz clip with exact transcript in `ref_ja.txt`.
Cold start after `/unload` (lazy Base load ~3.5 s + prompt ~0.9 s + warmup generation): 5.2 s wall.
Clone prompt build: ~0.9 s per new reference, 0 ms on cache hit.
Warm RTF: 0.75–0.79 (8/8 sentences succeeded; 39.04 s of audio in 29.75 s of synthesis).
Report: `data/voice-bakeoff/report_clone_0.6B.md`, timings: `data/voice-bakeoff/timings_clone_0.6B.json`,
audio: `data/voice-bakeoff/qwen_clone_0.6B/*.wav`. Two extra clone samples:
`data/voices/samples/clone_0.6B_01_neutral.wav`, `clone_0.6B_02_question.wav`.

| sentence | audio s | synth ms | RTF |
|---|---:|---:|---:|
| 01_neutral | 2.40 | 1879 | 0.78 |
| 02_question | 2.24 | 1762 | 0.79 |
| 03_teasing | 4.32 | 3315 | 0.77 |
| 04_angry | 4.64 | 3553 | 0.77 |
| 05_soft | 4.72 | 3611 | 0.77 |
| 06_excited | 3.76 | 2881 | 0.77 |
| 07_sad | 3.28 | 2516 | 0.77 |
| 08_long | 13.68 | 10236 | 0.75 |

Similarity/naturalness were **not** judged by listening (automated tests only check that cloning runs
and returns valid audio).

### VRAM (0.6B, `nvidia-smi` per-process)

| State | Worker process GPU memory |
|---|---|
| Idle (models not loaded) | ~360 MiB (CUDA context) |
| 0.6B Base loaded only | ~3034 MiB |
| 0.6B CustomVoice + Base both loaded | ~4878–5434 MiB |
| After `POST /unload` | ~360 MiB (models freed; health `loaded: false`) |

### 1.7B (both Base and CustomVoice tested)

Settings: `CHARMY_TTS_MODEL=1.7B`, `bfloat16`, `sdpa`. Load time measured on first request:
Base 6.5 s, CustomVoice 4.0 s.

Clone mode (Base, same 8-sentence bake-off, `data/voice-bakeoff/report_clone_1.7B.md`):
- First request after start: 11.72 s wall (Base load 6.5 s + prompt 0.93 s + synth 3.25 s for 2.96 s audio).
- 8/8 OK, 37.04 s audio, synthesis mean 3491 ms (min 1645, max 9767), **RTF 0.75** (0.75–0.76 per sentence).
- VRAM: ~4910 MiB for the worker while Base was resident, ~5554 MiB after the bake-off run (caching allocator).

CustomVoice mode (`Ono_Anna`, samples in `data/voices/samples/custom_1.7B_*.wav`):
- plain 「おはよう。今日もいい天気だね。」: load 4.0 s + warmup; synth 2473 ms for 3.28 s audio, RTF 0.75.
- `instruct: "明るく元気で、わくわくした様子で話してください。"` on the excited line: 2783 ms for 3.68 s, RTF 0.76.
- `instruct: "やさしく、落ち着いた小声で話してください。"` on the soft line: 3858 ms for 5.20 s, RTF 0.74.
- `instruct` is accepted and passed to the model (confirmed HTTP 200 / different audio; perceptual effect not judged blind).
- VRAM with both 1.7B models resident: **~8674 MiB** (8.5 GB) worker process.

Observation: warm RTF on this GPU is ~0.75 for both 0.6B and 1.7B (short utterances 1.6–3.9 s,
the 13–14 s sentence ~9.6–10.2 s); 1.7B mainly costs more VRAM and a longer model load.
VRAM numbers are `nvidia-smi` per-process values for the worker PID.

## Switching 0.6B ↔ 1.7B

```bash
CHARMY_TTS_MODEL=1.7B uv run --project services/tts-qwen python worker.py --host 127.0.0.1 --port 8765
```

`/health` reports `models.size`. Each size downloads/loads its own `…-<size>-CustomVoice` and
`…-<size>-Base` repos; no reinstall needed. `instruct` works only with 1.7B CustomVoice.
1.7B uses ~4.3 GB per model on disk and more VRAM (~8.7 GB with both loaded vs ~4.9–5.4 GB for 0.6B);
warm RTF measured the same (~0.75). Check `/health` (`models.size`, `models.load_ms`) after switching.

## Troubleshooting

- **CUDA not available / "no kernel image is available"**: the default PyPI torch wheel may not
  include Blackwell (sm_120) kernels. This project installs torch/torchaudio from the PyTorch CUDA
  index (`tool.uv.sources` in `pyproject.toml`). Check with
  `uv run --project services/tts-qwen python -c "import torch; print(torch.__version__, torch.version.cuda, torch.cuda.is_available(), torch.cuda.get_device_capability(0))"`
  (tested: `2.16.0+cu132 13.2 True (12, 0)`). If you changed the index, delete `.venv` and rerun `uv sync --project services/tts-qwen`.
- **Model download fails / slow**: pre-download with the snippet above; set `HF_HOME` or
  `CHARMY_TTS_HF_HOME` to a disk with space; in restricted networks use `HF_ENDPOINT=https://hf-mirror.com`
  or download on another machine and point `CHARMY_TTS_MODELS_DIR` at the local folders.
  The first request blocks until download finishes (check worker stderr).
- **flash-attn**: not installed; worker uses PyTorch SDPA. It works (measurements above) and falls
  back to `eager` if SDPA is rejected. FlashAttention 2 is optional; installing it needs a matching
  prebuilt wheel (building from source needs CUDA toolkit/nvcc and takes long). Then set
  `CHARMY_TTS_ATTN=flash_attention_2`.
- **VRAM**: both 0.6B models resident ~4.9–5.4 GB; both 1.7B models ~8.7 GB. Call `POST /unload` when idle, or only use one mode.
  Device is selectable with `CHARMY_TTS_DEVICE=cpu` (float32; very slow) as a fallback.
- **Reference audio**: use clean 5–15 s single-speaker clips ending at a sentence boundary and a
  correct `ref_text`; prepare with `tools/voice/prep_ref.py` (mono 24 kHz, loudnorm, silence trim).
  Long or noisy clips trigger warnings/longer prompt build. MP3/MP4/URLs are decoded by
  librosa/soundfile inside `qwen-tts`.
- **`python worker.py` not found from repo root**: `uv run --project` does not change cwd; use the
  root symlink (present) or `python services/tts-qwen/worker.py`.
- **First request slow**: expected (lazy load ~3.5–5.2 s + CUDA graph/kernel warmup). Optionally send
  a short warmup request after start.
- **`instruct` has no effect**: 0.6B ignores it; switch to `CHARMY_TTS_MODEL=1.7B`.
- **Port already in use**: pick another `--port` (Core passes its own port).

## Privacy note

- Reference clips (`data/voices/…`) and generated audio (`data/voices/samples`, `data/voice-bakeoff`)
  are local-only, gitignored files under `data/`.
- Synthesis is fully local: text and audio are never sent to external APIs. The only network access
  is the one-time Hugging Face model download (public repos) and, if you pass an `http(s)` URL as
  `ref_audio`, fetching that URL.
- Cloning a real person's voice (e.g. a seiyuu) requires their consent and is intended for private,
  non-distributed use only. The bundled placeholder reference (`data/voices/placeholder/ref_ja.wav`)
  is synthetic (generated by the built-in `Ono_Anna` voice), so it is safe for demos/tests.

## Files

- `worker.py` — FastAPI/uvicorn worker (lazy load, prompt cache, WAV encoding, `/health`, `/synthesize`, `/unload`).
- `pyproject.toml`, `uv.lock`, `.python-version` — uv env (Python 3.12).
- `../../worker.py` — symlink to `worker.py` so the contract command works from the repo root.
- `../../tools/voice/prep_ref.py`, `../../tools/voice/bakeoff.py` — reference prep + bake-off harness.
- `../../data/voices/samples/`, `../../data/voices/placeholder/`, `../../data/voice-bakeoff/` — local artifacts (gitignored).
