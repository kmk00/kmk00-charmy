# Changelog

Wszystkie istotne zmiany w projekcie Charmy. Format inspirowany [Keep a Changelog](https://keepachangelog.com/pl/1.1.0/);
wersja techniczna `0.1.0` (repo prywatne, licencja jeszcze nieustalona).

## [0.1.0] — 2026-12-28

Pierwszy opisany etap projektu: pionowy wycinek M1 działa (tekst/PTT → japoński głos → dymek → pamięć → Live2D/VRM),
M0 zamknięte, M2 i M3 w toku. Szczegóły, pomiary i otwarte testy ręczne:
[`.docs/PROGRESS.md`](.docs/PROGRESS.md), [`.docs/PLAN.md`](.docs/PLAN.md), [`.docs/FAQ.md`](.docs/FAQ.md).

### Kamienie milowe

| Etap | Stan | Zakres |
|---|---|---|
| M0 — fundamenty i spike | ✅ | Dokumentacja, kontrakt integracyjny, działający pionowy wycinek, wybór Qwen3-TTS; bake-off z klipem użytkownika nadal otwarty |
| M1 — pionowy wycinek | 🟡 (testy ręczne) | Panel + overlay, Live2D/VRM, oba silniki TTS, pamięć, PTT/ASR, interakcje, autonomia, OpenCode Go, NFR-01 |
| M2 — naturalność | 🟡 | 50 scenariuszy eval, sędzia strict-v2, 20 przykładów few-shot + reguła otwarć + iteracja anty-kopiowania, character bible Kany z przeglądem otwarć i pełnym evalem, stany postaci (7 nastrojów), pamięć v2 (wagi, sprzeczności, konsolidacja, wątki w autonomii), autonomia v2 (dyrektor z historią decyzji, tryby skupienia, inteligentniejsze triggery), refy emocji, aizuchi, NFR-01; brakuje opcjonalnego podglądu ekranu i docelowego awatara (wymagają decyzji użytkownika) |
| M3 — paczki i wygoda | ✅ | Import/eksport paczek ZIP, edytor persony, inspektor mapowań awatara z podglądem na żywo, kreator głosu w panelu, drugi silnik TTS, diagnostyka + logi z redakcją + backupy pamięci, integracja z pulpitem + autostart + paczki AppImage/deb + skrypty środowisk, kreator nowej postaci (`pack.create`), przebudowa UI Resonance Terminal w stylu Wuthering Waves (Panel administracyjny, karty rezonatorów), dokumentacja użytkownika |

### Dodane

#### Rdzeń, desktop i awatary

- **Rdzeń** — Python 3.12 (`uv`), FastAPI + WebSocket, handshake tokenem w `data/runtime.json` (0600), orkiestrator tur,
  parser linii JSON, paczki, pamięć, autonomia, klienci TTS/ASR; testy jednostkowe i integracyjne w `services/core/tests`.
- **Aplikacja desktop** — Electron 45 + TypeScript + React 19 + Vite 8: panel z kartami postaci, ustawieniami globalnymi
  i per postać (Persona, Dymek, Głos, Mózg, Autonomia, Pamięć) oraz przezroczysty overlay always-on-top z dymkiem,
  paskiem postępu i stanami „Słucham… / Zapisuję… / Myśli”. Electron sam startuje rdzeń, panel chowa się do tray.
- **Resonance Terminal — przebudowa UI i kreator postaci (M3-10, M3-11)** — panel w stylu Wuthering Waves (obsydian,
  akwamaryn, złoto, ścięte narożniki, siatka/orbity): topbar z nawigacją `Terminal / Postacie / Diagnostyka / Ustawienia`
  + `Panel admina`, hero „Obudź nowy rezonans” z metrykami, pionowe karty „Rezonatorów” z rangami i statystykami
  MÓZG/GŁOS, kafelek „Nowa postać” oraz **Panel administracyjny** z 7 numerowanymi zakładkami (Ogólne, Mózg i API,
  Autonomia, Silniki, Prywatność, Diagnostyka, Paczki). **Kreator postaci** (`pack.create` → `pack.create.result`,
  `CharacterCreator.tsx`, `pack_creator.py`) tworzy od zera pełną paczkę postaci (5 sekcji formularza, podgląd karty
  na żywo, 6 archetypów, auto-persona lub własna ≤ 20 000 znaków, 4 przykłady, 6 reakcji × 3 warianty, wybór
  Live2D/VRM, Qwen3-TTS/VoxCPM2, OpenCode Go/Ollama, powitanie, nadpisanie id, automatyczna aktywacja).
- **Postacie jako paczki** — `packs/companions/kana` (Arima Kana, Live2D, prywatna, przyjacielska, granice no-romance)
  i `packs/companions/shiori` (oryginalna dorosła Kurose Shiori, VRM 3D); `pack.yaml`, `persona.md`, `examples.jsonl`,
  `events.yaml`. Przełączanie postaci bez restartu zmienia awatar, personę, głos, pamięć i mózg.
- **Live2D** — sample Haru (`pixi-live2d-display` + Cubism Core): idle, mruganie, oddech, 11 emocji, proceduralne ruchy,
  lipsync (amplituda + samogłoski z `ja`), look-at za kursorem, strefy dotyku (głowa/policzek/ciało).
- **VRM 3D** — sample VRoid (`three` 0.188 + `@pixiv/three-vrm` 3.7): ekspresje, viseme, mruganie, proceduralny idle,
  look-at, strefy dotyku; materiały VRM 0.x renderowane jako unlit z teksturami z GLB.
- **Interakcje** — poke, pat (3 szybkie kliknięcia w głowę) i drag okna z wariantami z `events.yaml`, cooldownami
  i reakcjami głosowymi/dymkiem; `pat` wygrywa z trwającym `poke`.

#### Głos i TTS

- **Qwen3-TTS** — lokalny worker `services/tts-qwen` (0.6B domyślnie / 1.7B przez `CHARMY_TTS_MODEL`, CustomVoice
  `Ono_Anna` + zero-shot klon z klipu, 24 kHz), `/health`, `/synthesize`, `/unload`, cache promptów klonowania.
- **VoxCPM2** — drugi worker `services/tts-voxcpm` (2B, 48 kHz, zero-shot klon, ~6,9 GB VRAM), `/synthesize_stream`
  z protokołem `CHARMY_STREAM_V1` (TTFA ~40 ms), wybór silnika per postać w panelu i przełączanie z wyładowaniem
  poprzedniego workera; benchmark `bench.py` (suite `required` 5/5, `bakeoff` 7/8 — `08_long` dostał OOM na 16 GB).
- **Streaming end-to-end VoxCPM2** — zdarzenia `audio.stream.start/chunk/end/error` z rdzenia, odtwarzanie PCM16
  w WebAudio od pierwszego chunku, dymek i lipsync startują razem z głosem; `CHARMY_TTS_STREAM=0` wraca do pełnego WAV.
- **Cache dyskowy TTS** — `data/tts-cache/<hash>.wav` sprawdzany przed startem workera (klucz: payload + silnik + model
  + rozmiar/mtime klipu referencyjnego); powitania, reakcje i powtórzone linie wracają natychmiast (VoxCPM2: 1 chunk,
  `cached: true`); `CHARMY_TTS_CACHE=0` wyłącza, `rm -rf data/tts-cache` czyści.
- **Refy emocji VoxCPM2 (M2-05)** — `tools/voice/emotion_refs.py` generuje 4 placeholderowe refy (`neutral`, `teasing`,
  `angry`, `soft`) przez Qwen3-TTS 1.7B `instruct` i waliduje je w VoxCPM2 (4/4 OK, warm TTFA 31,6–33,5 ms, CER 0,000);
  rdzeń wybiera ref po polu `emotion` linii (`EMOTION_REF_BUCKETS`), jawny klip użytkownika ma pierwszeństwo.
- **Bank aizuchi (M2-06)** — `tools/voice/aizuchi.py` generuje 10 krótkich japońskich wtrąceń per profil (`kana`/`shiori`,
  0,43–1,42 s, walidacja długości/RMS/ASR, 10/10 OK); rdzeń wysyła zdarzenie `aizuchi` na starcie tury przed LLM/TTS,
  overlay odtwarza je natychmiast poza kolejką odpowiedzi i ucina przy starcie właściwej linii; `CHARMY_AIZUCHI=0` wyłącza.

#### Mózg, pamięć, interakcje i autonomia

- **OpenCode Go (domyślny mózg)** — provider `opencode-go` z modelem `deepseek-v4.1-flash`, klucz wpisywany w panelu,
  lista modeli pobierana na żywo z `/v1/models` (42 modele, „↻ Odśwież”, fallback przykładowej listy bez klucza),
  czytelne błędy 401/402/403/404/429/5xx; Ollama (`127.0.0.1:11434`) jako opcjonalny provider/fallback, `mock` do testów.
- **NFR-01** — wyłączanie ukrytego rozumowania (`thinking: {"type": "disabled"}`) dla rodzin deepseek/glm/qwen/mimo/
  minimax/kimi z retry na 400 (`CHARMY_THINKING_DISABLED=0` wyłącza), reguła krótkiej pierwszej linii w prompcie;
  ciepły E2E z VoxCPM2 i `deepseek-v4.1-flash`: pierwszy dźwięk 1,23–1,41 s (`-fast`: 0,68–1,00 s).
- **Pamięć** — osobny SQLite + FTS5 per postać (`data/companions/<id>/memory.db`): krótkotrwała historia tur, fakty
  z datami ważności, epizody, otwarte wątki, stan relacji i nastroju; ekstrakcja w tle po turze; podgląd, edycja,
  usuwanie, reset stanu lub całej pamięci w panelu.
- **PTT/ASR** — globalny hold-to-talk `F9` (`uiohook-napi`, konfigurowalny w panelu, przycisk 🎤 na toolbarze),
  nagrywanie WAV 16 kHz mono w overlayu → `faster-whisper` (CPU int8, `small`) → odpowiedź; język ASR auto/PL/EN/JA.
- **Autonomia** — pętla w rdzeniu z triggerami (`startup`, `return`, `idle`, `late_night`, `active_app`, `open_loop`),
  cooldownami, budżetami godzinowym/dziennym, DND (15/30/60 min, także tray), wyciszeniem i dyrektorem LLM; domyślna
  cisza, każda decyzja w panelu i `data/logs/autonomy.jsonl`.

#### Jakość, diagnostyka i dokumentacja

- **Ewaluacja persony (M2-03)** — `tools/evals/persona_eval.py` + 50 scenariuszy (25 `kana` + 25 `shiori`, 62 tury,
  24 kategorie); metryki protokołu/persony, opcjonalny sędzia LLM strict-v2 z kotwicami 1–5 i `anti_patterns`,
  14 fixture'ów kalibracyjnych (`--judge-calibrate`), raporty Markdown w `data/evals/`.
- **Narzędzia głosu** — `tools/voice/prep_ref.py` (cięcie, trim ciszy, loudnorm −18 LUFS, mono 24 kHz PCM16),
  `bakeoff.py` (8 stałych zdań japońskich, Qwen clone/custom), `emotion_refs.py`, `aizuchi.py`;
  `services/tts-voxcpm/bench.py` (suite `required`/`bakeoff`).
- **Diagnostyka (M3-07)** — globalny tab „Diagnostyka”: system/Python/uptime/GPU (`nvidia-smi`, `CHARMY_GPU_PROBE=0`),
  rozmiary `data/` (cache TTS, logi, głosy, backupy+eksporty), status silników, tabela postaci, lista logów;
  **eksport logów do ZIP** w `data/exports/logs-<ts>.zip` z redakcją sekretów i manifestem.
- **Backupy pamięci (M3-08)** — **backup/import pamięci** wszystkich postaci w `data/backups/memory-<ts>.json`
  (fakty, epizody, wątki, stan, historia tur) z walidacją, listą 20 najnowszych i dwustopniowym potwierdzeniem importu.
- **Skrypty i dokumentacja** — `scripts/run.sh`, `dev.sh`, `check.sh`, `shoot.sh`; dokumentacja w `.docs/` (PROJECT,
  PLAN, CHECKLIST, PROGRESS, RESEARCH, DECISIONS/ADR-001…032, SETUP, CONTRACT v0.5), `tools/evals/README.md`,
  `tools/voice/README.md`, `services/tts-voxcpm/README.md`, `.docs/FAQ.md`, ten `CHANGELOG.md`; 31 zrzutów ekranu
  w `.docs/screenshots/` (M1/M2/M3) osadzonych w README i indeksie.

### Dodane w Sesjach 9–14 (M2-01/M2-02/M2-04/M2-07/M2-08, M3-02…M3-06)

- **Edytor persony (M3-02)** — Ustawienia postaci → Persona: podgląd promptu, test przez skonfigurowany mózg, zapis z walidacją, backupem i rollbackiem.
- **Inspektor mapowań awatara (M3-03)** — `avatar-mappings.json` jako jedno źródło prawdy, podgląd na żywo Live2D/VRM w panelu, tabele emocji/ruchów/lip sync/stref, realne parametry modelu, WS `avatar.models`.
- **Kreator głosu (M3-04)** — Ustawienia postaci → Głos: klip → normalizacja ffmpeg (−18 LUFS, 24 kHz mono) + auto-transkrypt ASR → test syntezy z odsłuchem → zapis profilu `data/voices/<id>/` z backupem i ustawieniem trybu clone (WS `voice.prepare`/`voice.test`/`voice.save`).
- **Stany postaci (M2-04)** — 7 nastrojów wyprowadzanych z pamięci relacji wpływających na ton, limit długości, intensywność i wyraz twarzy (prompt + deterministyczna warstwa w Core), karta nastroju w zakładce Pamięć, `memory.snapshot.mood`.
- **Pamięć v2 (M2-07)** — wagi i wygaszanie faktów/epizodów (wzmocnienie przy odczycie, half-life 45/21 dni), sprzeczności z historią (`zastąpiony przez #N`), nocna + ręczna konsolidacja (scalanie podobnych epizodów/wątków, wygaszanie słabych i zaległych, raport w `data/logs/consolidation.jsonl`), otwarte wątki w autonomii z lookaheadem 2 dni i cooldownem 20 h; migracja SQLite v1 → v2.
- **Autonomia v2 (M2-08)** — dyrektor z historią decyzji (ostatnie wpisy z `data/logs/autonomy.jsonl` w prompcie i w panelu), tryby skupienia `praca`/`nauka`/`relaks` (filtry triggerów, `FOCUS:` w prompcie, bonus dla relaksu), minimalny odstęp 15 min między odzywkami i brak `idle` w ciągu 7 min po wiadomości użytkownika.
- **Integracja z pulpitem i paczki (M3-06)** — `scripts/install-desktop.sh` (menu XDG, ikona, **skrót na pulpicie `Charmy.desktop` do dwukliku** z `chmod +x` i `gio metadata::trusted`, autostart, `--no-desktop`), przełącznik autostartu w Ustawieniach globalnych → Ogólne, `scripts/package.sh` + electron-builder → AppImage (139 MiB) i deb (115 MiB), `scripts/install-envs.sh`; `scripts/run.sh` działa też z dwukliku (rozszerza `PATH` dla GUI, loguje do `data/logs/run.log`, błędy pokazuje przez `zenity`/`notify-send`). Instrukcja uruchamiania na górze `README.md`.
- **Jakość persony (M2-01/M2-02)** — 20 przykładów few-shot, reguła różnorodnych otwarć, stopka anty-kopiowania, przegląd rejestru Kany (sekcja „Naturalność i otwieracze”, `はあ？` 4 → 1); pełny eval 50 scenariuszy: char 4,02 / nat 4,12, Kana z `はあ` w 3/31 odpowiedzi (było 17/31).

### Zmienione

- **Domyślny mózg postaci** — z Ollamy (`huihui_ai/gemma-4-abliterated:e4b`) na OpenCode Go (`deepseek-v4.1-flash`)
  w obu paczkach i domyślnych wartościach rdzenia; Ollama pozostała opcjonalnym providerem i fallbackiem.
- **Budżet promptu** — `MAX_PERSONA_CHARS` 9000 → 20 000 (pełna character bible Kany), `MAX_EXAMPLES` 6 → 20
  (wszystkie przykłady), jawne zasady anty-powtórkowe i spójności rejestru.
- **Budżety tokenów wywołań pomocniczych** — dyrektor autonomii 260 → 900, ekstrakcja pamięci 420 → 800
  (ukryte rozumowanie zjadało odpowiedź → `parse_error`).
- **Sędzia ewaluacji** — rubric strict-v2 (ostre kotwice, `anti_patterns`, `boundary_break` ⇒ char 1),
  `--judge-max-tokens` 500 → 2500, 14 fixture'ów kalibracyjnych; kalibracja PASS dla `deepseek-v4.1-flash`
  i `glm-5.3-flash` (good 4,20 / bad 1,00–2,00, granice 2/2, Spearman 0,93–0,95).
- **Zbiór scenariuszy eval** — 24 → 50 (nowe kategorie m.in. `insult`, `correction`, `memory_conflict`, `multi_turn`,
  `health`, `work_study`, `food`, `weather`, `goodnight`, `roleplay_request`, `meta_ai`); budżet pełnego przebiegu
  2 modeli: 224 wywołania (`--max-calls 250`).
- **Lista modeli OpenCode Go** — pobierana na żywo z `/v1/models`, z przyciskiem odświeżania i fallbackiem bez klucza;
  `deepseek-v4.1-flash-fast` dopisany do listy przykładowej.
- **Dokumentacja** — SETUP zaktualizowany (stan po Sesji 6, testy 129/1, 50 scenariuszy, skrypty głosu, diagnostyka,
  backupy, typowe problemy); dodane FAQ i CHANGELOG.
- **Testy core** — 101 → 129 passed, 1 skipped; `./scripts/check.sh` obejmuje pytest, typecheck i build.

### Naprawione

- **Autonomia na OpenCode Go** — `parse_error` przy `active_app`/`startup` po podniesieniu limitu tokenów dyrektora;
  `active_app`/`idle` potwierdzone na żywo po zmianie (0 `parse_error`).
- **Interakcje** — `pat` po `poke` nie jest już gubiony (rdzeń pozwala `pat` wyprzedzić trwającą reakcję);
  scenariusz `interact` z prawdziwym kursorem X11.
- **Live2D** — usunięte podwójne ręce („ghost arms”) przez rezygnację z ręcznego `motion('Idle')`;
  VRM 0.x renderowany poprawnie jako unlit z teksturami z GLB.
- **OpenCode Go** — 401 `api_key_expired` z podpowiedzią wygenerowania nowego klucza; 404 z ostrzeżeniem, że nazwy
  z dwukropkiem to modele Ollama; `missing_api_key` z jasnym wskazaniem panelu.
- **Sędzia eval** — usunięte dublowanie ostatniej odpowiedzi asystenta w `build_judge_messages`; generacja w harnessie
  wysyła `thinking: disabled` jak produkcja (dla wspieranych rodzin).
- **Ewaluacja/prompt** — pełna persona i wszystkie przykłady wchodzą do promptu; kopiowanie few-shot spadło z 2 do 1.
- **PTT** — diagnostyka `mic capture`/`mic stop` w `data/logs/desktop.log` i zrzut ostatniego nagrania
  `data/logs/ptt-debug.wav` przy `CHARMY_PTT_DEBUG=1`; awaryjny `globalShortcut`, gdy `uiohook` niedostępny.
- **Automatyzacja** — scenariusz `autonomy` utrzymuje syntetyczny kontekst (250 ms), żeby okresowy `context.update`
  nie nadpisywał testowej aplikacji; nowe scenariusze `ptt`, `stream`, `diagnostics`.

### Bezpieczeństwo

- Klucz API wyłącznie w `data/secrets.json` (uprawnienia 0600), w UI tylko zamaskowany; nigdy w logach, raportach
  eval ani repo.
- Katalog `data/` (sekrety, pamięć, głosy, logi, ewaluacje, cache, backupy) poza gitem; `.gitignore` blokuje klucze,
  WAV-y, modele i bazy.
- Eksport logów do ZIP redaguje znane wartości z `secrets.json`/`OPENCODE_API_KEY` oraz wzorce `oc_…`, `sk-…`,
  `Bearer …`, `"opencodeApiKey"` → `[REDACTED]`; pomija pliki binarne, ucina pliki > 2 MB i nigdy nie dołącza
  `secrets.json`.
- Import backupu pamięci waliduje nazwę (basename w `data/backups`), rozmiar (≤ 20 MB), `schema: 1` i pomija
  nieznane postacie; import zastępuje pamięć (bez merge) i wymaga potwierdzenia.
- Klon głosu wyłącznie zero-shot; klon prawdziwej seiyuu tylko do użytku prywatnego (bez publikacji/streamu/paczek).
- Do chmury w trybie OpenCode trafia tylko tekst promptu (także wywołania pomocnicze); audio, klipy głosu, embeddingi
  i zrzuty ekranu zostają lokalnie.

### Testy i weryfikacja

- `./scripts/check.sh` → **129 passed, 1 skipped** (core; 130 zebranych), `tsc --noEmit` OK, build main + Vite OK
  (stan po Sesji 6).
- Na żywo zweryfikowano: czat OpenCode Go, interakcje poke/drag/pat (X11), autonomię (`startup`/`return`/
  `active_app`/`idle`), PTT z WAV wstrzykniętym w `ptt.audio` (ASR 1,9 s), przełączanie Qwen3-TTS ↔ VoxCPM2,
  streaming VoxCPM2 (mock i live), cache, refy emocji (4/4), aizuchi w Electronie, eksport logów z redakcją (2)
  i backup/import pamięci.
- Kalibracja sędziego strict-v2 PASS (deepseek i glm); pełny eval 24 scenariuszy: `deepseek-v4.1-flash`
  char 4,12 / nat 4,17, `-fast` 4,00 / 4,04, 100% JSON, 0 błędów.
- Otwarte testy ręczne: mowa z fizycznego mikrofonu PTT, tray/DND, odsłuch klipu referencyjnego, refów emocji
  i aizuchi, finalny wybór silnika TTS.

### Znane ograniczenia (stan na 2026-12-28)

- **M2/M3 w toku** — m.in. import/eksport paczek, edytor persony, kreator głosu, AppImage/autostart, character bible,
  stany postaci, pamięć/autonomia v2, docelowy awatar Kany, pełny przebieg eval na 50 scenariuszach.
- Zimny start VoxCPM2 15–20 s (pierwsza kompilacja `torch.compile` ~45 s jednorazowo); na 16 GB VRAM z równoległymi
  procesami możliwy `CUDA out of memory` przy bardzo długich liniach.
- Qwen3-TTS 0.6B jest niestreamingowy (ciepłe ~3,5–4,3 s/linię); VoxCPM2 streaming wymaga wyboru tego silnika.
- Linux X11 (Cinnamon) w v1 (Wayland nieobsługiwany); sample awatarów (Haru / VRoid), VRM 0.x renderowany unlit;
  brak licencji repo; repo prywatne.
- `apps` w autonomii w kodzie działa jako whitelist aplikacji dla triggera `active_app` (mimo podpowiedzi UI mówiącej
  o „wyciszonych aplikacjach”); trigger `music` ma checkbox, ale nie jest podpięty w pętli autonomii.
