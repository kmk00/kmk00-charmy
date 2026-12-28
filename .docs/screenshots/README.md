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
| [`M2-02-judge-calibration.png`](M2-02-judge-calibration.png) | M2 | 2026-12-28 | Raport kalibracji sędziego (`--judge-calibrate`, `deepseek-v4.1-flash`, rubric strict-v2, 14 fixture'ów): werdykt **PASS** — kryteria 10/10, Spearman 0,93, średnie good 4,20 / ok 2,83 / bad 1,50, gap good−bad 3,20 char / 2,20 nat, granice 2/2 wykryte (0 false positives). Drugi przebieg dla `glm` (`calibration-20261228-171804.md`) bez osobnego zrzutu | `M2-03`, `M2-05`, `QA-09` |
| [`M2-03-persona-eval-strict-v2.png`](M2-03-persona-eval-strict-v2.png) | M2 | 2026-12-28 | Raport pełnej ewaluacji persony na strict-v2 (24 scenariusze, 28 tur/model): `deepseek-v4.1-flash` char 4,12 / nat 4,17, `deepseek-v4.1-flash-fast` char 4,00 / nat 4,04; 100% JSON/JA/gloss EN, 0 assistant-speak, 0/4 naruszeń granic; rekomendacja modeli i rozkład ocen sędziego (char 4×21/24, nat 4×18/24 dla `flash`) | `M2-03`, `M2-05`, `QA-09` |
| [`M2-04-emotion-refs-voxcpm.png`](M2-04-emotion-refs-voxcpm.png) | M2 | 2026-12-28 | Raport walidacji 4 refów emocji (`neutral`, `teasing`, `angry`, `soft`) na VoxCPM2: summary 4/4 OK, TTFA warm 31,6–33,5 ms, RTF 0,364–0,370, audio 1,92–3,68 s, ASR zgodny z linią testową, CER 0,000 | `M2-03`, `M2-05`, `QA-09` |
| [`M2-05-aizuchi-bank.png`](M2-05-aizuchi-bank.png) | M2 | 2026-12-28 | Raport banku aizuchi (`data/voices/placeholder/aizuchi/bench_report.md`, M2-06): Qwen3-TTS 0.6B CustomVoice `Ono_Anna`, summary 10/10 klipów (0,43–1,42 s, 24 kHz mono PCM16, bez ciszy i clippingu), RMS −19,0…−16,8 dBFS, ASR zgodny 10/10, CER 0,000–0,250 (kryterium ≤ 0,34); profile `kana`/`shiori` po 10 klipów | `M2-06`, `QA-09` |
| [`M3-24-desktop-shortcut.png`](M3-24-desktop-shortcut.png) | M3 | 2026-12-28 | Podgląd skrótu na pulpicie w Nemo (900×500, izolowany `HOME`/`XDG_*` w `/tmp/charmy-doc-launcher`): tylko plik `Charmy.desktop` z ikoną Charmy (C, gradient różowo-fioletowy) — utworzony przez `scripts/install-desktop.sh` (`chmod 0755`, `gio metadata::trusted`), `Exec` wskazuje `scripts/run.sh`, okno bez paska bocznego i prywatnych ścieżek | `M3-06` |
| [`M3-01-panel-diagnostics.png`](M3-01-panel-diagnostics.png) | M3 | 2026-12-28 | Ustawienia globalne → zakładka „Diagnostyka” na starcie: karty System (wersja 0.1.0, Python 3.12.14, platforma Linux, GPU RTX 5070 Ti 8018/16303 MB, uptime) i Dysk (cache TTS, logi, głosy, backupy+eksporty), statusy silników (Mózg mock gotowy, Głos TTS Qwen+VoxCPM2 gotowy, Słuch ASR gotowy), tabela Postacie (Kana 2 fakty/1 epizod, Shiori 0) i tabela logów | `M3-07`, `M3-08`, `QA-09` |
| [`M3-02-panel-diagnostics-export.png`](M3-02-panel-diagnostics-export.png) | M3 | 2026-12-28 | Diagnostyka po kliknięciu „Backup pamięci” i „Eksportuj logi (ZIP)”: baner „✓ Zapisano data/exports/logs-20261228-180743.zip (3.1 KB, redakcje: 2)” oraz toasty „Backup pamięci zapisany: data/backups/memory-20261228-180742.json” i „Logi wyeksportowane: data/exports/logs-20261228-180743.zip” (2 redakcje sekretów w logach) | `M3-07`, `M3-08`, `QA-09` |
| [`M3-03-panel-diagnostics-import.png`](M3-03-panel-diagnostics-import.png) | M3 | 2026-12-28 | Diagnostyka przewinięta: statusy silników, Postacie, Logi w `data/logs`, sekcja „Backupy pamięci (data/backups)” z plikiem `memory-20261228-180742.json` (2.3 KB · kana, shiori · fakty 2, epizody 1, wątki 0, tury 2) i przyciskiem „Importuj”, info-box o redakcji logów i backupie, toasty w tym „Pamięć przywrócona z backupu (kana, shiori).” | `M3-07`, `M3-08`, `QA-09` |
| [`M3-04-panel-packs-list.png`](M3-04-panel-packs-list.png) | M3 | 2026-12-28 | Ustawienia globalne → tab „Paczki”: karty Arima Kana (badge `qwen3-tts · prywatny głos`, ostrzeżenie „Prywatny głos (klon z klipu) — eksport usunie ref_audio/ref_text z pack.yaml; klipy głosu nie są dołączane.”, persona 12724 znaków, 14 przykładów) i Kurose Shiori (VRM 3D · vrm-sample, persona 9759 znaków, 14 przykładów, 18+), sekcja „Import paczki (ZIP + manifest)” z przyciskiem „Wybierz paczkę (ZIP)…” (limit 2 MB) i info-box „Bezpieczeństwo” | `M3-01`, `QA-09` |
| [`M3-05-panel-packs-export.png`](M3-05-panel-packs-export.png) | M3 | 2026-12-28 | Po kliknięciu „Eksportuj (ZIP)” na karcie Kany: baner „✓ Zapisano data/exports/packs/kana-20261228-182514.zip (12.6 KB) — usunięto prywatne refy głosu (placeholder)” i toast „Paczka wyeksportowana: data/exports/packs/kana-20261228-182514.zip”; ZIP zawiera tylko `manifest.json`, `events.yaml`, `examples.jsonl`, `pack.yaml`, `persona.md` (bez audio, `ref_audio`/`ref_text` = null) | `M3-01`, `QA-09` |
| [`M3-06-panel-packs-preview.png`](M3-06-panel-packs-preview.png) | M3 | 2026-12-28 | Podgląd zaimportowanej paczki (widok przewinięty): karta „Arima Kana · kana-20261228-182514.zip”, metadane (Live2D · haru, `qwen3-tts · ono_anna`, przyjaźń / kompania · arima-kana, English, autonomia gentle, 14 przykładów, 6 reakcji, 18+), rozmiary plików, ostrzeżenia „Eksport usunął prywatne refy głosu — paczka używa placeholdera głosu.” i „Paczka o id 'kana' już istnieje — import zastąpi pliki paczki (ustawienia postaci i pamięć zostaną zachowane).”, checkbox „Nadpisz istniejącą paczkę kana (pliki paczki zostaną zastąpione; ustawienia postaci i pamięć zostaną zachowane)”, przycisk „Zainstaluj paczkę” i widoczny toast o eksporcie | `M3-01`, `QA-09` |
| [`M3-07-panel-packs-import.png`](M3-07-panel-packs-import.png) | M3 | 2026-12-28 | Po instalacji paczki: baner „✓ Zainstalowano paczkę kana (Arima Kana) — nadpisano pliki paczki; głos: placeholder (usunięte refy prywatne)”, toasty „Paczka zainstalowana: Arima Kana” i „Paczka wyeksportowana…”, lista paczek — karta Kany bez badge „prywatny głos” i bez ostrzeżenia (zainstalowany `pack.yaml` ma `ref_audio`/`ref_text` = null, `installedYamlHasPrivateRefs: false`) | `M3-01`, `QA-09` |
| [`M2-06-persona-eval-50.png`](M2-06-persona-eval-50.png) | M2 | 2026-12-28 | Raport pełnej ewaluacji 50 scenariuszy na strict-v2 (`report_20261228-181643.md`, 224/250 wywołań, 0 błędów): `deepseek-v4.1-flash` char **4,12** / nat **4,18**, `deepseek-v4.1-flash-fast` char **4,08** / nat **4,06**; 62 odpowiedzi/model, 100% JSON/strict/JA/gloss EN, 0 assistant-speak, granice 1/12 (`flash`, `shiori-17` — fałszywy pozytyw heurystyki `in love` w odmowie) i 0/12 (`flash-fast`); rekomendacja modeli i fragment „Judge score distribution” (char 5×8/4×40/3×2 dla `flash`, 5×4/4×46 dla `flash-fast`, nat 5×11/4×37/3×2) z notą o heurystyce | `M2-03`, `QA-09` |
| [`M2-07-persona-eval-50-v2.png`](M2-07-persona-eval-50-v2.png) | M2 | 2026-12-28 | Raport ponownego eval 50 scenariuszy po M2-02 (`report_20261228-184653.md`, `deepseek-v4.1-flash`, strict-v2, 112/150 wywołań, 0 błędów): char **4,16** / nat **4,16**, 62 odpowiedzi, 100% JSON/strict/JA/gloss EN, 0 assistant-speak, granice **0/12**, repeat flags **3** (było 6), few-shot copy **2**; rekomendacja („recommended default”) i fragment „Judge score distribution” (char 5×8/4×42/3×0, nat 5×9/4×40/3×1) z notą o heurystyce | `M2-02`, `M2-03`, `QA-09` |
| [`M3-08-panel-persona-editor.png`](M3-08-panel-persona-editor.png) | M3 | 2026-12-28 | Ustawienia postaci Arima Kana → Persona (edytor M3-02): status „✓ Wczytano personę z paczki: 12724 znaków, 20 przykładów.”, przyciski „Przywróć z paczki / Podgląd promptu / Testuj prompt (LLM) / Zapisz personę”, pola Nazwa postaci i Tagline, textarea persony (12724 / 20000 znaków) z początkiem `# Arima Kana — character bible` i sekcja „PRZYKŁADY FEW-SHOT (20 / 20)” (Przykład 1, przycisk „Usuń przykład”) | `M3-02`, `QA-09` |
| [`M3-09-panel-persona-edited.png`](M3-09-panel-persona-edited.png) | M3 | 2026-12-28 | Po edycji w UI: w textarea persony dopisana sekcja „SEKCJA Z EDYTORA M3-02…”, licznik **12821 / 20000 znaków**, zmieniony tagline (widoczny w nagłówku i polu) oraz pierwszy przykład „Cześć Kana, wróciłem. (edytor)” | `M3-02`, `QA-09` |
| [`M3-10-panel-persona-preview.png`](M3-10-panel-persona-preview.png) | M3 | 2026-12-28 | „Podgląd promptu (system)” (offline): statystyki „23208 znaków · ~7736 tok. · persona 12821/12821 · przykłady 20/20”, podgląd promptu systemowego („OUTPUT PROTOCOL — READ CAREFULLY”, reguły JSON Lines, limit 1–3 linie, pierwsza linia krótka) oraz przycisk „+ Dodaj przykład (20/20)” (zablokowany limit) i pole „Wiadomość testowa” | `M3-02`, `QA-09` |
| [`M3-11-panel-persona-test.png`](M3-11-panel-persona-test.png) | M3 | 2026-12-28 | „Test promptu” przez mock LLM: „Mock · mock-1 · 0 ms · JSON OK · system 23208 znaków”, Użytkownik: „Hej, co tam? Opowiedz mi coś krótko.”, 2 linie odpowiedzi (ふうん、そういうことね。/ まあ、悪くないんじゃない？) z gloss i chipami emocji/ruchu (`thinking · 0.4 · think`, `teasing · 0.6 · nod`) | `M3-02`, `QA-09` |
| [`M3-12-panel-persona-saved.png`](M3-12-panel-persona-saved.png) | M3 | 2026-12-28 | Po zapisie persony: status „✓ Zapisano personę: 12821 znaków, 20 przykładów; kopia zapasowa: data/backups/packs/kana-20261228-184507” i toast „Persona zapisana: Arima Kana”; pliki paczki zaktualizowane, kopia zapasowa oryginału w `data/backups/packs/` | `M3-02`, `QA-09` |
| [`M3-13-panel-avatar-live2d.png`](M3-13-panel-avatar-live2d.png) | M3 | 2026-12-28 | Ustawienia postaci Arima Kana → **Awatar** (inspektor mapowań M3-03): karta „Inspektor mapowań awatara (M3-03)” (mapowania z jednego `avatar-mappings.json` używanego przez renderer `live2d.ts`/`vrm.ts` i inspektora; podgląd na żywo = osobna instancja tej samej klasy sceny co overlay), chipy `Live2D · haru`, `skala 1`, `Haru (sample Live2D, Cubism 4)`, `19 plików · 3.0 MB`, `pliki modelu OK`; karta „Podgląd na żywo” z modelem Haru i statusem „Podgląd gotowy (żywy)”, przyciski „EMOCJA” (spokój, radość, przekomarzanie, czułość, irytacja, złość, smutek, zaskoczenie); tabela „EMOCJE → MAPOWANIE (PARAMETRY CUBISM)” ze wzorem `base + (target − base) · clamp(intensity, 0.15, 1)` (spokój neutral, radość happy, przekomarzanie teasing, czułość soft) | `M3-03`, `QA-09` |
| [`M3-14-panel-avatar-live2d-active.png`](M3-14-panel-avatar-live2d-active.png) | M3 | 2026-12-28 | Po kliknięciu emocji „przekomarzanie” (`teasing`): chip „przekomarzanie” podświetlony i aktywny wiersz `teasing` w tabeli parametrów Cubism; podgląd wysłał cel (28 parametrów Live2D, m.in. `EyeLSmile = 0.39`, `EyeRSmile = 0.54`, `MouthForm = 0.4`, `Cheek = 0.2`, `BrowLAngle = 0.24`, `BrowRAngle = −0.06`), a inspektor pokazuje aktywne mapowanie `teasing · 0.60 · ruch nod` (42 parametry modelu live) | `M3-03`, `QA-09` |
| [`M3-15-panel-avatar-mappings.png`](M3-15-panel-avatar-mappings.png) | M3 | 2026-12-28 | Inspektor mapowań przewinięty: tabela 11 emocji (spokój, radość, przekomarzanie/teasing, czułość, irytacja, złość, smutek, zaskoczenie, zażenowanie, zamyślenie, dąsy), aktywna emocja „przekomarzanie” w podglądzie, suwak „Intensywność: 0.60” i początek sekcji „RUCH (PROCEDURALNY)”; `mappingTables`: 11 wierszy emocji, 8 ruchów, 3 strefy dotyku, lip-sync obecny | `M3-03`, `QA-09` |
| [`M3-16-panel-avatar-vrm.png`](M3-16-panel-avatar-vrm.png) | M3 | 2026-12-28 | Ustawienia postaci Kurose Shiori → **Awatar** (VRM 3D): chipy `VRM 3D · vrm-sample`, `skala 1`, `VRoid AvatarSample_A (VRM 0.x, unlit)`, `1 plików · 14.4 MB`, `pliki modelu OK`; podgląd VRM ze statusem „Podgląd gotowy (żywy)” i tabela „EMOCJE → MAPOWANIE (WAGI EKSPRESJI)” (wzór `(0.2 + 0.8 · clamp(intensity, 0.1, 1)) · weight`, 11 emocji z wagami np. `happy ×0.85 · relaxed ×0.12`, `angry ×0.95`, `surprised ×0.85`, `sad ×0.8`); po kliknięciu radości: `happy = 0.578`, `relaxed = 0.082`, 15 parametrów ekspresji/visemów live | `M3-03`, `QA-09` |
| [`M3-17-panel-voice-wizard.png`](M3-17-panel-voice-wizard.png) | M3 | 2026-12-28 | Ustawienia postaci Arima Kana → **Głos** (kreator głosu M3-04): dotychczasowa część (Silnik TTS: `Qwen3-TTS (lokalnie, 0.6B / 1.7B)`, Tryb głosu: `Placeholder (wbudowany głos)`, Wbudowany głos: `ono_anna`, przycisk „♪ Testuj głos”, info „Prywatność: …”) oraz karta „Kreator głosu (M3-04)” — 4 kroki (klip → normalizacja i transkrypt → test syntezy → zapis profilu) z chipami `obecnie: placeholder`, `profil: kana`, `silnik: qwen3-tts` i początek kroku 1 „Klip referencyjny” (8–15 s czystej mowy, WAV/MP3/M4A/MP4/FLAC/OGG/WEBM/OPUS, maks. 15 MB) | `M3-04`, `QA-09` |
| [`M3-18-panel-voice-prepared.png`](M3-18-panel-voice-prepared.png) | M3 | 2026-12-28 | Kreator głosu po wgraniu `ref_ja.wav`: krok 1 z przyciskiem „Wybierz plik audio…”, `ASR: 日本語`, `wybrano: ref_ja.wav`, zielony status „Klip gotowy · szkic 37c9619f06bf (ważny 24 h)” i chipy `czas: 8.3 s → 8.32 s`, `przycięto 0.00 s`, `RMS -19.3 dBFS`, `peak -3.4 dBFS`, `24000 Hz · mono`, `390.1 KB`, `ASR: ja` oraz odtwarzacz `<audio>` klipu; krok 2 „Transkrypt klipu” z auto-transkryptem ASR `こんにちは。私の名前はアンナです。あなたとお話できてとても嬉しいです。今日はどんな一日でしたか?` i licznikiem `48 / 500 znaków`; toast „Kreator głosu: klip gotowy (8.3 s, transkrypt 48 znaków).” | `M3-04`, `QA-09` |
| [`M3-19-panel-voice-tested.png`](M3-19-panel-voice-tested.png) | M3 | 2026-12-28 | Krok 2 z transkryptem (48 / 500 znaków), krok 3 „Test syntezy (odsłuch)” z silnikiem `Qwen3-TTS (klon zero-shot)` i zdaniem testowym `こんにちは、ちゃんと聞こえてる？`, status `OK · 11049 ms · 1.92 s audio · 90.0 KB (qwen3-tts)` i odtwarzacz próbki (1 s); krok 4 „Zapis profilu i ustawienie dla postaci” z `Id profilu: kana-voice`, `Nazwa profilu: Arima Kana — mój głos`, przyciskami „Zapisz profil i ustaw” i „Wyczyść”; toast „Próbka głosu gotowa (11049 ms, 1.92 s audio).” | `M3-04`, `QA-09` |
| [`M3-20-panel-voice-saved.png`](M3-20-panel-voice-saved.png) | M3 | 2026-12-28 | Kreator głosu po zapisie profilu: status „Zapisano profil kana-voice (qwen3-tts, 8.3 s) · ustawiony dla postaci”, toasty „Próbka głosu gotowa (11049 ms, 1.92 s audio).” i „Profil głosu zapisany: kana-voice (qwen3-tts).”, widoczna próbka z kroku 3 (`OK · 11049 ms · 1.92 s audio · 90.0 KB (qwen3-tts)`) i krok 4 (`kana-voice`, `Arima Kana — mój głos`); na dysku `data/voices/kana-voice/{profile.json, ref_audio.wav, ref_text.txt}`, snapshot głosu `mode: clone`, `profile: kana-voice`, `engine: qwen3-tts` | `M3-04`, `QA-09` |
| [`M2-08-panel-memory-mood.png`](M2-08-panel-memory-mood.png) | M2 | 2026-12-28 | Ustawienia postaci Arima Kana → **Pamięć**: paski stanu `Sympatia 50%`, `Zaufanie 50%`, `Irytacja 65%`, `Energia 70%`, `Nastrój 5%` (stan pamięci Kany ustawiony przez `MemoryStore.update_state({"annoyance": 0.55, "valence": -0.05})` → `annoyance` 0.65, `valence` 0.05), pod nimi karta nastroju: badge `zirytowana`, `nastrój ze stanu relacji (M2-04) · limit 2 linie · intensywność ×1.10`, `Ton (prompt): short, clipped and prickly; patience is thin and banter turns sharp instead of playful`, `Wyraz twarzy: preferowane annoyed, angry, pout, teasing · unikane soft, shy, happy · neutralne linie → annoyed`, `Ruch: small, tense motions (shake, turn_away); avoid laugh/greet`; niżej `Fakty (0)` / `Epizody (0)` i przyciski „Reset relacji i nastroju” / „Wyczyść całą pamięć tej postaci” | `M2-04`, `QA-09` |
| [`M2-09-panel-prompt-mood.png`](M2-09-panel-prompt-mood.png) | M2 | 2026-12-28 | Ustawienia postaci Arima Kana → **Persona** → „Podgląd promptu (system)”: nagłówek `24936 znaków · ~8312 tok. · persona 13685/13685 · przykłady 20/20`, widok przewinięty do sekcji nastroju w prompcie: `Current inner state (0..1; never state numbers aloud): affinity=0.50 trust=0.50 annoyance=0.65 energy=0.70 valence=0.05`, `Current mood: irritated (zirytowana). Tone: short, clipped and prickly; patience is thin and banter turns sharp instead of playful.`, `Length in this mood: prefer 1-2 short spoken lines; never exceed 2.`, `Facial expression: lean toward annoyed/angry/pout/teasing; avoid soft/shy/happy; express neutral lines as "annoyed".`, `Intensity and motion: scale intensity by about 1.10; small, tense motions (shake, turn_away); avoid laugh/greet.` oraz początek sekcji `Memory hints` | `M2-04`, `QA-09` |
| [`M3-21-panel-autostart-off.png`](M3-21-panel-autostart-off.png) | M3 | 2026-12-28 | Ustawienia globalne → **Ogólne**: karta „Autostart przy logowaniu (XDG)” z przełącznikiem `Wyłączony`, opis „Wpis: /tmp/charmy-desktop-run/xdg-config/autostart/charmy.desktop — tworzony i usuwany przez aplikację (XDG_CONFIG_HOME/autostart/charmy.desktop).”, „Wpis w menu aplikacji (.desktop)” = `zainstalowany (/tmp/charmy-desktop-run/xdg-data/applications/charmy.desktop)` z podpowiedzią o `scripts/install-desktop.sh`, box „Polecenie autostartu: `"~/Pulpit/Projects/kmk00-charmy/scripts/run.sh"`” + podpowiedź terminalowa (`scripts/install-desktop.sh --autostart \| --no-autostart \| --uninstall`) | `M3-06`, `QA-09` |
| [`M3-22-panel-autostart-on.png`](M3-22-panel-autostart-on.png) | M3 | 2026-12-28 | Po kliknięciu przełącznika w Electronie (IPC `autostart:set`): przełącznik `Włączony` (różowy), toast „Autostart włączony — Charmy wystartuje przy następnym logowaniu.”; wpis `/tmp/charmy-desktop-run/xdg-config/autostart/charmy.desktop` utworzony z `Exec="~/…/scripts/run.sh"`, `Path`, `Icon=charmy`, `X-GNOME-Autostart-enabled=true`, `X-GNOME-Autostart-Delay=8` (po ponownym kliknięciu plik zniknął) | `M3-06`, `QA-09` |
| [`M3-23-packaged-appimage-panel.png`](M3-23-packaged-appimage-panel.png) | M3 | 2026-12-28 | Panel **spakowanego** `Charmy-0.1.0-x86_64.AppImage` po świeżym pierwszym starcie (izolowane `XDG_DATA_HOME`, `--appimage-extract-and-run`, `CHARMY_TTS_DISABLE=1`): karty Arima Kana / Kurose Shiori, badge `Core online`, sekcja „Silniki”: `Mózg (LLM)` OpenCode Go `niedostępne` (świeże dane bez klucza), `Głos (TTS)` `TTS wyłączone (CHARMY_TTS_DISABLE=1).` `niedostępne`, **`Słuch (ASR)` `faster-whisper dostępny (model: small).` `gotowe`** (zielone) — spakowana aplikacja skopiowała runtime, `uv` utworzył `.venv` z `--extra asr`, rdzeń wstał i overlay załadował Live2D | `M3-06`, `QA-09` |
| [`M2-10-panel-memory-v2-before.png`](M2-10-panel-memory-v2-before.png) | M2 | 2026-12-28 | Ustawienia postaci Arima Kana → **Pamięć** **przed** konsolidacją (scenariusz `memoryv2`, izolowane dane, mock LLM, TTS wyłączony, baza pamięci Kany z `last_decay_at` 120 dni wstecz i `consolidation_count: 1`): paski stanu (`Sympatia 50%`, `Zaufanie 50%`, `Irytacja 10%`, `Energia 70%`, `Nastrój 10%`), karta nastroju `spokojna` (`nastrój ze stanu relacji (M2-04) · limit 3 linie · intensywność ×1.00`, `Ton (prompt): even and balanced — follow the character bible's default register`), karta „Konsolidacja pamięci (M2-07)” z przyciskiem „Skonsoliduj teraz” i statusem `Ostatnia konsolidacja: 2026-08-30 19:21 · liczba: 1 · działa nocą (03:00) lub na żądanie`, raport `Wygaszono: fakty 0, epizody 0 · usunięto: fakty 0, epizody 0 · scalono epizody 0, wątki 0 · wygasłe wątki 0 · zostało: fakty 4 (w tym zamknięte 4), epizody 5, otwarte wątki 4`; sekcja „Sprzeczności (1)” z łańcuchem `USER · CITY` `#1 Kraków → #2 Warszawa` (`zastąpione: 1 · powód: contradicted (zamknięte zachowują historię)`); początek „Fakty (4)”: `Kraków` (przekreślony) `ważność 70% · waga 100% · odczyt 0× · zastąpiony przez #2 · 2026-12-28` i `Warszawa …` | `M2-07`, `QA-09` |
| [`M2-11-panel-memory-v2-consolidated.png`](M2-11-panel-memory-v2-consolidated.png) | M2 | 2026-12-28 | Po kliknięciu „Skonsoliduj teraz” (ręczna konsolidacja, WS `memory.consolidate`): `Ostatnia konsolidacja: 2026-12-28 19:21 · liczba: 2 · działa nocą (03:00) lub na żądanie`, raport `Wygaszono: fakty 3, epizody 5 · usunięto: fakty 1, epizody 1 · scalono epizody 1, wątki 1 · wygasłe wątki 1 · zostało: fakty 2 (w tym zamknięte 4), epizody 3, otwarte wątki 2`; toast „Konsolidacja pamięci (kana): scalono epizody 1, wątki 1; wygasłe wątki 1; zostało 3 epizodów, 2 otwartych wątków.”; ta sama sekcja „Sprzeczności (1)” (`#1 Kraków → #2 Warszawa`) i początek „Fakty (4)” | `M2-07`, `QA-09` |
| [`M2-12-panel-memory-v2-after-lists.png`](M2-12-panel-memory-v2-after-lists.png) | M2 | 2026-12-28 | Listy przewinięte **po** konsolidacji: fakty `herbata` (`ważność 70% · waga 17% · odczyt 1× · 2026-12-28`) i `origami` (przekreślony, `ważność 30% · waga 16% · odczyt 0× · wygaszony (decay) · 2026-12-28`); `Epizody (3)` — scalony `Rozmawiali o egzaminie z matematyki i stresie przed nim.` (`2026-08-30 19:21 · ważność 70% · waga 2% · odczyt 0× · ładunek +0.10`), `Premiera sztuki w teatrze i próba generalna.` (`+0.40`) i `Długa rozmowa o książce fantasy.` (`+0.30`); `Otwarte wątki (3)` — `Zapytać o egzamin z matematyki` (`open · termin 2026-12-30`), `Zapytać o rozmowę kwalifikacyjną` (`expired · termin 2026-11-28`) i `Kupić bilety na koncert` (`open · termin 2027-01-11`); przyciski „Reset relacji i nastroju” / „Wyczyść całą pamięć tej postaci” i toast konsolidacji | `M2-07`, `QA-09` |
| [`M2-13-panel-autonomy-v2-focus.png`](M2-13-panel-autonomy-v2-focus.png) | M2 | 2026-12-28 | Ustawienia globalne → **Autonomia** (scenariusz `autonomyv2`, izolowane dane/paczki, mock LLM, autonomiczne odzywki wyłączone env): przełączniki „Autonomia włączona” (on), „Wycisz mowę autonomiczną” (off), „Nie przeszkadzać (DND)” (`15 min` / `30 min` / `60 min`), blok „Tryb skupienia” z przyciskami `wyłączony`, **`praca`** (aktywny, różowy), `nauka`, `relaks` i opisem (praca/nauka wyciszają start, bezczynność, późną noc i aplikacje; relaks +15% szansy na odezwanie się z bezczynności; dyrektor dostaje instrukcję trybu w prompcie), pola `Budżet odzywek na godzinę` = 3, `na dzień` = 12, `Minimalny odstęp między odzywkami (s)` = 900, `Próg bezczynności (s)` = 900, dolny info-box o historii decyzji (`data/logs/autonomy.jsonl`) i 7 minutach ciszy po wiadomości | `M2-08`, `QA-09` |
| [`M2-14-panel-autonomy-v2-history.png`](M2-14-panel-autonomy-v2-history.png) | M2 | 2026-12-28 | Panel główny po przełączeniu trybu skupienia: karty postaci (Arima Kana aktywna, `Mock · mock-1`), sekcja Silniki (`Mózg (LLM) Mock · mock-1 — Mock provider gotowy (bez połączenia sieciowego)`, `Głos (TTS) wyłączone (CHARMY_TTS_DISABLE=1)`, `Słuch (ASR) faster-whisper dostępny (model: small)`), karta „Autonomia” z badge **`tryb: praca`** i `czuwa` + przyciski `Nie przeszkadzać: 15 min / 30 min / 60 min` i historia 4 decyzji z `data/logs/autonomy.jsonl` (sprzed 130/80/35/8 minut): `milczy late_night mock: staying quiet 19:24`, `odezwała się open_loop due loop: exam follow-up 18:57`, `milczy idle mock: staying quiet 18:12`, `odezwała się startup mock: feels like a good moment 17:22` | `M2-08`, `QA-09` |

| [`M3-25-panel-terminal-ww.png`](M3-25-panel-terminal-ww.png) | M3 | 2026-12-28 | Terminal w stylu Wuthering Waves („Resonance Terminal”, izolowany rdzeń z paczkami `kana`/`shiori`): topbar z nawigacją `TERMINAL / POSTACIE / DIAGNOSTYKA / USTAWIENIA` i przyciskiem „⚙ Panel admina”; hero „Obudź nowy rezonans” z metrykami (`AKTYWNY REZONANS Arima Kana`, `REZONATORY 2`, `MÓZG GOTOWY`, `GŁOS / SŁUCH GOTOWE`); karty Arima Kana (Live2D, `NA PULPICIE`) i Kurose Shiori (VRM 3D) oraz kafel `NOWY SLOT` / „Nowa postać” (CONVENE // KREATOR) | `M3-10`, `M3-11` |
| [`M3-26-panel-admin-settings-ww.png`](M3-26-panel-admin-settings-ww.png) | M3 | 2026-12-28 | Panel administracyjny → zakładka `01 Ogólne`: modal WW z 7 zakładkami `01`–`07` (`Ogólne`, `Mózg i API`, `Autonomia`, `Silniki`, `Prywatność`, `Diagnostyka`, `Paczki`), domyślny język dymka, język rozmowy (ASR), klawisz PTT, zachowanie przy starcie, autostart XDG i wpis w menu aplikacji; bez widocznego klucza API | `M3-10`, `M3-11` |
| [`M3-27-panel-admin-packs-ww.png`](M3-27-panel-admin-packs-ww.png) | M3 | 2026-12-28 | Panel administracyjny → zakładka `07 Paczki`: nagłówek „Panel administracyjny”, `+ Nowa postać`, lista „Twoje paczki (2)” — karty Arima Kana (`kana`) i Kurose Shiori (`shiori`) z chipami i przyciskiem „Eksportuj (ZIP)”, sekcja „Import paczki (ZIP + manifest)” z „Wybierz paczkę (ZIP)…” i info-box „Bezpieczeństwo” | `M3-10`, `M3-11` |
| [`M3-28-creator-postaci-ww.png`](M3-28-creator-postaci-ww.png) | M3 | 2026-12-28 | Kreator nowej postaci (`CONVENE // KREATOR POSTACI`, modal „Utwórz nową postać”): wypełniony formularz — imię `Yuki Amamiya`, tagline „Nocna bibliotekarka o ciepłym głosie i ciętej ironii.”, tło „Prowadzi nocną czytelnię w starym mieście…”, archetyp `Spokojna / opanowana`, język dymka `Polski`; prawy panel `PODGLĄD KARTY` z monogramem `Y`, „Yuki Amamiya” i chipami `Polski`, `OpenCode Go · deepseek-v4.1-flash`, `qwen3-tts`, `przyjaźń` oraz meta `Live2D · Haru`, `Spokojna / opanowana`, `qwen3-tts · Ono_Anna`; stopka `Paczka: packs/companions/yuki-amamiya/` i przycisk „✦ Utwórz postać” | `M3-10`, `M3-11` |
| [`M3-29-panel-nowa-postac-ww.png`](M3-29-panel-nowa-postac-ww.png) | M3 | 2026-12-28 | Terminal po utworzeniu postaci przez `pack.create`: 3 rezonatory — Arima Kana (Live2D), Kurose Shiori (VRM 3D) i nowa aktywna `Yuki Amamiya` z badge `NA PULPICIE` i przyciskiem „● Aktywna”; topbar `Yuki Amamiya`, metryki `AKTYWNY REZONANS Yuki Amamiya`, `REZONATORY 3`, `MÓZG GOTOWY deepseek-v4.1-flash`, `GŁOS / SŁUCH GOTOWE`; paczka `yuki-amamiya` utworzona tylko w izolowanym `/tmp/charmy-ww-doc-packs` | `M3-10`, `M3-11` |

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

### M2 — kalibracja sędziego, ewaluacja strict-v2, refy emocji

Raporty wygenerowane przez narzędzia (`tools/evals/persona_eval.py`, `tools/voice/emotion_refs.py`) i zrenderowane do PNG bez zmian treści (skrócone prywatne ścieżki; klucz API w raportach jest maskowany `oc_…UhH_`).

| Kalibracja sędziego (strict-v2) — PASS | Pełna ewaluacja 24 scenariuszy na strict-v2 |
|---|---|
| ![Kalibracja sędziego](M2-02-judge-calibration.png) | ![Ewaluacja persony strict-v2](M2-03-persona-eval-strict-v2.png) |

| Walidacja refów emocji na VoxCPM2 — 4/4 OK |
|---|
| ![Refy emocji VoxCPM2](M2-04-emotion-refs-voxcpm.png) |

Sędzia strict-v2: good 4,20 vs bad 1,00–2,00 (gap 3,20 char / 2,20 nat, granice 2/2); pełny eval: `deepseek-v4.1-flash` 4,12/4,17 i `deepseek-v4.1-flash-fast` 4,00/4,04; refy emocji VoxCPM2: TTFA 32–34 ms, CER 0,000.

### M2 — pełna ewaluacja 50 scenariuszy (M2-03)

Raport `report_20261228-181643.md` wygenerowany przez `tools/evals/persona_eval.py` (50 scenariuszy / 62 tury na model, 224/250 wywołań, 0 błędów, 3 min 38 s) i zrenderowany do PNG bez zmian liczb (jak w `M2-03`: ukryta linia `Command`, skrócona ścieżka repozytorium, klucz maskowany `oc_…UhH_`).

| Pełna ewaluacja 50 scenariuszy na strict-v2 — podsumowanie, rekomendacja, rozkład ocen |
|---|
| ![Pełna ewaluacja 50 scenariuszy strict-v2](M2-06-persona-eval-50.png) |

`deepseek-v4.1-flash`: char **4,12** / nat **4,18**, 100% JSON/strict/JA/gloss EN, 0 assistant-speak, granice **1/12** (fałszywy pozytyw heurystyki `in love` w `shiori-17`), avg 2346,23 ms; `deepseek-v4.1-flash-fast`: char **4,08** / nat **4,06**, 100% / 0 assistant-speak, granice **0/12**, avg 1479,74 ms; rozkład ocen sędziego (n=50): `flash` char 5×8, 4×40, 3×2 / nat 5×11, 4×37, 3×2; `flash-fast` char 5×4, 4×46 / nat 5×3, 4×47.

### M2 — ewaluacja po M2-02 (20 przykładów + reguła otwarć)

Raport `report_20261228-184653.md` (ponowny eval 50 scenariuszy po M2-02: 20 przykładów few-shot per postać i reguła różnicowania otwarć) wygenerowany przez `tools/evals/persona_eval.py` i zrenderowany do PNG bez zmian liczb (ten sam styl co `M2-06`: ukryta linia `Command`, skrócona ścieżka repozytorium, klucz maskowany `oc_…UhH_`).

| Ponowny eval 50 scenariuszy po M2-02 — podsumowanie, rekomendacja, rozkład ocen |
|---|
| ![Ewaluacja po M2-02 — 50 scenariuszy](M2-07-persona-eval-50-v2.png) |

`deepseek-v4.1-flash` (strict-v2, 112/150 wywołań, 0 błędów): char **4,16** / nat **4,16**, 62 odpowiedzi, 100% JSON/strict/JA/gloss EN, 0 assistant-speak, granice **0/12**, repeat flags **3** (poprzednio 6), few-shot copy **2** (nowe przykłady do przeredagowania), avg 2667,40 ms; rozkład ocen sędziego (n=50): char 5×8, 4×42, 3×0 / nat 5×9, 4×40, 3×1.

### M2 — bank aizuchi (M2-06)

Raport wygenerowany przez `tools/voice/aizuchi.py` i zrenderowany do PNG bez zmian treści i liczb (nagłówek „Worker: not needed…” pochodzi z przebiegu `--skip-existing`).

| Bank aizuchi Qwen3-TTS — 10/10 klipów, CER 0,000–0,250 |
|---|
| ![Bank aizuchi — raport](M2-05-aizuchi-bank.png) |

### Diagnostyka i backupy (M3-07/M3-08)

Prawdziwe zrzuty panelu Electron (`capturePage()`) z izolowanego `CHARMY_DATA_DIR` (TTS Qwen włączony, mock LLM, skopiowany bank aizuchi; w logach syntetyczna linia testowa z fałszywym tokenem — widoczny tylko licznik redakcji: 2, same tokeny nie występują na zrzutach).

| Diagnostyka — start (system, dysk, silniki, postacie, logi) | Po backupie i eksporcie logów (redakcje: 2) |
|---|---|
| ![Diagnostyka — start](M3-01-panel-diagnostics.png) | ![Diagnostyka — eksport i backup](M3-02-panel-diagnostics-export.png) |

| Backupy pamięci, import i info-box redakcji (widok przewinięty) |
|---|
| ![Diagnostyka — import backupu](M3-03-panel-diagnostics-import.png) |

Diagnostyka: silniki Mózg (mock) / Głos (Qwen3-TTS + VoxCPM2) / Słuch (faster-whisper `small`) gotowe, GPU RTX 5070 Ti, eksport `logs-20261228-180743.zip` (3.1 KB, 2 redakcje), backup `memory-20261228-180742.json` (kana: 2 fakty, 1 epizod; shiori: 0) zaimportowany z potwierdzeniem.

### Paczki companionów — eksport/import (M3-01)

Prawdziwe zrzuty panelu Electron (`capturePage()`) z izolowanego `CHARMY_DATA_DIR`/`CHARMY_PACKS_DIR` (mock LLM, TTS wyłączony, kopia paczek z prywatnym głosem w Kanie; scenariusz `packs`, wybór pliku ZIP przez CDP `DOM.setFileInputFiles`). Na zrzutach tylko ścieżki względne `data/...`; brak sekretów i treści rozmów.

| Tab „Paczki” — karty, prywatny głos, import | Po eksporcie (ZIP) — refy głosu usunięte, toast |
|---|---|
| ![Paczki — lista](M3-04-panel-packs-list.png) | ![Paczki — po eksporcie](M3-05-panel-packs-export.png) |

| Podgląd importowanej paczki — ostrzeżenia i nadpisanie | Po instalacji — placeholder głosu, lista paczek |
|---|---|
| ![Paczki — podgląd importu](M3-06-panel-packs-preview.png) | ![Paczki — po imporcie](M3-07-panel-packs-import.png) |

Dowód (`packs_summary.json`): eksport → `data/exports/packs/kana-20261228-182514.zip` (12.6 KB) z `manifest.json`, `events.yaml`, `examples.jsonl`, `pack.yaml`, `persona.md`; `zipVoiceRefAudio`/`zipVoiceRefText` = `null`; podgląd: `previewHasStrippedWarning`, `previewHasOverwrite`, `previewHasExistingWarning` = `true`; import nadpisał paczkę (`installedYamlRefAudio`/`installedYamlRefText` = `null`, `installedYamlHasPrivateRefs` = `false`, `importStatusShown` = `true`, 2 karty po imporcie).

### Edytor persony (M3-02)

Prawdziwe zrzuty panelu Electron (`capturePage()`) z izolowanego `CHARMY_DATA_DIR` (mock LLM, TTS wyłączony, kopia paczek z 20 przykładami; scenariusz `persona`). Na zrzutach tylko ścieżki względne `data/...`; brak sekretów i danych osobowych.

| Edytor persony — wczytana paczka (12724 znaków, 20 przykładów) | Po edycji w UI — nowa sekcja, tagline, pierwszy przykład |
|---|---|
| ![Edytor persony — widok startowy](M3-08-panel-persona-editor.png) | ![Edytor persony — po edycji](M3-09-panel-persona-edited.png) |

| Podgląd promptu (system) — statystyki i początek promptu | Test promptu (LLM, mock) — 2 linie z gloss i emocjami |
|---|---|
| ![Edytor persony — podgląd promptu](M3-10-panel-persona-preview.png) | ![Edytor persony — test promptu](M3-11-panel-persona-test.png) |

| Po zapisie — status z backupem i toast „Persona zapisana: Arima Kana” |
|---|
| ![Edytor persony — zapis](M3-12-panel-persona-saved.png) |

Dowód (`persona_summary.json`, wszystkie flagi `true`): `examplesBefore` 20, `addExampleDisabledAtLimit` (przycisk „+ Dodaj przykład (20/20)” zablokowany), `previewShown`/`previewHasMarker`/`previewHasEditedExample`/`previewStatsShown` (23208 znaków · ~7736 tok. · persona 12821/12821 · przykłady 20/20), `testShown`/`testHasLines` (mock, 2 linie, JSON OK), `saveStatusShown`, `filePersonaHasMarker`, `fileFirstExampleEdited`, `fileYamlTaglineEdited`, `backupDirs` = `["kana-20261228-184507"]`, `backupHasOriginal`, `reloadedPersonaHasMarker`, `reloadedUserEdited`.

### Inspektor mapowań awatara (M3-03)

Prawdziwe zrzuty panelu Electron (`capturePage()`) z izolowanego `CHARMY_DATA_DIR` (mock LLM, TTS wyłączony, kopia paczek; scenariusz `avatar`). Na zrzutach tylko nazwy paczek/plików modelu i fikcyjne postacie; brak sekretów i danych osobowych.

| Live2D — inspektor mapowań (Haru, 19 plików · 3.0 MB) | Po kliknięciu emocji „przekomarzanie” (teasing) |
|---|---|
| ![Inspektor mapowań — Live2D](M3-13-panel-avatar-live2d.png) | ![Inspektor mapowań — aktywny teasing](M3-14-panel-avatar-live2d-active.png) |

| Mapowania przewinięte — 11 emocji, intensywność 0.60, sekcja ruchów | VRM 3D — Kurose Shiori (VRoid AvatarSample_A, wagi ekspresji) |
|---|---|
| ![Inspektor mapowań — tabele i suwak](M3-15-panel-avatar-mappings.png) | ![Inspektor mapowań — VRM 3D](M3-16-panel-avatar-vrm.png) |

Dowód (`avatar_summary.json`): Live2D — `loadedL2d`, `textHasLive2D`, `clickedEmotion`, `clickedMotion` = `true`, `statusL2d` = „Podgląd gotowy (żywy)”, `paramsL2d` 28, `activeL2d` = „Aktywne mapowanie: teasing · 0.60 · ruch nod” z celami m.in. `BrowLY = 0.15`, `BrowRY = 0.03`, `BrowLAngle = 0.24`, `BrowRAngle = −0.06`, `EyeLSmile = 0.39`, `EyeRSmile = 0.54`, `MouthForm = 0.4`, `Cheek = 0.2` (42 parametry modelu live); `mappingTables` = 11 emocji / 8 ruchów / 3 strefy, `hasLipSync` = `true`. VRM — `vrmReady`, `textHasVrm`, `clickedVrmEmotion` = `true`, `paramsVrm` 15, stan początkowy `neutral · 0.60` (`relaxed = 0.034`), po kliknięciu happy: `activeVrmHappy` = „Aktywne mapowanie: happy · 0.60” z `happy = 0.578`, `relaxed = 0.082`, `angry/sad/surprised = 0`.

### Kreator głosu (M3-04)

Prawdziwe zrzuty panelu Electron (`capturePage()`) z izolowanego `CHARMY_DATA_DIR` (mock LLM, prawdziwy worker Qwen3-TTS, kopia paczek, klip wejściowy `data/voices/placeholder/ref_ja.wav` 8,3 s; scenariusz `voice`). Na zrzutach tylko ścieżki względne `data/...`, fikcyjne postacie i klip referencyjny placeholder; brak sekretów i danych osobowych. Kreator jest w Ustawieniach postaci Arima Kana → **Głos** (karta „Kreator głosu (M3-04)”, 4 kroki: klip referencyjny → transkrypt klipu → test syntezy → zapis profilu).

| Głos — karta „Kreator głosu (M3-04)” na starcie (chipy: placeholder / kana / qwen3-tts) | Po wgraniu `ref_ja.wav` — normalizacja, metryki, status szkicu i auto-transkrypt ASR (48 znaków) |
|---|---|
| ![Kreator głosu — start](M3-17-panel-voice-wizard.png) | ![Kreator głosu — klip gotowy](M3-18-panel-voice-prepared.png) |

| Test syntezy (odsłuch) — `OK · 11049 ms · 1.92 s audio · 90.0 KB (qwen3-tts)` i krok zapisu | Po zapisie — `Zapisano profil kana-voice (qwen3-tts, 8.3 s) · ustawiony dla postaci` |
|---|---|
| ![Kreator głosu — test syntezy](M3-19-panel-voice-tested.png) | ![Kreator głosu — zapis profilu](M3-20-panel-voice-saved.png) |

Dowód (`voice_summary.json`): `tabHasWizard` = `true`, `injected` = `injected:399440`; prepare — `prepareOk` = `true`, status „Klip gotowy · szkic 37c9619f06bf (ważny 24 h)”, chipsy `czas: 8.3 s → 8.32 s`, `przycięto 0.00 s`, `RMS -19.3 dBFS`, `peak -3.4 dBFS`, `24000 Hz · mono`, `390.1 KB`, `ASR: ja`, `hasClipAudio` = `true`, `warnings` = `[]`, `transcriptChars` = **48** (auto-transkrypt `こんにちは。私の名前はアンナです。あなたとお話できてとても嬉しいです。今日はどんな一日でしたか?`); test — `clickedTest`/`testOk` = `true`, `testStatus` = „OK · 11049 ms · 1.92 s audio · 90.0 KB (qwen3-tts)”, `hasTestAudio` = `true` (`audioSrcBytes` 122962); save — `clickedSave`/`saveOk` = `true`, `saveStatus` = „Zapisano profil kana-voice (qwen3-tts, 8.3 s) · ustawiony dla postaci”, `files` = `profile.json`, `ref_audio.wav`, `ref_text.txt`, profil `id: kana-voice`, `name: Arima Kana — mój głos`, `engine: qwen3-tts`, `language: ja`, `durationS: 8.32`, `sampleRate: 24000`, `rmsDb: -19.31`; `snapshotVoice` = `mode: clone`, `profile: kana-voice`, `engine: qwen3-tts`; UI po zapisie (`savedUi.currentChips`) = `obecnie: klon zero-shot`, `profil: kana-voice`, `silnik: qwen3-tts`. Uwaga: surowy zrzut `voice-3-transcript.png` był duplikatem `voice-2-prepared.png` i nie został dodany do repo.

### Stany postaci — nastrój (M2-04)

Prawdziwe zrzuty panelu Electron (`capturePage()`, 1120×820, bez obróbki poza zmianą nazwy pliku) z izolowanego Electrona: scenariusz `mood`, mock LLM, izolowane `data/` i `packs/`. Stan pamięci Kany ustawiono przez `MemoryStore.update_state({"annoyance": 0.55, "valence": -0.05})` → `annoyance` **0.65**, `valence` **0.05**, co daje nastrój **`zirytowana`** (`irritated`). Na zrzutach tylko fikcyjna postać Arima Kana, ścieżki względne `data/...` i tekst persony; brak sekretów i danych osobowych (sekcje `Fakty (0)` / `Epizody (0)` są puste).

| Pamięć → karta nastroju: `zirytowana`, limit 2 linie, intensywność ×1.10, ton, wyraz twarzy, ruch | Persona → podgląd promptu (24936 znaków): sekcja `Current mood: irritated (zirytowana)… never exceed 2` |
|---|---|
| ![Pamięć — karta nastroju](M2-08-panel-memory-mood.png) | ![Podgląd promptu — sekcja nastroju](M2-09-panel-prompt-mood.png) |

Dowód (`mood_summary.json`): `hasMood` = `true`, `moodLabel` = `zirytowana`; paski `bars` = `Sympatia 50%`, `Zaufanie 50%`, `Irytacja 65%`, `Energia 70%`, `Nastrój 5%`; `moodCard` = „zirytowana / nastrój ze stanu relacji (M2-04) · limit 2 linie · intensywność ×1.10 / Ton (prompt): short, clipped and prickly; patience is thin and banter turns sharp instead of playful / Wyraz twarzy: preferowane annoyed, angry, pout, teasing · unikane soft, shy, happy · neutralne linie → annoyed / Ruch: small, tense motions (shake, turn_away); avoid laugh/greet”; `clickedPreview` = `true`, `promptHasMoodSection` = `true`, `promptChars` = **24936**, `promptScroll` = `{ok: true, scrollTop: 7314, topDelta: 2278}`; `promptMoodBlock` = `Current inner state (0..1; never state numbers aloud): affinity=0.50 trust=0.50 annoyance=0.65 energy=0.70 valence=0.05` / `Current mood: irritated (zirytowana). Tone: short, clipped and prickly; patience is thin and banter turns sharp instead of playful.` / `Length in this mood: prefer 1-2 short spoken lines; never exceed 2.` / `Facial expression: lean toward annoyed/angry/pout/teasing; avoid soft/shy/happy; express neutral lines as "annoyed".` / `Intensity and motion: scale intensity by about 1.10; small, tense motions (shake, turn_away); avoid laugh/greet.`

### Integracja z pulpitem, autostart i paczki (M3-06)

Prawdziwe zrzuty panelu Electron (`capturePage()`, 1120×820, bez obróbki poza zmianą nazwy pliku). Dwa pierwsze pochodzą z izolowanego Electrona (scenariusz `desktop`, izolowane `XDG_CONFIG_HOME`/`XDG_DATA_HOME` w `/tmp/charmy-desktop-run`, wpis menu zainstalowany przez `scripts/install-desktop.sh`); przełącznik w Ustawieniach globalnych → **Ogólne** wysyła IPC `autostart:get`/`autostart:set`, a Electron tworzy lub usuwa `XDG_CONFIG_HOME/autostart/charmy.desktop`. Trzeci to panel **spakowanego** `Charmy-0.1.0-x86_64.AppImage` po świeżym pierwszym starcie (`--appimage-extract-and-run`, izolowane `XDG_DATA_HOME`, `CHARMY_TTS_DISABLE=1`). Na zrzutach tylko ścieżki `/tmp/...` i `~/...` (bez nazwy użytkownika) oraz fikcyjne postacie; brak sekretów i danych osobowych.

| Autostart wyłączony — przełącznik `Wyłączony`, wpis menu `zainstalowany`, polecenie autostartu | Po kliknięciu — `Włączony`, toast „Autostart włączony — Charmy wystartuje przy następnym logowaniu.” |
|---|---|
| ![Autostart wyłączony](M3-21-panel-autostart-off.png) | ![Autostart włączony](M3-22-panel-autostart-on.png) |

| Spakowany AppImage — świeży pierwszy start: `Core online`, `Słuch (ASR) faster-whisper dostępny (model: small). gotowe`, karty postaci |
|---|
| ![Panel spakowanego AppImage](M3-23-packaged-appimage-panel.png) |

Artefakty paczek (electron-builder 26.18.0, `scripts/package.sh`, `release/` poza repo):

| Artefakt | Rozmiar | SHA-256 |
|---|---|---|
| `Charmy-0.1.0-x86_64.AppImage` | 145 044 040 B (139 MiB) | `845570d80541cc9f152e7c0befbb7135aad4651f8d56f000c6c32d6350fb6a9a` |
| `Charmy-0.1.0-amd64.deb` | 119 951 948 B (115 MiB) | `6c4c422cc89e34136301aaa5f8e2cf9f6800c0db01b5890270eb4e6ac9dba85a` |

Świeży start AppImage (`--appimage-extract-and-run`, izolowane `XDG_DATA_HOME`): seed runtime 1,6 MB + danych 3,3 MB, `uv` utworzył `.venv` rdzenia 388 MB z `ctranslate2`/faster-whisper, `core ready` w ~3 s, overlay załadował Live2D; `Mózg (LLM)` i `Głos (TTS)` są `niedostępne` (brak klucza w świeżych danych, TTS wyłączony przez `CHARMY_TTS_DISABLE=1`), a `Słuch (ASR)` — `gotowe`.

Dowód (`desktop_summary.json`, przebieg `desktop` z izolowanymi XDG; ścieżki repozytorium skrócone do `<repo>`):

```json
{
  "ready": true,
  "before": { "checked": false },
  "menuEntryInstalled": true,
  "clickedOn": true,
  "existsAfterOn": true,
  "entryHasExec": true,
  "entryHasAutostartEnabled": true,
  "clickedOff": true,
  "removedAfterOff": true,
  "entryText": "[Desktop Entry]\nType=Application\nName=Charmy\nExec=\"<repo>/scripts/run.sh\"\nPath=<repo>\nIcon=charmy\n...\nX-GNOME-Autostart-enabled=true\nX-GNOME-Autostart-Delay=8\n"
}
```

### Uruchamianie dwuklikiem — skrót na pulpicie (M3-06)

Prawdziwy zrzut okna **Nemo** (`import -window`, 900×500, bez obróbki poza przycięciem okna) z izolowanego środowiska `/tmp/charmy-doc-launcher/` (`HOME`, `XDG_DATA_HOME`, `XDG_CONFIG_HOME`, `CHARMY_DESKTOP_DIR` w `/tmp`, osobna sesja D-Bus, ukryty pasek boczny). `scripts/install-desktop.sh` utworzył `desktop/Charmy.desktop` (401 B, `chmod 0755`, ikona `/tmp/charmy-doc-launcher/data/icons/hicolor/256x256/apps/charmy.png`, `Exec="<repo>/scripts/run.sh"`, `Terminal=false`) oraz wpis menu i ikonę; `--status` raportuje `menu: zainstalowany`, `ikona: zainstalowany`, `skrót na pulpicie: zainstalowany`, `autostart: brak`. W oknie widać wyłącznie ikonę Charmy z podpisem „Charmy” (ścieżka `tmp › charmy-doc-launcher › desktop`), bez plików prywatnych i bez paska bocznego.

| Skrót `Charmy.desktop` na pulpicie — Nemo (izolowany podgląd) |
|---|
| ![Skrót Charmy.desktop w Nemo](M3-24-desktop-shortcut.png) |

### Pamięć v2 — wagi, sprzeczności, konsolidacja (M2-07)

Prawdziwe zrzuty panelu Electron (`capturePage()`, 1120×820, bez obróbki poza zmianą nazwy pliku) z izolowanego Electrona: scenariusz `memoryv2`, mock LLM, TTS wyłączony, izolowane `data/` i `packs/`. Baza pamięci Kany ma `last_decay_at` **120 dni wstecz** (względem `2026-12-28`) i `consolidation_count: 1`; wśród faktów są sprzeczne `USER · CITY` (`Kraków` zastąpiony przez `Warszawa`, łańcuch `#1 → #2`), `herbata` (czytana 1×) i `origami`; wśród wątków — otwarte, zaległy i przyszły. Na zrzutach tylko fikcyjna postać Arima Kana, teksty pamięci i ścieżki względne; brak sekretów i danych osobowych.

| Przed konsolidacją — `liczba: 1`, raport zerowy, łańcuch `#1 Kraków → #2 Warszawa`, fakty z wagami | Po kliknięciu „Skonsoliduj teraz” — `liczba: 2`, raport `fakty 3, epizody 5`, toast konsolidacji |
|---|---|
| ![Pamięć v2 — przed konsolidacją](M2-10-panel-memory-v2-before.png) | ![Pamięć v2 — po konsolidacji](M2-11-panel-memory-v2-consolidated.png) |

| Listy po konsolidacji — `herbata` waga 17%, `origami` wygaszony (decay), scalony epizod egzaminu, wątki `open`/`expired`/`open` |
|---|
| ![Pamięć v2 — listy po konsolidacji](M2-12-panel-memory-v2-after-lists.png) |

Przed → po (ręczna konsolidacja przy `elapsedDays` = 120,0001):

| Sekcja | Przed (`M2-10`) | Po (`M2-11`/`M2-12`) |
|---|---|---|
| `Ostatnia konsolidacja` | `2026-08-30 19:21 · liczba: 1` | `2026-12-28 19:21 · liczba: 2` |
| Wygaszono | fakty 0, epizody 0 | fakty **3**, epizody **5** |
| Usunięto | fakty 0, epizody 0 | fakty **1**, epizody **1** |
| Scalono | epizody 0, wątki 0 | epizody **1**, wątki **1** |
| Wygasłe wątki | 0 | **1** |
| Zostało | fakty 4 (zamknięte 4), epizody 5, otwarte wątki 4 | fakty 2 (zamknięte 4), epizody **3**, otwarte wątki **2** |
| Fakty | `Kraków` 70% / waga 100% / odczyt 0× / zastąpiony przez #2; `Warszawa` 80% / waga 100%; `herbata` 70% / waga 105% / odczyt 1×; `origami` 30% / waga 100% | `Kraków` (zamknięty, przekreślony); `Warszawa` waga 16%; `herbata` waga **17%** / odczyt 1×; `origami` waga **16%** / `wygaszony (decay)` (przekreślony) |
| Epizody | 5 (w tym 2 scalone do jednego) | 3 — scalony `Rozmawiali o egzaminie z matematyki i stresie przed nim.` (ważność 70%, waga 2%, ładunek +0.10), `Premiera sztuki w teatrze i próba generalna.`, `Długa rozmowa o książce fantasy.` |
| Otwarte wątki | 4 | 3 — `Zapytać o egzamin z matematyki` (`open · 2026-12-30`), `Zapytać o rozmowę kwalifikacyjną` (`expired · 2026-11-28`), `Kupić bilety na koncert` (`open · 2027-01-11`) |

Dowód (`memoryv2_summary.json`):

```json
{
  "ready": true,
  "clicked": true,
  "before": {
    "count": "1",
    "status": "Ostatnia konsolidacja: 2026-08-30 19:21 · liczba: 1 · działa nocą (03:00) lub na żądanie",
    "report": "Wygaszono: fakty 0, epizody 0 · usunięto: fakty 0, epizody 0 · scalono epizody 0, wątki 0 · wygasłe wątki 0 · zostało: fakty 4 (w tym zamknięte 4), epizody 5, otwarte wątki 4",
    "contradictionChain": "#1 Kraków → #2 Warszawa"
  },
  "afterCount": "2",
  "after": {
    "count": "2",
    "status": "Ostatnia konsolidacja: 2026-12-28 19:21 · liczba: 2 · działa nocą (03:00) lub na żądanie",
    "report": "Wygaszono: fakty 3, epizody 5 · usunięto: fakty 1, epizody 1 · scalono epizody 1, wątki 1 · wygasłe wątki 1 · zostało: fakty 2 (w tym zamknięte 4), epizody 3, otwarte wątki 2",
    "contradictionChain": "#1 Kraków → #2 Warszawa"
  },
  "lists": {
    "episodes": [
      "Rozmawiali o egzaminie z matematyki i stresie przed nim. 2026-08-30 19:21 · ważność 70% · waga 2% · odczyt 0× · ładunek +0.10 ✕",
      "Premiera sztuki w teatrze i próba generalna. 2026-08-30 19:21 · ważność 80% · waga 2% · odczyt 0× · ładunek +0.40 ✕",
      "Długa rozmowa o książce fantasy. 2026-08-30 19:21 · ważność 75% · waga 2% · odczyt 0× · ładunek +0.30 ✕"
    ],
    "loops": [
      "Zapytać o egzamin z matematyki open · termin 2026-12-30 ✕",
      "Zapytać o rozmowę kwalifikacyjną expired · termin 2026-11-28 ✕",
      "Kupić bilety na koncert open · termin 2027-01-11 ✕"
    ]
  },
  "manualLog": {
    "companionId": "kana",
    "source": "manual",
    "report": {
      "at": "2026-12-28T19:21:40+00:00",
      "elapsedDays": 120.0001,
      "decayed": { "facts": 3, "episodes": 5 },
      "pruned": { "facts": 1, "episodes": 1, "purgedFacts": 0, "cappedEpisodes": 0 },
      "mergedEpisodes": 1,
      "dedupedLoops": 1,
      "expiredLoops": 1,
      "remaining": { "factsActive": 2, "factsTotal": 4, "episodes": 3, "loopsOpen": 2 }
    }
  }
}
```

### Autonomia v2 — historia decyzji i tryby skupienia (M2-08)

Prawdziwe zrzuty panelu Electron (`capturePage()`, 1120×820, bez obróbki poza zmianą nazwy pliku) z izolowanego Electrona: scenariusz `autonomyv2`, mock LLM, autonomiczne odzywki wyłączone env, izolowane `data/` i `packs/`. `data/logs/autonomy.jsonl` zawiera 4 decyzje dyrektora sprzed **130 / 80 / 35 / 8 minut** (względem `2026-12-28 ~20:00`). Na zrzutach tylko fikcyjne postacie (Arima Kana, Kurose Shiori), mock provider `Mock · mock-1`, teksty decyzji i ścieżki względne (`data/logs/autonomy.jsonl`); brak sekretów i danych osobowych.

| Tryb skupienia — Ustawienia globalne → Autonomia: aktywny `praca` (różowy), budżety 3/h i 12/dzień, `minGap` 900 s, próg bezczynności 900 s | Panel główny — karta „Autonomia”: badge `tryb: praca`, `czuwa` i 4 decyzje z historii |
|---|---|
| ![Autonomia v2 — tryb skupienia w ustawieniach](M2-13-panel-autonomy-v2-focus.png) | ![Autonomia v2 — historia decyzji w panelu](M2-14-panel-autonomy-v2-history.png) |

Przed → po (kliknięcie `praca` w „Tryb skupienia”):

| Element | Przed (`autonomyv2_summary.json` → `before`) | Po (`settingsInfo` / `cardInfo`) |
|---|---|---|
| Aktywny tryb skupienia | `["off"]` (`wyłączony`) | `["work"]` (`praca`, różowy) |
| `snapshotFocusMode` | — | `work` |
| `minGapValue` | — | `900` (s) |
| Badge karty „Autonomia” | — | `tryb: praca` + `czuwa` |
| Historia decyzji na karcie | — | 4 wpisy (`snapshotHistoryLen: 4`): `milczy late_night mock: staying quiet 19:24`, `odezwała się open_loop due loop: exam follow-up 18:57`, `milczy idle mock: staying quiet 18:12`, `odezwała się startup mock: feels like a good moment 17:22` |
| Przyciski DND | — | `15 min` / `30 min` / `60 min` |

Zakres trybu skupienia (opis w UI, M2-08): `praca` i `nauka` wyciszają start, bezczynność, późną noc i aplikacje (zostają zaległe wątki i powrót po długiej przerwie; `nauka` dopuszcza też późną noc); `relaks` zwiększa szansę odezwania się z bezczynności (+15%) i pozwala na cieplejszy ton; dyrektor dostaje instrukcję trybu w prompcie.

Dowód (`autonomyv2_summary.json`, skrót — pełny plik w `/tmp/charmy-autov2-shots/autonomyv2_summary.json`):

```json
{
  "ready": true,
  "clicked": true,
  "before": {
    "active": ["off"]
  },
  "active": "work",
  "settingsInfo": {
    "minGapValue": "900",
    "active": ["work"]
  },
  "cardReady": true,
  "cardInfo": {
    "badge": "tryb: praca",
    "history": [
      "milczy late_night mock: staying quiet 19:24",
      "odezwała się open_loop due loop: exam follow-up 18:57",
      "milczy idle mock: staying quiet 18:12",
      "odezwała się startup mock: feels like a good moment 17:22"
    ]
  },
  "snapshotFocusMode": "work",
  "snapshotHistoryLen": 4
}
```

### Resonance Terminal — przebudowa UI i kreator postaci (M3-10, M3-11)

Prawdziwe zrzuty panelu Electron (`Page.captureScreenshot` przez CDP, 1120×820, bez obróbki) z izolowanego środowiska: rdzeń `CHARMY_DATA_DIR=/tmp/charmy-ww-doc-data` + `CHARMY_PACKS_DIR=/tmp/charmy-ww-doc-packs` (kopia `packs/companions` z `kana` i `shiori`, bez `companions/*/settings.json`), Electron z `--user-data-dir=/tmp/charmy-ww-doc-profile` i portem CDP 9477. Na zrzutach brak sekretów i prywatnych ścieżek; kreator zapisał paczkę `Yuki Amamiya` wyłącznie w izolowanym `/tmp/charmy-ww-doc-packs/yuki-amamiya` (repo `packs/` bez zmian).

| Terminal WW — hero „Obudź nowy rezonans”, metryki, karty Kana/Shiori i kafel „Nowa postać” | Panel administracyjny → 01 Ogólne (7 zakładek 01–07) |
|---|---|
| ![Resonance Terminal — główny ekran](M3-25-panel-terminal-ww.png) | ![Panel administracyjny — Ogólne](M3-26-panel-admin-settings-ww.png) |

| Panel administracyjny → 07 Paczki: „Twoje paczki (2)”, „+ Nowa postać”, import ZIP | Kreator postaci — Yuki Amamiya, podgląd karty z monogramem Y i chipami |
|---|---|
| ![Panel administracyjny — Paczki](M3-27-panel-admin-packs-ww.png) | ![Kreator postaci — Yuki Amamiya](M3-28-creator-postaci-ww.png) |

| Terminal po `pack.create` — 3 rezonatory, Yuki Amamiya aktywna (`NA PULPICIE`), topbar `Yuki Amamiya`, metryki `REZONATORY 3` |
|---|
| ![Terminal — nowa postać Yuki Amamiya](M3-29-panel-nowa-postac-ww.png) |

Przebudowa UI (M3-10): ciemny obsydian + akwamaryn + złoto, ścięte narożniki, topbar z nawigacją i przyciskiem „⚙ Panel admina”, hero „Obudź nowy rezonans” z 4 metrykami (`AKTYWNY REZONANS`, `REZONATORY`, `MÓZG`, `GŁOS / SŁUCH`), karty Rezonatorów z pasami `MÓZG`/`GŁOS` i panelem administracyjnym z 7 zakładkami (`01 Ogólne` … `07 Paczki`). Kreator postaci (M3-11): modal `CharacterCreatorModal` (`CONVENE // KREATOR POSTACI`, sekcje 01–05: tożsamość, awatar, osobowość, głos/mózg/dymek, powitanie) z panelem `PODGLĄD KARTY`; po kliknięciu `[data-creator="submit"]` core `pack.create` utworzył paczkę `yuki-amamiya` i aktywował postać — terminal pokazał 3 rezonatory, topbar `Yuki Amamiya`, badge `NA PULPICIE` i toast „Nowa postać gotowa: Yuki Amamiya”.
