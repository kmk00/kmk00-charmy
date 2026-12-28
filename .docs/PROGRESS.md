# Dziennik postępu

Chronologiczny zapis pracy nad projektem. Każdy wpis: data, zrobione, decyzje, screenshoty, problemy, następny krok. Najnowsze wpisy na górze.

## Szablon wpisu

```md
## RRRR-MM-DD — <krótki tytuł sesji>
**Zrobione:**
- ...

**Zmienione pliki / zadania (CHECKLIST):**
- `ID-01`, ...

**Decyzje / problemy:**
- ...

**Screenshoty:**
- `screenshots/<plik>.png` — opis (jeśli dotyczy)

**Następny krok:**
- ...
```

---

## 2026-12-28 — Sesja 1: implementacja pionowego wycinka M1 (prawdziwy głos, pamięć, Live2D + VRM, panel)

**Podział pracy (subagenci):**
- **Core** → `services/core` (Python 3.12, `uv`): serwer WS, orkiestrator tur, parser linii JSON, providerzy Ollama / OpenCode Go / mock, pamięć SQLite per companion, autonomia, reakcje, klient TTS/ASR, 102 testy.
- **Packs** → `packs/companions/kana` (prywatna, przyjacielska Kana, `adult: false`) i `packs/companions/shiori` (oryginalna dorosła Kurose Shiori, VRM 3D): `pack.yaml`, `persona.md` (131/120 linii), `examples.jsonl` (14/14), `events.yaml` (24/20 wariantów reakcji).
- **TTS** → `services/tts-qwen` (Qwen3-TTS 0.6B/1.7B, custom + zero-shot clone), `tools/voice/prep_ref.py`, `tools/voice/bakeoff.py`, próbki w `data/voices/`.
- **Desktop** (prowadzący) → `apps/desktop` (Electron 45 + React 19 + Vite 8): panel, overlay, sceny Live2D/VRM, audio/lipsync, PTT, automatyzacja zrzutów.

**Zrobione:**
- **Core** działa end-to-end: `hello → init`, `user.text` / `ptt.audio`, `utterance.line` + `audio.line` / `audio.none`, `snapshot`, `memory.*`, `tts.test`, `llm.test`, `interaction`, `stage.ready`, autonomia. Testy: `101 passed, 1 skipped` po doinstalowaniu ASR (wcześniej 102 passed bez ASR).
- **Głos (lokalnie, zero-shot, zawsze japoński):** worker Qwen3-TTS na RTX 5070 Ti. Zmierzone: 0.6B CustomVoice RTF 0.74–0.75 (5,12 s audio w 3,84 s), 0.6B Base ~3,0 GB VRAM, oba modele ~4,9–5,4 GB, 1.7B oba ~8,7 GB; pierwsza synteza po starcie workera 8,8–19,8 s (ładowanie modelu + rozgrzewka), kolejne 3,5–4,3 s. Tryb clone (zero-shot z klipu `data/voices/placeholder/ref_ja.wav` + transkrypt) funkcjonalnie zweryfikowany (8/8 zdań bake-offu, 0.6B i 1.7B).
- **Desktop:** panel z kartami postaci, ustawieniami globalnymi i per postać (6 zakładek), podglądem/edycją/usuwaniem pamięci; overlay z przezroczystym tłem (alpha w `capturePage()`), dymkiem (typewriter zakończony na ~78% audio), paskiem postępu, stanami „Słucham…/Myśli…”, paskiem tekstowym, toolbarami, PTT (uiohook-napi, F9) i nagrywaniem WAV 16 kHz.
- **Live2D:** sample Haru (`pixi-live2d-display 0.4` + Cubism Core 5): idle, mruganie, oddech, emocje przez nadpisywanie parametrów w `beforeModelUpdate`, lipsync (amplituda + samogłoski z kana), proceduralne ruchy (greet, nod, shake, laugh, tease, turn_away, pout, think), strefy dotyku (head/cheek/body), look-at za kursorem.
- **VRM 3D:** `three 0.188` + `@pixiv/three-vrm 3.7`; sample VRoid `AvatarSample_A` (VRM 0.x): ekspresje, viseme `aa/ih/ou/ee/oh`, mruganie, proceduralny idle z opuszczonymi ramionami, look-at, strefy dotyku przez projekcję punktów.
- **Mózg:** Ollama `huihui_ai/gemma-4-abliterated:e4b` (domyślny w paczkach), OpenCode Go provider zaimplementowany i przetestowany na mocku HTTP (nagłówki, `x-opencode-session`, mapowanie błędów) — **brak klucza, więc chmura nieprzetestowana na żywo**.
- **ASR/PTT:** doinstalowano `faster-whisper` (`uv sync --project services/core --extra asr`), domyślnie CPU int8 (model `small`). Test przez `ptt.audio` z próbką japońską: transkrypcja „また忘れちゃったの? 本当にうっかりさんなんだから” (lang `ja`) w 1,9 s → odpowiedź Kany 2 linie. Poprawki: dekodowanie WAV przez `wave`+`numpy` (faster-whisper 1.2.1 wymaga nowszego PyAV niż zainstalowany), domyślny device `cpu` (ctranslate2 na CUDA wymaga systemowego `libcublas.so.12`).
- **Pamięć:** fakty, epizody, stan relacji i otwarte wątki w osobnym SQLite per postać; w przebiegu końcowym zapisano m.in. `user has_name Łukasz`, `user likes herbatę`, a odpowiedź Kany nawiązała do imienia i herbaty.
- **Dokumentacja:** `.docs/CONTRACT.md` (kontrakt integracyjny), zrzuty ekranu w `.docs/screenshots/`, aktualizacja planu/checklisty/ADR/research/setup.

**Przebieg E2E (automatyzacja Electrona, prawdziwy rdzeń + Ollama + Qwen3-TTS + faster-whisper):**
- `init.health`: `llm ok` (Ollama, gemma-4-abliterated:e4b), `tts ok`, `asr ok`.
- Kana: powitanie `……何よ、やっと来たの？` → dymek `...What? Finally decided to show up?`, audio WAV 24 kHz mono 2,96–3,68 s.
- Czat 1 (PL): 2 linie po japońsku z angielskim glossem („Oh, you were glued to that computer again?”), audio 6,24 s + 9,68 s; czat 2 („mam na imię Łukasz i lubię herbatę”): 2 linie, w tym `……なるほど。Łukasz、か。`; audio 4,8 s + 6,0 s.
- Przełączenie na Shiori bez restartu → VRM, powitanie `……おかえりなさい。ちょうどお茶をいれたところよ。`, audio 4,88 s.
- Latencje (lokalnie, gemma e4b): pierwszy token LLM ~0,31 s, pierwsza linia ~0,63–0,65 s, **pierwszy dźwięk ~4,2–4,7 s** (TTS 0.6B nie-streamingowy, RTF ~0,75) — cel NFR-01 (≤1,5 s) **nie jest jeszcze spełniony w trybie lokalnym**; wąskim gardłem jest TTS.

**Napotkane problemy i poprawki:**
- Podwójne ręce Haru („ghost arms”) — usunięto ręczne `motion('Idle')`; idle startuje sam z pixi-live2d-display.
- VRM 0.x (VRoid) renderował się jako szary manekin — `three-vrm` 3.7 nie podpina tekstur z `extensions.VRM.materialProperties`; przebudowano materiały na unlit `MeshBasicMaterial` z tekstur wyciągniętych z `bufferViews` GLB (12/12 materiałów).
- `idle_loop.vrma` z ChatVRM zniekształcał rig VRM 1.0 → wyłączony, proceduralny idle.
- Overlay w trybie automatyzacji pozostaje click-through i nie pokazuje toolbara pod prawdziwym kursorem (żeby nie przeszkadzać użytkownikowi i nie psuć zrzutów).
- Typewriter w dymku kończy się na ~78% audio, żeby całe zdanie było czytelne przed końcem linii.
- Model `mistral:latest` nie trzymał formatu JSON Lines (odpowiadał po polsku prozą) → domyślnym modelem paczek został `huihui_ai/gemma-4-abliterated:e4b`, który zwraca poprawne linie JSON.

**Screenshoty (`.docs/screenshots/`):**
- `M1-01-panel-start.png`, `M1-02-overlay-kana-greeting.png`, `M1-03-overlay-kana-idle.png`, `M1-04-overlay-kana-chat.png`, `M1-05-panel-memory.png`, `M1-06-overlay-shiori-vrm-greeting.png`, `M1-07-panel-switched-to-shiori.png`, `M1-08-panel-global-settings.png`, `M1-09-panel-chat.png` (indeks i opis: `screenshots/README.md`).

**Otwarte / do zrobienia w następnej sesji:**
- Test ręczny na pulpicie: klikalność overlayu (poke/pat/drag), tray, PTT z prawdziwym mikrofonem (F9), DND/wyciszenie, wybór urządzeń audio.
- Autonomia na żywo: uruchomić rdzeń bez `CHARMY_AUTONOMY_DISABLE` (kontekst `context.update` jest już wysyłany co 15 s) i sprawdzić triggery `idle`/`return`/`late_night`/`active_app` + log decyzji.
- OpenCode Go: dodać klucz i sprawdzić na żywo (`llm.test`, czat, model lista); awaryjnie Ollama.
- Wydajność: cel ≤1,5 s pierwszy dźwięk — krótsza pierwsza linia, streaming TTS / `flash-attn`, ewentualnie 1.7B; obecnie ~4,2 s.
- Klip użytkownika do klonu + odsłuch bake-offu (VoxCPM2/CosyVoice3 to na razie hooki w `bakeoff.py`).
- ASR: domyślny model `small` → rozważyć `large-v3-turbo`; testy PL/EN; zależność od PyAV usunięta.
- M2/M3: character bible Kany, eval 50 scenariuszy, refy emocji + aizuchi, pamięć v2, edytor paczek, onboarding, miniatury kart.

---

## 2026-12-28 — Dzień 0: dokumentacja, plan, repozytorium

**Zrobione:**
- Ustalono wymagania i architekturę w sesji planowania (lista postaci, osobna pamięć per companion, zero-shot klon głosu z jednego klipu, Live2D + VRM, OpenCode Go + Ollama, PTT + tekst, lokalna autonomia, język dymka z opcji).
- Zebrano research: projekty referencyjne (Open-LLM-VTuber, AIRI), kandydaci zero-shot TTS (Qwen3-TTS, VoxCPM2, Fun-CosyVoice3, MOSS-TTS-Realtime, Chatterbox), OpenCode Inference/Go, Ollama, sprzęt użytkownika.
- Powstała pełna dokumentacja w `.docs/`: opis projektu, plan M0–M3, szczegółowa checklista, research, decyzje, setup, dziennik, indeks screenshotów.
- Utworzono repozytorium GitHub `kmk00/kmk00-charmy` (prywatne) i wypchnięto pierwszy commit.

**Zmienione pliki / zadania (CHECKLIST):**
- `DOC-01`…`DOC-04` (repo, struktura `.docs/`, README + `.gitignore`, opis projektu/plan/checklista).

**Decyzje / problemy:**
- Repozytorium na start **prywatne** — ze względu na prywatny charakter persony, plany klonu głosu i przyszłe dane; można upublicznić później świadomie.
- Brak licencji do decyzji użytkownika (`DOC-05`).
- Otwarte potrzeby (nie blokują M0): klip referencyjny głosu, konto/klucz OpenCode Go, decyzja o drugiej postaci testowej, docelowy awatar Kany.

**Screenshoty:**
- Brak — brak implementacji. Pierwsze zrzuty planowane w M0 (`OVL-10`).

**Następny krok:**
- M0: szkielet `apps/desktop` + `services/core` (`CORE-01`…`CORE-10`), spike overlayu na Cinnamon/X11 (`OVL-01`…`OVL-10`), bake-off TTS (`TTS-01`…`TTS-10`).
