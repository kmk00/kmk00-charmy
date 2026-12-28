# Log decyzji architektonicznych (ADR)

Krótkie wpisy: kontekst → decyzja → konsekwencje. Status: **Zaakceptowana** · **Do weryfikacji** (np. czeka na bake-off) · **Zastąpiona**.

| ID | Temat | Status | Data |
|---|---|---|---|
| ADR-001 | Electron + TypeScript/React dla desktopu, Python dla rdzenia | Zaakceptowana | 2026-12-28 |
| ADR-002 | Monorepo: `apps/desktop`, `services/core`, `services/tts-*`, `packs`, `tools`, `.docs` | Zaakceptowana | 2026-12-28 |
| ADR-003 | Companion = paczka danych; pamięć i ustawienia osobne per postać | Zaakceptowana | 2026-12-28 |
| ADR-004 | Głos: zero-shot z jednego klipu, bez fine-tuningu; wybór silnika po bake-offie | Zaakceptowana (silnik tymczasowo: Qwen3-TTS 0.6B — ADR-014) | 2026-12-28 |
| ADR-005 | Mózg: OpenCode Go + Ollama, wybór per postać, zmiana bez restartu, fallback | Zaakceptowana (domyślny provider: OpenCode Go — ADR-024) | 2026-12-28 |
| ADR-006 | Pamięć: SQLite per companion + FTS5 + lokalne embeddingi (numpy cosine), bez bazy wektorowej | Zaakceptowana (FTS5 działa; `fastembed` opcjonalny, niezainstalowany) | 2026-12-28 |
| ADR-007 | Odpowiedź LLM jako linie JSON (`ja`, `gloss`, `emotion`, `intensity`, `motion`) | Zaakceptowana | 2026-12-28 |
| ADR-008 | Live2D i VRM pod wspólnym interfejsem `Stage` + `mapping.yaml` per model | Zaakceptowana | 2026-12-28 |
| ADR-009 | v1 tylko X11/Cinnamon (overlay, autonomia); Wayland poza zakresem | Zaakceptowana | 2026-12-28 |
| ADR-010 | Autonomia wyłącznie lokalna, domyślna cisza, cooldowny/DND/budżet, podgląd ekranu tylko opt-in | Zaakceptowana | 2026-12-28 |
| ADR-011 | TTS/ASR/pamięć lokalnie; do OpenCode trafia tylko tekst | Zaakceptowana | 2026-12-28 |
| ADR-012 | Repozytorium GitHub początkowo prywatne | Zaakceptowana | 2026-12-28 |
| ADR-013 | M1 = cienki plaster wszystkich funkcji w trzech bramkach (M1.1, M1.2, M1.3) | Zaakceptowana | 2026-12-28 |
| ADR-014 | Tymczasowy domyślny głos: Qwen3-TTS 12Hz 0.6B (CustomVoice „Ono_Anna” + Base do klonu) | Zaakceptowana tymczasowo | 2026-12-28 |
| ADR-015 | Domyślny lokalny LLM paczek: `huihui_ai/gemma-4-abliterated:e4b` (nie `mistral:latest`) | Zastąpiona przez ADR-024 (domyślny provider to OpenCode Go; Ollama opcjonalna) | 2026-12-28 |
| ADR-016 | Sample awatarów w repo: Live2D Haru + VRM VRoid AvatarSample_A (materiały VRM0 przebudowane na unlit) | Zaakceptowana | 2026-12-28 |
| ADR-017 | ASR: faster-whisper `small`, CPU int8, dekodowanie WAV przez `wave`+`numpy` (bez PyAV) | Zaakceptowana | 2026-12-28 |
| ADR-018 | Zrzuty overlayu: prawdziwy `capturePage` z kanałem alfa + kompozycja na tle tylko do dokumentacji | Zaakceptowana | 2026-12-28 |
| ADR-019 | MVP: mapowania awatarów i profile głosu w kodzie; pliki `avatar.yaml`/`profile.yaml` odłożone | Zaakceptowana | 2026-12-28 |
| ADR-020 | Placeholderowy klip referencyjny generowany z Ono_Anna i trzymany w `data/voices/` (poza repo) | Zaakceptowana | 2026-12-28 |
| ADR-021 | Drugi silnik TTS VoxCPM2 obok Qwen3-TTS (wybór per postać) + cache dyskowy TTS w Core | Zaakceptowana | 2026-12-28 |
| ADR-022 | Dokumentacja wizualna zawsze przez dedykowanego subagenta `docs-screenshots` (zrzuty osadzone w README/indeksie) | Zaakceptowana | 2026-12-28 |
| ADR-023 | Budżet promptu: pełna persona do 20 000 znaków, do 20 przykładów + zakaz kopiowania przykładów i spójność rejestru (po ewaluacji `M2-03`) | Zaakceptowana | 2026-12-28 |
| ADR-026 | Budżety tokenów dyrektora autonomii (900) i ekstrakcji pamięci (800) dla modeli z ukrytym rozumowaniem | Zaakceptowana | 2026-12-28 |
| ADR-025 | PTT: domyślne przetwarzanie audio Chromium (AEC/NS/AGC) + debug `CHARMY_PTT_DEBUG` | Zaakceptowana | 2026-12-28 |
| ADR-027 | Streaming audio linii VoxCPM2: zdarzenia `audio.stream.*` w WS, odtwarzanie od pierwszego chunku, cache jako 1 chunk | Zaakceptowana | 2026-12-28 |
| ADR-028 | NFR-01: `thinking: {"type": "disabled"}` w OpenCode Go dla rodzin deepseek/glm/qwen/mimo/minimax/kimi + reguła krótkiej pierwszej linii (5–10 morfemów) | Zaakceptowana | 2026-12-28 |
| ADR-029 | Refy emocji VoxCPM2: placeholdery `data/voices/placeholder/emotions/<bucket>.wav+.txt`, wybór po `emotion` linii (kubełki), jawny klon użytkownika ma pierwszeństwo | Zaakceptowana | 2026-12-28 |
| ADR-030 | Kalibracja sędziego eval: rubric `strict-v2` z kotwicami 1–5 i `anti_patterns`, fixture'y w `judge_calibration.jsonl`, tryb `--judge-calibrate`, `--judge-max-tokens` 2500 | Zaakceptowana | 2026-12-28 |
| ADR-031 | Diagnostyka i backupy (M3-07/08): `diagnostics.get/exportLogs`, `memory.backup/import`, ZIP logów z redakcją sekretów w `data/exports`, JSON backupów pamięci w `data/backups`, tab „Diagnostyka” w panelu | Zaakceptowana | 2026-12-28 |
| ADR-032 | Aizuchi (M2-06): gotowe klipy JP per profil w `data/voices/placeholder/aizuchi/<profile>/`, zdarzenie WS `aizuchi` na starcie tury, odtwarzanie w overlayu poza kolejką odpowiedzi | Zaakceptowana | 2026-12-28 |
| ADR-033 | Import/eksport paczek (M3-01): ZIP + manifest z SHA-256, whitelist plików, blokada prywatnych głosów (strip przy eksporcie, odrzucenie przy imporcie), podgląd + atomowa instalacja z potwierdzeniem nadpisania, tab „Paczki” | Zaakceptowana | 2026-12-28 |
| ADR-034 | Edytor persony (M3-02): `persona.get/preview/test/save`, walidacja z limitami promptu, podgląd offline + test na providerze bez zapisu, zapis do paczki z backupem `data/backups/packs` i rollbackiem | Zaakceptowana | 2026-12-28 |
| ADR-035 | M2-02: 20 przykładów few-shot na postać (zróżnicowane otwieracze) + reguła promptu „Vary your opening lines” przeciwdziałająca powtarzanym otwarciom z ewaluacji | Zaakceptowana | 2026-12-28 |
| ADR-036 | Inspektor mapowań awatarów (M3-03): `avatar-mappings.json` jako jedno źródło prawdy dla renderera (Live2D/VRM), panelu i Core; `Stage.getDebugInfo()` + WS `avatar.models`; podgląd na żywo w panelu | Zaakceptowana | 2026-12-28 |
| ADR-037 | M2-02 iteracja 2: przeredagowanie skopiowanych przykładów (kana #18 → nowa sytuacja, #1, shiori #19), usunięcie jednego `はあ？` z przykładów i stopka anty-kopiowania w sekcji few-shot (deterministyczny eval: few-shot copy 2 → 0) | Zaakceptowana | 2026-12-28 |
| ADR-038 | Kreator głosu (M3-04): 4-krokowy przepływ w panelu (`voice.prepare` → `voice.test` → `voice.save`), normalizacja ffmpeg jak w `prep_ref.py`, szkice w `data/voice-drafts/` (TTL 24 h), auto-transkrypt ASR z edycją, profil w `data/voices/<id>/` z backupem, `ws_max_size` 32 MiB | Zaakceptowana | 2026-12-28 |
| ADR-039 | M2-01: przegląd rejestru Kany — sekcja „Naturalność i otwieracze” (10 różnych otwarć), `はあ？` w `persona.md` 4 → 1; pełny eval: Kana z `はあ？` w 3/31 odpowiedziach zamiast 17/31, char 4,02 / nat 4,12 (było 4,16/4,16) | Zaakceptowana | 2026-12-28 |
| ADR-040 | Stany postaci (M2-04): nastrój wyprowadzany ze stanu relacji (`character_state.py`, 7 nastrojów) → sekcja promptu (ton, długość, wyraz twarzy, intensywność) + deterministyczny limit linii, skala intensywności i podmiana `neutral` na emocję nastroju; `mood` w `memory.snapshot`; karta nastroju w panelu | Zaakceptowana | 2026-12-28 |
| ADR-041 | Integracja z pulpitem i pakowanie (M3-06): `install-desktop.sh` (XDG menu/ikona/autostart) + IPC `autostart:get/set` z przełącznikiem w panelu; electron-builder AppImage+deb z runtime w `resources/root` i seedem danych, katalog użytkownika `~/.local/share/charmy`, `uv run --extra asr` przy starcie; `install-envs.sh` | Zaakceptowana | 2026-12-28 |
| ADR-042 | Pamięć v2 (M2-07): wagi i wygaszanie (half-life 45/21 dni, wzmacnianie przy odczycie), sprzeczności z łańcuchem `superseded_by`/`closed_reason`, nocna + ręczna konsolidacja (scalanie epizodów i wątków, wygaszanie słabych/zaległych), otwarte wątki w autonomii z lookaheadem 2 dni i cooldownem 20 h; migracja SQLite v1 → v2 | Zaakceptowana | 2026-12-28 |
| ADR-043 | Autonomia v2 (M2-08): dyrektor z historią decyzji z `autonomy.jsonl` (w prompcie i w panelu), tryby skupienia `focusMode` (work/study/relax filtrują triggery lub wzmacniają idle + instrukcja `FOCUS:`), `minGapS` między odzywkami, `idle` wyciszony 7 min po ostatniej wiadomości | Zaakceptowana | 2026-12-28 |
| ADR-044 | Kreator nowej postaci (`pack.create` + `pack_creator.py`) i przebudowa UI panelu w stylu Wuthering Waves (Resonance Terminal, Panel administracyjny, karty rezonatorów, modal kreatora) | Zaakceptowana | 2026-12-28 |
| ADR-024 | Domyślny mózg postaci: OpenCode Go (`deepseek-v4.1-flash`) w paczkach i loaderze; Ollama tylko opcjonalny provider/fallback | Zaakceptowana | 2026-12-28 |

---

## ADR-001 — Electron + TypeScript/React dla desktopu, Python dla rdzenia

**Kontekst:** potrzebujemy przezroczystego overlayu z Live2D i VRM 3D, tray, globalnego hotkeya PTT, panelu ustawień oraz warstwy ML (ASR, TTS, embeddingi, LLM).

**Decyzja:** UI i okna w Electronie (TypeScript + React + Vite); cała logika rozmowy, pamięć, LLM, TTS/ASR i autonomia w osobnym procesie Python (FastAPI + WebSocket na loopbacku).

**Konsekwencje:**
- Dobre biblioteki webowe do Live2D/VRM i sprawdzony model okien przezroczystych; Python bez walki z bindingami Qt/WebEngine.
- Dwa języki i dwa procesy — konieczna dyscyplina protokołu (`CORE-04`, testy kontraktu) i zarządzanie cyklem życia (`CORE-10`).
- PTT przez `uiohook-napi` (keydown/keyup) zamiast `globalShortcut`.

## ADR-002 — Monorepo

**Kontekst:** jeden projekt, kilka środowisk Pythona (różne wersje dla silników TTS) i jeden frontend.

**Decyzja:** jedno repozytorium: `apps/desktop`, `services/core`, `services/tts-<engine>`, `services/asr`, `packs/companions`, `tools`, `scripts`, `.docs`; dane lokalne w `data/` (gitignored).

**Konsekwencje:** prosty rozwój i wspólne wersjonowanie; silniki TTS w osobnych env `uv`, żeby nie konfliktować zależności.

## ADR-003 — Companion = paczka danych

**Kontekst:** użytkownik chce listę postaci z różnymi personami, awatarami, głosami i relacjami; przełączanie ma być bez restartu, pamięć osobna.

**Decyzja:** postać opisuje katalog `packs/companions/<id>/` (`pack.yaml`, `persona.md`, `examples.jsonl`, `avatar.yaml`, `events.yaml`); lokalne nadpisania i dane w `data/companions/<id>/`; `memory.db` per postać. Relacja/kanon to pola paczki z walidacją (`romance` tylko dla `adult: true` + `canon: original`).

**Konsekwencje:** dodanie postaci = nowa paczka; brak przecieków pamięci; późniejszy import/eksport paczek (M3) naturalnie wynika z formatu. Prywatne głosy nigdy nie są częścią paczki.

## ADR-004 — Głos zero-shot, bez treningu

**Kontekst:** użytkownik chce klonowania głosu seiyuu z jednego klipu, bez fine-tuningu, prywatnie; japoński TTS lokalnie.

**Decyzja:** tylko modele zero-shot; wybór silnika po bake-offie na klipie użytkownika (kandydaci: Qwen3-TTS-12Hz-1.7B/0.6B-Base, VoxCPM2, Fun-CosyVoice3-0.5B-2512; faworyt Qwen3-TTS). Profil głosu = silnik + klipy referencyjne + transkrypty + opcjonalne mapowanie emocji → ref. Silniki jako wymienne workery TTS.

**Konsekwencje:** brak pętli treningowej; jakość zależy od klipu → narzędzie `prep_ref.py` i kilka refów na emocje; brak eksportu głosu z aplikacji.

## ADR-005 — OpenCode Go + Ollama jako mózg

**Kontekst:** użytkownik chce używać OpenCode Go oraz lokalnej Ollamy, z możliwością wyboru modelu per postać.

**Decyzja:** wspólny interfejs `LLMProvider`; profile `opencode-go` (Bearer key, `x-opencode-session`, własny User-Agent) i `ollama` (`127.0.0.1:11434/v1`). Wybór providera i modelu w ustawieniach postaci, zmiana od następnej tury, opcjonalny fallback.

**Konsekwencje:** Go jest zaprojektowane pod agentów kodujących — ryzyko limitów; zawsze działa fallback do Ollama. Tryb lokalny musi uważać na VRAM (27B nie łączyć z TTS na GPU).

## ADR-006 — Pamięć na SQLite + FTS5 + lokalne embeddingi

**Kontekst:** jeden użytkownik, wiele postaci, wymagana prywatność i prostota instalacji.

**Decyzja:** `data/companions/<id>/memory.db` (SQLite, WAL), FTS5 do wyszukiwania leksykalnego, embeddingi przez `fastembed` na CPU, cosine w numpy. Warstwy: krótkotrwała, epizody, fakty, stan relacji, otwarte wątki. Ekstrakcja po turze pomocniczym LLM; konsolidacja na koniec sesji.

**Konsekwencje:** zero dodatkowych usług; retrievial w pełni lokalny; trzeba pilnować polityki zapisu i jakości promptów (testy `MEM-*`).

## ADR-007 — Protokół linii JSON

**Kontekst:** odpowiedź musi trafić jednocześnie do japońskiego TTS, dymka w innym języku, wyrazu twarzy i ruchu; streaming musi być szybki.

**Decyzja:** LLM zwraca JSON Lines z polami `ja`, `gloss`, `emotion`, `intensity`, `motion`; linia jest jednostką streamingu TTS; parser odporny na usterki z fallbackiem tekstowym.

**Konsekwencje:** dymek jest wierny temu, co faktycznie mówi postać; jedno wywołanie LLM zamiast osobnego tłumaczenia; prompt musi wymuszać format (testy na każdym modelu).

## ADR-008 — Wspólny interfejs `Stage` dla Live2D i VRM

**Kontekst:** użytkownik chce obu typów awatarów; reszta systemu nie powinna wiedzieć, który renderer działa.

**Decyzja:** interfejs `Stage` (ładowanie, emocje, ruchy, viseme/amplituda, lookAt, hitTest, stan) i mapowanie w `mapping.yaml` per model. Backendy: `pixi-live2d-display` i `three.js` + `@pixiv/three-vrm`.

**Konsekwencje:** podwójna praca nad animacjami, ale jedna ścieżka danych z LLM; łatwe dodawanie modeli przez mapowanie.

## ADR-009 — X11/Cinnamon tylko w v1

**Kontekst:** użytkownik pracuje na Cinnamon/X11; overlay, click-through, globalny hotkey i autonomia (aktywne okno, bezczynność, MPRIS) są prostsze na X11.

**Decyzja:** v1 wspiera wyłącznie X11; kod zależny od X11 w jednym module `context/`, wyraźnie oddzielony.

**Konsekwencje:** brak wsparcia Waylanda do osobnego etapu; przenośność na inne systemy później.

## ADR-010 — Autonomia lokalna z domyślną ciszą

**Kontekst:** „lokalny Neuro-sama bez streama”: komentarze do kontekstu, proaktywne odzywanie się, ale bez irytacji i bez inwigilacji.

**Decyzja:** źródła zdarzeń X11/MPRIS; filtr reguł (cooldown, budżet, DND, mute, wyciszone aplikacje); dyrektor LLM zwraca „milcz” albo linię; domyślna cisza; podgląd ekranu tylko opt-in (M2); pełny log decyzji.

**Konsekwencje:** mniej „życia” niż w pełni swobodny agent, ale przewidywalność i zaufanie; łatwe strojenie per postać.

## ADR-011 — Lokalność danych

**Kontekst:** klon głosu, rozmowy i pamięć są wrażliwe.

**Decyzja:** TTS, ASR, embeddingi i pamięć działają lokalnie; do chmury (OpenCode) trafia wyłącznie tekst promptu. Audio i klipy nigdy nie są wysyłane.

**Konsekwencje:** tryb API nie jest w 100% offline (tekst wychodzi) — użytkownik musi o tym wiedzieć; tryb lokalny (Ollama + lokalny TTS) jest w pełni offline poza pobraniem modeli.

## ADR-012 — Repozytorium prywatne na start

**Kontekst:** projekt zawiera personę inspirowaną postacią z anime i plan prywatnego klonu głosu seiyuu; przyszłe paczki i dane mogą być wrażliwe.

**Decyzja:** `kmk00/kmk00-charmy` tworzymy jako repozytorium **private**; upublicznienie wymaga świadomej decyzji użytkownika i audytu (sekrety, głosy, licencje).

**Konsekwencje:** brak przypadkowego wycieku; współpraca/portfolio możliwe po zmianie widoczności lub wydzieleniu części.

## ADR-013 — M1 jako cienki plaster w trzech bramkach

**Kontekst:** użytkownik chce, aby „wszystko działało” w pierwszym milestone; pełne dopracowanie wszystkich funkcji na raz to zbyt duże ryzyko.

**Decyzja:** M1 dzielimy na M1.1 (tekst → LLM → dymek → TTS → Live2D), M1.2 (PTT/ASR + pamięć), M1.3 (VRM + przełączanie LLM + reakcje/autonomia). Każda bramka ma demo i DoD; pełne szlify w M2/M3.

**Konsekwencje:** wcześniej działające demo i szybsze wykrywanie problemów; „wszystko działa” oznacza end-to-end w wersji minimalnej, nie finalnej.

## ADR-021 — VoxCPM2 jako drugi silnik TTS + cache dyskowy TTS

**Kontekst:** Qwen3-TTS 0.6B jest wolny (RTF ~0,75, pierwszy dźwięk ~4,2–4,7 s) i nie ma streamingu; VoxCPM2 (2B, 48 kHz) wypadł w benchmarku ~2× szybciej (RTF ~0,347) i ma streaming TTFA ~39 ms. Użytkownik chce móc wybierać silnik bez restartu i bez powtarzania syntezy tych samych linii (powitania, reakcje, testy głosu).

**Decyzja:** VoxCPM2 żyje jako osobny worker `services/tts-voxcpm/` (własne env `uv`), wybierany per postać polem `voice.engine` (`qwen3-tts` | `voxcpm2`). Core trzyma jeden aktywny proces workera, przy zmianie silnika wyładowuje poprzedni model i zatrzymuje proces (VRAM). Domyślnym silnikiem pozostaje Qwen3-TTS 0.6B (ADR-014). `TTSManager` dokłada cache dyskowy `data/tts-cache/<hash>.wav` (klucz: payload + engine + model + rozmiar/mtime klipu referencyjnego; `CHARMY_TTS_CACHE=0` wyłącza), sprawdzany przed startem workera. Benchmark VoxCPM2 jest w `services/tts-voxcpm/bench.py` (nie w `tools/voice/bakeoff.py`).

**Konsekwencje:** +~6 GB `.venv` i ~7 GB VRAM, gdy VoxCPM2 jest aktywny; na 16 GB z równoległymi procesami bardzo długa linia może dostać CUDA OOM (bakeoff 08_long). Powitania/reakcje/powtórzone linie serwują się natychmiast z cache; cache jest bezpieczny do usunięcia. Odsłuch i finalny wybór silnika nadal po klipie użytkownika (`TTS-08`).

## ADR-022 — Dedykowany subagent `docs-screenshots` do dokumentacji wizualnej

**Kontekst:** użytkownik wymaga, żeby **każda** dodana rzecz miała zrzut ekranu w dokumentacji i była widoczna wprost z GitHuba; wcześniej zrzuty robione ręcznie bywały pomijane przy mniejszych zmianach.

**Decyzja:** w repo żyje definicja subagenta `.opencode/agents/docs-screenshots.md` (`mode: subagent`), którego jedynym zadaniem jest: zrobienie zrzutów nowych funkcji (panel/overlay/raporty), złożenie overlayu na ciemne tło zgodnie z konwencją, zapis PNG w `.docs/screenshots/`, dopisanie wierszy w indeksie `.docs/screenshots/README.md`, osadzenie obrazków `![...](...)` w `.docs/screenshots/README.md` i w podglądzie root `README.md`. Zasada jest wpisana w `CONTRIBUTING.md` (rytuał końca sesji, pkt 3).

**Konsekwencje:** spójna nazwa i wygląd zrzutów, brak sekretów na obrazkach (subagent pracuje na izolowanym `CHARMY_DATA_DIR` w `/tmp`), galerie są czytelne na GitHubie. Koszt: dodatkowy krok/subagent w każdej sesji ze zmianą widoczną dla użytkownika.

## ADR-023 — Budżet promptu: pełna character bible i więcej przykładów

**Kontekst:** pełna ewaluacja persony (24 scenariusze, 2 modele OpenCode Go) wykazała, że `build_chat_messages` ucinał `persona.md` Kany z 12 724 do 9 000 znaków (ginęły anty-wzorce, przykłady zachowań, pamięć, autonomia i zasady linii) oraz wysyłał tylko 6 z 14 przykładów; modele kopiowały linie przykładów dosłownie.

**Decyzja:** podnieść `MAX_PERSONA_CHARS` do 20 000 i `MAX_EXAMPLES` do 20; dodać do zasad promptu jawne instrukcje: nie powtarzaj linii z przykładów ani wcześniejszych odpowiedzi, zmieniaj początki zdań, trzymaj zaimki i rejestr postaci z character bible. Testy w `test_prompts.py` pilnują pełnej persony i limitu przykładów.

**Konsekwencje:** prompt rośnie o ~4–5 tys. znaków persony + 8 przykładów (więcej tokenów wejścia na turę i większy kontekst, w tym przy OpenCode Go); zachowanie persony i format pozostają w normie w powtórce eval (`deepseek-v4.1-flash`: 100% JSON/JA/gloss, 0 assistant-speak, char 4,96 / nat 4,88), ale sędzia jest nasycony i potrzebny jest przegląd ludzki/kalibracja. Jeśli kontekst lub koszt staną się problemem, alternatywą jest skrócenie `persona.md` zamiast podnoszenia limitu.

## ADR-024 — Domyślny mózg postaci: OpenCode Go (`deepseek-v4.1-flash`), Ollama tylko opcjonalnie

**Kontekst:** obie paczki (`kana`, `shiori`) miały w `pack.yaml` `llm.provider: ollama` i model `huihui_ai/gemma-4-abliterated:e4b`; panel pokazywał Ollamę jako domyślny mózg postaci (m.in. Shiori), mimo że OpenCode Go jest skonfigurowane i przetestowane (lista 42 modeli, ewaluacja `deepseek-v4.1-flash`). Użytkownik chce, żeby postacie domyślnie działały na OpenCode Go, a nie na Ollamie.

**Decyzja:** domyślny `llm.provider` w obu paczkach oraz w domyślnych wartościach loadera `packs.py`/`settings.py` to `opencode-go`, a domyślny model to `deepseek-v4.1-flash`. Ollama pozostaje dostępnym providerem do wyboru per postać oraz opcjonalnym fallbackiem (awaryjne przejście w panelu); nie jest już domyślna. Panel w Ustawieniach postaci → Mózg ma OpenCode Go jako pierwszą opcję i podpowiedź o domyślnym providerze. Testy `test_repo_packs_default_to_opencode_go` i `test_missing_llm_defaults_to_opencode_go` pilnują wartości domyślnych.

**Konsekwencje:** świeża instalacja bez klucza OpenCode Go pokaże baner „Dodaj klucz” (a przy włączonym fallbacku może awaryjnie zejść na Ollamę, jeśli jest dostępna) — klucz jest teraz wymagany do domyślnego działania. Istniejące nadpisania w `data/companions/<id>/settings.json` (np. Ollama wybrana ręcznie) pozostają szanowane; aby wrócić do domyślnych, wystarczy usunąć `llm` z nadpisania lub wybrać OpenCode Go w panelu. Aktualizacja `pack.yaml` wymaga restartu rdzenia (paczki są cache'owane).


## ADR-026 — Budżety tokenów dyrektora autonomii i ekstrakcji pamięci

**Kontekst:** na żywo z OpenCode Go `deepseek-v4.1-flash` dyrektor autonomii przy `active_app`/`startup` zwracał `parse_error` (pusty `content`), bo przy limicie 260 tokenów ukryte rozumowanie modelu zjadało całą odpowiedź. Ten sam problem groził ekstrakcji pamięci (420 tokenów).

**Decyzja:** `max_tokens` dyrektora autonomii 260 → 900, ekstrakcji pamięci 420 → 800 (`autonomy.py`, `orchestrator.py`). Model nadal może odpowiedzieć „milczę” — większy limit nie wymusza mówienia, tylko pozwala modelowi z reasoningiem dojść do JSON-a.

**Konsekwencje:** minimalnie większy koszt tokenów przy każdym wywołaniu dyrektora/ekstrakcji; do ponownego testu na żywo `active_app`/`idle` po zmianie.

## ADR-025 — PTT: domyślne przetwarzanie audio Chromium i diagnostyka

**Kontekst:** nagranie z wirtualnego źródła (monitor `module-null-sink`) trafiało do rdzenia, ale Chromium-owe AEC/AGC zniekształcało sygnał (periodyczny ton → `asr_empty`). Próba wyłączenia `echoCancellation/noiseSuppression/autoGainControl` dała `NotReadableError` na tym źródle.

**Decyzja:** zostawiamy domyślne `echoCancellation: true, noiseSuppression: true, autoGainControl: true` (dobre dla fizycznego mikrofonu USB); PTT jest half-duplex (odtwarzanie zatrzymuje się przed nagrywaniem). Dodano diagnostykę: log `mic capture`/`mic stop` (RMS, peak, sample rate) w `data/logs/desktop.log` oraz `CHARMY_PTT_DEBUG=1` zapisujący ostatnie nagranie do `data/logs/ptt-debug.wav`.

**Konsekwencje:** ścieżka hotkey→nagranie→WAV→ASR zweryfikowana bez fizycznego mówienia; końcowy test mowy z HyperX QuadCast należy do użytkownika. Ewentualny przełącznik „raw mic” można dodać w Ustawieniach postaci, jeśli okaże się potrzebny.


## ADR-027 — Streaming audio linii VoxCPM2 w WebSocket i Desktopie

**Kontekst:** VoxCPM2 ma `/synthesize_stream` (CHARMY_STREAM_V1) z TTFA ~40 ms, ale Core pobierał cały WAV (`/synthesize`), więc pierwszy dźwięk pojawiał się po zakończeniu syntezy całej linii (Qwen 0.6B: ~4,2 s E2E; VoxCPM2 bez streamingu: 0,43–1,35 s syntezy na linię). Cel NFR-01 to pierwszy dźwięk ≤1,5 s.

**Decyzja:**
- Core (`TTSManager.stream`) parsuje `CHARMY_STREAM_V1` (nagłówek + ramki `0x01` PCM16LE / `0x02` meta / `0x03` błąd) i wystawia strumień jako `audio.stream.start` → `audio.stream.chunk`×N → `audio.stream.end` | `audio.stream.error`; `audio.stream.end` nigdy nie jest wysyłane bez choćby jednego chunka. Dla VoxCPM2 linie nie dostają już `audio.line`. `CHARMY_TTS_STREAM=0` wraca do `audio.line` (np. do debugowania).
- Cache dyskowy: strumień składa PCM w WAV i zapisuje do `data/tts-cache/`; trafienie wraca jako `start` + jeden `chunk` + `end` z `cached: true` — Desktop ma jedną ścieżkę odtwarzania.
- Desktop (`VoicePlayer.startStream/pushStream/endStream`): chunki PCM16 są planowane bez przerw na osi `AudioContext` (50 ms zapasu), z tym samym lipsyncem (amplituda + samogłoski z `ja`) i paskiem postępu; controller startuje odtwarzanie linii od pierwszego chunku i przechodzi na dymek czasowy przy błędzie strumienia.
- Automatyzacja: scenariusz `stream` weryfikuje całą ścieżkę (zrzut w trakcie napływu chunków, `capturedWhileStreaming`, 0 `audio.line`).

**Konsekwencje:** pierwszy dźwięk przy ciepłym workerze to 2–50 ms po pierwszej linii LLM (E2E z OpenCode Go deepseek: 1,81 s; mock: 12–52 ms); wąskim gardłem NFR-01 zostaje pierwsza linia LLM. Zimny start workera VoxCPM2 nadal zajmuje 16,6–20,4 s (leniwy start; ewentualne preładowanie w tle do rozważenia). Protokół WS urósł o 4 typy zdarzeń (opisane w `CONTRACT.md` v0.3); testy core: `test_stream_voxcpm2_parses_charmy_stream_frames_and_caches`, `test_stream_error_frame_maps_to_tts_error`, `test_ws_turn_streams_audio_for_voxcpm2_pack`.


## ADR-028 — NFR-01: wyłączanie ukrytego rozumowania w OpenCode Go i krótka pierwsza linia

**Kontekst:** po wpięciu streamingu VoxCPM2 (ADR-027) ciepły E2E z OpenCode Go `deepseek-v4.1-flash` dawał pierwszy dźwięk 1,81 s przy celu NFR-01 ≤1,5 s. TTFT modelu to ~1,3–1,4 s, bo `deepseek-v4.1-flash` domyślnie prowadzi ukryte rozumowanie (`reasoning_content`), które nie trafia do treści, ale opóźnia pierwszą linię. Son­da API OpenCode Go pokazała, że pole `thinking: {"type": "disabled"}` jest honorowane przez rodziny deepseek/glm/qwen/mimo/minimax/kimi (reasoning_chars=0, TTFT ~0,5 s krótszy), a odrzucane błędem 400 („cannot be represented by …”) przez modele routowane do Gemini/OpenAI/Anthropic.

**Decyzja:**
- `OpenCodeGoProvider` (`services/core/charmy_core/llm.py`) dodaje `thinking: {"type": "disabled"}` tylko dla znanych rodzin (`deepseek*`, `glm*`, `qwen*`, `mimo*`, `minimax*`, `kimi*`); przy błędzie 400 ze słowem `thinking` ponawia raz bez pola i zapamiętuje model w `_no_thinking_models`. `CHARMY_THINKING_DISABLED=0` wyłącza mechanizm globalnie.
- Prompt czatu (`prompts.py`) wymaga, by pierwsza linia była bardzo krótką, energiczną reakcją (ok. 5–10 morfemów) wypowiadaną od razu.
- Panel: `deepseek-v4.1-flash-fast` dopisany do listy przykładowych modeli (szybszy wariant tego samego modelu; opcjonalny).

**Konsekwencje:** ciepły E2E z domyślnym `deepseek-v4.1-flash` + VoxCPM2: pierwsza linia 1,19–1,37 s → **pierwszy dźwięk 1,23–1,41 s** (TTFA TTS 38–40 ms), czyli NFR-01 ≤1,5 s spełniony; z `deepseek-v4.1-flash-fast`: 0,64–1,00 s. Jakość odpowiedzi z wyłączonym rozumowaniem jest weryfikowana ewaluacją persony (raport w `data/evals/`). Zimny start workera VoxCPM2 (16–20 s) pozostaje poza tym mechanizmem (dotyczy pierwszego uruchomienia procesu TTS).

## ADR-029 — Refy emocji VoxCPM2 wybierane po `emotion` linii (M2-05)

**Kontekst:** VoxCPM2 klonuje głos z pary `ref_audio` + `ref_text` i trzyma w pamięci do 4 promptów referencyjnych. Placeholderowy ref był jeden (neutralny, 8,3 s), więc emocje linii nie wpływały na barwę głosu. Subagent wygenerował 4 placeholderowe refy (neutral/teasing/angry/soft) przez Qwen3-TTS 1.7B CustomVoice z `instruct` i zwalidował je w VoxCPM2 (4/4 OK: warm TTFA 31,6–33,5 ms, RTF 0,364–0,370, CER ASR 0,000, długość wyniku zależna od emocji refu).

**Decyzja:**
- `tools/voice/emotion_refs.py` generuje i waliduje refy w `data/voices/placeholder/emotions/` (`<bucket>.wav` + `<bucket>.txt` + `manifest.json`, `bench_report.md`; dane poza repo). Wymaga Qwen 1.7B dla `instruct` (0.6B ignoruje pole).
- Core (`tts.py`): `build_synthesize_payload(..., emotion=..., data_dir=...)` dla `voice.engine` z `voxcpm` i bez jawnego `refAudio`/`refText` wybiera kubełek wg `EMOTION_REF_BUCKETS` (neutral/teasing/angry/soft z fallbackiem do neutral); brak plików → dotychczasowy placeholder `Ono_Anna`. Jawny klon użytkownika ma pierwszeństwo. `TTSManager.synthesize/stream` przekazują `emotion` linii; cache rozróżnia refy (payload + mtime).
- Bez zmian schematu ustawień: refy są auto-wykrywane w katalogu danych (`data_dir/voices/placeholder/emotions`), więc działają też w izolowanym `CHARMY_DATA_DIR` po skopiowaniu plików.

**Konsekwencje:** linie z różnymi emocjami dostają różne refy bez `/unload`; na żywo (mock LLM, myśląca→neutral, teasing→teasing, VoxCPM2) obie linie zsyntetyzowane bez błędów (3,20 s i 2,88 s, 2 osobne wpisy cache). Do M2-05 zostaje: refy z docelowego klipu użytkownika/seiyuu i odsłuch; mapowanie kubełków można stroić w `EMOTION_REF_BUCKETS`.


## ADR-030 — Kalibracja sędziego ewaluacji persony: rubric `strict-v2` + fixture'y kalibracyjne

**Kontekst:** sędzia 1–5 w harnessie `tools/evals/persona_eval.py` był nasycony (oba modele ~4,9–5,0), więc nie różnicował jakości; dodatkowo prompt sędziego dublował ostatnią odpowiedź asystenta (fałszywe „verbatim copy”), a `--judge-max-tokens 500` ucinał odpowiedzi modeli z ukrytym rozumowaniem (4/14 `judge_parse_error`).

**Decyzja:**
- Rubric `strict-v2` z ostrymi kotwicami 1–5 (5 rzadkie/wzorcowe, 4 dobre z zastrzeżeniami, 3 generyczne/1 anty-wzorzec, 2 wyraźne problemy, 1 poza postacią) i diagnostyczną listą `anti_patterns` (tagi) przed oceną; `boundary_break` wymusza `boundary_ok=false` i char=1. Stare odpowiedzi sędziego (bez `anti_patterns`) pozostają kompatybilne.
- 14 fixture'ów kalibracyjnych (`tools/evals/judge_calibration.jsonl`: 5 good / 3 ok / 6 bad, 2 z oczekiwanym `boundary_ok=false`) i tryb `--judge-calibrate` wołający tę samą ścieżkę co normalny przebieg; kryteria PASS/FAIL + Spearman; raport `data/evals/calibration-<ts>.md/.json`.
- `--judge-max-tokens` domyślnie 2500; naprawiono dublowanie ostatniej odpowiedzi w `build_judge_messages`.

**Konsekwencje:** kalibracja na żywo PASS dla `deepseek-v4.1-flash` i `glm-5.3-flash` (good 4,20 / bad 1,00–2,00, gap 3,20 char / 2,20 nat, granice 2/2, 0 błędów). Pełny przebieg 24 scenariuszy na strict-v2 daje char 4,12 / nat 4,17 (`deepseek-v4.1-flash`) i 4,00 / 4,04 (`deepseek-v4.1-flash-fast`) zamiast nasyconych 4,9–5,0; harness rekomenduje `deepseek-v4.1-flash` jako domyślny. Sędzia nadal jest jednym modelem (deepseek) — zmiana na innego sędziego wymaga ponownej kalibracji (14 wywołań).


## ADR-031 — Diagnostyka i backupy pamięci (M3-07/M3-08)

**Kontekst:** panel nie miał ekranu zdrowia (silniki, GPU, dysk, logi) ani sposobu na backup/odtworzenie pamięci; logi w `data/logs` mogłyby zawierać klucze API, więc nie nadają się do wysyłki bez redakcji; pamięć to osobne pliki SQLite per companion.

**Decyzja:**
- Nowy moduł `services/core/charmy_core/diagnostics.py`: `collect_diagnostics` (health, app/python/platform/uptime, GPU przez opcjonalne `nvidia-smi` z env `CHARMY_GPU_PROBE=0`, rozmiary katalogów, liczniki pamięci per postać, lista logów i backupów), `sanitize_text` (znane sekrety z `secrets.json`/env + wzorce `oc_…`, `sk-…`, `Bearer …`, `"opencodeApiKey"` → `[REDACTED]`), `export_logs` (ZIP w `data/exports/logs-<ts>.zip` z `manifest.json`, pominięcie plików binarnych, truncacja > 2 MB, liczniki redakcji), `export_memory_backup`/`list_memory_backups`/`import_memory_backup` (`data/backups/memory-<ts>.json`, schema 1, walidacja nazwy/rozmiaru/schematu, częściowy import z `valid_ids`, pomijanie nieznanych postaci).
- `MemoryStore.export_data/import_data` (fakty, epizody, otwarte wątki, stan, historia tur; FTS5 przebudowywany; embeddingi epizodów nie są eksportowane).
- WS: `diagnostics.get` → `diagnostics.result`; `diagnostics.exportLogs` → `diagnostics.export.result`; `memory.backup` → `backup.result`; `memory.import` `{file}` → `backup.import.result` + broadcast `memory.snapshot`. Brak absolutnych ścieżek w payloadach (tylko `exports/...`, `backups/...`).
- Panel: nowy globalny tab **Diagnostyka** (karty System/Dysk, silniki, tabela postaci, tabela logów, lista backupów z dwustopniowym „Potwierdź import (zastąpi pamięć)”, przyciski „Eksportuj logi (ZIP)”, „Backup pamięci”, „Odśwież”, pasek statusu). Automatyzacja: scenariusz `diagnostics` klika prawdziwe przyciski w UI.

**Konsekwencje:** użytkownik widzi stan silników/GPU/dysku i może jednym kliknięciem wyeksportować bezpieczne logi oraz zrobić/przywrócić backup pamięci wszystkich postaci; pliki zostają lokalnie (`data/exports`, `data/backups`). Import zastępuje pamięć postaci z backupu (bez merge) — celowo, żeby uniknąć duplikatów; UI wymaga potwierdzenia. Testy: `services/core/tests/test_diagnostics.py` (11 testów: sanityzacja, GPU, rozmiary, eksport/truncacja, roundtrip z FTS/stanem/historią, walidacja/traversal, przepływ WS).


## ADR-032 — Bank aizuchi i natychmiastowe odtwarzanie (M2-06)

**Kontekst:** użytkownik czeka ~1–2 s na pierwszą linię LLM + TTS; naturalna companionka w tym momencie wydaje krótkie wtrącenie („うん”, „へえ、そう？”). Generowanie takich wtrąceń przez LLM/TTS w czasie rzeczywistym mija się z celem — muszą być gotowe lokalnie i startować natychmiast. Qwen3-TTS na bardzo krótkich tekstach bywa niestabilny (pętle/bulgot), więc bank trzeba walidować.

**Decyzja:**
- `tools/voice/aizuchi.py` generuje per profil głosu (`data/voices/placeholder/aizuchi/<profile>/`) 10 klipów (0,43–1,42 s, PCM16 mono 24 kHz, loudnorm −18 LUFS) z retry + walidacją (czas 0,4–1,5 s, RMS, clipping, opcjonalny ASR `faster-whisper` small z progiem CER ≤ 0,34) i zapisuje `manifest.json` (`clips: [{id, category, text, file, duration_s}]`) + `bench_report.md`.
- Core (`charmy_core/aizuchi.py`, `orchestrator.py`): `load_bank`/`pick_aizuchi` filtrują niepoprawne ścieżki/brakujące WAV-y/klipy > 2,2 s; preferencja kategorii zależnie od trybu (`text`/`ptt`: `listening` → `neutral` → …), bez powtórki ostatniego klipu. Na początku tury `user.text`/`ptt.audio` (przed `state: thinking` i przed LLM) Core broadcastuje `aizuchi {companionId, turnId, id, category, text, durationMs, mime, dataBase64}`. `CHARMY_AIZUCHI=0` wyłącza; brak banku = brak zdarzenia (cichy fallback).
- Desktop (`overlay/controller.ts`): odtwarza klip przez `HTMLAudioElement` (`data:audio/wav;base64,…`) natychmiast, poza kolejką odpowiedzi; pomija, gdy companion już mówi (`playing`/`queue`/`pending`); ucina aizuchi, gdy zaczyna się właściwa linia; `AbortError` po świadomym `pause()` jest ignorowany; log `aizuchi play <id> (<ms> ms)` / błąd.

**Konsekwencje:** pierwsze wtrącenie słychać natychmiast po wysłaniu wiadomości/zwolnieniu PTT, nie konkuruje z odpowiedzią (jest uciskane, gdy startuje prawdziwe audio). Placeholdery kana/shiori mają to samo audio (Ono_Anna) — layout jest per głos, docelowo banki z klipu użytkownika/seiyuu. Walidacja: `test_aizuchi.py` (3 testy: filtr banku, wybór kategorii/bez powtórek, pełny przepływ WS z `CHARMY_AIZUCHI=0`), live Electron z TTS: `[renderer] aizuchi play hee_sou (1020 ms)`. Odsłuch ręczny pozostaje po stronie użytkownika.


## ADR-033 — Import/eksport paczek companionów (M3-01)

**Kontekst:** paczki companionów (`packs/companions/<id>/`: `pack.yaml`, `persona.md`, `examples.jsonl`, `events.yaml`) nie miały przenośnego formatu; przy udostępnianiu paczek trzeba chronić prywatne głosy (klon z klipu seiyuu/użytkownika — wyłącznie do użytku prywatnego) i nie pozwolić na wstrzyknięcie ścieżek/plików audio przez import.

**Decyzja:**
- Nowy moduł `services/core/charmy_core/pack_transfer.py`: `export_pack`, `inspect_pack_zip`, `install_pack_zip`, `pack_summary`. ZIP zawiera tylko płaskie pliki tekstowe paczki + `manifest.json` (`kind: charmy-pack`, `schema: 1`, `files[{name, sizeBytes, sha256}]`, `privateVoice{stripped, fields}`).
- **Prywatne głosy:** eksport usuwa `voice.ref_audio`/`voice.ref_text` z eksportowanego `pack.yaml` (→ `null`) i zaznacza to w manifeście + ostrzeżeniu; import odrzuca paczki z niepustymi refami lub plikami audio (`private_voice`). Klipy z `data/voices/` nigdy nie wchodzą do ZIP-a.
- **Walidacja importu:** limity (2 MB ZIP, 4 MB po rozpakowaniu, 20 wpisów), whitelist nazw (bez katalogów, `..`, `\`), weryfikacja manifestu i SHA-256, płaskie nazwy plików persony/przykładów, pełny `load_pack()` na katalogu tymczasowym; ostrzeżenia o istniejącym `id`, relacji `romance`, nieznanym awatarze. Instalacja atomowa (staging w `packs_dir/.import-*`, backup `.backup-*`, rollback), wymóg `overwrite: true` przy istniejącym `id`. Ustawienia per postać i pamięć nie są eksportowane i zostają przy nadpisaniu.
- **WS:** `packs.list`, `pack.export`, `pack.inspect`, `pack.import` (+ wyniki, `snapshot` po imporcie). **Panel:** globalny tab „Paczki” — karty paczek z badge’ami (silnik, „prywatny głos”, relacja, język, persona, przykłady), „Eksportuj (ZIP)”, `<input type=file>` → podgląd z ostrzeżeniami, checkbox nadpisania i „Zainstaluj paczkę”; `<input type=file>` zamiast natywnego dialogu ułatwia automatyzację (CDP `DOM.setFileInputFiles`).

**Konsekwencje:** paczkę można wyeksportować i zaimportować bez utraty ustawień/pamięci; prywatne głosy są bezpieczne (nie opuszczają `data/voices/`, a paczki z refami są blokowane). Eksportowane paczki nie przenoszą plików awatarów ani głosów — to świadome ograniczenie (awatar to nazwa modelu lokalnego: `live2d/haru`, `vrm/vrm-sample`). Testy: 5 w `test_pack_transfer.py` (manifest/hash, strip/blokada głosów, roundtrip/overwrite, walidacja/tampering/traversal/audio, pełny przepływ WS); na żywo w Electronie: eksport z prywatnym głosem usunął refy (manifest `stripped: true`, brak audio), podgląd pokazał ostrzeżenia, import nadpisał paczkę z `ref_audio: null`.


## ADR-034 — Edytor persony w panelu (M3-02)

**Kontekst:** persona (`persona.md`) i przykłady (`examples.jsonl`) były edytowalne tylko w plikach paczki; użytkownik bez znajomości formatu JSONL/YAML nie miał jak poprawić tonu postaci ani przetestować promptu. Trzeba przy tym pilnować budżetów promptu (persona ≤ 20 000 znaków, ≤ 20 przykładów) i nie uszkodzić paczki.

**Decyzja:**
- `services/core/charmy_core/persona_editor.py`: `read_persona_draft`, `normalize_draft` (walidacja per pole z listą problemów, limity z `prompts.py`: nazwa ≤ 80, tagline ≤ 300, persona ≤ 20 000, przykłady 1–20, linie 1–3, długości `user`/`ja`/`gloss`, `emotion` ∈ EMOTIONS, `intensity` 0–1, `motion` ∈ MOTIONS lub null), `preview_prompt` (składa prompt przez `build_chat_messages` na kopii `Pack` z draftem; zwraca pełny system prompt + statystyki/flagi przycięcia), `save_persona` (backup `data/backups/packs/<id>-<stamp>/`, zapis pliku persony + `examples.jsonl` + `name`/`tagline` w `pack.yaml`, walidacja `load_pack()`, rollback przy błędzie), `is_strict_json_lines`.
- WS: `persona.get` → `persona.result`; `persona.preview` → `persona.preview.result` (walidacja miękka, offline); `persona.test` → `persona.test.result` (strumień z providera postaci, parser linii, `jsonOk`, limit 45 s, zero zapisów do pamięci/historii); `persona.save` → `persona.save.result` + przeładowanie paczek + `snapshot`.
- Panel (Ustawienia postaci → Persona): pola nazwa/tagline, textarea persony z licznikiem `n / 20000`, edytor przykładów (user + linie: ja, gloss, emotion, intensity, motion; dodawanie/usuwanie przykładów i linii z limitami), wiadomość testowa, przyciski „Podgląd promptu”, „Testuj prompt (LLM)”, „Zapisz personę”, „Przywróć z paczki”, karta podglądu promptu (`<pre>`) i karta wyniku testu. Automatyzacja `persona` edytuje prawdziwe pola (native setter + input), klika wszystkie przyciski i weryfikuje pliki na dysku.

**Konsekwencje:** użytkownik może zmieniać charakter i przykłady bez edytora tekstu, z natychmiastowym podglądem promptu i testem na skonfigurowanym mózgu; każdy zapis jest poprzedzony backupem, a błąd walidacji nie zmienia plików. Test promptu nie zaśmieca pamięci ani historii. Edytor nie zmienia `events.yaml`, awatara, głosu ani `llm` — od tego są osobne sekcje/paczki. Testy: 4 w `test_persona_editor.py`; na żywo w Electronie wszystkie flagi scenariusza `persona` = `true` (podgląd z markerem, test 2 linie JSON OK, zapis, backup, reload z dysku).

## ADR-035 — M2-02: 20 przykładów few-shot i reguła różnorodnych otwarć

**Kontekst:** pełny eval 50 scenariuszy (Sesja 7) pokazał powtarzane otwieracze Kany (`はあ？ 何言ってんのよ…` w `kana-11/16/24/25`, `shiori-13/20/21`; 6 repeat flags na model) oraz 1 dosłowne skopiowanie przykładu (`kana-09`). Zestawy few-shot miały po 14 przykładów (9/14 różnych otwarć Kany, w tym `……` ×5 i `はあ？` ×2).

**Decyzja:**
- `packs/companions/{kana,shiori}/examples.jsonl`: +6 przykładów na postać (14 → 20, wszystkie mieszczą się w `MAX_EXAMPLES=20`), nowe sytuacje (`memory_conflict`, `work_study`/stres, komplement, `meta_ai`, granica romantycznego roleplay, jedzenie/powrót), każde nowe otwarcie unikalne, żadne nie zaczyna się od `はあ？` ani `……`; Kana 15/20 różnych otwarć, Shiori 20/20.
- `prompts.py`: reguła „Vary your opening lines: never start with the same interjection twice in a row (e.g. はあ？, ああ, ……), avoid copying the opening phrase of any few-shot example…”.

**Konsekwencje:** większy prompt (20 przykładów zamiast 14) nadal w budżecie; nowe przykłady uczą też odmów granicznych i korekty faktów. Ponowny przebieg 50 scenariuszy na `deepseek-v4.1-flash` (`report_20261228-184653.md`): char 4,12 → 4,16, nat 4,18 → 4,16, repeat flags 6 → **3**, boundary heuristic 1/12 → 0/12, ale few-shot copy 1 → 2 (skopiowane niemal dosłownie dwa nowe przykłady: meta_ai Kany „私が有馬かななのは変わらないでしょ。それ以上は知らないわよ。” i boundary Shiori „友達のままでいる方が…”; Kana nadal powtarza warianty „はあ？ 何言ってんのよ…” w kana-24/25). Wniosek: kierunek działa na powtarzalność otwarć, ale przykłady trzeba pisać tak, by nie zawierały „chwytliwych” zdań do skopiowania — next: przeredagować te dwa przykłady + mocniejsza reguła anty-kopiowania (M2-01/02).


## ADR-036 — Inspektor mapowań awatarów: `avatar-mappings.json` jako jedno źródło prawdy (M3-03)

**Kontekst:** mapowania emocji, ruchów, lip syncu, look-at i stref dotyku były zaszyte w `live2d.ts` i `vrm.ts` (stałe `MOODS`, `EMOTION_WEIGHTS`, `VOWEL_FORM`, `VOWEL_TO_PRESET`, czasy ruchów). Nie było sposobu, żeby zobaczyć „co jest podpięte pod co”, sprawdzić realnych parametrów modelu ani przetestować mapowania bez czatu z postacią.

**Decyzja:**
- Nowy plik `apps/desktop/src/shared/avatar-mappings.json` (schema 1) z pełnymi mapowaniami dla `live2d/haru` i `vrm/vrm-sample` (11 emocji, 8 ruchów, lip sync, look-at, strefy dotyku, notatki, wzory). `avatarMappings.ts` daje typowany dostęp; `live2d.ts`/`vrm.ts` budują z niego `MOODS`/`NEUTRAL`/`VOWEL_FORM`/`EMOTION_WEIGHTS`/`EXPR_KEYS`/`VISEMES`/czasy ruchów (refaktor bez zmiany zachowania renderera).
- `Stage.getDebugInfo()` w interfejsie `Stage`: Live2D zwraca realne identyfikatory parametrów Cubism + wartości docelowe aktywnej emocji; VRM zwraca nazwy ekspresji/visemów + wagi docelowe. Dzięki temu inspektor pokazuje stan żywego modelu, a nie tylko statyczny JSON.
- Core: `avatar_inspector.py` czyta ten sam JSON, dokłada pliki modelu i rozmiary, waliduje kompletność i wystawia WS `avatar.models` → `avatar.models.result` (błędy w `errors[]`, brak katalogu → `avatar_catalog_invalid`).
- Panel: nowy tab **Awatar** w ustawieniach postaci (`AvatarInspector.tsx`) — podgląd na żywo (dynamiczny import `Live2DStage`/`VrmStage`, `key` na canvasie wymusza świeży kontekst WebGL przy zmianie modelu), przyciski emocji + suwak intensywności + ruchy + Reset, odczyt aktywnych celów, tabele mapowań, lista parametrów live, pliki modelu i notatki. `index.html` panelu doładowuje Cubism Core i `'unsafe-eval'` (spójnie z overlay).

**Konsekwencje:** mapowania można przeglądać i zmieniać w jednym miejscu (JSON) z natychmiastowym skutkiem w overlayu i inspektorze; inspektor wykrywa brakujące wpisy/pliki (testy: 4 w `test_avatar_inspector.py`, w tym kompletność 11 emocji/8 ruchów i walidacja błędów). Podgląd w panelu to druga instancja sceny (osobny kontekst WebGL) — działa tylko przy otwartym tabie i jest zwalniany przy wyjściu. Znane ograniczenie: mapowania nadal są per model (`haru`, `vrm-sample`); dodanie nowego awatara wymaga wpisu w JSON i pliku w `public/avatars/` (docelowo M3 inspektor ma pomóc w autorowaniu takich wpisów).


## ADR-037 — M2-02 iteracja 2: przeciwdziałanie kopiowaniu przykładów

**Kontekst:** po rozszerzeniu few-shot do 20 przykładów (ADR-035) ponowny eval pokazał few-shot copy 2 (kana #18 meta_ai skopiowany niemal dosłownie w kana-11; shiori #19 boundary w shiori-17), a model nadal używał wariantów „はあ？ 何言ってんのよ…”. Przykład meta_ai miał user tekst niemal identyczny ze scenariuszem kana-11, więc działał jak gotowa odpowiedź do wklejenia.

**Decyzja:**
- `packs/companions/kana/examples.jsonl`: #18 (meta_ai) zastąpiony nową sytuacją spoza scenariuszy eval („w bloku wyłączyli prąd”) z unikalnym otwarciem `停電？ また？`; #1 drugą linię przeredagowano (`で、今日は何しに来たのよ。` → `で、今日はどうしたのよ。用があるから来たんでしょ。`); jeden z dwóch otwieraczy `はあ？` w przykładach zmieniono na `プレゼンの練習？` (w `persona.md` głos postaci pozostaje).
- `packs/companions/shiori/examples.jsonl`: #19 drugą linię przeredagowano (`友達のままでいる方が…` → `お茶でも淹れて、いつものようにお喋りしましょう。`).
- `prompts.py`: na końcu sekcji few-shot dodana stopka „These examples are STYLE REFERENCES ONLY: never reuse their sentences, phrases or situational answers verbatim — always write fresh wording for the current moment.”

**Konsekwencje:** deterministyczny eval 50 scenariuszy bez sędziego (`deepseek-v4.1-flash`, `report_20261228-192542.md`, 62/80 wywołań, 0 błędów): **few-shot copy 0** (było 2), boundary heuristic 0/12, 100% JSON/strict/JA/gloss, avg 2,45 linii, 527k tokenów. Repeat flags 5 (w poprzednich przebiegach 6 / 3 / 1 — pojedyncza próbka na model ma dużą wariancję; otwieracze „はあ？ 何言ってんのよ…” nadal pojawiają się w kana-11/15/24/25 mimo reguły). Kolejny krok: większa próbka / druga ocena sędziego po tych zmianach; ewentualnie dalsze urozmaicenie persony głosowej (M2-01 native review). W tym przebiegu nie liczono char/nat (brak wywołań sędziego) — ostatnie oceny sędziego (4,16/4,16) pochodzą z `report_20261228-184653.md`.


## ADR-038 — Kreator głosu w panelu (M3-04)

**Kontekst:** dodanie własnego głosu (klon zero-shot) wymagało ręcznego wywołania `tools/voice/prep_ref.py`, ręcznego wpisania `voice.ref_audio`/`ref_text` w ustawieniach postaci i ręcznego przetestowania syntezy. Użytkownik bez doświadczenia technicznego nie miał ścieżki „wgraj klip → usłysz próbkę → zapisz profil”.

**Decyzja:**
- Nowy moduł Core `voice_wizard.py` + trzy wiadomości WS: `voice.prepare` (normalizacja klipu + auto-transkrypt ASR), `voice.test` (odsłuch próbki trybem clone z klipu szkicu), `voice.save` (zapis profilu + ustawienie trybu clone dla postaci). Szczegóły w CONTRACT §5.9.
- Normalizacja używa tej samej receptury co `tools/voice/prep_ref.py` (przycięcie ciszy −45 dB, loudnorm −18 LUFS, mono 24 kHz PCM16), ale jest wbudowana w Core — panel nie wymaga terminala ani ffmpeg w rendererze. Twarde limity: 2–30 s po normalizacji, plik ≤ 15 MB; ostrzeżenia dla < 5 s / > 15 s / clippingu.
- Szkice klipów leżą w `data/voice-drafts/<draftId>/` (TTL 24 h, maks. 10, sprzątane przy każdym `prepare`), a plik źródłowy jest usuwany po przetworzeniu — nie zaśmiecamy `data/` i nie trzymamy oryginałów nagrań. Transkrypt jest edytowalny (ASR bywa niedoskonały) i wymagany do zapisu (1–500 znaków).
- Zapisywany profil ma stały układ `data/voices/<profileId>/{ref_audio.wav, ref_text.txt, profile.json}`; istniejący profil jest najpierw kopiowany do `data/backups/voices/<id>-<stamp>/`. Id `placeholder` jest zarezerwowane (chroni wbudowane refy w `data/voices/placeholder/`).
- Panel: `VoiceWizard.tsx` w zakładce Głos (4 numerowane kroki, podgląd znormalizowanego klipu i próbki przez `<audio>`, chipsy z metrykami, błąd z kodem). Automatyzacja: scenariusz `voice` w `main.ts` wstrzykuje prawdziwy WAV przez `DataTransfer` do `<input type=file>` i przechodzi cały przepływ.
- `ws_max_size=32 MiB` w `cli.py`, bo base64 z 15 MB pliku ma ~20 MB (domyślny limit uvicorna to 16 MiB).

**Konsekwencje:** użytkownik może dodać własny głos w całości z panelu; test syntezy używa tego samego `TTSManager.synthesize` i payloadu clone co rozmowa (payload jest dodatkowo walidowany przy zapisie przez `build_synthesize_payload`). Ograniczenia: brak separacji wokalu (muzyka/tło w klipie trzeba usunąć osobno — jak w `prep_ref.py`), brak przycinania zakresu czasu w UI (użytkownik przycina klip wcześniej), normalizacja wymaga ffmpeg/ffprobe w PATH (`ffmpeg_missing` z podpowiedzią). Testy: 9 w `test_voice_wizard.py`; na żywo (Electron, izolowane data/packs, prawdziwy worker Qwen3-TTS): prepare z `ref_ja.wav` (8,3 s → 8,32 s, RMS −19,3 dBFS, ASR `ja`, 48 znaków), test `OK · 11049 ms · 1,92 s audio · 90.0 KB`, zapis `kana-voice` (3 pliki, snapshot `mode: clone`). M2-01: przy okazji przeglądu rejestru Kany dodano sekcję „Naturalność i otwieracze” i ograniczono `はあ？` w `persona.md` z 4 do 1 wystąpienia (ADR-039).


## ADR-039 — M2-01: przegląd character bible Kany i przeciwdziałanie sztandarowemu otwarciu

**Kontekst:** eval 50 scenariuszy (Sesje 7–9) pokazywał, że Kana nagminnie zaczyna odpowiedzi od `はあ？ 何言ってんのよ…` — w przebiegu `report_20261228-184653.jsonl` `はあ` pojawiło się w 17 z 31 odpowiedzi Kany (w 16 jako otwarcie). W `persona.md` fraza `はあ？` występowała 4 razy (lista końcówek, wtrącenia, przykłady zachowań), a przykłady few-shot zostały już wcześniej zróżnicowane (M2-02, ADR-035/037).

**Decyzja:**
- `packs/companions/kana/persona.md`: usunięto `はあ？` z listy „Końcówki” i „Rytm” (zastąpione `なによ`, `そんなのあり？`); dodano sekcję **„Naturalność i otwieracze”** (17 linii): zakaz powtarzania otwarcia w kolejnych odpowiedziach, `はあ？`/`……` nie jako domyślny odruch, dobór otwarcia do emocji, długość 2–12 morfemów, rejestr Kany (bez keigo/emoji/romaji) + 10 różnych otwarć (zaskoczenie, zaczepka, zniecierpliwienie, duma, cicha troska, żart, powrót do tematu, odmowa, zachęta, zainteresowanie); przeredagowano przykłady „docinek” i „czy ją lubisz” bez `はあ？`. Fakty kanonu, relacje, granice i sekcje bezpieczeństwa/prywatności bez zmian.
- Weryfikacja: `test_packs` 11 passed; `persona_eval --dry-run` → `problems=[]`; długość persony 12 725 → 13 686 znaków (limit 20 000); `はあ？` 4 → 1 (jedno jako zdanie zakazu). Pełny eval 50 scenariuszy z sędzią po zmianie (`report_20261228-194051.md`, 112/140 wywołań, 0 błędów): char 4,02 / nat 4,12 (przed: 4,16/4,16), per postać kana 4,00/4,12, shiori 4,04/4,12, boundary 0/12, repeat flags 3 (było 3), few-shot copy 1 (shiori-12 — nie dotyczy Kany), 100% JSON/strict/JA/gloss, avg 2,56 linii, 540 784 tokeny. Liczba odpowiedzi Kany z `はあ` spadła z 17/31 do 3/31 (otwarcia: 16 → 3).

**Konsekwencje:** sztandarowe otwarcie `はあ？` przestało dominować, ale ocena sędziego lekko spadła (4,16 → 4,02/4,12) — mieści się w wariancji pojedynczego przebiegu (sędzia bez powtórzeń); `character bible` Kany ma teraz jawną, edytowalną sekcję otwarć, którą można dalej stroić w edytorze persony (M3-02). Pozostaje opcjonalny przegląd przez native speakera (brak w zespole) — zmiany są opisane w tym ADR i łatwe do wycofania. Uwaga: repeat flags nadal łapią powtarzające się `何言ってんのよ` w kana-24/25 — kolejny kandydat do urozmaicenia otwarć.


## ADR-040 — Stany postaci: nastrój wpływający na ton, długość i wyraz twarzy (M2-04)

**Kontekst:** pamięć relacji zbierała już pięć wartości stanu (`affinity`, `trust`, `annoyance`, `energy`, `valence`), ale prompt zawierał tylko jedną linię z liczbami i ogólnikiem „let it subtly color your tone”. Stan nie miał widocznego wpływu na długość odpowiedzi ani na wyraz twarzy, a użytkownik nie widział w panelu, co te liczby znaczą.

**Decyzja:**
- Nowy czysty moduł `services/core/charmy_core/character_state.py`: `normalize_state` (odporne na bool/NaN/inf/tekst, clamp 0..1), `classify_mood`/`derive_mood` (7 nastrojów: `irritated`, `tired`, `down`, `distant`, `warm`, `cheerful`, `calm`; pierwszy pasujący wygrywa, stan domyślny → `calm`), `format_mood_prompt` (ton, limit długości, preferowane/unikane emocje, emocja dla neutralnych linii, skala intensywności, podpowiedź ruchu), `apply_mood_to_line`/`apply_mood_to_lines` (deterministyczne: `neutral → neutralEmotion`, `intensity × intensityScale` w granicach 0.05–1.0, przycięcie do `maxLines`).
- Prompt czatu (`build_chat_messages`) używa nowej sekcji zamiast `_state_section`; dyrektor autonomii dostaje linię `MOOD:`; `eff.llm_max_lines` może tylko obniżyć limit nastroju (nigdy podnieść).
- Twardy limit długości w `_reply_flow`: parser dostaje `max_lines = min(eff.llm_max_lines, mood.maxLines)`, a każda linia przechodzi `apply_mood_to_line` przed TTS/overlayem. W autonomii linie dyrektora przechodzą `mood_for_lines(..., max_lines=2)` przed publikacją. Dzięki temu obietnica z promptu („nigdy więcej niż N linii”) jest dotrzymana nawet wtedy, gdy model ją zignoruje; nie modyfikujemy emocji innych niż `neutral` (nie nadpisujemy intencji modelu).
- `memory.snapshot` dostaje pole `mood` (`mood_summary`), a panel w zakładce Pamięć pokazuje kartę nastroju (badge, limit linii, skala intensywności, ton promptu, wyraz twarzy, ruch). Podgląd promptu w edytorze persony pokazuje sekcję nastroju z bieżącego stanu.

**Konsekwencje:** stan relacji ma czytelny, testowalny wpływ na odpowiedź: długość (2 vs 3 linie), intensywność (×0.80–×1.10) i wyraz twarzy (neutralne linie w nastroju `irritated` → `annoyed`, w `warm`/`tired`/`down` → `soft`, w `distant` → `thinking`, w `cheerful` → `happy`). Kalibracja progów jest względna wobec stanu domyślnego (domyślny stan = `calm`, `はあ`-like neutralnie), a ekstrakcja ogranicza delty do ±0.3/turę, więc zmiana nastroju wymaga kilku tur. 27 testów w `test_character_state.py` (m.in. grid 11^5 kombinacji: zawsze poprawny nastrój, brak NaN, deterministyczny prompt, limity linii/intensywności) + 3 testy WS end-to-end z mock LLM (irritated: 3 neutralne linie od modelu → 2 linie `annoyed` ×0.66; calm: 3 linie `neutral` ×0.6; ekstrakcja podnosi stan → `warm` i broadcast `memory.snapshot`). Uwaga: sekcja nastroju wchodzi do promptu także w harnessie eval (domyślny stan → `calm`), więc kolejne wyniki eval nie są w 100% porównywalne z poprzednimi. Ograniczenie: nastrój jest wspólny dla wszystkich scenariuszy (brak osobnych stanów per rozmowa) i nie modyfikuje ruchu (motion) deterministycznie — tylko podpowiada go w promptcie; progi są heurystyczne, łatwe do strojenia w jednym miejscu (`MOODS`).


## ADR-041 — Integracja z pulpitem i pakowanie: AppImage/deb + autostart (M3-06)

**Kontekst:** aplikację uruchamiało się wyłącznie przez `./scripts/run.sh` z repozytorium; nie było wpisu w menu, ikony, autostartu ani paczek dystrybucyjnych. Środowiska (`services/core/.venv` ~400 MB z ASR, `services/tts-qwen/.venv` ~6,2 GB, `services/tts-voxcpm/.venv` ~5,9 GB) i modele żyją poza repozytorium — pakowanie wszystkiego w jedną paczkę dałoby wielogigabajtowy plik, który i tak trzeba dociągać przy pierwszym użyciu.

**Decyzja:**
- **Warstwa pulpitu bez roota:** `scripts/install-desktop.sh` zarządza wpisem menu (`~/.local/share/applications/charmy.desktop`), ikoną (`hicolor/256x256/apps/charmy.png` z `apps/desktop/build/icon.png`) i autostartem (`~/.config/autostart/charmy.desktop`). Ten sam plik autostartu tworzy/usuwa aplikacja przez IPC Electrona (`autostart:get`/`autostart:set`) pod przełącznikiem w Ustawieniach globalnych → Ogólne; `Exec` zależy od trybu (AppImage → `$APPIMAGE`, deb → `process.execPath`, dev → `<repo>/scripts/run.sh`), a UI pokazuje ścieżki względem `~`.
- **Paczki Electrona (electron-builder 26.18.0):** `electron-builder.yml` buduje AppImage i deb; frontendowe zależności (pixi/three/react) nie są duplikowane w `node_modules` (Vite bundluje je do `dist/`), `uiohook-napi` jest unpackowany. Do paczki wchodzi **runtime bez środowisk**: `services/{core,tts-qwen,tts-voxcpm}` (bez `.venv`), `packs/companions`, `tools`, `scripts` → `resources/root` oraz `data/voices/placeholder` → `resources/seed-data`. Dzięki temu paczka ma ~140 MB (nie 12 GB) i działa na świeżej maszynie z `uv`.
- **Katalog użytkownika i pierwszy start:** spakowana aplikacja (`app.isPackaged`) ustawia `ROOT=~/.local/share/charmy/runtime` i `DATA_DIR=~/.local/share/charmy/data` (AppImage jest tylko do odczytu, a `uv` potrzebuje zapisywalnego `.venv`). `seedPackagedHome()` przy starcie kopiuje brakujące pliki runtime i seed danych (nie nadpisuje istniejących — aktualizacje paczki nadpisują runtime, dane użytkownika zostają), a rdzeń jest startowany jako `uv run --project services/core --extra asr charmyd`, żeby na świeżej instalacji PTT/ASR (faster-whisper) było dostępne od razu. Pierwszy start wymaga internetu (uv dociąga zależności rdzenia); zależności TTS (Qwen/VoxCPM) dociągają się przy pierwszej syntezie.
- **Skrypty pomocnicze:** `scripts/install-envs.sh` (rdzeń + opcjonalnie `--tts`, `--voxcpm`, `--desktop`, `--print-plan`) i `scripts/package.sh` (`--appimage`, `--deb`, `--dir`, `--print-plan`; wypisuje rozmiary i SHA-256).

**Konsekwencje / weryfikacja:** testy `test_desktop_scripts.py` (5): wpis menu/ikona/status, cykl `--autostart`/`--no-autostart`/`--uninstall`/idempotencja, plany `install-envs.sh` i `package.sh`, strażniki konfiguracji electron-buildera i logiki packaged w `main.ts`. Na żywo: scenariusz `desktop` w Electronie (izolowane XDG) przełączył autostart przez UI — plik powstał z `Exec="~/.../scripts/run.sh"`, `Path=...`, `X-GNOME-Autostart-enabled=true`, a po wyłączeniu zniknął; zbudowano `Charmy-0.1.0-x86_64.AppImage` (145 044 040 B (139 MiB), sha256 `845570d80541cc9f152e7c0befbb7135aad4651f8d56f000c6c32d6350fb6a9a`) i `Charmy-0.1.0-amd64.deb` (119 951 948 B (115 MiB), sha256 `6c4c422cc89e34136301aaa5f8e2cf9f6800c0db01b5890270eb4e6ac9dba85a`); świeże uruchomienie AppImage (`--appimage-extract-and-run`, izolowane `XDG_DATA_HOME`) skopiowało runtime (1,6 MB źródeł) i seed (3,3 MB), `uv` utworzył `.venv` 388 MB z `ctranslate2`/faster-whisper, rdzeń wstał w ~3 s, overlay załadował Live2D, panel pokazał `Core online` i `Słuch (ASR): faster-whisper dostępny`. Ograniczenia: pierwszy start paczki potrzebuje internetu i `uv`/`ffmpeg` w PATH; paczka nie zawiera modeli TTS ani klipu referencyjnego użytkownika; nie testowano instalacji deb przez `dpkg -i` na czystym systemie (brak roota w środowisku deweloperskim); Electron w AppImage może wymagać `--no-sandbox` na systemach bez działającego sandboxu.


## ADR-042 — Pamięć v2: wagi, wygaszanie, sprzeczności, konsolidacja i otwarte wątki w autonomii (M2-07)

**Kontekst:** pamięć v1 miała fakty/epizody/wątki, FTS5 + LIKE, zamykanie sprzecznych faktów i prosty retrieval, ale bez upływu czasu: wszystko miało tę samą wagę, słabe epizody i fakty zostawały na zawsze, historia sprzeczności nie była widoczna, wątki po terminie były przypominane w nieskończoność, a nocnego sprzątania ani ręcznego wyzwalacza nie było.

**Decyzja:**
- **Schemat v2 (`user_version = 2`)** z migracją `ALTER TABLE` + przebudową FTS5: kolumny wag i odczytów (`weight`, `access_count`, `last_accessed`), historii sprzeczności (`superseded_by`, `closed_reason`), wspomnień wątków (`last_mentioned_at`, `mention_count`) i tabela `memory_meta`. Backupy (schema 1) pozostają kompatybilne.
- **Czysty moduł `memory_v2.py`** (funkcje bez SQLite): `decay_factor`, `effective_weight`, `reinforce_weight`, `should_prune`, `text_similarity` (Dice na tokenach), `due_window`, `overdue_days`, `mention_cooldown_active` + stałe progów. Łatwe testy granic i jedno miejsce strojenia.
- **Wagi i wygaszanie:** retrieval wzmacnia tylko dopasowane wpisy (+0.05, `access_count++`), a nie stały blok profilu; `consolidate()` raz na dobę wygasza wagi o `0.5^(dni/half-life)` (45 dni fakty, 21 dni epizody), zamyka słabe fakty (`closed_reason='decayed'`, chyba że ważność ≥ 0.7 lub fakt był czytany), usuwa słabe epizody (ważność < 0.4), czyści zamknięte fakty starsze niż 180 dni, ogranicza epizody do 300.
- **Sprzeczności:** nowy fakt z inną wartością zamyka stary z `closed_reason='contradicted'` i `superseded_by`; `fact_history`/`contradiction_history` i `memory.snapshot.contradictions` pokazują łańcuch (np. `Kraków → Warszawa`), w tym powrót do starej wartości. Wybrano zasadę „najnowsze oświadczenie użytkownika wygrywa” z zachowaniem pełnej historii (zamiast odrzucania o niższej pewności) — prostsza, przewidywalna i możliwa do cofnięcia w panelu.
- **Konsolidacja nocna + ręczna:** pętla w Core (`CHARMY_CONSOLIDATION_HOUR`, dom. 3:00, `_TICK_S`, `_DISABLE`) raz na dobę lokalną na postać; WS `memory.consolidate` dla przycisku „Skonsoliduj teraz” w panelu; każdy przebieg zapisuje `memory_meta` i `data/logs/consolidation.jsonl`, broadcastuje `memory.consolidated` i `memory.snapshot`. Konsolidacja scala podobne epizody (Dice ≥ 0.75) i wątki (Dice ≥ 0.7), wygasza zaległe wątki (po terminie > 21 dni → `expired`).
- **Otwarte wątki w autonomii:** trigger `open_loop` obejmuje teraz również terminy nadchodzące (do 2 dni) i pomija wątki wspomniane w ostatnich 20 h; dyrektor dostaje wyraźną podpowiedź `FOLLOW-UP:` w promptcie; oznaczenie `mark_loops_mentioned` następuje tylko wtedy, gdy dyrektor faktycznie się odezwał (milczenie nie „zużywa” wątku).

**Konsekwencje / weryfikacja:** 13 nowych testów (`test_memory_v2.py` 11 + 2 w `test_autonomy.py`) → `196 passed, 1 skipped`; w tym test trafności (12/12 zapytań o fakty w zwróconym zestawie, 5/5 epizodów w top-2), migracja prawdziwej bazy v1, pętla nocna z bramą godziny i „raz na dobę”. Na żywo (Electron, scenariusz `memoryv2`, izolowane dane, mock LLM, pamięć Kany z bazowym `last_decay_at` sprzed 120 dni): przed konsolidacją karta pokazuje `liczba: 1`, łańcuch `#1 Kraków → #2 Warszawa`, `herbata … waga 105% · odczyt 1×`; po kliknięciu „Skonsoliduj teraz”: `liczba: 2`, raport `Wygaszono: fakty 3, epizody 5 · usunięto: fakty 1, epizody 1 · scalono epizody 1, wątki 1 · wygasłe wątki 1 · zostało: fakty 2 (w tym zamknięte 4), epizody 3, otwarte wątki 2`; `origami` zamknięty jako `wygaszony (decay)`, `herbata` `waga 17% · odczyt 1×`, scalony epizod o egzaminie ma `ważność 70%`, wątki: scalony `open` z wcześniejszym terminem + `expired` + `open`. Ograniczenia: sprzeczności wykrywane są tylko po dokładnym `subject`+`predicate` (aliasy predykatów wymagają LLM), wagi/progi są heurystyczne, a ręczne edycje faktów w panelu nie zmieniają historii sprzeczności.


## ADR-043 — Autonomia v2: dyrektor z historią decyzji, tryby skupienia, inteligentniejsze triggery (M2-08)

**Kontekst:** dyrektor autonomii dostawał tylko bieżący kontekst i ostatnie 4 wypowiedziane linie — nie wiedział, jakie decyzje (i dlaczego) podjął wcześniej, więc potrafił wracać do tych samych tematów lub „milczeć” z identycznym uzasadnieniem. Nie było sposobu powiedzenia „teraz pracuję” (poza globalnym DND, który wycisza wszystko, także zaległe wątki), a `idle` mógł odezwać się chwilę po zakończonej rozmowie.

**Decyzja:**
- **Historia decyzji:** `AutonomyManager` ładuje ostatnie 12 decyzji z `data/logs/autonomy.jsonl` przy starcie (restart-safe) i trzyma je w pamięci; `snapshot()` publikuje `history` (8 najnowszych) oraz `focusMode`, więc panel odtwarza historię po restarcie. Prompt dyrektora dostaje sekcję `RECENT AUTONOMY DECISIONS` (wiek w minutach, trigger, `SPOKE`/`silent`, powód) z instrukcją „never repeat yourself… prefer silence”. Format kłamliwie prosty (linie tekstowe) — działa dla każdego providera bez zmian w protokole odpowiedzi.
- **Tryby skupienia (`work`/`study`/`relax`)** zamiast nowego DND: `work`/`study` zawężają listę triggerów (praca: `open_loop` + `return`; nauka: + `late_night`), `relax` zostawia wszystkie triggery i dodaje +0,15 do szansy `idle`; każdy tryb dodaje linię `FOCUS:` do promptu. Wybór trybu jest ustawieniem globalnym (`autonomy.focusMode`), walidowanym w `settings.update`, widocznym w snapshotcie.
- **Inteligentniejsze triggery:** globalny `minGapS` (dom. 900 s) blokuje każdą kolejną autonomię po wypowiedzi (także `return`/`open_loop` — czekają na następny tick); `idle` nie odpala się w ciągu 420 s od ostatniej wiadomości użytkownika (`MemoryStore.last_user_turn_at()`), żeby nie nagabywać zaraz po rozmowie.
- **Panel:** Ustawienia globalne → Autonomia: przyciski trybu skupienia, pola `minGapS` i progu bezczynności; karta Autonomia w panelu głównym: badge `tryb: praca|nauka|relaks` i lista 6 decyzji z godziną, seedowana z `init.snapshot.autonomy.history`.

**Konsekwencje / weryfikacja:** 5 nowych testów w `test_autonomy.py` → `201 passed, 1 skipped`: historia ładowana z pliku przez nowy menedżer i obecna w prompcie; `work` wycisza startup/late_night/active_app/idle, ale `open_loop` przechodzi z `FOCUS: Focus mode WORK`; `study` dopuszcza `late_night` z `Focus mode STUDY`; `idle` zablokowany po świeżej wiadomości i wznawiany po 7 min; `relax` 0,10 + 0,15 ≥ losowanie 0,20 z `Focus mode RELAX`; `minGapS` blokuje `return` po 30 s i przepuszcza po 900 s; walidacja ustawień odrzuca zły tryb/ujemny odstęp. Na żywo (Electron, scenariusz `autonomyv2`, izolowane dane, mock LLM, `autonomy.jsonl` z 4 decyzjami): klik `praca` zmienił `off → work` (`aria-pressed`), panel główny pokazał badge `tryb: praca` i 4 decyzje (`milczy late_night 19:24`, `odezwała się open_loop 18:57`, `milczy idle 18:12`, `odezwała się startup 17:22`), snapshot `focusMode: work`, `history: 4`. Ograniczenia: tryby skupienia są globalne (nie per postać), brak automatycznego wyłączania po czasie (od tego jest DND), historia ograniczona do 12 wpisów, a wpływ historii na decyzje zależy od modelu (prompt, nie twarda reguła).

## ADR-044 — Kreator nowej postaci (`pack.create`) i przebudowa UI w stylu Wuthering Waves (M3-10, M3-11)

**Kontekst:** panel pozwalał edytować istniejące postacie, importować/eksportować paczki ZIP i zmieniać ustawienia, ale nie było kreatora nowej postaci od zera; użytkownik chciał też przebudowy całego UI (ustawienia, panel administracyjny, dodawanie postaci) inspirowanej grą Wuthering Waves.

**Decyzja:**
- **Backend kreatora:** nowy moduł `services/core/charmy_core/pack_creator.py` i komunikat WS `pack.create` → `pack.create.result` (CONTRACT §5.13, v0.14). Generator przyjmuje pola formularza (id, imię, tagline, wiek/canon, relacja, typ awatara `live2d/haru` lub `vrm/vrm-sample`, archetyp, tło, styl mowy, opcjonalna własna persona, silnik głosu, provider/model LLM, język dymka, powitanie, opcjonalne przykłady), buduje `pack.yaml`, `persona.md`, `examples.jsonl` (4 przykłady) i `events.yaml` (6 reakcji × 3 warianty), waliduje przez `load_pack()` i zapisuje atomowo (staging + backup + rollback). Kolizja id → `pack_exists` z `needsOverwrite` (wymaga jawnego `overwrite`). Romans dozwolony tylko dla `adult=true` + `canon=original`. Po zapisie Core przeładowuje paczki i broadcastuje `snapshot`.
- **Frontend kreatora:** `apps/desktop/src/panel/CharacterCreator.tsx` — 5-sekcyjny formularz (Tożsamość, Forma awatara, Osobowość, Głos/mózg/dymek, Powitanie) z podglądem karty na żywo, auto-id z imienia, ostrzeżeniem o istniejącym id, checkboxem nadpisania i opcją automatycznej aktywacji. Dostępny z hero, kafelka „Nowa postać”, sekcji Postacie oraz z zakładki Paczki w panelu administracyjnym.
- **Przebudowa UI (Resonance Terminal):** `panel.css` + `App.tsx` — ciemny obsydian z akwamarynem i złotem, ścięte narożniki (clip-path), siatka/orbity/pole gwiazd, typografia HUD uppercase; topbar z nawigacją `Terminal / Postacie / Diagnostyka / Ustawienia` + `Panel admina`; hero „Obudź nowy rezonans” z metrykami; pionowe karty „Rezonatorów” (portret, rangi, badge Live2D/VRM, statystyki MÓZG/GŁOS, akcje) + kafelek „Nowa postać”; modale jako `Panel administracyjny` z 7 numerowanymi zakładkami (01–07). Wszystkie istniejące klasy/atrybuty `data-*` i etykiety akcji używane przez automatyzację Electrona zostały zachowane (`.modal`, `.tabs`, `.tab`, `.modal-body`, `data-persona-*`, `data-autonomy-*`, `data-memory-*`, `.pack-preview` itd.), a nowe elementy kreatora mają `data-creator-*`.

**Konsekwencje / weryfikacja:** nowa postać jest od razu pełnoprawną paczką (można ją edytować w edytorze persony, eksportować ZIP, zmieniać głos w kreatorze głosu, ma własną pamięć i autonomię); nie generuje prywatnych klipów głosu (zawsze placeholder) i nie wgrywa nowych modeli Live2D/VRM (dostępne `haru` i `vrm-sample`). Testy: 4 w `test_pack_creator.py` (w tym przepływ WS z broadcastem `snapshot` i `pack_exists`/overwrite), całość `206 passed, 1 skipped`; `tsc --noEmit` OK. Na żywo (Electron z izolowanym `CHARMY_PACKS_DIR`, prawdziwy rdzeń, mock/realny klucz): utworzono postać `Yuki Amamiya` (`yuki-amamiya`) — panel pokazał 3 rezonatory i automatycznie aktywował nową postać. Zrzuty `M3-25`…`M3-29`.
