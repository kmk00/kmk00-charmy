# tools/voice

Helper scripts for Charmy voice profiles and TTS bake-off. They need only Python 3 and `ffmpeg`
(for `bakeoff.py`: Python 3 stdlib only; the Qwen worker must be running).

## `prep_ref.py` — prepare a reference clip for zero-shot cloning

```bash
python tools/voice/prep_ref.py INPUT OUTPUT.wav [--start S] [--end E] [--target-lufs -18]
        [--keep-silence] [--no-loudnorm]
```

- Input: anything ffmpeg decodes (wav, mp3, mp4, m4a, flac, ogg, webm, ...).
- Cuts to `--start`/`--end` seconds (omit for whole file).
- Trims leading/trailing silence (threshold -45 dB, ~50 ms padding; `--keep-silence` disables).
- Loudness-normalizes with ffmpeg `loudnorm` (default -18 LUFS, true peak -1.5 dBTP; `--no-loudnorm` disables).
- Output: mono, 24 kHz, PCM16 WAV (PCM16 mono 24 kHz is also what the Qwen worker returns).
- Prints a JSON summary (duration, sample rate, channels, codec, measured loudness).

Examples:

```bash
# take 12.5 s .. 24.0 s from a raw recording
python tools/voice/prep_ref.py raw.mp3 data/voices/me/ref_ja.wav --start 12.5 --end 24.0
# from a video, different loudness target
python tools/voice/prep_ref.py clip.mp4 out.wav --start 3 --end 11 --target-lufs -16
```

Tips: 5–15 s of clean single-speaker speech ending at a sentence boundary; write down the exact
transcript of the produced clip (`ref_text`). For noisy/musical sources, run vocal separation
first (UVR5, MVSEP, or demucs) and feed the vocal stem to this script — optional, not automated.

## `emotion_refs.py` — per-emotion placeholder references + VoxCPM2 validation (M2-05 foundation)

Generates 4 short Japanese reference clips (`neutral`, `teasing`, `angry`, `soft`) for the Kana
placeholder voice and checks that VoxCPM2 accepts every one of them via `/synthesize_stream`
(clone mode: `ref_audio` + `ref_text`). Needs only the core env (stdlib HTTP, optional
`faster-whisper` for ASR; calls `prep_ref.py` + `ffmpeg`). It does **not** start/stop workers — start
them yourself on free ports, sequentially (Qwen first, unload/stop it, then VoxCPM2):

```bash
# 1) generate refs with Qwen3-TTS CustomVoice (1.7B needed for instruct!)
CHARMY_TTS_MODEL=1.7B uv run --project services/tts-qwen \
  python services/tts-qwen/worker.py --host 127.0.0.1 --port 51901 &
uv run --project services/core python tools/voice/emotion_refs.py \
  --worker-url http://127.0.0.1:51901          # [--out-dir DIR] [--emotions neutral,soft]
                                               # [--skip-existing] [--force] [--allow-no-instruct]
curl -s -X POST http://127.0.0.1:51901/unload && kill <qwen-pid>

# 2) validate all refs on VoxCPM2 (optionally add --runs N, --check-text ..., --no-asr)
uv run --project services/tts-voxcpm \
  python services/tts-voxcpm/worker.py --host 127.0.0.1 --port 51902 &
uv run --project services/core python tools/voice/emotion_refs.py --validate-voxcpm \
  --voxcpm-url http://127.0.0.1:51902
curl -s -X POST http://127.0.0.1:51902/unload && kill <voxcpm-pid>
```

`--validate-voxcpm` sends the test line 「ちょっと、何してるのよ。」 twice per reference (run 0
builds the prompt cache, run 1 is warm), measures client TTFA (POST → first PCM frame), server
`first_chunk_ms`/`synth_ms`/`clone_prompt_ms`, audio duration and RTF, runs `faster-whisper`
`small` (CPU int8, `language=ja`) and computes CER against the test line. WAVs, manifest and reports
go to `data/voices/placeholder/emotions/` (gitignored):

| File | Contents |
|---|---|
| `<emotion>.wav` | reference clip, mono 24 kHz PCM16, ~-18 LUFS (via `prep_ref.py`) |
| `<emotion>.txt` | exact transcript (use as `ref_text`) |
| `manifest.json` | per clip: `emotion`, `instruct`, `text`, `duration_s`, `rms`/`rms_dbfs`, `peak`, `sample_rate`, `engine`, `model`, `ts`, `instruct_honored`, Qwen timings |
| `check_<emotion>.wav` | VoxCPM2 output for the test line using that reference (48 kHz PCM16 mono) |
| `bench_report.md` / `.json` | validation table, timings, ASR transcripts, warmup/cold-start info |

Generation is idempotent (overwrites; `--skip-existing` keeps existing pairs and merges the
manifest; `--force` is the default, kept for clarity).

### `instruct` in Qwen3-TTS — important limitation

The Qwen worker accepts `instruct` in CustomVoice mode, but **only the 1.7B model honors it** — the
0.6B CustomVoice drops it (`services/tts-qwen/worker.py` logs a warning; `/health` reports
`models.supports_instruct`). `emotion_refs.py` checks `/health` and refuses to run on a 0.6B worker
unless `--allow-no-instruct` is passed; in that case it records `instruct_honored: false` in the
manifest. The clips in `data/` were generated with `Qwen3-TTS-12Hz-1.7B-CustomVoice` (speaker
`Ono_Anna`, `language: Japanese`, `mode: custom`).

### Generated placeholder refs (2026-12-28)

| emotion | text | instruct (ja) | ref s | peak |
|---|---|---|---:|---:|
| neutral | ……ふうん。別にいいわよ。 | 落ち着いたトーンで、少しだけ気だるそうに、自然体で話してください。 | 3.06 | 0.79 |
| teasing | ふふん、また忘れちゃったの？ | 楽しそうに、少しからかうような笑みを含んだ、上げ気味の声で話してください。 | 3.16 | 0.84 |
| angry | もう！何度言ったら分かるのよ。いい加減にしなさい！ | かなり怒って、声を張り上げて、早口で鋭く話してください。 | 3.89 | 0.84 |
| soft | ……無理しなくていいわよ。 | 小さな声で、やさしく、落ち着いて、相手を気遣うように話してください。 | 3.25 | 0.64 |

All four are 24 kHz mono PCM16, 3.1–3.9 s, RMS −17.3 to −18.8 dBFS (no clipping). `instruct`
visibly changes prosody even without blind listening: angry has 23 characters in 3.89 s (fastest
speaking rate), soft is drawn out (3.25 s for 12 characters) with lower peak (0.64), teasing is
upbeat/shorter. A faster-whisper pass over the refs themselves transcribes them consistently with
their transcripts (minor variants: `ふうん` heard as `うふふ`, `いい加減` as `いいかげん`).

### VoxCPM2 validation results (RTX 5070 Ti 16 GB, 2 runs per ref)

Test line: 「ちょっと、何してるのよ。」 · mode `clone`, `ref_audio=<emotion>.wav`,
`ref_text=<emotion>.txt`, `/synthesize_stream`, `timesteps=10`, `cfg=2.0`, `optimize=1`.
Warmup / cold start on a fresh worker: 15.4 s wall (lazy load + compile cache + default prompt
warmup), then all 4 refs validated **4/4 OK**, no rejections or empty audio.

| emotion | ref s | TTFA warm ms | TTFA first ms | prompt build ms | synth ms | audio s | RTF | ASR transcript | CER |
|---|---:|---:|---:|---:|---:|---:|---:|---|---:|
| neutral | 3.06 | 32.7 | 61.7 | 29 | 1362 | 3.68 | 0.370 | ちょっと何してるのよ | 0.000 |
| teasing | 3.16 | 31.8 | 56.1 | 22 | 1000 | 2.72 | 0.368 | ちょっと、何してるのよ | 0.000 |
| angry | 3.89 | 33.5 | 62.3 | 27 | 699 | 1.92 | 0.364 | ちょっと、何してるのよ? | 0.000 |
| soft | 3.25 | 31.6 | 54.6 | 22 | 1360 | 3.68 | 0.370 | ちょっと、何してるのよ | 0.000 |

- Warm TTFA is ~32–34 ms (same as the 8.3 s placeholder baseline ~39 ms); the first call with a new
  3 s ref only adds ~22–29 ms prompt build (much cheaper than the 425 ms for the 8.3 s clip).
  The 4-entry prompt cache holds all four refs after the first pass (the extra default warmup key
  is evicted once); it only rebuilds when a fifth distinct ref is mixed in.
- Synth RTF ~0.36–0.37, output 48 kHz PCM16 mono, non-silent (−18.6 to −20.8 dBFS), no clipping.
- ASR transcripts match the test line for all four refs (CER 0.000 after punctuation stripping).
  Audio durations differ with the reference's emotion (angry ref → shorter, punchier 1.92 s;
  neutral/soft refs → 3.68 s) — a good sign VoxCPM2 picks up prosody from the reference.
- Not judged by ear: timbre similarity between `<emotion>.wav` clips (they are all `Ono_Anna`, so
  they should share timbre) and subjective naturalness/emotion intensity remain a listening task.

### Limitations and M2-05 plan

- These are **placeholders** synthesized with Qwen3-TTS `Ono_Anna` + `instruct`, not Kana's real
  voice and not a seiyuu clip; safe for demos/tests (synthetic voice, no consent issue). The
  intended final refs are per-emotion clips cut from the user's own voice clip or a consented
  seiyuu recording (2–4 s each, single speaker, clean, exact `ref_text`, prepared with
  `prep_ref.py`), stored under `data/voices/<profile>/emotions/` with the same `<emotion>.wav` +
  `.txt` + `manifest.json` layout.
- Core does not yet choose a reference per line (`packs/companions/kana/pack.yaml` has a single
  `voice.profile`). Proposed M2-05 wiring: voice profile gets `emotion_refs: {neutral: {ref_audio,
  ref_text}, teasing: ..., angry: ..., soft: ...}`; before each TTS request Core maps the line's
  `emotion` to one of the four buckets (e.g. `happy`/`surprised`/`thinking` → `neutral` or
  `teasing`, `annoyed`/`pout` → `angry`, `sad`/`shy` → `soft`) with `neutral` as fallback, and
  passes that pair as `ref_audio`/`ref_text` to the VoxCPM2 (or Qwen clone) worker. Keep
  `instruct: null` on VoxCPM2 when the emotion comes from the reference, so the style prefix does
  not fight the ref. Selecting a ref per line is cheap (~0–30 ms prompt build, cached).
- If a target engine is Qwen3-TTS clone (0.6B), the same ref pairs work, but prompt build is
  ~0.2–0.9 s and cache is keyed per pair; prefer VoxCPM2 if latency matters.

## `aizuchi.py` — placeholder aizuchi/reaction bank per voice profile (M2-06 foundation)

Generates 10 short Japanese backchannels/reactions in Kana's register, normalized with
`prep_ref.py` (silence trim + loudnorm −18 LUFS, mono 24 kHz PCM16), and writes them in a
per-voice-profile layout so Core/Desktop can play them instantly from disk (no LLM/TTS in the
loop). No extra dependencies beyond the core env (`faster-whisper` is optional for ASR validation;
stdlib HTTP; `ffmpeg`/`ffprobe` for normalization). It does **not** require network access (only the
local worker).

```bash
# one-shot: start own Qwen3-TTS worker on 127.0.0.1:51903, generate/validate, unload+stop it
uv run --project services/core python tools/voice/aizuchi.py --start-worker
# or use an already-running worker on a free port
uv run --project services/core python tools/voice/aizuchi.py --worker-url http://127.0.0.1:51903
# offline re-verify existing clips + regenerate manifests/report (no worker needed)
uv run --project services/core python tools/voice/aizuchi.py --skip-existing
# subsets / options
uv run --project services/core python tools/voice/aizuchi.py --profiles kana --ids un,hee --force
```

| Option | Meaning |
|---|---|
| `--worker-url` | Qwen worker URL (default `http://127.0.0.1:51903`) |
| `--out-dir` | output root (default `data/voices/placeholder/aizuchi`) |
| `--profiles` | comma-separated voice profiles (default `kana,shiori`); first profile is synthesized, the rest are byte-copied from it |
| `--ids` | optional subset of clip ids |
| `--force` / `--skip-existing` | re-synthesize/overwrite (default) or keep existing `.wav`+`.txt`; if all exist, no worker is needed |
| `--start-worker` | start this script's **own** Qwen3-TTS worker (0.6B by default, log `--worker-log`, `CHARMY_TTS_MAX_NEW_TOKENS=24` unless already set) and stop only that PID/process group (`POST /unload` + SIGTERM) on exit |
| `--stop-worker` | with an existing worker: `POST /unload` when done (does not kill it) |
| `--attempts` | max synthesis attempts per clip until checks pass (default 16) |
| `--asr` / `--no-asr` | faster-whisper `small` (CPU int8, ja) validation during retries and in the report (default on) |
| `--asr-model` | faster-whisper model name/size (default `small`) |

Why retries: Qwen3-TTS CustomVoice samples at temperature 0.9 and very short interjections can
loop/babble (`ううう…`, `へぇぇぇ…`, `はっはっ…`) on both 0.6B and 1.7B. Each attempt must be
0.4–1.5 s, 24 kHz mono PCM16, non-silent, unclipped, and (with ASR on) transcribe to the expected
text (CER ≤ 0.34 after punctuation/long-vowel normalization; repetition loops are rejected). When
`--start-worker` is used, output tokens are capped at 24 (~1.9 s) so runaway attempts fail fast.
`instruct` is sent only when `/health` reports `supports_instruct` (1.7B); 0.6B is enough for
aizuchi and `instruct_honored: false` is recorded. Texts that repeatedly failed on 0.6B
(`うん、うん。`, `……ふうん。`, `ふーん。`) were replaced by reliable ones; `instruct` style
variants need a 1.7B worker.

Output layout (`data/voices/placeholder/aizuchi/`, gitignored):

| File | Contents |
|---|---|
| `manifest.json` | top-level index: schema, engine/model, profiles → manifest paths + clip counts + source |
| `<profile>/manifest.json` | per-profile: `schema`, `voice_profile`, `placeholder_voice`, `engine`, `model`, `speaker`, `language`, `instruct_honored`, `clips[]` |
| `<profile>/<id>.wav` | placeholder clip, mono 24 kHz PCM16 WAV, ~-18 LUFS, 0.4–1.5 s |
| `<profile>/<id>.txt` | exact Japanese text (no romaji/emoji) |
| `bench_report.md` / `.json` | validation table, attempts count, duration/RMS/peak, ASR transcript/CER/match, profile summary |

Each clip entry contains `id`, `category` (`neutral` / `listening` / `thinking` / `soft` /
`teasing`), `text`, `file`, `duration_s`, `rms_db`/`rms_dbfs`, `peak`, `sample_rate`, `channels`,
`codec`, `instruct`, `instruct_honored`, `model`, `attempts`, `accepted_attempt`, `copied_from`
and `validation {ok, issues}`. Default profiles `kana` and `shiori` both use the `ono_anna`
placeholder, so the clips are synthesized once into the first profile and byte-copied into the
second (identical audio, profile-specific manifest); when a real per-voice/seiyuu bank exists,
re-run with that profile using its own voice/worker — the layout is already per profile.

### Generated placeholder aizuchi (2026-12-28, Qwen3-TTS-12Hz-0.6B-CustomVoice, speaker Ono_Anna)

Generated on a temporary 0.6B pass (instruct ignored), ASR `faster-whisper small`; 10/10 clips
passed format/length/RMS/clipping checks and ASR match (CER ≤ 0.34):

| id | category | text | duration s | RMS dBFS | peak | próby | ASR transcript | CER |
|---|---|---|---:|---:|---:|---:|---|---:|
| `un` | neutral | うん。 | 0.43 | -17.4 | 0.420 | 1 | うん | 0.000 |
| `hee` | neutral | へえ。 | 0.46 | -17.9 | 0.456 | 1 | へぇ? | 0.000 |
| `un_sou` | listening | うん、そう。 | 1.37 | -17.5 | 0.484 | 6 | うーん、そう。 | 0.000 |
| `hee_sou` | listening | へえ、そう？ | 1.02 | -17.2 | 0.564 | 1 | へぇ、そう | 0.000 |
| `sou_nano` | thinking | そうなの？ | 1.20 | -17.1 | 0.513 | 1 | そうな | 0.250 |
| `uun` | thinking | うーん。 | 1.22 | -17.9 | 0.390 | 1 | うーん | 0.000 |
| `naruhodo_ne` | soft | なるほどね。 | 1.42 | -16.8 | 0.516 | 2 | なるほどね | 0.000 |
| `sokka` | soft | そっか。 | 1.08 | -19.0 | 0.586 | 2 | そっか… | 0.000 |
| `maa_ne` | teasing | まあね。 | 0.68 | -17.4 | 0.446 | 1 | まあね | 0.000 |
| `a_haihai` | teasing | あ、はい、はい。 | 1.16 | -18.5 | 0.441 | 1 | は、はいはい | 0.200 |

All are 24 kHz mono PCM16, 0.43–1.42 s, RMS −16.8 to −19.0 dBFS, peak ≤ 0.59, no clipping (or
silence). `sou_nano` and `a_haihai` have small ASR discrepancies (truncated final `の` / dropped
leading `あ`); a human listening check is still recommended.

### Limitations and M2-06 plan (instant playback in Core / Desktop)

- These are **placeholders** synthesized with Qwen3-TTS `Ono_Anna` (synthetic voice, no consent
  issue), not Kana's/Shiori's real voice. Both profile dirs currently contain identical audio;
  the intended final bank is per voice/seiyuu under `data/voices/<profile>/aizuchi/` with the same
  `<id>.wav` + `<id>.txt` + `manifest.json` layout (and `instruct`-driven style if a 1.7B worker is
  used). `instruct_honored: false` means the current clips vary prosody only through the text.
- Naturalness/emotion intensity and whether `a_haihai` reads as teasing were not judged by ear;
  short clips from 0.6B are usable placeholders, not final voice direction.
- **M2-06 wiring (proposed):** Core/Desktop loads the active profile's
  `aizuchi/<profile>/manifest.json` at startup and preloads the WAV/PCM into memory (or a tiny
  audio cache). Playback is triggered locally with **no LLM/TTS request**: (1) right after the
  user starts a turn / while recording or transcribing → `listening` or `neutral` clip
  (`un_sou`, `hee_sou`, `un`, `hee`); (2) while waiting for the LLM or TTS ("thinking" state) →
  `thinking` clip (`sou_nano`, `uun`); (3) optional persona/emotion seasoning → `teasing`
  (`maa_ne`, `a_haihai`) or `soft` (`naruhodo_ne`, `sokka`). Pick randomly within a category,
  avoid immediate repeats, enforce a small cooldown (≈2–3 s) and stop/fade the aizuchi when the
  real TTS response starts, so it never overlaps the companion's main line. Failures/missing file
  should silently fall back to no aizuchi; never block the conversation.
- Paths in manifests are relative to the manifest's directory (`file: "<id>.wav"`); resolve with
  `profile_dir / clip["file"]` and read `text` from the manifest or sibling `<id>.txt`.

## `bakeoff.py` — compare TTS engines on fixed Japanese sentences

```bash
python tools/voice/bakeoff.py \
  --ref-audio data/voices/placeholder/ref_ja.wav \
  --ref-text "$(cat data/voices/placeholder/ref_ja.txt)" \
  --engines qwen --mode clone --tag clone_0.6B
```

- Fixed list of 8 Japanese sentences (neutral, question, teasing, angry, soft, excited, sad, long).
- `--engines qwen` is the only implemented engine. It calls the local Qwen worker over HTTP:
  `--mode clone` (Base + `ref_audio` + `ref_text`) or `--mode custom` (CustomVoice + `--speaker`, default `Ono_Anna`).
- `--worker-url` defaults to `http://127.0.0.1:8765`.
- Outputs to `data/voice-bakeoff/` (gitignored):
  - `qwen[_tag]/<id>.wav` — synthesized audio (`_warmup.wav` excluded from timings),
  - `timings[_tag].json` — full results (cold start, per-sentence status/wall/synth ms/audio duration),
  - `report[_tag].md` — Markdown table + manual listening checklist.
- `--no-warmup` skips the warmup request; otherwise the first request is recorded as `cold_start`
  (includes lazy model load if the worker has not loaded the model yet).
- Hooks: `run_voxcpm2` and `run_cosyvoice` are `NotImplementedError` stubs. Passing
  `--engines voxcpm2` / `cosyvoice` marks them "NOT IMPLEMENTED" in the report; no results exist
  for those engines yet.

Metrics: HTTP status, wall time, `X-Synth-Ms` (server-side synthesis), audio duration,
RTF = synth seconds / audio seconds, sample rate. Listening criteria (timbre similarity,
naturalness, Japanese accent, stability) and VRAM are manual — see the checklist in the report.
