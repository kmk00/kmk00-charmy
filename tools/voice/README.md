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
