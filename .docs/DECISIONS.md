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
