# Screenshoty implementacji

Zrzuty ekranu z kolejnych kamieni milowych i widocznych zmian w UI. Każdy plik jest linkowany w tabeli poniżej oraz w [`../PROGRESS.md`](../PROGRESS.md).

## Konwencja nazw

`<ETAP>-<NN>-<krótki-opis>.png`, np.:

- `M1-01-panel-start.png`
- `M1-02-overlay-kana-greeting.png`
- `M1-04-overlay-kana-chat.png`

## Jak powstają

- **Panel i modale:** prawdziwe zrzuty okna Electron (`webContents.capturePage()`), bez obróbki poza zmianą nazwy pliku.
- **Overlay:** prawdziwy zrzut przezroczystego okna overlayu (`capturePage()`, PNG z kanałem alfa), a następnie złożony na jednolitym ciemnym tle (`magick bg overlay.png -composite`) tylko po to, żeby był widoczny na GitHubie — sama aplikacja renderuje awatar i dymek bez tła. Żadne piksele interfejsu nie są retuszowane.
- **Automatyzacja:** scenariusz `M1` w Electronie (`CHARMY_SHOT_DIR=... npx electron .`) łączy się z prawdziwym rdzeniem, wysyła wiadomości przez WebSocket i robi zrzuty w trakcie odtwarzania odpowiedzi. Ten sam przebieg zapisuje `events.json` (dowód E2E — patrz `PROGRESS.md`).

## Zasady

- Tylko własne zrzuty ekranu z działającej aplikacji (albo zrzuty raportów/narzędzi).
- **Zero sekretów i danych osobowych na zrzucie:** zasłoń klucze API, pełne ścieżki z nazwiskiem użytkownika, prywatne treści rozmów, jeśli nie chcesz ich publikować.
- Preferowany format PNG; kompresja bez widocznej utraty jakości.
- Zrzut opisuje, **co pokazuje** i **które zadanie z checklisty** potwierdza.

## Indeks

| Plik | Etap | Data | Co pokazuje | Powiązane zadania |
|---|---|---|---|---|
| [`M1-01-panel-start.png`](M1-01-panel-start.png) | M1.1 | 2026-12-28 | Panel startowy: karty Arima Kana (Live2D) i Kurose Shiori (VRM 3D), badge języków/LLM/głosu, sekcja Silniki (LLM/TTS/ASR wszystkie „gotowe”) i Autonomia | `UI-01`, `UI-02`, `PACK-03`, `PACK-04`, `UI-10` |
| [`M1-02-overlay-kana-greeting.png`](M1-02-overlay-kana-greeting.png) | M1.1 | 2026-12-28 | Overlay z Kana (sample Live2D Haru) i dymkiem powitalnym po angielsku w trakcie odtwarzania japońskiego głosu (Qwen3-TTS, Ono_Anna) | `OVL-01`, `L2D-02`…`L2D-06`, `TTS-09`, `TURN-06` |
| [`M1-03-overlay-kana-idle.png`](M1-03-overlay-kana-idle.png) | M1.1 | 2026-12-28 | Overlay w spoczynku (bez dymka) — przezroczyste tło złożone na ciemnym gradiencie tylko do prezentacji | `OVL-01`, `L2D-03` |
| [`M1-04-overlay-kana-chat.png`](M1-04-overlay-kana-chat.png) | M1.1 | 2026-12-28 | Odpowiedź Kany na wiadomość tekstową: pełny angielski dymek („Oh, you were glued to that computer again?”), pasek postępu linii, japoński głos odtwarzany równolegle | `TURN-03`…`TURN-07`, `L2D-04` |
| [`M1-05-panel-memory.png`](M1-05-panel-memory.png) | M1.2 | 2026-12-28 | Ustawienia postaci → Pamięć: stan relacji (sympatia/zaufanie/irytacja/energia/nastrój), fakty (imię Łukasz, herbata, zmęczenie), edycja/usuwanie, reset | `MEM-01`…`MEM-10`, `UI-04` |
| [`M1-06-overlay-shiori-vrm-greeting.png`](M1-06-overlay-shiori-vrm-greeting.png) | M1.3 | 2026-12-28 | Przełączenie na drugą postać (Kurose Shiori) — awatar VRM 3D (VRoid AvatarSample_A) z powitaniem po japońsku i angielskim dymkiem | `VRM-01`…`VRM-07`, `UI-05`, `PACK-04` |
| [`M1-07-panel-switched-to-shiori.png`](M1-07-panel-switched-to-shiori.png) | M1.3 | 2026-12-28 | Panel po przełączeniu: aktywna Shiori (VRM 3D), Kana nieaktywna; statusy i autonomiczne logi | `UI-05`, `PACK-02` |
| [`M1-08-panel-global-settings.png`](M1-08-panel-global-settings.png) | M1.1 | 2026-12-28 | Ustawienia globalne → Ogólne: język dymka, język ASR, klawisz PTT, opis działania | `UI-03`, `UI-10` |
| [`M1-09-panel-chat.png`](M1-09-panel-chat.png) | M1.1 | 2026-12-28 | Panel w trakcie rozmowy (stan „po chacie”) — układ kart i silników bez zmian | `UI-01` |
| [`M1-10-panel-opencode-models.png`](M1-10-panel-opencode-models.png) | M1.3 | 2026-12-28 | Ustawienia postaci Kany → Mózg: provider OpenCode Go, lista 42 modeli pobrana z `/v1/models`, wybrany `deepseek-v4.1-flash`, przycisk „↻ Odśwież” | `LLM-04`, `UI-06` |
| [`M1-11-panel-opencode-models-no-key.png`](M1-11-panel-opencode-models-no-key.png) | M1.3 | 2026-12-28 | Ten sam ekran bez klucza API: komunikat „Brak klucza API — pokazuję przykładowe modele…” i fallback lista modeli (odświeżanie zablokowane) | `LLM-04`, `UI-06` |
| [`M1-12-panel-voice-voxcpm.png`](M1-12-panel-voice-voxcpm.png) | M1.3 | 2026-12-28 | Ustawienia postaci Kany → Głos: silnik TTS „VoxCPM2 (lokalnie, klon z klipu)”, tryb Placeholder, hint o klipie referencyjnym i prywatności | `TTS-04`, `TTS-11`, `UI-06` |
| [`M1-13-overlay-kana-poke.png`](M1-13-overlay-kana-poke.png) | M1.3 | 2026-12-28 | Overlay po kliknięciu (poke) w policzek — dymek reakcji Kany („Mm... I said cut it out.”) i pasek postępu linii | `OVL-02`, `L2D-07`, `AUTO-01` |
| [`M1-14-overlay-kana-drag.png`](M1-14-overlay-kana-drag.png) | M1.3 | 2026-12-28 | Overlay po przeciągnięciu (drag) — reakcja „Don't you think you're being a little rough with people?” z dymkiem i paskiem postępu | `OVL-02`, `L2D-07`, `AUTO-01` |
| [`M1-15-overlay-kana-pat.png`](M1-15-overlay-kana-pat.png) | M1.3 | 2026-12-28 | Overlay po potrójnym kliknięciu w głowę (pat) — reakcja „Ow... What do you think you're doing?!”; dowód, że `pat` wygrywa z trwającym `poke` | `OVL-02`, `L2D-07`, `AUTO-01` |
| [`M1-16-overlay-kana-autonomy.png`](M1-16-overlay-kana-autonomy.png) | M1.3 | 2026-12-28 | Overlay z proaktywną linią autonomii (trigger `return`, prawdziwy LLM + TTS): „You're back? Don't just stare at the screen — rest your eyes for a bit” | `AUTO-04`…`AUTO-06`, `AUTO-08` |
| [`M1-17-panel-autonomy-live.png`](M1-17-panel-autonomy-live.png) | M1.3 | 2026-12-28 | Panel po przebiegu autonomii — w sekcji Autonomia decyzja „odezwała się” (trigger `return`) z uzasadnieniem dyrektora; statusy silników | `AUTO-04`…`AUTO-06`, `AUTO-08` |
| [`M1-18-voxcpm-benchmark-report.png`](M1-18-voxcpm-benchmark-report.png) | M1.3 | 2026-12-28 | Raport benchmarku VoxCPM2 (suite `required`, 5/5 ok): podsumowanie RTF ~0,347, 48 kHz, VRAM ~6,9 GB i tabela pomiarów `/synthesize` | `TTS-04`, `TTS-11` |
| [`M1-19-panel-default-opencode-go.png`](M1-19-panel-default-opencode-go.png) | M1.3 | 2026-12-28 | Panel startowy na świeżym rdzeniu z nowymi paczkami: obie karty (Arima Kana i Kurose Shiori) pokazują domyślny mózg `✦ OpenCode Go · deepseek-v4.1-flash` (bez Ollamy na kartach) | `LLM-05`, `LLM-10`, `PACK-03`, `PACK-04` |
| [`M1-20-panel-shiori-mozg-opencode-go.png`](M1-20-panel-shiori-mozg-opencode-go.png) | M1.3 | 2026-12-28 | Ustawienia postaci Kurose Shiori → Mózg: provider `OpenCode Go (chmura)`, model `deepseek-v4.1-flash`, lista 42 modeli pobrana z `/v1/models` („Pobrano 42 modeli z OpenCode Go.”) | `LLM-05`, `LLM-10`, `PACK-03`, `PACK-04` |
| [`M1-21-overlay-kana-stream-voxcpm2.png`](M1-21-overlay-kana-stream-voxcpm2.png) | M1.3 | 2026-12-28 | Overlay w trakcie strumieniowania VoxCPM2 (scenariusz `stream`, Kana, mock LLM): dymek „Hmm, I” już widoczny i rośnie pasek postępu, chunki PCM napływają (zrzut 800 ms po pierwszym chunku; `audio.stream.end` linii po 1001 ms, 30 chunków w turze, `cached=false`) | `TTS-08`, `QA-05`, `NFR-01`, `OVL-01` |
| [`M1-22-overlay-kana-stream-cache.png`](M1-22-overlay-kana-stream-cache.png) | M1.3 | 2026-12-28 | Overlay po powtórzeniu tej samej tury — trafienie cache dyskowego VoxCPM2 (`cached=true`, 1 chunk na linię, pierwszy chunk 13 ms od wysłania wiadomości); dymek „Hmm,” z paskiem postępu | `TTS-08`, `QA-05`, `NFR-01`, `OVL-01` |
| [`M1-23-panel-stream-voxcpm2.png`](M1-23-panel-stream-voxcpm2.png) | M1.3 | 2026-12-28 | Panel po turze streamującej (Kana aktywna, mock LLM, TTS `voxcpm2`): silniki gotowe, bez błędów (zrzut identyczny z turą cache) | `TTS-08`, `QA-05`, `NFR-01`, `OVL-01` |
| [`M2-01-persona-eval-report.png`](M2-01-persona-eval-report.png) | M2 | 2026-12-28 | Fragment raportu ewaluacji persony (`tools/evals/persona_eval.py`, live run `deepseek-v4.1-flash`, 2 scenariusze `kana-01`/`shiori-01`, `--no-judge`): nagłówek i tabele podsumowania modeli | `M2-03` |

> Uwaga: zrzuty `M1-02`, `M1-03`, `M1-04`, `M1-06`, `M1-13`…`M1-16` oraz `M1-21`…`M1-22` to zrzuty overlayu z kanałem alfa złożone na ciemnym tle. Surowe pliki z automatyzacji (w tym `events.json` z pełnym zapisem zdarzeń WS) są generowane lokalnie do katalogu wskazanego przez `CHARMY_SHOT_DIR` i nie są commitowane (zawierają treści rozmów).

## Galeria

### Panel — domyślny mózg OpenCode Go

| Panel startowy — domyślny mózg obu postaci | Kurose Shiori → Mózg (OpenCode Go) |
|---|---|
| ![Panel startowy — domyślny OpenCode Go](M1-19-panel-default-opencode-go.png) | ![Shiori — Mózg OpenCode Go](M1-20-panel-shiori-mozg-opencode-go.png) |

### Panel — mózg (OpenCode Go) i głos (VoxCPM2)

| Lista modeli z `/v1/models` (42 modele) | Bez klucza API — fallback lista |
|---|---|
| ![OpenCode Go — lista modeli](M1-10-panel-opencode-models.png) | ![OpenCode Go — brak klucza](M1-11-panel-opencode-models-no-key.png) |

| Głos: VoxCPM2 (lokalnie, klon z klipu) | Benchmark VoxCPM2 — raport |
|---|---|
| ![Głos VoxCPM2](M1-12-panel-voice-voxcpm.png) | ![Raport benchmarku VoxCPM2](M1-18-voxcpm-benchmark-report.png) |

### Overlay — reakcje na dotyk

| Poke w policzek | Drag |
|---|---|
| ![Poke — reakcja](M1-13-overlay-kana-poke.png) | ![Drag — reakcja](M1-14-overlay-kana-drag.png) |

| Pat (potrójne kliknięcie w głowę) | Autonomia na żywo — proaktywna linia |
|---|---|
| ![Pat — reakcja](M1-15-overlay-kana-pat.png) | ![Autonomia — dymek](M1-16-overlay-kana-autonomy.png) |

### Autonomia i ewaluacja persony

| Panel po autonomii na żywo | Ewaluacja persony — podsumowanie modeli |
|---|---|
| ![Panel — decyzje autonomii](M1-17-panel-autonomy-live.png) | ![Raport ewaluacji persony](M2-01-persona-eval-report.png) |

### Strumieniowe audio VoxCPM2 (Core → Desktop)

Scenariusz automatyzacji `stream` (Kana, VoxCPM2, mock LLM): w turze 1 chunki PCM napływały przez 1001 ms (30 chunków, `cached=false`), a zrzut zrobiono 800 ms po pierwszym chunku — dymek i pasek postępu już rosły, choć synteza jeszcze się nie skończyła. W turze 2 ten sam tekst trafił do cache dyskowego (`cached=true`, 1 chunk na linię, pierwszy chunk 13 ms od wysłania).

| Strumień na żywo — dymek i pasek rosną w trakcie syntezy | Trafienie cache — 1 chunk na linię |
|---|---|
| ![Strumień VoxCPM2 — overlay](M1-21-overlay-kana-stream-voxcpm2.png) | ![Cache VoxCPM2 — overlay](M1-22-overlay-kana-stream-cache.png) |

| Panel po turze streamującej (mock LLM, VoxCPM2) |
|---|
| ![Panel po turze streamującej](M1-23-panel-stream-voxcpm2.png) |
