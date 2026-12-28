# Charmy — desktop anime companion

Prywatny, lokalny companion na pulpit: postać anime (Live2D lub VRM 3D), która mówi po japońsku (klonowany głos TTS, zero-shot), pokazuje to, co mówi, w dymku w wybranym języku (EN/PL/JA), ma osobowość, pamięć krótko- i długotrwałą oraz reaguje na dotyk, bezczynność i kontekst komputera.

> **Status (2026-12-28):** pionowy wycinek M1 działa — panel z 2 postaciami, przezroczysty overlay z Live2D i VRM 3D, lokalny japoński głos Qwen3-TTS i VoxCPM2 (wybór per postać, cache TTS), **domyślny mózg OpenCode Go** (`deepseek-v4.1-flash`, lista modeli live z `/v1/models`) z opcjonalną Ollamą jako fallbackiem, pamięć SQLite per postać, ASR dla PTT, reakcje na dotyk (poke/pat/drag) i autonomia na żywo. Szczegóły postępu, testów ręcznych i następnych kroków: [`.docs/PROGRESS.md`](.docs/PROGRESS.md) i [`.docs/PLAN.md`](.docs/PLAN.md). Zweryfikowane na żywo: interakcje poke/drag/pat (prawdziwy kursor X11), autonomia (`return` → wypowiedź), czat OpenCode Go (`deepseek-v4.1-flash` – 3 linie JSON w ~2 s), PTT (F9 i przycisk toolbaru → nagranie → ASR; treść z fizycznego mikrofonu do testu ręcznego).

## Uruchomienie — najprościej

### 1. Pierwszy raz (jednorazowo)

Z katalogu repozytorium:

```bash
./scripts/install-envs.sh --all   # środowiska: rdzeń+ASR, Qwen3-TTS, VoxCPM2, Electron (kilka GB, wymaga internetu)
./scripts/install-desktop.sh      # ikona „Charmy” na pulpicie (dwuklik) + wpis w menu + ikona
# opcjonalnie: ./scripts/install-desktop.sh --autostart   # start Charmy przy logowaniu
```

- Wymagane: Linux X11 (Cinnamon), `uv`, Node 22 + npm, GPU NVIDIA ~16 GB VRAM dla lokalnego TTS; `ffmpeg`/`ffprobe` do kreatora głosu.
- Klucz **OpenCode Go** (domyślny mózg) wpisz w panelu: **Ustawienia globalne → Mózg i API → Klucz API OpenCode**. Bez klucza zobaczysz baner „Dodaj klucz”; Ollama zostaje opcjonalnym fallbackiem/lokalnym providerem.
- Zamiast budować ze źródeł możesz użyć gotowej paczki z lokalnego `release/`: `chmod +x release/Charmy-*.AppImage && ./release/Charmy-*.AppImage` (bez FUSE: `APPIMAGE_EXTRACT_AND_RUN=1 ./release/Charmy-*.AppImage`) albo `sudo dpkg -i release/Charmy-*-amd64.deb`.

### 2. Na co dzień — dwuklikiem

- **Pulpit / menu:** kliknij dwukrotnie ikonę **Charmy** na pulpicie (`~/Pulpit/Charmy.desktop` — w katalogu z `xdg-user-dir DESKTOP`) albo wybierz **Charmy** w menu aplikacji Cinnamon.
- Skrót uruchamia `scripts/run.sh`: w razie potrzeby instaluje zależności desktopu i buduje UI, startuje Electrona (panel + overlay), a Electron sam uruchamia rdzeń i workery TTS przy pierwszej syntezie.
- Pierwszy start po instalacji może potrwać kilkanaście–kilkadziesiąt sekund (build + start rdzenia + ładowanie modelu TTS). Jeśli na Cinnamon pojawi się pytanie o zaufanie do pliku `.desktop`: prawy klik na ikonę → **Właściwości → Uprawnienia → Zezwól na uruchamianie** (skrypt dodatkowo ustawia `gio set metadata::trusted true`).
- Zamknięcie panelu chowa aplikację do tray; **Zakończ Charmy** w tray zatrzymuje rdzeń i workery.
- Logi startu z dwukliku: `data/logs/run.log` (oraz `desktop.log`, `core.log`). Stan integracji z pulpitem: `./scripts/install-desktop.sh --status`.

### 3. Z terminala

```bash
./scripts/run.sh      # to samo co dwuklik: build + Electron + rdzeń
./scripts/dev.sh      # developersko: Vite HMR (5273) + Electron (rdzeń ręcznie)
./scripts/check.sh    # testy: pytest + tsc + build
```

Zatrzymanie: tray → **Zakończ Charmy** (w `run.sh`/`dev.sh` z terminala możesz też użyć Ctrl+C).

### 4. Integracja z pulpitem — opcje

```bash
./scripts/install-desktop.sh              # menu + ikona + skrót na pulpicie (bez autostartu)
./scripts/install-desktop.sh --autostart  # jw. + autostart przy logowaniu
./scripts/install-desktop.sh --no-desktop # tylko menu + ikona (bez skrótu na pulpicie)
./scripts/install-desktop.sh --status     # co jest zainstalowane
./scripts/install-desktop.sh --uninstall  # usuwa wpis, ikonę, skrót i autostart
```

Skrót zawiera ścieżkę do repo — po przeniesieniu katalogu uruchom `./scripts/install-desktop.sh` ponownie. Szczegółowa instrukcja i rozwiązywanie problemów: [`.docs/SETUP.md`](.docs/SETUP.md) §3.3 i §3.9, [`.docs/FAQ.md`](.docs/FAQ.md).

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

| Mózg: OpenCode Go — lista modeli (42) | Mózg bez klucza API — fallback lista |
|---|---|
| ![OpenCode Go — lista modeli](.docs/screenshots/M1-10-panel-opencode-models.png) | ![OpenCode Go — brak klucza](.docs/screenshots/M1-11-panel-opencode-models-no-key.png) |

| Głos: VoxCPM2 (lokalnie, klon z klipu) | Reakcja na dotyk (pat) |
|---|---|
| ![Głos VoxCPM2](.docs/screenshots/M1-12-panel-voice-voxcpm.png) | ![Pat — reakcja](.docs/screenshots/M1-15-overlay-kana-pat.png) |

| Poke w policzek | Drag |
|---|---|
| ![Poke — reakcja](.docs/screenshots/M1-13-overlay-kana-poke.png) | ![Drag — reakcja](.docs/screenshots/M1-14-overlay-kana-drag.png) |

| Autonomia na żywo — dymek (`return`) | Panel po autonomii — decyzje |
|---|---|
| ![Autonomia — dymek](.docs/screenshots/M1-16-overlay-kana-autonomy.png) | ![Panel — decyzje autonomii](.docs/screenshots/M1-17-panel-autonomy-live.png) |

| Raport benchmarku VoxCPM2 (suite `required`) | Ewaluacja persony — podsumowanie modeli |
|---|---|
| ![Raport benchmarku VoxCPM2](.docs/screenshots/M1-18-voxcpm-benchmark-report.png) | ![Raport ewaluacji persony](.docs/screenshots/M2-01-persona-eval-report.png) |

| Domyślny mózg: OpenCode Go (`deepseek-v4.1-flash`) — obie postacie | Kurose Shiori → Mózg: OpenCode Go, 42 modele z `/v1/models` |
|---|---|
| ![Panel startowy — domyślny OpenCode Go](.docs/screenshots/M1-19-panel-default-opencode-go.png) | ![Shiori — Mózg OpenCode Go](.docs/screenshots/M1-20-panel-shiori-mozg-opencode-go.png) |

| Strumień VoxCPM2 na żywo — dymek i głos rosną w trakcie syntezy | Cache VoxCPM2 — 1 chunk na linię (13 ms) |
|---|---|
| ![Strumień VoxCPM2 — overlay](.docs/screenshots/M1-21-overlay-kana-stream-voxcpm2.png) | ![Cache VoxCPM2 — overlay](.docs/screenshots/M1-22-overlay-kana-stream-cache.png) |

| Panel po turze streamującej (mock LLM, VoxCPM2) |
|---|
| ![Panel po turze streamującej](.docs/screenshots/M1-23-panel-stream-voxcpm2.png) |

Strumieniowe audio VoxCPM2: pierwszy chunk dociera niemal natychmiast po linii (mock 2–9 ms; live ~47 ms TTFA), dymek i głos startują przed końcem syntezy; cache = 1 chunk na linię.

| Kalibracja sędziego (strict-v2) — PASS | Pełna ewaluacja 24 scenariuszy — strict-v2 |
|---|---|
| ![Kalibracja sędziego](.docs/screenshots/M2-02-judge-calibration.png) | ![Ewaluacja persony strict-v2](.docs/screenshots/M2-03-persona-eval-strict-v2.png) |

| Refy emocji VoxCPM2 — walidacja 4/4 OK |
|---|
| ![Refy emocji VoxCPM2](.docs/screenshots/M2-04-emotion-refs-voxcpm.png) |

Sędzia strict-v2: good 4,20 vs bad 1,00–2,00; pełny eval: 4,12/4,17 (`flash`) i 4,00/4,04 (`flash-fast`); refy emocji VoxCPM2: TTFA 32–34 ms, CER 0,000.

| Pełna ewaluacja 50 scenariuszy — strict-v2 (`report_20261228-181643.md`) |
|---|
| ![Pełna ewaluacja 50 scenariuszy strict-v2](.docs/screenshots/M2-06-persona-eval-50.png) |

Pełna ewaluacja 50 scenariuszy (`deepseek-v4.1-flash` i `deepseek-v4.1-flash-fast`, 224/250 wywołań, 0 błędów): char **4,12** / nat **4,18** vs char **4,08** / nat **4,06**, 100% JSON/strict/JA/gloss EN, 0 assistant-speak, granice 1/12 (fałszywy pozytyw heurystyki `in love`) i 0/12.

| Ponowny eval 50 scenariuszy po M2-02 — strict-v2 (`report_20261228-184653.md`) |
|---|
| ![Ewaluacja po M2-02 — 50 scenariuszy](.docs/screenshots/M2-07-persona-eval-50-v2.png) |

Po M2-02 (20 przykładów few-shot + reguła różnicowania otwarć, `deepseek-v4.1-flash`, 112/150 wywołań, 0 błędów): char **4,16** / nat **4,16**, 100% JSON/strict/JA/gloss EN, 0 assistant-speak, granice 0/12, repeat flags 3 (było 6), few-shot copy 2.

| Bank aizuchi Qwen3-TTS — 10/10 klipów, ASR 10/10, CER 0,000–0,250 |
|---|
| ![Bank aizuchi — raport](.docs/screenshots/M2-05-aizuchi-bank.png) |

| Diagnostyka — start (system, dysk, silniki, postacie, logi) | Po backupie i eksporcie logów (redakcje: 2) |
|---|---|
| ![Diagnostyka — start](.docs/screenshots/M3-01-panel-diagnostics.png) | ![Diagnostyka — eksport i backup](.docs/screenshots/M3-02-panel-diagnostics-export.png) |

| Backupy pamięci, import i info-box redakcji |
|---|
| ![Diagnostyka — import backupu](.docs/screenshots/M3-03-panel-diagnostics-import.png) |

Bank aizuchi (M2-06): 10 klipów Qwen3-TTS `Ono_Anna`, 0,43–1,42 s, 24 kHz mono PCM16, profile `kana`/`shiori`. Diagnostyka i backupy (M3-07/M3-08): eksport logów ZIP z redakcją sekretów (2 redakcje), backup/import pamięci wszystkich postaci z potwierdzeniem.

| Paczki — tab „Paczki”: karty, prywatny głos, import | Po eksporcie (ZIP) — refy głosu usunięte, toast |
|---|---|
| ![Paczki — lista](.docs/screenshots/M3-04-panel-packs-list.png) | ![Paczki — po eksporcie](.docs/screenshots/M3-05-panel-packs-export.png) |

| Podgląd importowanej paczki — ostrzeżenia i nadpisanie | Po instalacji — placeholder głosu, lista paczek |
|---|---|
| ![Paczki — podgląd importu](.docs/screenshots/M3-06-panel-packs-preview.png) | ![Paczki — po imporcie](.docs/screenshots/M3-07-panel-packs-import.png) |

Paczki companionów (M3-01): eksport `kana-20261228-182514.zip` (12.6 KB, tylko pliki tekstowe + `manifest.json`, `ref_audio`/`ref_text` = `null`, ostrzeżenie o prywatnym głosie), podgląd z ostrzeżeniem o usuniętych refach i nadpisaniu istniejącego id, instalacja z checkboxem „Nadpisz istniejącą paczkę” → głos placeholder, bez prywatnych refów w `pack.yaml`.

| Edytor persony — wczytana paczka (12724 znaki, 20 przykładów) | Po edycji — nowa sekcja, tagline, pierwszy przykład |
|---|---|
| ![Edytor persony — widok startowy](.docs/screenshots/M3-08-panel-persona-editor.png) | ![Edytor persony — po edycji](.docs/screenshots/M3-09-panel-persona-edited.png) |

| Podgląd promptu (system) — statystyki i reguły | Test promptu (LLM, mock) — 2 linie z emocjami |
|---|---|
| ![Edytor persony — podgląd promptu](.docs/screenshots/M3-10-panel-persona-preview.png) | ![Edytor persony — test promptu](.docs/screenshots/M3-11-panel-persona-test.png) |

| Po zapisie — status z backupem i toast |
|---|
| ![Edytor persony — zapis](.docs/screenshots/M3-12-panel-persona-saved.png) |

Edytor persony (M3-02): status „Wczytano personę z paczki: 12724 znaków, 20 przykładów”, edycja persony (12821/20000 znaków) i pierwszego przykładu, podgląd promptu (23208 znaków · ~7736 tok. · persona 12821/12821 · przykłady 20/20), test przez mock LLM (2 linie, JSON OK) i zapis z backupem `data/backups/packs/kana-20261228-184507`.

| Inspektor mapowań awatara (M3-03) — Live2D: Haru, 19 plików · 3.0 MB | Po kliknięciu emocji „przekomarzanie” (teasing) |
|---|---|
| ![Inspektor mapowań — Live2D](.docs/screenshots/M3-13-panel-avatar-live2d.png) | ![Inspektor mapowań — aktywny teasing](.docs/screenshots/M3-14-panel-avatar-live2d-active.png) |

| Przewinięte mapowania — 11 emocji, intensywność 0.60, ruchy proceduralne | VRM 3D — Kurose Shiori (VRoid AvatarSample_A, wagi ekspresji) |
|---|---|
| ![Inspektor mapowań — tabele i suwak](.docs/screenshots/M3-15-panel-avatar-mappings.png) | ![Inspektor mapowań — VRM 3D](.docs/screenshots/M3-16-panel-avatar-vrm.png) |

Inspektor mapowań awatara (M3-03): podgląd na żywo Live2D/VRM w panelu (ta sama klasa sceny co overlay), 11 emocji, suwak intensywności, mapa parametrów Cubism (np. `teasing · 0.60`: `EyeLSmile = 0.39`, `EyeRSmile = 0.54`, `MouthForm = 0.4`, `Cheek = 0.2`, 42 parametry live) i wagi ekspresji VRM (`happy = 0.578`, `relaxed = 0.082`, 15 parametrów live); mapowania pochodzą z jednego `avatar-mappings.json`.

| Kreator głosu (M3-04) — karta na starcie: placeholder / kana / qwen3-tts | Po wgraniu `ref_ja.wav` — 8.3 → 8.32 s, RMS −19.3 dBFS, 24 kHz mono, ASR `ja` (48 znaków) |
|---|---|
| ![Kreator głosu — start](.docs/screenshots/M3-17-panel-voice-wizard.png) | ![Kreator głosu — klip gotowy](.docs/screenshots/M3-18-panel-voice-prepared.png) |

| Test syntezy — `OK · 11049 ms · 1.92 s audio · 90.0 KB (qwen3-tts)` | Po zapisie — profil `kana-voice` ustawiony dla postaci |
|---|---|
| ![Kreator głosu — test syntezy](.docs/screenshots/M3-19-panel-voice-tested.png) | ![Kreator głosu — zapis profilu](.docs/screenshots/M3-20-panel-voice-saved.png) |

Kreator głosu (M3-04): prawdziwe zrzuty panelu (`capturePage()`, scenariusz `voice`, mock LLM, prawdziwy worker Qwen3-TTS, klip `data/voices/placeholder/ref_ja.wav`): szkic `37c9619f06bf` (ważny 24 h), normalizacja ffmpeg (przycięto 0.00 s, RMS −19.3 dBFS, peak −3.4 dBFS, 24000 Hz mono, 390.1 KB), auto-transkrypt ASR 48 znaków, test klonem zero-shot `11049 ms` → 1.92 s audio, zapis `data/voices/kana-voice/{profile.json, ref_audio.wav, ref_text.txt}` i snapshot `mode: clone`.

| Stany postaci (M2-04) — Pamięć: karta nastroju `zirytowana · limit 2 linie · intensywność ×1.10` | Persona → podgląd promptu (24936 znaków): `Current mood: irritated (zirytowana)… never exceed 2` |
|---|---|
| ![Pamięć — karta nastroju](.docs/screenshots/M2-08-panel-memory-mood.png) | ![Podgląd promptu — sekcja nastroju](.docs/screenshots/M2-09-panel-prompt-mood.png) |

Stany postaci (M2-04): stan relacji Kany (`Sympatia 50%`, `Zaufanie 50%`, `Irytacja 65%`, `Energia 70%`, `Nastrój 5%`, ustawiony przez `MemoryStore.update_state`) daje nastrój **`zirytowana`** — karta w zakładce Pamięć pokazuje `limit 2 linie · intensywność ×1.10`, ton `short, clipped and prickly…`, wyraz twarzy (`preferowane annoyed, angry, pout, teasing · unikane soft, shy, happy · neutralne linie → annoyed`) i ruch `small, tense motions (shake, turn_away); avoid laugh/greet`; ten sam nastrój trafia do promptu (`Current inner state: affinity=0.50 trust=0.50 annoyance=0.65 energy=0.70 valence=0.05`, `Current mood: irritated (zirytowana)…`, `Length in this mood: prefer 1-2 short spoken lines; never exceed 2.`, `Facial expression…`, `Intensity and motion: scale intensity by about 1.10…`).

| Pamięć v2 (M2-07) — przed konsolidacją: `liczba: 1`, łańcuch `#1 Kraków → #2 Warszawa`, fakty z wagami | Po „Skonsoliduj teraz” — `liczba: 2`, raport `fakty 3, epizody 5`, toast |
|---|---|
| ![Pamięć v2 — przed konsolidacją](.docs/screenshots/M2-10-panel-memory-v2-before.png) | ![Pamięć v2 — po konsolidacji](.docs/screenshots/M2-11-panel-memory-v2-consolidated.png) |

| Listy po konsolidacji — `herbata` waga 17%, `origami` wygaszony (decay), scalony epizod egzaminu, wątki `open`/`expired`/`open` |
|---|
| ![Pamięć v2 — listy po konsolidacji](.docs/screenshots/M2-12-panel-memory-v2-after-lists.png) |

Pamięć v2 (M2-07): prawdziwe zrzuty panelu (`capturePage()`, scenariusz `memoryv2`, mock LLM, TTS wyłączony, baza Kany z `last_decay_at` 120 dni wstecz i `consolidation_count: 1`). Przed: `Ostatnia konsolidacja: 2026-08-30 19:21 · liczba: 1`, raport zerowy, `Sprzeczności (1)` z łańcuchem `#1 Kraków → #2 Warszawa`, `Kraków` przekreślony (`zastąpiony przez #2`), `herbata` waga 105% / odczyt 1×. Po kliknięciu „Skonsoliduj teraz”: `2026-12-28 19:21 · liczba: 2`, `Wygaszono: fakty 3, epizody 5 · usunięto: fakty 1, epizody 1 · scalono epizody 1, wątki 1 · wygasłe wątki 1 · zostało: fakty 2 (w tym zamknięte 4), epizody 3, otwarte wątki 2`, toast „Konsolidacja pamięci (kana): scalono epizody 1, wątki 1; wygasłe wątki 1; zostało 3 epizodów, 2 otwartych wątków.”; listy: `herbata` waga 17% / odczyt 1×, `origami` 16% `wygaszony (decay)`, `Epizody (3)` z scalonym `Rozmawiali o egzaminie z matematyki i stresie przed nim.` (ważność 70%), `Otwarte wątki (3)` — `open · 2026-12-30`, `expired · 2026-11-28`, `open · 2027-01-11`.

| Autostart wyłączony (M3-06) — przełącznik, wpis menu `zainstalowany`, polecenie `~/…/scripts/run.sh` | Po kliknięciu — `Włączony` i toast „Autostart włączony — Charmy wystartuje przy następnym logowaniu.” |
|---|---|
| ![Autostart wyłączony](.docs/screenshots/M3-21-panel-autostart-off.png) | ![Autostart włączony](.docs/screenshots/M3-22-panel-autostart-on.png) |

| Spakowany AppImage (M3-06) — świeży pierwszy start: `Core online`, `Słuch (ASR) faster-whisper dostępny (model: small). gotowe` |
|---|
| ![Panel spakowanego AppImage](.docs/screenshots/M3-23-packaged-appimage-panel.png) |

Integracja z pulpitem i paczki (M3-06): przełącznik w Ustawieniach globalnych → Ogólne (IPC `autostart:get`/`autostart:set`) tworzy i usuwa wpis `XDG_CONFIG_HOME/autostart/charmy.desktop` (`Exec="<repo>/scripts/run.sh"`, `Path`, `Icon=charmy`, `X-GNOME-Autostart-enabled=true`, `X-GNOME-Autostart-Delay=8`) — off → on utworzył plik, off → usunął. `scripts/package.sh` buduje `release/Charmy-0.1.0-x86_64.AppImage` (145 044 040 B, 139 MiB, sha256 `845570d8…0fb6a9a`) i `release/Charmy-0.1.0-amd64.deb` (119 951 948 B, 115 MiB, sha256 `6c4c422c…9dba85a`); spakowana aplikacja po świeżym starcie (izolowane `XDG_DATA_HOME`, `--appimage-extract-and-run`, `CHARMY_TTS_DISABLE=1`) skopiowała seed runtime 1,6 MB + danych 3,3 MB, `uv` utworzył `.venv` rdzenia 388 MB z `ctranslate2`/faster-whisper, `core ready` w ~3 s, overlay załadował Live2D, panel pokazał `Core online` i zielone `Słuch (ASR) … gotowe` (LLM i TTS `niedostępne`: brak klucza w świeżych danych i wyłączony TTS).

| Skrót na pulpicie (M3-06) — Nemo: tylko `Charmy.desktop` z ikoną Charmy, bez prywatnych plików |
|---|
| ![Skrót Charmy.desktop na pulpicie](.docs/screenshots/M3-24-desktop-shortcut.png) |

Skrót na pulpicie (M3-06): `scripts/install-desktop.sh` instaluje ikonę i wpis menu oraz skrót `Charmy.desktop` (`chmod 0755`, `gio metadata::trusted`) w katalogu `xdg-user-dir DESKTOP` (u użytkownika `~/Pulpit/Charmy.desktop`, tu podgląd z izolowanego `/tmp/charmy-doc-launcher/`); `Exec` wskazuje `scripts/run.sh`, który działa z dwukliku (`Terminal=false`, log `data/logs/run.log`).

| Autonomia v2 (M2-08) — Ustawienia globalne → Autonomia: aktywny tryb `praca` (różowy), budżety 3/h i 12/dzień, `minGap` 900 s | Panel główny — karta „Autonomia”: badge `tryb: praca`, `czuwa` i 4 decyzje z historii |
|---|---|
| ![Autonomia v2 — tryb skupienia](.docs/screenshots/M2-13-panel-autonomy-v2-focus.png) | ![Autonomia v2 — historia decyzji](.docs/screenshots/M2-14-panel-autonomy-v2-history.png) |

Autonomia v2 (M2-08): prawdziwe zrzuty panelu (`capturePage()`, scenariusz `autonomyv2`, mock LLM, autonomiczne odzywki wyłączone env, izolowane `data/` i `packs/`, `data/logs/autonomy.jsonl` z 4 decyzjami sprzed 130/80/35/8 minut). W Ustawieniach globalnych → Autonomia: przełączniki „Autonomia włączona” (on) / „Wycisz mowę autonomiczną” (off) / „Nie przeszkadzać (DND)” (`15 min`, `30 min`, `60 min`), blok „Tryb skupienia” z przyciskami `wyłączony`, **`praca`** (aktywny, różowy), `nauka`, `relaks` — kliknięcie przełączyło `["off"] → "work"`, pola `Budżet odzywek na godzinę` = 3, `na dzień` = 12, `Minimalny odstęp między odzywkami (s)` = 900, `Próg bezczynności (s)` = 900 i info-box o historii decyzji (`data/logs/autonomy.jsonl`) oraz 7 minutach ciszy po wiadomości. W panelu karta „Autonomia” pokazuje badge `tryb: praca` i `czuwa` oraz historię: `milczy late_night mock: staying quiet 19:24`, `odezwała się open_loop due loop: exam follow-up 18:57`, `milczy idle mock: staying quiet 18:12`, `odezwała się startup mock: feels like a good moment 17:22` (`snapshotFocusMode: "work"`, `snapshotHistoryLen: 4`); silniki: `Mózg (LLM) Mock · mock-1 — Mock provider gotowy`, `Głos (TTS) wyłączone (CHARMY_TTS_DISABLE=1)`, `Słuch (ASR) faster-whisper dostępny (model: small)`.

| Resonance Terminal (M3-10, M3-11) — hero „Obudź nowy rezonans”, metryki, karty Kana/Shiori i kafel „Nowa postać” | Panel administracyjny (7 zakładek 01–07) → 01 Ogólne |
|---|---|
| ![Resonance Terminal — główny ekran](.docs/screenshots/M3-25-panel-terminal-ww.png) | ![Panel administracyjny — Ogólne](.docs/screenshots/M3-26-panel-admin-settings-ww.png) |

| Panel administracyjny → 07 Paczki: „Twoje paczki (2)”, „+ Nowa postać”, import ZIP | Kreator postaci — Yuki Amamiya, formularz + podgląd karty |
|---|---|
| ![Panel administracyjny — Paczki](.docs/screenshots/M3-27-panel-admin-packs-ww.png) | ![Kreator postaci — Yuki Amamiya](.docs/screenshots/M3-28-creator-postaci-ww.png) |

| Terminal po utworzeniu postaci (`pack.create`): 3 rezonatory — Yuki Amamiya aktywna (`NA PULPICIE`), topbar `Yuki Amamiya`, metryki `REZONATORY 3` |
|---|
| ![Terminal — nowa postać Yuki Amamiya](.docs/screenshots/M3-29-panel-nowa-postac-ww.png) |

Przebudowa UI (M3-10, M3-11): styl Wuthering Waves „Resonance Terminal” (obsydian + akwamaryn + złoto, ścięte narożniki), hero z metrykami, karty Rezonatorów i kafel „Nowa postać”, Panel administracyjny z 7 zakładkami (`01 Ogólne` … `07 Paczki`) oraz Kreator nowej postaci (`CharacterCreatorModal`) z podglądem karty; po zapisie (`pack.create`) nowa postać `Yuki Amamiya` pojawia się w terminalu jako aktywny rezonator.

Więcej (w tym indeks i sposób powstawania zrzutów): [`.docs/screenshots/README.md`](.docs/screenshots/README.md).

## Co działa teraz

- **Panel** (Electron + React): karty postaci z badge'ami (język dymka, LLM, głos, relacja), ustawienia globalne (język dymka, ASR, klawisz PTT, autonomia, klucz OpenCode, silniki, prywatność) i per postać (persona, dymek, głos: silnik Qwen3-TTS/VoxCPM2 + placeholder/klon z klipu, mózg: OpenCode Go (domyślnie) / Ollama + model z listy live lub ręczny, autonomia: poziom/triggery, pamięć: fakty/epizody/wątki/stan relacji z edycją i usuwaniem).
- **Resonance Terminal — UI w stylu Wuthering Waves** — topbar z nawigacją `Terminal / Postacie / Diagnostyka / Ustawienia` + `Panel admina`, hero „Obudź nowy rezonans” z metrykami (aktywny rezonans, liczba rezonatorów, mózg, głos/słuch), pionowe karty „Rezonatorów” (portret z rangami, badge Live2D/VRM, statystyki MÓZG/GŁOS, akcje) i kafelek „Nowa postać”; **Panel administracyjny** z 7 numerowanymi zakładkami: `01 Ogólne`, `02 Mózg i API`, `03 Autonomia`, `04 Silniki`, `05 Prywatność`, `06 Diagnostyka`, `07 Paczki` (lista, eksport/import ZIP, `+ Nowa postać`).
- **Kreator nowej postaci (`pack.create`)** — modal „CONVENE // KREATOR POSTACI” z 5 sekcjami: tożsamość (imię, id, tagline, relacja/kanon/dorosłość), awatar (`Live2D · Haru` lub `VRM 3D · VRoid`), osobowość (6 archetypów + tło/styl mowy/własna persona ≤ 20 000 znaków), głos/mózg/dymek (Qwen3-TTS/VoxCPM2, OpenCode Go/Ollama, język dymka) i powitanie; podgląd karty na żywo, walidacja romansu (`adult=true` + `canon=original`), potwierdzenie nadpisania id i opcja automatycznej aktywacji. Rdzeń generuje kompletną paczkę `packs/companions/<id>/` (`pack.yaml`, `persona.md`, `examples.jsonl`, 6 reakcji × 3 warianty w `events.yaml`), waliduje `load_pack()` i broadcastuje `snapshot`; nowa postać od razu dostaje własną pamięć, głos i miejsce w Terminalu.
- **Przełączanie postaci bez restartu** — zmienia się awatar, persona, głos, pamięć i profil LLM.
- **Overlay** — przezroczyste okno always-on-top z awatarem i dymkiem; typewriter i pasek postępu zsynchronizowane z linią; stany „Słucham…/Myśli…”.
- **Live2D** (sample Haru, `pixi-live2d-display` + Cubism Core): idle, mruganie, oddech, 11 emocji (nadpisywanie parametrów), proceduralne ruchy, lipsync (amplituda + samogłoski z japońskiego tekstu), look-at za kursorem, strefy dotyku (poke/pat/drag zweryfikowane prawdziwym kursorem X11; `pat` wygrywa z trwającym `poke`).
- **VRM 3D** (VRoid AvatarSample_A, `three` + `@pixiv/three-vrm`): ekspresje, viseme, mruganie, proceduralny idle, look-at, strefy dotyku.
- **Głos** — lokalne workery: Qwen3-TTS 0.6B/1.7B (CustomVoice `Ono_Anna` + zero-shot klon z klipu) oraz **VoxCPM2** (2B, 48 kHz, klon zero-shot, `/synthesize_stream` ~40 ms do pierwszego chunk audio); wybór silnika per postać w panelu, automatyczne przełączanie workerów z zwalnianiem VRAM, cache dyskowy powtarzanych linii w `data/tts-cache/`. Zawsze po japońsku. Strumień VoxCPM2 jest wpięty end-to-end (`audio.stream.*` → WebAudio od pierwszego chunku; TTFA 2–50 ms od linii, cache = 1 chunk; ciepły E2E 1,23–1,41 s z OpenCode Go `deepseek-v4.1-flash`). **Refy emocji:** placeholdery `neutral/teasing/angry/soft` generowane przez `tools/voice/emotion_refs.py` (Qwen3-TTS 1.7B `instruct`) i wybierane w Core po `emotion` linii (VoxCPM2 klonuje z refu pasującego do emocji; walidacja 4/4, TTFA 32–34 ms, ASR CER 0,000). **Aizuchi:** 10 gotowych klipów JP per profil (`tools/voice/aizuchi.py`, Qwen3-TTS, 0,43–1,42 s, 10/10 OK) — Core wysyła `aizuchi` na starcie tury, overlay odtwarza je natychmiast poza kolejką odpowiedzi.
- **Mózg** — **domyślnie OpenCode Go** (`deepseek-v4.1-flash`; wymaga klucza; w panelu lista rozwijalna z modelami pobieranymi na żywo z `/v1/models` — 42 modele — z przyciskiem odświeżania i fallbackiem bez klucza). Ollama (`huihui_ai/gemma-4-abliterated:e4b`) jest opcjonalnym providerem / awaryjnym fallbackiem. Wybór modelu per postać; format odpowiedzi: linie JSON `{ja, gloss, emotion, intensity, motion}`. **NFR-01:** dla rodzin deepseek/glm/qwen/mimo/minimax/kimi Core wyłącza ukryte rozumowanie (`thinking: {"type": "disabled"}`), a prompt wymaga krótkiej pierwszej linii — pierwszy dźwięk z VoxCPM2 to 1,23–1,41 s (`deepseek-v4.1-flash`), a `deepseek-v4.1-flash-fast` (na liście w panelu) 0,68–1,00 s.
- **Pamięć** — osobny SQLite per companion: krótkotrwała (historia + sesje), fakty z datami ważności, epizody, otwarte wątki, stan relacji; ekstrakcja po turze; podgląd/edycja/usuwanie/reset w panelu.
- **Diagnostyka i backupy (M3-07/M3-08)** — globalny tab „Diagnostyka”: zdrowie silników (LLM/TTS/ASR), system/Python/uptime, GPU (`nvidia-smi`), rozmiary `data/` (cache TTS, logi, głosy, backupy), pamięć per postać, lista logów; **eksport logów do ZIP z redakcją sekretów** (`oc_…`/`sk-…`/Bearer/`opencodeApiKey` → `[REDACTED]`, manifest z licznikami) oraz **backup/import pamięci wszystkich postaci** (`data/backups/memory-*.json`, dwustopniowe potwierdzenie importu).
- **Paczki companionów (M3-01)** — globalny tab „Paczki”: lista paczek (karty z badge silnika, „prywatny głos”, relacji, języka, rozmiaru persony i liczby przykładów), **eksport do ZIP** w `data/exports/packs/` (`manifest.json` z SHA-256 plików, tylko `pack.yaml`/persona/examples/events) i **import ZIP** z podglądem (ostrzeżenia o istniejącym id, relacji romance, nieznanym awatarze), potwierdzeniem nadpisania i atomową instalacją. **Blokada prywatnych głosów:** eksport usuwa `voice.ref_audio`/`ref_text` i oznacza to w manifeście; import odrzuca paczki z refami głosu lub plikami audio; ustawienia per postać i pamięć nie są częścią paczki.
- **Edytor persony (M3-02)** — Ustawienia postaci → **Persona**: nazwa/tagline, pełna character bible z licznikiem limitu (20 000 znaków), edytor przykładów few-shot (20 przykładów, linie `ja`/`gloss`/`emotion`/`intensity`/`motion`), **Podgląd promptu** (offline, pełny prompt systemowy + statystyki), **Testuj prompt (LLM)** (przez skonfigurowany mózg postaci, bez zapisu w pamięci/historii) i **Zapisz personę** (walidacja limitów, backup w `data/backups/packs/`, atomowy zapis do paczki z walidacją i rollbackiem).
- **Inspektor mapowań awatara (M3-03)** — Ustawienia postaci → **Awatar**: podgląd na żywo Live2D/VRM w panelu (ta sama klasa sceny co overlay), przyciski 11 emocji + suwak intensywności + 8 ruchów + Reset, odczyt aktywnych wartości docelowych, tabele mapowań (emocje → parametry Cubism lub wagi ekspresji VRM, ruchy, lip sync, look-at, strefy dotyku), lista realnych parametrów modelu (live) oraz pliki modelu. Wszystkie mapowania pochodzą z jednego pliku `avatar-mappings.json`, którego używają renderer, panel i Core (WS `avatar.models`).
- **Kreator głosu (M3-04)** — Ustawienia postaci → **Głos** → „Kreator głosu (M3-04)”: 4 kroki w panelu — (1) wybór klipu (WAV/MP3/M4A/FLAC/OGG/WEBM, ≤ 15 MB, język ASR) z normalizacją ffmpeg (przycięcie ciszy −45 dB, −18 LUFS, 24 kHz mono) i metrykami/ostrzeżeniami, (2) edytowalny auto-transkrypt ASR, (3) test syntezy trybem clone z odsłuchem (Qwen3-TTS lub VoxCPM2), (4) zapis profilu `data/voices/<id>/{ref_audio.wav, ref_text.txt, profile.json}` z backupem przy nadpisaniu i natychmiastowym ustawieniem trybu klonowania dla postaci. WS `voice.prepare`/`voice.test`/`voice.save` (CONTRACT §5.9); testy: 9 w `test_voice_wizard.py`; na żywo (prawdziwy Qwen3-TTS, klip 8,3 s): ASR `ja` 48 znaków, synteza `OK · 11049 ms · 1,92 s audio`, profil `kana-voice` zapisany.
- **Stany postaci (M2-04)** — pamięć relacji (sympatia, zaufanie, irytacja, energia, nastrój) wyznacza 7 nastrojów (`irritated`/`tired`/`down`/`distant`/`warm`/`cheerful`/`calm`), które wpływają na odpowiedź dwutorowo: prompt dostaje ton, limit długości, preferowane/unikane emocje, emocję dla neutralnych linii, skalę intensywności i podpowiedź ruchu, a deterministyczna warstwa w Core gwarantuje limit linii (`min(llm_max_lines, mood.maxLines)`), skalę intensywności (0.05–1.0) i podmianę `neutral` na emocję nastroju (także w autonomii). W panelu zakładka **Pamięć** pokazuje kartę nastroju (etykieta, limit linii, ton, wyraz twarzy, ruch), a podgląd promptu w Personie — sekcję `Current mood:`; `memory.snapshot.mood` udostępnia nastrój klientom. Testy: 27 w `test_character_state.py` (w tym grid stabilności 11^5 kombinacji i 3 E2E WS); na żywo (mock LLM, stan Kany „zirytowana”): karta `limit 2 linie · intensywność ×1.10` i prompt `Current mood: irritated (zirytowana)… never exceed 2`.
- **Pamięć v2 (M2-07)** — fakty i epizody mają wagi (wzmacniane przy odczycie +0.05) i wygasają po półokresie 45/21 dni; sprzeczności zamykają stary fakt z historią (`zastąpiony przez #N`, łańcuch `Kraków → Warszawa` w panelu); **konsolidacja** (nocna o 03:00 lub przycisk „Skonsoliduj teraz”) wygasza słabe wpisy, scala podobne epizody i wątki, wygasza zaległe wątki (> 21 dni) i zapisuje raport do `data/logs/consolidation.jsonl`; otwarte wątki w autonomii obejmują terminy do 2 dni z cooldownem 20 h (bez nagabywania). Migracja SQLite v1 → v2 automatyczna; 13 nowych testów (w tym trafność 12/12 faktów i 5/5 epizodów); zrzuty M2-10…M2-12.
- **Autonomia v2 (M2-08)** — dyrektor widzi historię ostatnich decyzji z `data/logs/autonomy.jsonl` (restart-safe; w prompcie jako `RECENT AUTONOMY DECISIONS`, w panelu jako lista z godziną), tryby skupienia **praca** (tylko zaległe wątki i powrót), **nauka** (+ późna noc) i **relaks** (+15% szansy na `idle`, cieplejszy ton) z instrukcją `FOCUS:` w prompcie, minimalny odstęp 15 minut między odzywkami (`minGapS`) oraz brak `idle` w ciągu 7 minut po Twojej wiadomości. 5 nowych testów; na żywo: przełączenie `off → work`, badge `tryb: praca` i 4 decyzje z historii; zrzuty M2-13/M2-14.
- **Integracja z pulpitem i paczki (M3-06)** — `scripts/install-desktop.sh` (wpis w menu XDG, ikona, `--autostart`/`--no-autostart`, `--uninstall`, `--status`), przełącznik **Autostart przy logowaniu (XDG)** w Ustawieniach globalnych → Ogólne (IPC Electrona `autostart:get`/`autostart:set`) oraz paczki electron-builder: `scripts/package.sh` buduje `release/Charmy-0.1.0-x86_64.AppImage` (139 MiB) i `Charmy-0.1.0-amd64.deb` (115 MiB) z runtime w `resources/root` (usługi bez gigantycznych `.venv`, paczki, narzędzia, skrypty) i seedem placeholderowego głosu. Spakowana aplikacja trzyma runtime i dane w `~/.local/share/charmy/{runtime,data}`, a przy pierwszym starcie `uv` tworzy środowisko rdzenia z `--extra asr` (zweryfikowane na świeżym AppImage: `Core online`, ASR `faster-whisper` gotowe, Live2D załadowany). `scripts/install-envs.sh` instaluje środowiska (`--tts`, `--voxcpm`, `--desktop`, `--all`, `--print-plan`).
- **PTT/ASR** — `faster-whisper` (CPU int8, model `small`) + nagrywanie WAV w overlayu; przetestowane na próbce japońskiej (1,9 s). Prawdziwy mikrofon i hold-to-talk czekają na test ręczny.
- **Autonomia** — silnik w core (triggery, cooldowny, budżety, DND, dyrektor LLM) + kontekst z Electrona (`context.update` co 15 s: bezczynność, aktywna aplikacja); przebieg na żywo z OpenCode Go `deepseek-v4.1-flash` potwierdził triggery `return` (dymek + wpis w panelu), `startup` (`speak=true`), `active_app` i `idle` (poprawne decyzje `speak=false`, 0 `parse_error` po podniesieniu limitu tokenów dyrektora do 900).
- **Ewaluacja persony** — `tools/evals/persona_eval.py` + **50 scenariuszy** (25 kana + 25 shiori, 62 tury, 24 kategorie), metryki protokołu/persony, sędzia LLM **strict-v2** (kotwice 1–5 + `anti_patterns`, 14 fixture'ów, `--judge-calibrate`, kalibracja PASS: good 4,20 / bad 1,00–2,00), raporty Markdown w `data/evals/`. **Pełny przebieg 50 scenariuszy (`report_20261228-181643.md`, 224/250 wywołań, 0 błędów):** `deepseek-v4.1-flash` — 100% JSON/strict/JA/gloss, 0 assistant-speak, char **4,12** / nat **4,18**; `deepseek-v4.1-flash-fast` — char **4,08** / nat **4,06**; sędzia `boundary_ok` 50/50. **Po M2-02 (20 przykładów + reguła otwarć, `report_20261228-184653.md`):** char 4,16 / nat 4,16, repeat flags 6 → 3, boundary heuristic 0/12, few-shot copy 2 (dwa nowe przykłady do przeredagowania). Szczegóły: `tools/evals/README.md`, `.docs/RESEARCH.md` §8.13, §8.16 i §8.17.

### Znane ograniczenia (stan po Sesji 7)

- **Testy ręczne użytkownika:** PTT z fizycznym mikrofonem (HyperX QuadCast — treść mowy), tray/DND i toolbar pod prawdziwym kursorem.
- **Klip referencyjny głosu:** placeholdery (Ono_Anna) — docelowy klon zero-shot, odsłuch Qwen3-TTS vs VoxCPM2, refy emocji i aizuchi z klipu użytkownika/seiyuu są do zrobienia.
- **Zimny start TTS:** pierwsza synteza po starcie procesu workera trwa ~12 s (Qwen 0.6B) / 15–20 s (VoxCPM2, ~6,9 GB VRAM; przy równoległych procesach na 16 GB może zabraknąć VRAM na bardzo długie linie — bake-off 7/8, `08_long` OOM). Ciepły streaming: TTFA 2–50 ms, pierwszy dźwięk 1,23–1,41 s z `deepseek-v4.1-flash`.
- **Gateway OpenCode Go:** zmienny ogon latencji (pojedyncze wywołania 80+ s); domyślny model to `deepseek-v4.1-flash` z wyłączonym myśleniem (`thinking: disabled`), `deepseek-v4.1-flash-fast` jako szybsza opcja.
- **M2 w toku:** character bible + 20+ przykładów (M2-01/02 — m.in. powtarzane otwieracze Kany i pojedyncze kopiowanie przykładów), stany postaci w tonie/długości (M2-04), pamięć v2 (M2-07), autonomia v2 (M2-08), docelowy awatar Kany (M2-10; obecnie sample Haru / VRoid AvatarSample_A, VRM 0.x renderowany jako unlit).
- **M3 w toku:** edytor persony (M3-02), inspektor mapowań awatara (M3-03), kreator głosu (M3-04), pakowanie AppImage/deb/autostart (M3-06). Paczki nie przenoszą plików awatarów ani głosów (tylko nazwy lokalnych modeli i placeholder głosu).
- **Autonomia:** triggery `return`, `startup`, `active_app`, `idle` potwierdzone na żywo z OpenCode Go (0 `parse_error`); `late_night`, `open_loop` i `music` — tylko testy jednostkowe / niepodpięte w pętli.

## Szybki start (CLI — szczegóły deweloperskie)

```bash
# 1. Rdzeń (Python 3.12 przez uv) + ASR
uv sync --project services/core --extra asr
# opcjonalnie drugi silnik głosu (VoxCPM2, ~6 GB env + model HF)
uv sync --project services/tts-voxcpm

# 2. Aplikacja desktop (Electron sam wystartuje rdzeń i worker TTS)
cd apps/desktop && npm install && npm run build
cd ../.. && ./scripts/run.sh
# albo bezpośrednio z Electrona: cd apps/desktop && npm run start:fast
# inne skrypty: ./scripts/dev.sh (HMR), ./scripts/check.sh (testy), ./scripts/install-desktop.sh (dwuklik/autostart), ./scripts/shoot.sh (zrzuty)
```

Wymagania: Linux X11 (Cinnamon), **klucz OpenCode Go** (domyślny mózg postaci; Ollama opcjonalnie jako fallback/lokalny provider), GPU NVIDIA ~16 GB VRAM dla lokalnego TTS (VoxCPM2 ~7 GB). Pełna instrukcja, testy i rozwiązywanie problemów: [`.docs/SETUP.md`](.docs/SETUP.md).

## Dokumentacja

Cała dokumentacja żyje w [`.docs/`](.docs/README.md):

| Dokument | Co zawiera |
|---|---|
| [`.docs/PROJECT.md`](.docs/PROJECT.md) | Pełny opis projektu: wymagania, architektura, formaty, pamięć, głos, LLM, awatary, autonomia, UI, prywatność |
| [`.docs/PLAN.md`](.docs/PLAN.md) | Roadmapa M0–M3, status, bramki demo, kryteria ukończenia |
| [`.docs/TEST_PLAN.md`](.docs/TEST_PLAN.md) | Plan testów M1: automatyzacja, scenariusze manualne, kryteria wyjścia, raport |
| [`.docs/CHECKLIST.md`](.docs/CHECKLIST.md) | Szczegółowa, żywa checklista implementacji (156 zadań z ID i statusami) |
| [`.docs/PROGRESS.md`](.docs/PROGRESS.md) | Dziennik postępu: co zrobione, pomiary, problemy, następne kroki |
| [`.docs/RESEARCH.md`](.docs/RESEARCH.md) | Research i wyniki weryfikacji: modele TTS/LLM/ASR, awatary, źródła, licencje |
| [`.docs/DECISIONS.md`](.docs/DECISIONS.md) | Log decyzji architektonicznych (ADR-001…ADR-044) |
| [`.docs/CONTRACT.md`](.docs/CONTRACT.md) | Kontrakt integracyjny Core ↔ Desktop ↔ TTS worker ↔ paczki (v0.14, `pack.create` + UI M3-11) |
| [`.docs/SETUP.md`](.docs/SETUP.md) | Co przygotować, jak uruchomić, testować i rozwiązywać problemy |
| [`.docs/FAQ.md`](.docs/FAQ.md) | FAQ użytkownika: uruchomienie, klucze, głos, PTT, pamięć/backupy, autonomia, diagnostyka, prywatność |
| [`CHANGELOG.md`](CHANGELOG.md) | Historia zmian (wersja 0.1.0, kamienie M0–M3, Dodane/Zmienione/Naprawione/Bezpieczeństwo) |
| [`.docs/screenshots/`](.docs/screenshots/README.md) | Indeks i galeria zrzutów ekranu (66 plików, osadzone obrazy) |
| [`tools/evals/`](tools/evals/README.md) | Harness ewaluacji persony, scenariusze, metryki, wyniki i rekomendacje |

## Stack

- **Desktop:** Electron 45 + TypeScript + React 19 + Vite 8; `pixi-live2d-display` (Cubism 4) i `three` 0.188 + `@pixiv/three-vrm` 3.7; WebAudio; `uiohook-napi` (PTT).
- **Rdzeń:** Python 3.12 (`uv`), FastAPI + WebSocket; SQLite (FTS5) per companion; klienci OpenCode Go (domyślny) / Ollama (opcjonalny fallback); autonomiczny silnik zachowań.
- **Głos:** `services/tts-qwen` — Qwen3-TTS 12Hz 0.6B/1.7B (CustomVoice + Base zero-shot clone); `services/tts-voxcpm` — VoxCPM2 2B (klon + streaming 48 kHz); `tools/voice` — prep_ref i bakeoff; cache TTS w `data/tts-cache/`.
- **Ewaluacja:** `tools/evals/persona_eval.py` + 50 scenariuszy (`scenarios.jsonl`), sędzia strict-v2 + 14 fixture'ów kalibracyjnych; raporty w `data/evals/` (poza repo).
- **ASR:** `faster-whisper` (CPU int8, `small`).
- **Paczki:** `packs/companions/kana` (Arima Kana, Live2D, prywatna, przyjacielska) i `packs/companions/shiori` (oryginalna dorosła Kurose Shiori, VRM 3D).
- **Dokumentacja wizualna:** subagent `.opencode/agents/docs-screenshots.md` (każda nowa rzecz → zrzut + galeria w README/indeksie).

## Zasady

- **Prywatność:** dźwięk, klipy głosu i pamięć zostają na dysku. Do chmury trafia wyłącznie tekst promptu w trybie OpenCode.
- **Klon głosu:** wyłącznie zero-shot, bez fine-tuningu; klon prawdziwej seiyuu tylko prywatnie, nigdy w publicznym streamie ani w paczce.
- **Kanon:** postacie z canonu (np. Kana) są przyjacielskie/mentorskie; romans wyłącznie dla dorosłych, oryginalnych postaci.
- **Licencje sample:** modele Live2D/VRM i Cubism Core mają własne licencje (użytek prywatny; szczegóły w `RESEARCH.md`).

## Licencja

Jeszcze nieustalona (domyślnie: wszystkie prawa zastrzeżone). Decyzja należy do właściciela repozytorium.
