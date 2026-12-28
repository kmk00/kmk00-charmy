# Charmy — desktop anime companion

Prywatny, lokalny companion na pulpit: postać anime (Live2D lub VRM 3D), która mówi po japońsku (klonowany głos TTS, zero-shot), pokazuje to, co mówi, w dymku w wybranym języku (EN/PL/JA), ma osobowość, pamięć krótko- i długotrwałą oraz reaguje na dotyk, bezczynność i kontekst komputera.

> **Status (2026-12-28):** pionowy wycinek M1 działa — panel z 2 postaciami, przezroczysty overlay z Live2D i VRM 3D, lokalny japoński głos (Qwen3-TTS), Ollama (`huihui_ai/gemma-4-abliterated:e4b`), pamięć SQLite per postać, ASR dla PTT. Szczegóły postępu, testów ręcznych i następnych kroków: [`.docs/PROGRESS.md`](.docs/PROGRESS.md) i [`.docs/PLAN.md`](.docs/PLAN.md).

## Podgląd

| Panel startowy | Kana (Live2D) — powitanie |
|---|---|
| ![Panel startowy](.docs/screenshots/M1-01-panel-start.png) | ![Powitanie Kany](.docs/screenshots/M1-02-overlay-kana-greeting.png) |

| Rozmowa — japoński głos + angielski dymek | Pamięć postaci (fakty, epizody, relacja) |
|---|---|
| ![Czat z Kaną](.docs/screenshots/M1-04-overlay-kana-chat.png) | ![Pamięć Kany](.docs/screenshots/M1-05-panel-memory.png) |

| Kurose Shiori (VRM 3D) — powitanie | Ustawienia globalne |
|---|---|
| ![Shiori VRM](.docs/screenshots/M1-06-overlay-shiori-vrm-greeting.png) | ![Ustawienia globalne](.docs/screenshots/M1-08-panel-global-settings.png) |

Więcej (w tym indeks i sposób powstawania zrzutów): [`.docs/screenshots/README.md`](.docs/screenshots/README.md).

## Co działa teraz

- **Panel** (Electron + React): karty postaci z badge'ami (język dymka, LLM, głos, relacja), ustawienia globalne (język dymka, ASR, klawisz PTT, autonomia, klucz OpenCode, silniki, prywatność) i per postać (persona, dymek, głos: placeholder/klon z klipu, mózg: Ollama/OpenCode Go + model, autonomia: poziom/triggery, pamięć: fakty/epizody/wątki/stan relacji z edycją i usuwaniem).
- **Przełączanie postaci bez restartu** — zmienia się awatar, persona, głos, pamięć i profil LLM.
- **Overlay** — przezroczyste okno always-on-top z awatarem i dymkiem; typewriter i pasek postępu zsynchronizowane z linią; stany „Słucham…/Myśli…”.
- **Live2D** (sample Haru, `pixi-live2d-display` + Cubism Core): idle, mruganie, oddech, 11 emocji (nadpisywanie parametrów), proceduralne ruchy, lipsync (amplituda + samogłoski z japońskiego tekstu), look-at za kursorem, strefy dotyku.
- **VRM 3D** (VRoid AvatarSample_A, `three` + `@pixiv/three-vrm`): ekspresje, viseme, mruganie, proceduralny idle, look-at, strefy dotyku.
- **Głos** — lokalny worker Qwen3-TTS 0.6B/1.7B: CustomVoice (wbudowany żeński głos japoński `Ono_Anna`) oraz zero-shot klonowanie z klipu (`ref_audio` + `ref_text`). Zawsze po japońsku.
- **Mózg** — Ollama (domyślnie `huihui_ai/gemma-4-abliterated:e4b`) lub OpenCode Go (provider gotowy, wymaga klucza); wybór modelu per postać; fallback; format odpowiedzi: linie JSON `{ja, gloss, emotion, intensity, motion}`.
- **Pamięć** — osobny SQLite per companion: krótkotrwała (historia + sesje), fakty z datami ważności, epizody, otwarte wątki, stan relacji; ekstrakcja po turze; podgląd/edycja/usuwanie/reset w panelu.
- **PTT/ASR** — `faster-whisper` (CPU int8, model `small`) + nagrywanie WAV w overlayu; przetestowane na próbce japońskiej (1,9 s). Prawdziwy mikrofon i hold-to-talk czekają na test ręczny.
- **Autonomia** — silnik w core (triggery, cooldowny, budżety, DND, dyrektor LLM) + kontekst z Electrona (`context.update` co 15 s: bezczynność, aktywna aplikacja). Wymaga testu na żywo bez `CHARMY_AUTONOMY_DISABLE`.

### Znane ograniczenia (stan M1)

- Pierwszy dźwięk w trybie lokalnym to ~4,2–4,7 s (TTS 0.6B nie-streamingowy, RTF ~0,75; brak `flash-attn`) — cel ≤1,5 s wymaga optymalizacji TTS.
- OpenCode Go nieprzetestowany na żywo (brak klucza); interakcje myszą (poke/pat/drag), tray, PTT z fizycznym mikrofonem i autonomia na żywo wymagają testu ręcznego na pulpicie.
- Sample awatarów (Haru / VRoid AvatarSample_A) — docelowy awatar Kany w M2; VRM 0.x renderowany jako unlit (obejście braku tekstur w three-vrm 3.7).
- Klip referencyjny użytkownika i pełny bake-off (VoxCPM2, CosyVoice3) — do zrobienia.

## Szybki start

```bash
# 1. Rdzeń (Python 3.12 przez uv) + ASR
uv sync --project services/core --extra asr

# 2. Aplikacja desktop (Electron sam wystartuje rdzeń i worker TTS)
cd apps/desktop && npm install && npm run start:fast
# albo z katalogu repo: ./scripts/run.sh   (dev: ./scripts/dev.sh, testy: ./scripts/check.sh, zrzuty: ./scripts/shoot.sh)
```

Wymagania: Linux X11 (Cinnamon), Ollama z modelem `huihui_ai/gemma-4-abliterated:e4b` (lub zmień model w panelu), GPU NVIDIA ~16 GB VRAM dla lokalnego TTS. Pełna instrukcja, testy i rozwiązywanie problemów: [`.docs/SETUP.md`](.docs/SETUP.md).

## Dokumentacja

Cała dokumentacja żyje w [`.docs/`](.docs/README.md):

| Dokument | Co zawiera |
|---|---|
| [`.docs/PROJECT.md`](.docs/PROJECT.md) | Pełny opis projektu: wymagania, architektura, formaty, pamięć, głos, LLM, awatary, autonomia, UI, prywatność |
| [`.docs/PLAN.md`](.docs/PLAN.md) | Roadmapa M0–M3, status, bramki demo, kryteria ukończenia |
| [`.docs/CHECKLIST.md`](.docs/CHECKLIST.md) | Szczegółowa, żywa checklista implementacji (152 zadania z ID i statusami) |
| [`.docs/PROGRESS.md`](.docs/PROGRESS.md) | Dziennik postępu: co zrobione, pomiary, problemy, następne kroki |
| [`.docs/RESEARCH.md`](.docs/RESEARCH.md) | Research i wyniki weryfikacji: modele TTS/LLM/ASR, awatary, źródła, licencje |
| [`.docs/DECISIONS.md`](.docs/DECISIONS.md) | Log decyzji architektonicznych (ADR-001…ADR-020) |
| [`.docs/CONTRACT.md`](.docs/CONTRACT.md) | Kontrakt integracyjny Core ↔ Desktop ↔ TTS worker ↔ paczki |
| [`.docs/SETUP.md`](.docs/SETUP.md) | Co przygotować, jak uruchomić, testować i rozwiązywać problemy |
| [`.docs/screenshots/`](.docs/screenshots/README.md) | Zrzuty ekranu z implementacji i ich indeks |

## Stack

- **Desktop:** Electron 45 + TypeScript + React 19 + Vite 8; `pixi-live2d-display` (Cubism 4) i `three` 0.188 + `@pixiv/three-vrm` 3.7; WebAudio; `uiohook-napi` (PTT).
- **Rdzeń:** Python 3.12 (`uv`), FastAPI + WebSocket; SQLite (FTS5) per companion; klienci Ollama / OpenCode Go; autonomiczny silnik zachowań.
- **Głos:** `services/tts-qwen` — Qwen3-TTS 12Hz 0.6B/1.7B (CustomVoice + Base zero-shot clone); `tools/voice` — prep_ref i bakeoff.
- **ASR:** `faster-whisper` (CPU int8, `small`).
- **Paczki:** `packs/companions/kana` (Arima Kana, Live2D, prywatna, przyjacielska) i `packs/companions/shiori` (oryginalna dorosła Kurose Shiori, VRM 3D).

## Zasady

- **Prywatność:** dźwięk, klipy głosu i pamięć zostają na dysku. Do chmury trafia wyłącznie tekst promptu w trybie OpenCode.
- **Klon głosu:** wyłącznie zero-shot, bez fine-tuningu; klon prawdziwej seiyuu tylko prywatnie, nigdy w publicznym streamie ani w paczce.
- **Kanon:** postacie z canonu (np. Kana) są przyjacielskie/mentorskie; romans wyłącznie dla dorosłych, oryginalnych postaci.
- **Licencje sample:** modele Live2D/VRM i Cubism Core mają własne licencje (użytek prywatny; szczegóły w `RESEARCH.md`).

## Licencja

Jeszcze nieustalona (domyślnie: wszystkie prawa zastrzeżone). Decyzja należy do właściciela repozytorium.
