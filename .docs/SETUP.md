# Setup — co przygotować i jak uruchomić

Stan na 2026-12-28 (po Sesji 12). M0 ✅, pionowy wycinek M1 działa („tekst/PTT → japoński głos → dymek → pamięć → Live2D/VRM”), M3 ✅, M2 w toku (zostają pamięć v2, autonomia v2, docelowy awatar). Część rzeczy wymaga jeszcze testów ręcznych (patrz [`CHECKLIST.md`](CHECKLIST.md)). Najczęstsze pytania: [`FAQ.md`](FAQ.md); historia zmian: [`../CHANGELOG.md`](../CHANGELOG.md).

---

## 1. Co po stronie użytkownika

| Rzecz | Do czego | Kiedy | Jak |
|---|---|---|---|
| Klip referencyjny głosu | Zero-shot klon w TTS i bake-off | M0/M2 — **nadal do dostarczenia** | 8–15 s czystej mowy jednej osoby, bez muzyki; WAV/FLAC/MP3; **transkrypt po japońsku** w pliku `.txt`. Opcjonalnie 2–3 dodatkowe klipy na emocje (zły, złośliwy, miękki). Przygotuj `tools/voice/prep_ref.py`, wrzuć do `data/voices/<nazwa>/` (poza repo) i podaj ścieżkę + transkrypt w Ustawieniach postaci → Głos |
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
- Opcjonalnie `CHARMY_AUTONOMY_DISABLE=1` do testów bez samodzielnego odzywania się; `CHARMY_TTS_DISABLE=1`, `CHARMY_ASR_MODEL=small` (domyślny), `CHARMY_CORE_PORT`; konsolidacja pamięci: `CHARMY_CONSOLIDATION_HOUR=3` (godzina lokalna), `CHARMY_CONSOLIDATION_TICK_S=900`, `CHARMY_CONSOLIDATION_DISABLE=1` (wyłącza nocną pętlę; ręczne „Skonsoliduj teraz” w panelu działa dalej).

### 3.2. Workery TTS (Qwen3-TTS, VoxCPM2)

Workery są uruchamiane automatycznie przez rdzeń przy pierwszej syntezie, zgodnie z polem `voice.engine` postaci (`qwen3-tts` — domyślne, albo `voxcpm2`). Przy zmianie silnika rdzeń wyładowuje poprzedni model i zatrzymuje proces, żeby zwolnić VRAM. Pierwsza synteza Qwen trwa ~9–20 s (ładowanie modelu + rozgrzewka), kolejne ~3,5–4,3 s na krótką linię (Qwen 0.6B). VoxCPM2 startuje zimno 15–20 s (pierwsza kiedykolwiek kompilacja `torch.compile` ~45 s, cache'owana), a potem strumieniuje z TTFA ~30–50 ms. Przed pierwszym startem warto raz zsynchronizować środowiska: `uv sync --project services/tts-qwen` i (dla VoxCPM2) `uv sync --project services/tts-voxcpm`.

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
- W panelu: Ustawienia postaci → Głos → „Silnik TTS” → `VoxCPM2 (lokalnie, klon z klipu)`. `POST /unload` zwalnia ~7 GB VRAM; po zmianie silnika poprzedni worker jest zatrzymywany automatycznie. Streaming jest wpięty end-to-end (`audio.stream.*` → WebAudio); `CHARMY_TTS_STREAM=0` wraca do pełnych WAV-ów. Refy emocji (`data/voices/placeholder/emotions/`) są wykrywane automatycznie po polu `emotion` linii (sekcja 3.7).

### 3.3. Aplikacja desktop (Electron)

**Najprościej — dwuklikiem:** po jednorazowym `./scripts/install-envs.sh --all` i `./scripts/install-desktop.sh` na pulpicie (katalog z `xdg-user-dir DESKTOP`, tutaj `~/Pulpit`) pojawia się ikona **Charmy** (`Charmy.desktop`), a w menu aplikacji wpis „Charmy”. Dwuklik ikony uruchamia `scripts/run.sh` (bez terminala, log w `data/logs/run.log`): w razie potrzeby buduje UI, startuje Electrona, panel, overlay i rdzeń. Jeśli Cinnamon zapyta o zaufanie, wybierz prawy klik → Właściwości → Uprawnienia → „Zezwól na uruchamianie” (`install-desktop.sh` ustawia też `gio metadata::trusted true`). Szczegóły integracji: §3.9.

Z terminala:

```bash
./scripts/run.sh            # to samo co dwuklik: build + Electron + rdzeń
# albo ręcznie:
cd apps/desktop
npm install                 # pierwszy raz
npm run start:fast          # build main + vite build + electron .
# albo: npm start (to samo z pełnym buildem)
```

- Electron sam uruchamia rdzeń (`uv run --project services/core charmyd`), czeka na `/health`, otwiera panel i overlay. Jeśli rdzeń już działa (np. odpalony ręcznie), Electron go użyje.
- Wymagane: `uv` w `PATH` lub `/usr/bin/uv`; katalog `data/` w repo. Można nadpisać: `CHARMY_ROOT`, `CHARMY_DATA_DIR`, `CHARMY_NO_SPAWN=1`.
- Panel startowy: karty postaci, „Ustawienia globalne”, „Ustawienia postaci”. Overlay: awatar + dymek; po najechaniu dolną częścią okna pojawia się toolbar (💬 tekst, 🎤 PTT, ⚙ panel). Globalny hotkey PTT: domyślnie **F9** (przytrzymaj, mów, puść) — konfigurowalny w panelu.
- W zamkniętym panelu aplikacja zostaje w tray (ikona). „Zakończ Charmy” w tray zamyka rdzeń i workery.

### 3.4. Testy i skrypty

```bash
./scripts/run.sh                                # build + start Electrona (sam startuje rdzeń)
./scripts/dev.sh                                # rdzeń + Vite HMR (5273) + Electron (autonomia wyłączona domyślnie)
./scripts/check.sh                              # pytest + typecheck + build
uv run --project services/core pytest -q        # 202 passed, 1 skipped (stan 2026-12-28, po Sesji 14 + skrót na pulpicie)
cd apps/desktop && npx tsc --noEmit -p tsconfig.json
```

- `scripts/check.sh` uruchamia `pytest` w `services/core`, `tsc --noEmit` i build main + Vite w `apps/desktop`. Testy core nie wymagają sieci, Ollamy ani GPU (mock LLM, atrapy workerów TTS).
- `scripts/dev.sh` ustawia `CHARMY_AUTONOMY_DISABLE=1` domyślnie (nadpisz, jeśli chcesz autonomiczne odzywki w dev); logi: `data/logs/core.dev.log`, `data/logs/vite.dev.log`.

### 3.5. Zrzuty ekranu / E2E (automatyzacja)

Skrót: `./scripts/shoot.sh [katalog_wyjsciowy] [scenariusz]` (domyślnie `/tmp/charmy-shots` i `m1`; scenariusze: `m1`, `interact`, `autonomy`, `ptt`, `stream`, `diagnostics`, `panel`). Skrypt startuje rdzeń, jeśli nie działa (`CHARMY_AUTONOMY_DISABLE=1`), buduje desktop i uruchamia Electron z `CHARMY_AUTO_QUIT=1`. Wymaga X11, GPU dla TTS i działającego mózgu zgodnie z ustawieniami paczek (domyślnie OpenCode Go z kluczem; `interact` dodatkowo `xdotool`). Ręcznie:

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
- Scenariusze dodatkowe: `ptt` (hotkey `F9` + przycisk 🎤, `ptt_summary.json`), `stream` (VoxCPM2 + mock LLM: strumień i cache, `stream_summary.json`), `diagnostics` (klika przyciski w tabie Diagnostyka: eksport logów i backup/import pamięci, `diagnostics_summary.json`), `panel` (sam zrzut panelu).
- W trybie automatyzacji overlay jest domyślnie click-through, toolbar się nie pokazuje, a okno nie przeszkadza w pracy (wyjątek: `interact` z `CHARMY_SHOT_INTERACTIVE=1`).
- Zrzuty overlayu mają kanał alfa; do dokumentacji składamy je na ciemnym tle: `magick -size 560x760 radial-gradient:'#3b2c5c'-'#101120' bg.png shot.png -composite out.png`.
- **Dokumentacja wizualna:** każdą nową rzecz screenshotuje i osadza w README/indeksie dedykowany subagent `docs-screenshots` (`.opencode/agents/docs-screenshots.md`) — patrz `CONTRIBUTING.md`.

### 3.6. Ewaluacja persony (`tools/evals`)

```bash
# sprawdzenie paczek/klucza/scenariuszy bez sieci (klucz tylko zamaskowany)
uv run --project services/core python tools/evals/persona_eval.py --dry-run

# kalibracja sędziego (14 fixture'ów = 14 wywołań; bez generacji czatu)
uv run --project services/core python tools/evals/persona_eval.py --judge-calibrate \
  --judge-model deepseek-v4.1-flash --out data/evals

# pełny przebieg (dwa modele OpenCode Go, 50 scenariuszy = 224 wywołania, sędzia LLM; raporty w data/evals/)
uv run --project services/core python tools/evals/persona_eval.py \
  --models deepseek-v4.1-flash,glm-5.3-flash --companions kana,shiori \
  --out data/evals --max-calls 250 --concurrency 2
```

- Wymaga klucza `opencodeApiKey` w `data/secrets.json` lub `OPENCODE_API_KEY` (env obsługuje skrypt ewaluacji; rdzeń aplikacji czyta klucz z panelu/`data/secrets.json`); klucz nigdy nie trafia do raportu (maskowany).
- 50 scenariuszy (25 `kana` + 25 `shiori`, 62 tury, 24 kategorie). Pełny przebieg 2 modeli z sędzią to 124 generacje + ≤100 ocen = **224 wywołania** — domyślny limit `--max-calls 120` nie wystarczy, użyj `--max-calls 250`. Jeden model z sędzią = 112 wywołań. `--no-judge` liczy tylko metryki deterministyczne; `--from-results <json>` odtwarza raport bez sieci.
- Sędzia strict-v2 (kotwice 1–5, `anti_patterns`, domyślnie `--judge-max-tokens 2500`); generacja wysyła `thinking: disabled` dla wspieranych rodzin (jak produkcja).
- Wyniki, metryki, wnioski i ograniczenia: `tools/evals/README.md`; opis w `.docs/RESEARCH.md` §8.8/8.13; skrót w [`FAQ.md`](FAQ.md).

### 3.7. Refy emocji i aizuchi — skrypty głosu (`tools/voice`)

- `tools/voice/prep_ref.py` — przygotowanie klipu referencyjnego (cięcie, trim ciszy, loudnorm −18 LUFS, mono 24 kHz PCM16):
  `python tools/voice/prep_ref.py INPUT OUTPUT.wav [--start S] [--end E] [--target-lufs -18] [--keep-silence] [--no-loudnorm]`.
- `tools/voice/emotion_refs.py` — 4 placeholderowe refy emocji VoxCPM2 (`neutral`, `teasing`, `angry`, `soft`) + walidacja na VoxCPM2; generacja wymaga Qwen3-TTS **1.7B** (`instruct`, 0.6B go ignoruje). Workery uruchamiasz i zatrzymujesz ręcznie — najpierw Qwen na wolnym porcie (np. 51901), `POST /unload` i stop, dopiero potem VoxCPM2 (np. 51902), żeby nie zabrakło VRAM na 16 GB. Wyniki: `data/voices/placeholder/emotions/` (`<bucket>.wav` + `.txt`, `manifest.json`, `bench_report.md`).
- `tools/voice/aizuchi.py` — 10 krótkich jp. wtrąceń per profil (`kana`, `shiori`) z retry i walidacją ASR (długość 0,4–1,5 s, RMS, clipping, CER ≤ 0,34). `--start-worker` sam uruchamia i zatrzymuje Qwen 0.6B; `--skip-existing` waliduje istniejące klipy bez workera. Wyniki: `data/voices/placeholder/aizuchi/<profil>/` + `bench_report.md`. Rdzeń odtwarza aizuchi natychmiast na starcie tury; `CHARMY_AIZUCHI=0` wyłącza.
- `tools/voice/bakeoff.py` — 8 stałych zdań japońskich na Qwen (clone/custom, wymaga workera Qwen). `services/tts-voxcpm/bench.py` — suite `required`/`bakeoff` (wymaga workera VoxCPM2).
- Pełne flagi, przykłady i wyniki: [`../tools/voice/README.md`](../tools/voice/README.md), [`../services/tts-voxcpm/README.md`](../services/tts-voxcpm/README.md), `services/tts-qwen/README.md` oraz [`FAQ.md`](FAQ.md).

```bash
# najprostsze odświeżenie banku aizuchi (sam startuje i zatrzymuje worker)
uv run --project services/core python tools/voice/aizuchi.py --start-worker
```

### 3.8. Diagnostyka, backupy pamięci i prywatność

- **Globalny tab „Diagnostyka”** (Ustawienia globalne → Diagnostyka): system/Python/platforma/uptime, GPU (`nvidia-smi`; wyłączane `CHARMY_GPU_PROBE=0`), rozmiary `data/` (razem, cache TTS, logi, głosy, backupy + eksporty), zdrowie silników LLM/TTS/ASR, tabela postaci (fakty aktywne, epizody, wątki, rozmiar DB), lista logów i backupów oraz przyciski „Odśwież”, „Eksportuj logi (ZIP)”, „Backup pamięci”.
- **Eksport logów (ZIP):** `data/exports/logs-<ts>.zip` + `manifest.json`; znane wartości z `data/secrets.json`/`OPENCODE_API_KEY` oraz wzorce `oc_…`, `sk-…`, `Bearer …`, `"opencodeApiKey"` są redagowane do `[REDACTED]`; pliki binarne pomijane, pliki > 2 MB ucinane; `secrets.json` nigdy nie trafia do paczki.
- **Backupy pamięci:** `data/backups/memory-<ts>.json` (fakty, epizody, otwarte wątki, stan relacji, historia tur; embeddingi nie są eksportowane, FTS5 przebudowywany przy imporcie). Import z listy w Diagnostyce **zastępuje** pamięć postaci z backupu (bez merge) i wymaga dwustopniowego potwierdzenia; walidacja nazwy (basename w `data/backups`), rozmiaru ≤ 20 MB i `schema: 1`; nieznane postacie są pomijane. Lista pokazuje 20 najnowszych backupów.
- **Logi:** `data/logs/core.log`, `desktop.log`, `tts-worker.log`, `latency.jsonl`, `autonomy.jsonl`, opcjonalnie `ptt-debug.wav` (`CHARMY_PTT_DEBUG=1`); w `dev.sh` także `core.dev.log` i `vite.dev.log`.
- **Prywatność:** klucz w `data/secrets.json` (0600), dane/klipy/pamięć w `data/` poza gitem; do chmury (OpenCode Go) trafia tylko tekst promptu. Szczegóły: `.docs/PROJECT.md` §15, `.docs/CONTRACT.md` §5.5, [`FAQ.md`](FAQ.md).

---

### 3.9. Integracja z pulpitem, autostart i paczki (M3-06)

```bash
# 1) Środowiska (rdzeń + opcjonalnie TTS/Electron) — bez roota
./scripts/install-envs.sh                 # tylko rdzeń: uv sync --project services/core --extra asr
./scripts/install-envs.sh --all           # + Qwen3-TTS (~6 GB), VoxCPM2 (~6 GB), npm install + build
./scripts/install-envs.sh --all --print-plan   # tylko podgląd poleceń

# 2) Wpis w menu + ikona + skrót na pulpicie do dwukliku (XDG, bez roota); --autostart włącza też start przy logowaniu
./scripts/install-desktop.sh              # ~/.local/share/applications/charmy.desktop + ikona + <Pulpit|Desktop>/Charmy.desktop
./scripts/install-desktop.sh --autostart  # + ~/.config/autostart/charmy.desktop
./scripts/install-desktop.sh --no-autostart   # wyłącza autostart (menu/skrót zostają)
./scripts/install-desktop.sh --no-desktop     # bez skrótu na pulpicie (tylko menu + ikona)
./scripts/install-desktop.sh --status     # co jest zainstalowane (menu, ikona, skrót, autostart)
./scripts/install-desktop.sh --uninstall  # usuwa wpis, ikonę, skrót i autostart

# 3) Paczki dystrybucyjne (electron-builder) → release/
./scripts/package.sh                      # AppImage + .deb
./scripts/package.sh --appimage           # tylko AppImage
./scripts/package.sh --dir                # katalog z binarką (release/linux-unpacked)
./scripts/package.sh --print-plan         # podgląd bez budowania
```

- **Skrót na pulpicie (dwuklik):** `scripts/install-desktop.sh` zapisuje `<XDG_DESKTOP_DIR>/Charmy.desktop` (katalog z `xdg-user-dir DESKTOP`, np. `~/Pulpit`, nadpisywalny `CHARMY_DESKTOP_DIR`), ustawia `chmod 0755` i `gio set metadata::trusted true`; wpis ma `Exec="<repo>/scripts/run.sh"`, `Path=<repo>`, `Icon=<ikona hicolor>` i `Terminal=false`. Dwuklik uruchamia `scripts/run.sh`, który dokłada typowe ścieżki GUI do `PATH` (`~/.local/bin`, pi-node/nvm/fnm), w razie braku robi `npm install`, buduje UI, startuje Electrona i zapisuje log do `data/logs/run.log`; przy błędzie w trybie bez terminala pokazuje okno `zenity`/`notify-send` z treścią i ścieżką logu. `--no-desktop` pomija skrót, `--uninstall` go usuwa, a `--status` go raportuje. Po przeniesieniu repo trzeba ponownie uruchomić `install-desktop.sh` (skrót trzyma ścieżkę).
- **Autostart w panelu:** Ustawienia globalne → **Ogólne** → „Autostart przy logowaniu (XDG)” (przełącznik zapisuje/usuwa `~/.config/autostart/charmy.desktop`; obok stan wpisu w menu aplikacji i polecenie, które zostanie uruchomione). Skrypt `install-desktop.sh` i panel operują na tych samych plikach.
- **Co jest w paczce:** aplikacja Electrona (`dist/`, `dist-electron/`, ikona, `uiohook-napi`) + `resources/root` z runtime bez środowisk (`services/{core,tts-qwen,tts-voxcpm}` bez `.venv`, `packs/companions`, `tools`, `scripts`) + `resources/seed-data/voices/placeholder` (placeholder głosu referencyjnego). Paczka ma ~140 MB (AppImage 139 MiB, deb 115 MiB), a nie 12 GB, bo środowiska TTS i modele dociągają się przy pierwszym użyciu.
- **Pierwszy start spakowanej aplikacji** (`AppImage`: `chmod +x Charmy-*.AppImage && ./Charmy-*.AppImage`; `deb`: `sudo dpkg -i Charmy-*.deb`): aplikacja kopiuje runtime do `~/.local/share/charmy/runtime` i seed danych do `~/.local/share/charmy/data`, a rdzeń startuje jako `uv run --project services/core --extra asr charmyd` — `uv` tworzy `.venv` w runtime (potrzebny internet i `uv` w PATH; `ffmpeg`/`ffprobe` w PATH dla kreatora głosu). Klucz OpenCode i własny klip referencyjny wpisujesz w panelu (świeże dane są puste poza seedem placeholderowym). Workery TTS dociągają swoje zależności (~6 GB każdy) przy pierwszej syntezie.
- **Aktualizacja paczki:** dane użytkownika w `~/.local/share/charmy/data` zostają (seed nie nadpisuje istniejących plików). Runtime w `~/.local/share/charmy/runtime` też nie jest nadpisywany — po instalacji nowej wersji paczki usuń go, żeby skopiować świeże usługi/paczki: `rm -rf ~/.local/share/charmy/runtime` (dane i klucze zostają).
- **Uwagi:** AppImage w środowisku bez działającego sandboxu może wymagać `--no-sandbox`; pierwszy start AppImage bez FUSE można odpalić przez `APPIMAGE_EXTRACT_AND_RUN=1 ./Charmy-*.AppImage`. Instalacja deb przez `dpkg -i` na czystym systemie nie była testowana w tym repo.

### 3.10. Kreator nowej postaci i Panel administracyjny (M3-10, M3-11)

- **Kreator postaci:** w panelu (Terminal) kliknij **✦ Nowa postać** (hero / kafelek „Nowa postać” / sekcja Postacie) albo **Panel admina → Paczki → + Nowa postać**. Wypełnij 5 sekcji: tożsamość (imię, id, tagline, relacja/kanon/dorosłość), forma awatara (`Live2D · Haru` albo `VRM 3D · VRoid`), osobowość (archetyp + opcjonalne tło/styl mowy/własna persona), głos/mózg/dymek (Qwen3-TTS/VoxCPM2, OpenCode Go/Ollama, język dymka) i powitanie (ja/gloss/emocja/intensywność/ruch). Po prawej widać podgląd karty na żywo; kliknij **✦ Utwórz postać** — rdzeń wygeneruje paczkę `packs/companions/<id>/` (`pack.yaml`, `persona.md`, `examples.jsonl`, `events.yaml`), zwaliduje ją i doda postać do Terminala. Jeśli id już istnieje, pojawi się checkbox „Nadpisz” (pamięć i ustawienia zostają). Romans wymaga `adult=true` + `canon=original`. Kreator używa zawsze głosu placeholder i wbudowanych modeli awatarów — własny głos dodasz w Kreatorze głosu (M3-04), a nowe pliki Live2D/VRM trzeba podmienić ręcznie w `apps/desktop/public/avatars/` i `avatar-mappings.json`.
- **CLI/WS:** kreator wysyła `pack.create` (`CONTRACT.md` §5.13, v0.14) i odbiera `pack.create.result`; generator: `services/core/charmy_core/pack_creator.py` (`create_pack`), testy `services/core/tests/test_pack_creator.py`.
- **Panel administracyjny (UI w stylu Wuthering Waves):** przycisk **⚙ Panel admina** w topbarze otwiera modal z numerowanymi zakładkami 01–07: Ogólne, Mózg i API, Autonomia, Silniki, Prywatność, Diagnostyka, Paczki. Terminal główny ma topbar z nawigacją (`Terminal / Postacie / Diagnostyka / Ustawienia`), hero „Obudź nowy rezonans” z metrykami, pionowe karty „Rezonatorów” i kafelek „Nowa postać”. Wszystkie dotychczasowe akcje i atrybuty `data-*` automatyzacji zostały zachowane.
- **Narzędzie CLI do szybkiego testu generatora** (opcjonalnie): `uv run --project services/core pytest -q services/core/tests/test_pack_creator.py`.

## 4. Pierwsze uruchomienie w aplikacji

1. Otwórz panel (start aplikacji): powinny być 2 karty — Arima Kana (Live2D) i Kurose Shiori (VRM 3D) — oraz sekcja Silniki z trzema zielonymi statusami (LLM, TTS, ASR).
2. Kliknij „Uruchom” przy postaci (albo zostaw aktywną). Overlay pojawi się w prawym dolnym rogu głównego monitora i powita Cię japońskim głosem + dymkiem w języku z opcji.
3. Rozmawiaj: przytrzymaj **F9** i mów (PTT) albo kliknij 💬 na toolbarze i wpisz tekst. Odpowiedź: japoński głos, dymek EN/PL/JA (Ustawienia postaci → Dymek), emocja i ruch postaci.
4. W „Ustawienia postaci” zmienisz język dymka, głos (placeholder / klon z klipu), mózg (domyślnie OpenCode Go + model, opcjonalnie Ollama), autonomię i pamięć.
5. Jeśli wybierzesz OpenCode Go bez klucza, panel pokaże baner „Dodaj klucz” (Ustawienia globalne → Mózg i API) i przykładową listę modeli. Z zapisanym kluczem lista modeli w Ustawienia postaci → Mózg jest pobierana na żywo z `/v1/models` (przycisk „↻ Odśwież”, status „Pobrano N modeli z OpenCode Go”).
6. W **Ustawieniach globalnych → Diagnostyka** sprawdzisz stan silników, GPU i dysku, wyeksportujesz zredagowane logi (ZIP) i zrobisz backup/import pamięci. Otwarte testy ręczne (fizyczny mikrofon PTT, tray/DND, odsłuch klipu referencyjnego i refów) opisuje [`FAQ.md`](FAQ.md) i [`CHECKLIST.md`](CHECKLIST.md).

---

## 5. Rozwiązywanie problemów

- **Panel pokazuje „Core offline” / „Łączenie z rdzeniem…”** — sprawdź `data/logs/desktop.log` i `data/logs/core.log`; upewnij się, że `uv` jest dostępne (`PATH`, `/usr/bin/uv`, `~/.local/bin/uv` lub `CHARMY_UV`) i `uv sync --project services/core --extra asr` przeszło. Możesz uruchomić rdzeń ręcznie (`uv run --project services/core charmyd`) i odpalić Electron z `CHARMY_NO_SPAWN=1`.
- **Brak `uv`** — rdzeń i workery TTS nie wystartują (w logach „Nie znaleziono polecenia `uv`”); zainstaluj `uv` i zsynchronizuj środowiska (`uv sync --project services/core --extra asr`, `uv sync --project services/tts-qwen`, opcjonalnie `services/tts-voxcpm`). Nie używaj systemowego Pythona 3.14.
- **„Model … nie jest dostępny w Ollama”** — dotyczy tylko, gdy w Ustawieniach postaci → Mózg wybrano provider Ollama. Domyślnie postacie używają OpenCode Go (`deepseek-v4.1-flash`); sprawdź klucz API i połączenie. Dla Ollama sprawdź `ollama list` i albo pobierz model, albo zmień model w panelu.
- **Pierwsza odpowiedź trwa dłużej** — worker TTS ładuje model: Qwen 9–20 s, VoxCPM2 15–20 s (pierwsza kompilacja `torch.compile` ~45 s). Kolejne linie: Qwen ~3,5–4,3 s, VoxCPM2 ze streamingiem pierwszy chunk ~30–50 ms (ciepły E2E z OpenCode Go 1,23–1,41 s). Powtarzane linie trafiają do `data/tts-cache/`; `CHARMY_TTS_CACHE=0` wyłącza cache. Brak `flash-attn` — patrz `RESEARCH.md` §8.
- **TTS timeout** — sprawdź `data/logs/tts-worker.log` (pierwszy start może pobierać model HF); limity startu/syntezy: `CHARMY_TTS_START_TIMEOUT_S` (150 s) i `CHARMY_TTS_TIMEOUT_S` (180 s).
- **Pełne logi/historię ewaluacji persony** znajdziesz w `tools/evals/README.md`; raporty z przebiegów lądują w `data/evals/` (poza repo). `uv run --project services/core python tools/evals/persona_eval.py --dry-run` sprawdza paczki/klucz/scenariusze bez sieci.
- **VoxCPM2: `CUDA out of memory` na długiej linii** — model 2B zajmuje ~7 GB VRAM (Qwen 0.6B ~4,9–5,4 GB); na 16 GB z równoległymi workerami/Ollamą/innymi procesami GPU oraz przy bardzo długiej linii (bakeoff `08_long`) może zabraknąć VRAM. Użyj krótszych linii, zwolnij VRAM (`POST /unload`, zmiana silnika w panelu, zatrzymanie równoległego workera), `CHARMY_VOXCPM_OPTIMIZE=0` albo zostań przy Qwen3-TTS 0.6B. VoxCPM2 nie ma wbudowanych głosów — w trybie placeholder używa `data/voices/placeholder/ref_ja.wav` (albo refów emocji).
- **VoxCPM2: błąd `torch.jit` / `libtorchaudio.so`** — niezgodność torch/torchaudio po aktualizacjach; uruchom `uv sync --project services/tts-voxcpm` (piny `torch 2.11.0` / `torchaudio 2.11.0`).
- **Głos brzmi jak placeholder, nie jak seiyuu** — paczka używa wbudowanego głosu Ono_Anna; w Ustawienia postaci → Głos ustaw tryb „Klon zero-shot z klipu” i podaj `refAudio` (ścieżka) + `refText` (transkrypt). Klip przygotuj `tools/voice/prep_ref.py` i umieść w `data/voices/`. Refy emocji i aizuchi to nadal placeholdery (sekcja 3.7).
- **PTT nie nagrywa / `asr_empty`** — sprawdź mikrofon w systemie i uprawnienia; błąd mikrofonu pokaże się w dymku. `CHARMY_PTT_DEBUG=1` zapisuje ostatnie nagranie do `data/logs/ptt-debug.wav`, a `mic capture`/`mic stop` (RMS, peak, sample rate) trafiają do `data/logs/desktop.log`. `asr_empty` = ASR nie rozpoznał mowy (za cicho, artefakty przetwarzania Chromium); domyślne AEC/NS/AGC są włączone w `apps/desktop/src/overlay/audio/recorder.ts` i nie ma na nie przełącznika w UI (szczegóły w [`FAQ.md`](FAQ.md)). Hotkey wymaga X11 (`uiohook-napi`); w razie problemów użyj przycisku 🎤 na toolbarze.
- **Kliknięcia w awatar nie działają / przechodzą przez okno** — overlay przełącza click-through na podstawie pozycji kursora (polling 50 ms); zgłoś, jeśli hit-test stref wymaga kalibracji dla Twojego monitora.
- **VRM wygląda płasko** — sample VRoid VRM 0.x są renderowane jako unlit (obejście braku tekstur w three-vrm 3.7); docelowy model VRM 1.0/VRoid powinien wyglądać lepiej.
- **Brak miejsca na VRAM w trybie lokalnym** — użyj mniejszego modelu (np. `huihui_ai/gemma-4-abliterated:e4b`) lub trybu API; `CHARMY_TTS_MODEL=0.6B`; patrz `PROJECT.md` §9.4.
- **Klucz API odrzucony** — sprawdź, czy to klucz z aktywnej subskrypcji Go lub salda Console; przetestuj w Ustawienia postaci → Mózg → „Testuj połączenie”. Komunikat 401 z `api_key_expired` oznacza, że klucz wygasł — wygeneruj nowy w OpenCode Console → API keys (ponowne logowanie nie odnawia tego klucza). 404 przy modelu z dwukropkiem (np. `huihui_ai/…:e4b`) oznacza model Ollama wybrany przy providerze OpenCode Go — wybierz model z listy.
- **`faster-whisper` / ASR** — zainstalowany przez `--extra asr`; działa na CPU int8 z modelem `small`. Jeśli w logach pojawi się błąd `libcublas`, upewnij się, że `CHARMY_ASR_DEVICE` nie jest ustawione na `cuda`.
- **Diagnostyka i logi** — w Ustawieniach globalnych → Diagnostyka sprawdzisz GPU (`nvidia-smi`; wyłączysz sondę `CHARMY_GPU_PROBE=0`), silniki, dysk i logi; „Eksportuj logi (ZIP)” zapisuje zredagowaną paczkę w `data/exports/`. Nie wklejaj kluczy ręcznie — używaj eksportu. Więcej pytań: [`FAQ.md`](FAQ.md).
