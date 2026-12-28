# Setup — co przygotować i jak uruchomić

Stan na 2026-12-28 (po Sesji 2). Projekt jest w fazie M1: działa pionowy wyciek „tekst/PTT → japoński głos → dymek → pamięć → Live2D/VRM”. Część rzeczy wymaga jeszcze testów ręcznych (patrz [`CHECKLIST.md`](CHECKLIST.md)).

---

## 1. Co po stronie użytkownika

| Rzecz | Do czego | Kiedy | Jak |
|---|---|---|---|
| Klip referencyjny głosu | Zero-shot klon w TTS i bake-off | M0/M2 (mile widziany) | 8–15 s czystej mowy jednej osoby, bez muzyki; WAV/FLAC/MP3; **transkrypt po japońsku** w pliku `.txt`. Opcjonalnie 2–3 dodatkowe klipy na emocje (zły, złośliwy, miękki). Wrzuć do `data/voices/<nazwa>/refs/` (poza repo) |
| Klucz OpenCode | Mózg w chmurze — **domyślny provider postaci** (Go lub Console pay-as-you-go) | teraz (domyślny) | Konto na <https://opencode.ai/console> → subskrypcja Go ($10/mc) lub balance → personal API key. Klucz wpiszesz w panelu: Ustawienia globalne → Mózg i API. Uwaga: Go jest zaprojektowane pod agentów kodujących — możliwe limity przy companionie; awaryjnie Ollama |
| Ollama | Mózg lokalny — opcjonalny tryb/fallback (nie jest już domyślny) | opcjonalnie | Usługa na `127.0.0.1:11434`; użyj, jeśli wybierzesz provider Ollama w Ustawieniach postaci → Mózg (np. `huihui_ai/gemma-4-abliterated:e4b`; `ollama pull huihui_ai/gemma-4-abliterated:e4b`). `mistral:latest` jest słabym fallbackiem (nie trzyma formatu JSON) |
| Decyzja o docelowym awatarze Kany | Zamiast sample w M2 | M2 | VRM z VRoid Studio (darmowo) **albo** zlecony model Live2D (koszt czasowo-pieniężny) |
| Decyzja o licencji repo | Publikacja kodu | M3 / przed upublicznieniem | Domyślnie brak licencji = wszystkie prawa zastrzeżone |

> **Prywatność:** klipy głosu, wygenerowane próbki, modele i bazy pamięci trzymamy w `data/` (`.gitignore`). Nigdy nie commitujemy ich do repozytorium. Klon prawdziwej seiyuu jest tylko do prywatnego użytku.

---

## 2. Środowisko (stan obecny)

| Element | Stan |
|---|---|
| System | CachyOS, Cinnamon na X11 (v1 wymaga X11) |
| GPU | NVIDIA RTX 5070 Ti 16 GB (sterownik 615.x) |
| RAM / dysk | 30 GB / ~190 GB wolne na `/home` |
| Python | systemowy 3.14 — nie używać bezpośrednio; `uv` tworzy środowiska 3.12 (core, Qwen3-TTS) |
| Node / npm | Node v22.23.2 / npm 10.9 |
| Narzędzia | `git`, `gh`, `uv`, `ffmpeg`, `docker`, `ollama`, `xdotool`, `xprop` |
| Zainstalowane zależności | `services/core/.venv` (z extra `asr`: faster-whisper 1.2.1, numpy), `services/tts-qwen/.venv` (~6,2 GB: qwen-tts 0.1.1, torch 2.16+cu132), `services/tts-voxcpm/.venv` (~5,9 GB: voxcpm 2.0.3, torch 2.11.0+cu130, torchaudio 2.11.0), `apps/desktop/node_modules` (Electron 45.8.2 itd.) |
| Modele | Ollama: `huihui_ai/gemma-4-abliterated:e4b`, `mistral:latest`, `qwen3.8:27b`, `huihui_ai/gemma-4-abliterated:26b`; HF cache: Qwen3-TTS 0.6B/1.7B CustomVoice + Base (~13 GB), VoxCPM2 (`openbmb/VoxCPM2` ~2 GB) |

---

## 3. Uruchomienie

### 3.1. Rdzeń (Python)

```bash
# z katalogu repo
uv sync --project services/core --extra asr     # pierwszy raz / po zmianach
uv run --project services/core charmyd          # nasłuchuje na 127.0.0.1:<losowy port>
```

- Rdzeń zapisuje `data/runtime.json` (port + token, 0600) i usuwa przy czystym zamknięciu.
- `GET /health` → `{"ok": true, "name": "charmy-core", "version": "0.1.0"}`.
- Opcjonalnie `CHARMY_AUTONOMY_DISABLE=1` do testów bez samodzielnego odzywania się; `CHARMY_TTS_DISABLE=1`, `CHARMY_ASR_MODEL=small` (domyślny), `CHARMY_CORE_PORT`.

### 3.2. Workery TTS (Qwen3-TTS, VoxCPM2)

Workery są uruchamiane automatycznie przez rdzeń przy pierwszej syntezie, zgodnie z polem `voice.engine` postaci (`qwen3-tts` — domyślne, albo `voxcpm2`). Przy zmianie silnika rdzeń wyładowuje poprzedni model i zatrzymuje proces, żeby zwolnić VRAM. Pierwsza synteza trwa ~9–20 s (ładowanie modelu + rozgrzewka), kolejne ~3,5–4,3 s na krótką linię (Qwen 0.6B).

Powtarzane linie (powitania, reakcje, testy głosu) są serwowane z cache dyskowego `data/tts-cache/` bez wołania workera — `CHARMY_TTS_CACHE=0` wyłącza cache, `rm -rf data/tts-cache` go czyści.

Ręczny test workera Qwen3-TTS:

```bash
uv run --project services/tts-qwen python worker.py --host 127.0.0.1 --port 8765 &
curl -s http://127.0.0.1:8765/health
curl -s -X POST http://127.0.0.1:8765/synthesize -H 'Content-Type: application/json' \
  -d '{"text":"こんにちは。","language":"Japanese","mode":"custom","speaker":"Ono_Anna"}' --output /tmp/test.wav
```

- `CHARMY_TTS_MODEL=0.6B` (domyślnie) lub `1.7B`, `CHARMY_TTS_ATTN=sdpa`, `POST /unload` zwalnia VRAM.
- Próbki i wyniki bake-offu: `data/voices/samples/`, `data/voice-bakeoff/` (poza repo).

VoxCPM2 (drugi silnik, 48 kHz, zero-shot klon z klipu; **brak wbudowanych mówców** — placeholder używa `data/voices/placeholder/ref_ja.wav`):

```bash
# pierwszy raz / po zmianach w services/tts-voxcpm
uv sync --project services/tts-voxcpm

# ręczny test workera (cwd = repo)
uv run --project services/tts-voxcpm python services/tts-voxcpm/worker.py --host 127.0.0.1 --port 8766 &
curl -s http://127.0.0.1:8766/health
curl -s -X POST http://127.0.0.1:8766/synthesize -H 'Content-Type: application/json' \
  -d '{"text":"こんにちは。","language":"Japanese","mode":"clone"}' --output /tmp/voxcpm-test.wav
```

- Benchmark (wymaga działającego workera na `127.0.0.1:8766`):
  `uv run --project services/tts-voxcpm python services/tts-voxcpm/bench.py --worker-url http://127.0.0.1:8766 --worker-pid <pid> --out-dir data/voices/voxcpm-samples --suite required`
- Wyniki: `data/voices/voxcpm-samples/report.md` (suite `required`) i `data/voice-bakeoff/voxcpm_report.md` (suite `bakeoff`) — poza repo.
- W panelu: Ustawienia postaci → Głos → „Silnik TTS” → `VoxCPM2 (lokalnie, klon z klipu)`. `POST /unload` zwalnia ~7 GB VRAM; po zmianie silnika poprzedni worker jest zatrzymywany automatycznie.

### 3.3. Aplikacja desktop (Electron)

```bash
cd apps/desktop
npm install                 # pierwszy raz
npm run start:fast          # build main + vite build + electron .
# albo: npm start (to samo z pełnym buildem)
```

- Electron sam uruchamia rdzeń (`uv run --project services/core charmyd`), czeka na `/health`, otwiera panel i overlay. Jeśli rdzeń już działa (np. odpalony ręcznie), Electron go użyje.
- Wymagane: `uv` w `PATH` lub `/usr/bin/uv`; katalog `data/` w repo. Można nadpisać: `CHARMY_ROOT`, `CHARMY_DATA_DIR`, `CHARMY_NO_SPAWN=1`.
- Panel startowy: karty postaci, „Ustawienia globalne”, „Ustawienia postaci”. Overlay: awatar + dymek; po najechaniu dolną częścią okna pojawia się toolbar (💬 tekst, 🎤 PTT, ⚙ panel). Globalny hotkey PTT: domyślnie **F9** (przytrzymaj, mów, puść) — konfigurowalny w panelu.
- W zamkniętym panelu aplikacja zostaje w tray (ikona). „Zakończ Charmy” w tray zamyka rdzeń i workery.

### 3.4. Testy

```bash
./scripts/check.sh                              # pytest + typecheck + build
uv run --project services/core pytest -q        # 106 passed, 1 skipped (stan 2026-12-28, po Sesji 2)
cd apps/desktop && npx tsc --noEmit -p tsconfig.json
```

### 3.5. Zrzuty ekranu / E2E (automatyzacja)

```bash
# rdzeń musi działać (lub pozwól Electronowi go wystartować: usuń CHARMY_NO_SPAWN)
cd apps/desktop
CHARMY_NO_SPAWN=1 CHARMY_SHOT_DIR=/tmp/charmy-shots CHARMY_SHOT_SCENARIO=m1 CHARMY_AUTO_QUIT=1 \
  timeout 430 npx electron .

# scenariusze dodatkowe (prawdziwy kursor X11 przez xdotool / prawdziwa autonomia):
CHARMY_NO_SPAWN=1 CHARMY_SHOT_DIR=/tmp/charmy-interact CHARMY_SHOT_SCENARIO=interact CHARMY_SHOT_INTERACTIVE=1 CHARMY_AUTO_QUIT=1 timeout 240 npx electron .
CHARMY_NO_SPAWN=1 CHARMY_SHOT_DIR=/tmp/charmy-autonomy CHARMY_SHOT_SCENARIO=autonomy CHARMY_AUTO_QUIT=1 timeout 420 npx electron .
```

- Scenariusz `m1`: `M1-01-panel.png`, `M1-02-overlay-greeting.png`, …, `M1-09-panel-global.png` oraz `events.json`.
- Scenariusz `interact` (wymaga `xdotool`, `CHARMY_SHOT_INTERACTIVE=1`): poke w policzek, przeciągnięcie okna, potrójny klik (pat) — zrzuty `M1-10-overlay-kana-poke.png`, `M1-11-…-drag.png`, `M1-12-…-pat.png`, `M1-13-panel-after-interactions.png` + `events.json`.
- Scenariusz `autonomy`: wymusza triggery `return`/`active_app`/`idle` przez `context.update` i zapisuje dymek autonomii (`M1-10-overlay-kana-autonomy.png`), panel (`M1-11-panel-autonomy.png`) i `autonomy_summary.json`.
- W trybie automatyzacji overlay jest domyślnie click-through, toolbar się nie pokazuje, a okno nie przeszkadza w pracy (wyjątek: `interact` z `CHARMY_SHOT_INTERACTIVE=1`).
- Zrzuty overlayu mają kanał alfa; do dokumentacji składamy je na ciemnym tle: `magick -size 560x760 radial-gradient:'#3b2c5c'-'#101120' bg.png shot.png -composite out.png`.
- **Dokumentacja wizualna:** każdą nową rzecz screenshotuje i osadza w README/indeksie dedykowany subagent `docs-screenshots` (`.opencode/agents/docs-screenshots.md`) — patrz `CONTRIBUTING.md`.

### 3.6. Ewaluacja persony (`tools/evals`)

```bash
# sprawdzenie paczek/klucza/scenariuszy bez sieci (klucz tylko zamaskowany)
uv run --project services/core python tools/evals/persona_eval.py --dry-run

# pełny przebieg (dwa modele OpenCode Go, 24 scenariusze, sędzia LLM; raporty w data/evals/)
uv run --project services/core python tools/evals/persona_eval.py \
  --models deepseek-v4.1-flash,glm-5.3-flash --companions kana,shiori --out data/evals --concurrency 2
```

- Wymaga klucza `opencodeApiKey` w `data/secrets.json` lub `OPENCODE_API_KEY`; klucz nigdy nie trafia do raportu (maskowany).
- Wyniki, metryki, wnioski i ograniczenia: `tools/evals/README.md`; opis w `.docs/RESEARCH.md` §8.8.

---

## 4. Pierwsze uruchomienie w aplikacji

1. Otwórz panel (start aplikacji): powinny być 2 karty — Arima Kana (Live2D) i Kurose Shiori (VRM 3D) — oraz sekcja Silniki z trzema zielonymi statusami (LLM, TTS, ASR).
2. Kliknij „Uruchom” przy postaci (albo zostaw aktywną). Overlay pojawi się w prawym dolnym rogu głównego monitora i powita Cię japońskim głosem + dymkiem w języku z opcji.
3. Rozmawiaj: przytrzymaj **F9** i mów (PTT) albo kliknij 💬 na toolbarze i wpisz tekst. Odpowiedź: japoński głos, dymek EN/PL/JA (Ustawienia postaci → Dymek), emocja i ruch postaci.
4. W „Ustawienia postaci” zmienisz język dymka, głos (placeholder / klon z klipu), mózg (domyślnie OpenCode Go + model, opcjonalnie Ollama), autonomię i pamięć.
5. Jeśli wybierzesz OpenCode Go bez klucza, panel pokaże baner „Dodaj klucz” (Ustawienia globalne → Mózg i API) i przykładową listę modeli. Z zapisanym kluczem lista modeli w Ustawienia postaci → Mózg jest pobierana na żywo z `/v1/models` (przycisk „↻ Odśwież”, status „Pobrano N modeli z OpenCode Go”).

---

## 5. Rozwiązywanie problemów

- **Panel pokazuje „Core offline” / „Łączenie z rdzeniem…”** — sprawdź `data/logs/desktop.log` i `data/logs/core.log`; upewnij się, że `uv` jest dostępne i `uv sync --project services/core --extra asr` przeszło. Możesz uruchomić rdzeń ręcznie (`uv run --project services/core charmyd`) i odpalić Electron z `CHARMY_NO_SPAWN=1`.
- **„Model … nie jest dostępny w Ollama”** — dotyczy tylko, gdy w Ustawieniach postaci → Mózg wybrano provider Ollama. Domyślnie postacie używają OpenCode Go (`deepseek-v4.1-flash`); sprawdź klucz API i połączenie. Dla Ollama sprawdź `ollama list` i albo pobierz model, albo zmień model w panelu.
- **Pierwsza odpowiedź trwa ~10–20 s** — worker TTS ładuje model; kolejne linie ~3,5–4,3 s (Qwen) albo ~1–2 s (VoxCPM2). Brak `flash-attn` i streamingu w kliencie Core — patrz `RESEARCH.md` §8. Powtarzane linie powinny trafić do `data/tts-cache/`; jeśli nie chcesz cache, ustaw `CHARMY_TTS_CACHE=0`.
- **Pełne logi/historię ewaluacji persony** znajdziesz w `tools/evals/README.md`; raporty z przebiegów lądują w `data/evals/` (poza repo). `uv run --project services/core python tools/evals/persona_eval.py --dry-run` sprawdza paczki/klucz/scenariusze bez sieci.
- **VoxCPM2: `CUDA out of memory` na długiej linii** — model 2B zajmuje ~7 GB VRAM; w teście bake-offu linia 08_long (bardzo długa) nie zmieściła się przy współdzielonym GPU (16 GB). Użyj krótszych linii, zwolnij VRAM (`POST /unload` lub wyłącz inny worker) albo zostań przy Qwen3-TTS 0.6B. VoxCPM2 nie ma wbudowanych głosów — w trybie placeholder używa `data/voices/placeholder/ref_ja.wav`.
- **Głos brzmi jak placeholder, nie jak seiyuu** — paczka używa wbudowanego głosu Ono_Anna; w Ustawienia postaci → Głos ustaw tryb „Klon zero-shot z klipu” i podaj `refAudio` (ścieżka) + `refText` (transkrypt). Klip umieść w `data/voices/`.
- **PTT nie nagrywa** — sprawdź mikrofon w systemie i uprawnienia; błąd mikrofonu pokaże się w dymku. Hotkey wymaga X11 (`uiohook-napi`); w razie problemów użyj przycisku 🎤 na toolbarze.
- **Kliknięcia w awatar nie działają / przechodzą przez okno** — overlay przełącza click-through na podstawie pozycji kursora (polling 50 ms); zgłoś, jeśli hit-test stref wymaga kalibracji dla Twojego monitora.
- **VRM wygląda płasko** — sample VRoid VRM 0.x są renderowane jako unlit (obejście braku tekstur w three-vrm 3.7); docelowy model VRM 1.0/VRoid powinien wyglądać lepiej.
- **Brak miejsca na VRAM w trybie lokalnym** — użyj mniejszego modelu (np. `huihui_ai/gemma-4-abliterated:e4b`) lub trybu API; `CHARMY_TTS_MODEL=0.6B`; patrz `PROJECT.md` §9.4.
- **Klucz API odrzucony** — sprawdź, czy to klucz z aktywnej subskrypcji Go lub salda Console; przetestuj w Ustawienia postaci → Mózg → „Testuj połączenie”. Komunikat 401 z `api_key_expired` oznacza, że klucz wygasł — wygeneruj nowy w OpenCode Console → API keys (ponowne logowanie nie odnawia tego klucza). 404 przy modelu z dwukropkiem (np. `huihui_ai/…:e4b`) oznacza model Ollama wybrany przy providerze OpenCode Go — wybierz model z listy.
- **`faster-whisper` / ASR** — zainstalowany przez `--extra asr`; działa na CPU int8 z modelem `small`. Jeśli w logach pojawi się błąd `libcublas`, upewnij się, że `CHARMY_ASR_DEVICE` nie jest ustawione na `cuda`.
