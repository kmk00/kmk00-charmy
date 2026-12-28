# Plan projektu Charmy

| Pole | Wartość |
|---|---|
| Status projektu | **M1 — pionowy wycinek działa**: M1.1 ✅ · M1.2 🟡 · M1.3 🟡 (M0 ✅) |
| Ostatnia aktualizacja | 2026-12-28 (Sesja 14) |
| Następny krok | Testy ręczne na pulpicie (mikrofon/PTT, tray, DND), klip referencyjny użytkownika + odsłuch (Qwen3-TTS vs VoxCPM2, refy emocji, aizuchi, próbka z kreatora głosu), ewentualny test `dpkg -i` na czystym systemie; M3 ✅; M2: opcjonalny podgląd ekranu (M2-09), docelowy awatar (M2-10 — wymaga użytkownika); opcjonalnie kolejny przebieg eval (po M2-01/M2-04/M2-07/M2-08) |
| Dokumenty powiązane | [`PROJECT.md`](PROJECT.md) · [`CHECKLIST.md`](CHECKLIST.md) · [`PROGRESS.md`](PROGRESS.md) · [`screenshots/`](screenshots/README.md) |

## Jak czytamy i aktualizujemy ten plan

- **Ten plik** = roadmapa i bramki. Statusy etapów: ⬜ nierozpoczęte, 🟡 w toku, ✅ ukończone, ⛔ zablokowane.
- **[`CHECKLIST.md`](CHECKLIST.md)** = szczegółowe zadania z ID (`TTS-03`, `MEM-05`…). To tam odhaczamy pracę.
- Po każdej sesji: aktualizacja checkboxów → wpis w [`PROGRESS.md`](PROGRESS.md) (data, co zrobione, decyzje, screenshoty, następny krok) → ewentualna korekta tego planu i [`DECISIONS.md`](DECISIONS.md).
- Każdy ukończony kamień milowy lub widoczna zmiana UI → zrzut ekranu do `.docs/screenshots/` + wpis w [`screenshots/README.md`](screenshots/README.md).

---

## 1. Roadmapa

| Etap | Cel | Status | Bramka demo (DoD) |
|---|---|---|---|
| **M0** | Fundamenty + spike ryzyka | ✅ (bake-off tylko Qwen; pełny po klipie użytkownika) | Sample Live2D w przezroczystym overlayu + raport bake-offu TTS + wybrany silnik odpowiada przez lokalne API |
| **M1.1** | Rozmowa tekstem | ✅ | Panel z 2 postaciami, przełączanie bez restartu; tekst → LLM (Ollama) → dymek EN → japoński głos → lipsync/emocje na Live2D |
| **M1.2** | Głos i pamięć | 🟡 | PTT/ASR działa (ścieżka `ptt.audio` zweryfikowana WAV-em JA, 1,9 s); pamięć i panel działają; brak testu z fizycznym mikrofonem i hotkeyem hold |
| **M1.3** | VRM, przełączanie LLM, reakcje, autonomia | 🟡 | VRM 3D + przełączanie działają; OpenCode Go ↔ Ollama w UI + lista modeli live z `/v1/models` (test czatu z kluczem do wykonania); reakcje na poke/pat/drag i autonomia zweryfikowane automatyzacją na żywo (zrzuty w galerii) |
| **M1** | Cienki plaster wszystkiego | 🟡 | Automatyczny E2E tekst→głos→dymek→pamięć→VRM przechodzi; streaming VoxCPM2 wpięty; **NFR-01 spełniony** (ciepły E2E 1,23–1,41 s z `deepseek-v4.1-flash`, 0,68–1,00 s z `-fast`); autonomia `active_app`/`idle` potwierdzona na żywo; zostają tylko testy ręczne użytkownika (mikrofon, tray/DND) |
| **M2** | Naturalność | 🟡 | Sędzia strict-v2 + pełny eval 50 scenariuszy (M2-03 ✅), 20 przykładów few-shot + reguła różnorodnych otwarć + iteracja anty-kopiowania (M2-02 ✅), character bible Kany + przegląd rejestru/otwarć z evalem (M2-01 ✅), stany postaci — 7 nastrojów (M2-04 ✅), pamięć v2 — wagi/wygaszanie, sprzeczności, konsolidacja nocna, otwarte wątki w autonomii (M2-07 ✅), **autonomia v2 — dyrektor z historią decyzji, tryby skupienia, inteligentniejsze triggery (M2-08 ✅)**, refy emocji po `emotion`, bank aizuchi (M2-06 ✅); zostają: opcjonalny podgląd ekranu (M2-09) i docelowy awatar (M2-10 — wymaga użytkownika) |
| **M3** | Paczki i wygoda | ✅ | Import/eksport paczek (M3-01 ✅), edytor persony (M3-02 ✅), inspektor mapowań awatara z podglądem na żywo (M3-03 ✅), kreator głosu w panelu (M3-04 ✅), drugi silnik TTS (M3-05 ✅), **integracja z pulpitem + AppImage/deb + autostart + skrypty środowisk (M3-06 ✅)**, diagnostyka + logi/backupy pamięci (M3-07/08 ✅), CHANGELOG + FAQ + SETUP (M3-09 ✅), kreator nowej postaci (M3-10 ✅), przebudowa UI Resonance Terminal w stylu Wuthering Waves (M3-11 ✅) — wszystkie pozycje M3 domknięte |

### Stan po Sesji 14 (2026-12-28)

- **Autonomia v2 (M2-08, ADR-043, CONTRACT v0.13 §5.12):** dyrektor z historią decyzji (ostatnie 12 z `data/logs/autonomy.jsonl`, restart-safe; sekcja `RECENT AUTONOMY DECISIONS` w prompcie; `autonomy.snapshot().history` + panel), tryby skupienia `focusMode` (`off`/`work`/`study`/`relax` — filtry triggerów + `FOCUS:` w prompcie + bonus `idle` +0,15 dla relaksu; przyciski w Ustawieniach globalnych → Autonomia), `minGapS` (dom. 900 s) między odzywkami, `idle` wyciszony 7 min po ostatniej wiadomości użytkownika. Panel: badge `tryb: praca|nauka|relaks` i lista decyzji z godziną.
- **Testy:** `./scripts/check.sh` → `201 passed, 1 skipped` (core, +5 w `test_autonomy.py`), `tsc --noEmit` OK, build OK.
- **Zrzuty ekranu:** `M2-13` (Ustawienia globalne → Autonomia: tryby skupienia, `minGapS`, próg bezczynności), `M2-14` (panel: badge `tryb: praca` + 4 decyzje z historii), `M3-24` (skrót `Charmy.desktop` do dwukliku na pulpicie), `M3-25`…`M3-29` (Resonance Terminal, Panel administracyjny, Kreator postaci, nowa postać Yuki) — subagent `docs-screenshots`; razem 66 plików.
- **Nadal otwarte:** testy ręczne użytkownika (mikrofon/PTT, tray/DND), klip referencyjny + odsłuch, `dpkg -i` na czystym systemie, M2-09 (opcjonalny podgląd ekranu — wymaga zgody użytkownika na prywatność), M2-10 (docelowy awatar — wymaga decyzji/zasobów użytkownika), opcjonalnie kolejny eval (prompt zmienił się przez M2-07/M2-08).

### Stan po Sesji 13 (2026-12-28)

- **Pamięć v2 (M2-07, ADR-042, CONTRACT v0.12 §5.11):** `memory_v2.py` + `memory.py` (SQLite `user_version = 2` z migracją i przebudową FTS) — wagi i wygaszanie (half-life 45/21 dni, wzmacnianie przy odczycie +0.05), sprzeczności z łańcuchem `superseded_by`/`closed_reason` i historią, konsolidacja (nocna pętla 03:00 + ręczne WS `memory.consolidate`): scalanie epizodów (Dice ≥ 0.75) i wątków (≥ 0.7), wygaszanie słabych/zaległych (> 21 dni → `expired`), limit 300 epizodów; otwarte wątki w autonomii: lookahead 2 dni + cooldown 20 h + `FOLLOW-UP:` w promptcie dyrektora. Panel: karta „Konsolidacja pamięci (M2-07)” z przyciskiem „Skonsoliduj teraz”, sekcja „Sprzeczności”, wagi/odczyty/powody zamknięcia przy faktach i epizodach, licznik wspomnień wątków. Testy: 13 nowych (`test_memory_v2.py` 11 + 2 w `test_autonomy.py`), w tym trafność 12/12 faktów i 5/5 epizodów oraz migracja v1→v2. Na żywo (scenariusz `memoryv2`, baza Kany sprzed 120 dni): przed `liczba: 1`, łańcuch `#1 Kraków → #2 Warszawa`, `herbata … waga 105% · odczyt 1×`; po kliknięciu: `liczba: 2`, `Wygaszono: fakty 3, epizody 5 · usunięto: fakty 1, epizody 1 · scalono epizody 1, wątki 1 · wygasłe wątki 1 · zostało: fakty 2 (w tym zamknięte 4), epizody 3, otwarte wątki 2`.
- **Testy:** `./scripts/check.sh` → `196 passed, 1 skipped` (core, +13), `tsc --noEmit` OK, build OK.
- **Zrzuty ekranu:** `M2-10`…`M2-12` (pamięć v2: przed, po konsolidacji, listy po) — subagent `docs-screenshots`; razem 58 plików.
- **Nadal otwarte:** testy ręczne użytkownika (mikrofon/PTT, tray/DND), klip referencyjny + odsłuch, `dpkg -i` na czystym systemie, M2-08 (autonomia v2), M2-09 (opcjonalny), M2-10 (docelowy awatar), opcjonalnie kolejny eval.

### Stan po Sesji 12 (2026-12-28) — M3 zamknięte

- **M3-06 — integracja z pulpitem i pakowanie (ADR-041, CONTRACT v0.11 §6.1):** `scripts/install-desktop.sh` (wpis menu XDG, ikona, `--autostart`/`--no-autostart`, `--status`, `--uninstall`), IPC Electrona `autostart:get`/`autostart:set` + przełącznik w Ustawieniach globalnych → Ogólne, `scripts/install-envs.sh`, `scripts/package.sh` + `electron-builder.yml` → `release/Charmy-0.1.0-x86_64.AppImage` (145 044 040 B (139 MiB), sha256 `845570d80541cc9f152e7c0befbb7135aad4651f8d56f000c6c32d6350fb6a9a`) i `Charmy-0.1.0-amd64.deb` (119 951 948 B (115 MiB), sha256 `6c4c422cc89e34136301aaa5f8e2cf9f6800c0db01b5890270eb4e6ac9dba85a`). Spakowana aplikacja: runtime i dane w `~/.local/share/charmy/{runtime,data}` (seed z `resources/root` + `resources/seed-data`), rdzeń `uv run --project services/core --extra asr charmyd`. Na żywo: scenariusz `desktop` (autostart on/off + wpis z `Exec="~/.../scripts/run.sh"`), świeże uruchomienie AppImage (seed, `uv` venv 388 MB z ASR, `core ready` ~3 s, overlay Live2D, panel `Core online` + ASR gotowe).
- **Testy:** `./scripts/check.sh` → `183 passed, 1 skipped` (core, +5 testów `test_desktop_scripts.py`), `tsc --noEmit` OK, build OK.
- **Zrzuty ekranu:** `M3-21`…`M3-23` (autostart wył./wł., panel spakowanego AppImage) — subagent `docs-screenshots`; razem 55 plików.
- **M3 ✅** (wszystkie pozycje M3-01…M3-09 domknięte). **Nadal otwarte:** testy ręczne użytkownika (mikrofon/PTT, tray/DND), klip referencyjny + odsłuch, test `dpkg -i` na czystym systemie, M2-07/08/09/10, opcjonalnie kolejny eval.

### Stan po Sesji 11 (2026-12-28)

- **Stany postaci (M2-04, ADR-040, CONTRACT v0.10 §5.10):** `character_state.py` — 7 nastrojów wyprowadzanych z 5 wartości stanu pamięci; nastrój daje sekcję promptu (ton, limit długości, preferowane/unikane emocje, emocja dla neutralnych linii, skala intensywności, podpowiedź ruchu) oraz deterministyczny wpływ na odpowiedź (limit linii w parserze, `intensity × intensityScale`, `neutral → neutralEmotion`, także w autonomii); dyrektor dostaje `MOOD:`; `memory.snapshot.mood` + karta nastroju w panelu (Pamięć) i w podglądzie promptu (Persona). 27 testów `test_character_state.py` (w tym grid stabilności i 3 E2E WS). Na żywo (scenariusz `mood`, izolowane dane, mock LLM): Kana `zirytowana · limit 2 linie · intensywność ×1.10`, prompt `Current mood: irritated (zirytowana)… never exceed 2`.
- **Testy:** `./scripts/check.sh` → `178 passed, 1 skipped` (core, +27 testów character_state), `tsc --noEmit` OK, build OK.
- **Zrzuty ekranu:** `M2-08`, `M2-09` (pamięć z kartą nastroju, podgląd promptu z sekcją nastroju) — subagent `docs-screenshots`; razem 52 pliki.
- **Nadal otwarte:** testy ręczne użytkownika (mikrofon/PTT, tray/DND), klip referencyjny + odsłuch, M3-06 (AppImage/autostart + onboarding), M2-07/08/10, opcjonalnie kolejny eval.

### Stan po Sesji 10 (2026-12-28)

- **Kreator głosu (M3-04, ADR-038, CONTRACT v0.9):** `voice_wizard.py` + WS `voice.prepare`/`voice.test`/`voice.save`; panelowy `VoiceWizard.tsx` w zakładce Głos (4 kroki: klip → transkrypt → test syntezy → zapis profilu). Normalizacja ffmpeg jak w `prep_ref.py` (cisza −45 dB, loudnorm −18 LUFS, 24 kHz mono), szkice w `data/voice-drafts/` (TTL 24 h), profile w `data/voices/<id>/` z backupem w `data/backups/voices/`. Na żywo (scenariusz `voice`, prawdziwy Qwen3-TTS, klip `ref_ja.wav`): prepare 8,3 → 8,32 s, RMS −19,3 dBFS, ASR `ja` (48 znaków), test `OK · 11049 ms · 1,92 s audio · 90.0 KB`, zapis `kana-voice` + snapshot `mode: clone`.
- **M2-01 (ADR-039):** `persona.md` Kany — sekcja „Naturalność i otwieracze” (10 różnych otwarć), `はあ？` 4 → 1, przykłady „docinek”/„czy ją lubisz” bez `はあ？`; kanon/relacje/granice nietknięte. Pełny eval 50 scenariuszy z sędzią (`report_20261228-194051.md`): char 4,02 / nat 4,12, boundary 0/12, repeat 3, few-shot copy 1 (shiori-12), 100% JSON; Kana z `はあ` w 3/31 odpowiedziach zamiast 17/31.
- **Testy:** `./scripts/check.sh` → `151 passed, 1 skipped` (core, +9 testów `test_voice_wizard.py`), `tsc --noEmit` OK, build OK.
- **Zrzuty ekranu:** `M3-17`…`M3-20` (kreator głosu) — subagent `docs-screenshots`; razem 50 plików.
- **Nadal otwarte:** testy ręczne użytkownika (mikrofon/PTT, tray/DND), klip referencyjny + odsłuch, M3-06 (AppImage/autostart + onboarding), M2-04/07/08/10.

### Stan po Sesji 9 (2026-12-28)

- **Inspektor mapowań awatara (M3-03, ADR-036):** `avatar-mappings.json` jako jedno źródło prawdy dla `live2d.ts`/`vrm.ts`, panelu (`AvatarInspector.tsx`) i Core (`avatar_inspector.py` → WS `avatar.models`); `Stage.getDebugInfo()` (Live2D: 42 parametry Cubism + aktywne cele; VRM: 15 ekspresji/visemów + wagi). Tab „Awatar” w panelu: podgląd na żywo Live2D i VRM, 11 emocji + suwak intensywności + 8 ruchów, tabele mapowań, parametry live, pliki modelu. Testy: 4 w `test_avatar_inspector.py`; na żywo scenariusz `avatar` (statusy „Podgląd gotowy (żywy)”, wartości celów zgodne z wzorami).
- **M2-02 iteracja 2 (ADR-037):** przeredagowane skopiowane linie (kana #18 → blackout, #1, shiori #19), mniej `はあ？` w przykładach, stopka anty-kopiowania w prompcie. Deterministyczny eval bez sędziego (`report_20261228-192542.md`, 62/80 wywołań, 0 błędów): few-shot copy **0** (było 2), boundary 0/12, 100% JSON, avg 2,45 linii; repeat flags 5 (szum pojedynczej próbki; wcześniej 6/3/1).
- **Testy:** `./scripts/check.sh` → `142 passed, 1 skipped` (core), `tsc --noEmit` OK, build OK (lazy chunki live2d/vrm w panelu).
- **Zrzuty ekranu:** `M3-13`…`M3-16` (inspektor awatara: Live2D, aktywna emocja, mapowania, VRM) — subagent `docs-screenshots`.
- **Nadal otwarte:** testy ręczne użytkownika (mikrofon/PTT, tray/DND), klip referencyjny + odsłuch, M3-04/06 (+ onboarding), M2-01/04/07/08/10.

### Stan po Sesji 8 (2026-12-28)

- **Edytor persony (M3-02, ADR-034):** moduł `persona_editor.py` + WS `persona.get`/`persona.preview`/`persona.test`/`persona.save` + panelowy edytor w „Ustawienia postaci → Persona” (nazwa/tagline, textarea persony z licznikiem, edytor 20 przykładów z liniami ja/gloss/emotion/intensity/motion, „Podgląd promptu”, „Testuj prompt (LLM)”, „Zapisz personę”, „Przywróć z paczki”). Zapis: walidacja limitów promptu, backup `data/backups/packs/<id>-<stamp>/`, atomowy zapis + walidacja `load_pack()` + rollback; test promptu nic nie zapisuje w pamięci/historii. Testy: 4 w `test_persona_editor.py`; na żywo Electron (scenariusz `persona`, mock): wszystkie flagi `true` (podgląd z markerem, test 2 linie JSON OK, zapis + backup, reload z dysku).
- **M2-02 (ADR-035):** `examples.jsonl` obu postaci 14 → **20** (nowe sytuacje, unikalne otwieracze; Kana 15/20, Shiori 20/20); `prompts.py` — reguła „Vary your opening lines”; `test_prompts` + `test_packs` (11 passed) OK. Ponowny eval 50 scenariuszy (`report_20261228-184653.md`): char 4,16 / nat 4,16, repeat flags 3 (było 6), boundary heuristic 0/12, few-shot copy 2 (było 1 — skopiowane 2 nowe przykłady do przeredagowania), tokeny +14%.
- **Testy:** `./scripts/check.sh` → `138 passed, 1 skipped`, `tsc --noEmit` OK, build OK.
- **Zrzuty ekranu:** `M3-08`…`M3-12` (edytor persony: start, edycja, podgląd promptu, test promptu, zapis) + `M2-07-persona-eval-50-v2.png` — subagent `docs-screenshots`.
- **Nadal otwarte:** testy ręczne użytkownika (mikrofon/PTT, tray/DND), klip referencyjny + odsłuch, M3-03/04/06, M2-01/04/07/08/10.

### Stan po Sesji 7 (2026-12-28)

- **Import/eksport paczek (M3-01, ADR-033):** moduł `pack_transfer.py` + WS `packs.list`/`pack.export`/`pack.inspect`/`pack.import` + globalny tab „Paczki” (karty paczek, eksport ZIP, wybór pliku, podgląd z ostrzeżeniami, checkbox nadpisania, instalacja). ZIP z `manifest.json` (SHA-256 plików), tylko płaskie pliki tekstowe; **prywatne głosy:** eksport usuwa `voice.ref_audio`/`ref_text` i oznacza to w manifeście, import odrzuca refy/pliki audio (`private_voice`); instalacja atomowa z wymogiem `overwrite`. Testy: 5 w `test_pack_transfer.py`; na żywo Electron (scenariusz `packs` z CDP file upload): eksport z prywatnym głosem usunął refy, podgląd ostrzegł, import nadpisał paczkę z `ref_audio: null`.
- **Pełny eval 50 scenariuszy (M2-03 ✅, `report_20261228-181643.md`):** 224/250 wywołań, 0 błędów, 3 min 38 s; `deepseek-v4.1-flash` char 4,12 / nat 4,18, `-fast` 4,08 / 4,06; 100% JSON/strict/JA/gloss, sędzia `boundary_ok` 50/50 (1 FP heurystyki). Słabości: powtarzane otwieracze Kany, 1 few-shot copy (flash), pojedyncze długie pierwsze linie.
- **Dokumentacja użytkownika (M3-09 ✅):** `CHANGELOG.md` (170 linii), `.docs/FAQ.md` (234 linie), uzupełniony `.docs/SETUP.md`; README: naprawione nieaktualne „Znane ograniczenia”, linki do FAQ/CHANGELOG, 50 scenariuszy w Stack.
- **Testy:** `./scripts/check.sh` → `134 passed, 1 skipped` (core), `tsc --noEmit` OK, build OK.
- **Zrzuty ekranu:** `M3-04`…`M3-07` (tab „Paczki”: lista, eksport, podgląd, import) i `M2-06-persona-eval-50.png` — subagent `docs-screenshots`.
- **Nadal otwarte:** testy ręczne użytkownika (mikrofon/PTT, tray/DND), klip referencyjny + odsłuch, M3-02/03/04/06, M2-01/02/04/07/08/10.

### Stan po Sesji 6 (2026-12-28)

- **Diagnostyka (M3-07, ADR-031):** globalny tab „Diagnostyka” (system/Python/uptime/GPU, rozmiary dysku, silniki, pamięć per postać, logi) + eksport logów do ZIP z redakcją sekretów (`data/exports/`, `redactions` w manifeście) + `diagnostics.get`/`diagnostics.exportLogs`. Na żywo: `exportRedactions=2` na syntetycznym logu, tokeny zredagowane w ZIP.
- **Backupy pamięci (M3-08, ADR-031):** `memory.backup`/`memory.import` + lista w Diagnostyce z dwustopniowym potwierdzeniem; backup `data/backups/memory-*.json` (fakty, epizody, wątki, stan, historia), roundtrip z FTS w testach, na żywo backup + import przez UI.
- **Bank aizuchi (M2-06, ADR-032):** `tools/voice/aizuchi.py` → 10 klipów per profil (0,43–1,42 s, 10/10 OK, ASR 10/10); Core broadcastuje `aizuchi` na starcie tury (przed LLM/TTS), Desktop gra natychmiast przez `HTMLAudioElement` poza kolejką; na żywo `[renderer] aizuchi play hee_sou (1020 ms)`.
- **Ewaluacja (M2-03):** 50 scenariuszy (25+25, 62 tury, 24 kategorie) — `--dry-run` OK; pełny przebieg 50 jeszcze do odpalenia. Sędzia strict-v2 i wyniki 24-scenariuszowe z Sesji 5 bez zmian.
- **Testy:** `./scripts/check.sh` → `129 passed, 1 skipped` (core: +11 testów diagnostyki/backupów, +3 testy aizuchi), `tsc --noEmit` OK, build OK.
- **Zrzuty ekranu:** `M3-01`…`M3-03` (Diagnostyka: start, po eksporcie logów i backupie, po imporcie) + `M2-05-aizuchi-bank.png` — subagent `docs-screenshots`.
- **Nadal otwarte:** testy ręczne użytkownika (mikrofon/PTT, tray/DND), klip referencyjny i odsłuch (refy emocji, aizuchi), M3-01/02/04/06/09, M2-01/02/04/07/08/10, pełny eval 50.

### Stan po Sesji 5 (2026-12-28)

- **NFR-01 spełniony (ADR-028):** OpenCode Go dostaje `thinking: {"type": "disabled"}` dla znanych rodzin (deepseek/glm/qwen/mimo/minimax/kimi; retry na 400 „thinking”, env `CHARMY_THINKING_DISABLED=0`) + reguła promptu „pierwsza linia 5–10 morfemów”. Ciepły E2E z VoxCPM2: `deepseek-v4.1-flash` pierwsza linia 1,19–1,37 s → **pierwszy dźwięk 1,23–1,41 s** (TTFA 38–40 ms; było 1,81 s); `deepseek-v4.1-flash-fast` 0,64–0,96 s → 0,68–1,00 s. Testy: `115 passed, 1 skipped`.
- **Kalibracja sędziego (M2-03, ADR-030):** rubric `strict-v2` + `anti_patterns`, 14 fixture'ów, `--judge-calibrate`, `--judge-max-tokens` 2500, naprawiony bug dublowania ostatniej odpowiedzi; kalibracja PASS dla deepseek i glm (good 4,20 / bad 1,00–2,00; gap 3,20 char / 2,20 nat; granice 2/2). Pełny eval 24 scenariuszy: `deepseek-v4.1-flash` char 4,12 / nat 4,17; `-fast` 4,00 / 4,04; 100% JSON, 0 błędów, 0 assistant-speak — oceny nie są już nasycone.
- **Refy emocji VoxCPM2 (M2-05, ADR-029):** `tools/voice/emotion_refs.py` (Qwen 1.7B `instruct` → 4 refy neutral/teasing/angry/soft; walidacja VoxCPM2: TTFA 31,6–33,5 ms, RTF 0,364–0,370, ASR CER 0,000); Core wybiera ref po `emotion` linii (`EMOTION_REF_BUCKETS`, auto-discovery w `data_dir/voices/placeholder/emotions`); testy + przebieg na żywo (mock→VoxCPM2, 2 różne refy, 0 błędów). Zostaje odsłuch i refy z docelowego klipu użytkownika.
- **Zrzuty ekranu:** `M2-02` (kalibracja), `M2-03` (raport strict-v2), `M2-04` (refy emocji) — subagent `docs-screenshots`.
- **Nadal otwarte:** testy ręczne użytkownika (fizyczny mikrofon, tray/DND), klip referencyjny głosu i odsłuch, M2-01/02 (character bible, 20+ przykładów), M2-04 stany, M2-06 aizuchi, M2-07/08 pamięć/autonomia v2, M2-10 docelowy awatar (wymaga użytkownika), 50 scenariuszy eval.

### Stan po Sesji 4 (2026-12-28)

- **Streaming VoxCPM2 end-to-end (`TTS-13`, ADR-027):** Core parsuje `CHARMY_STREAM_V1` (`TTSManager.stream`) i emituje `audio.stream.start/chunk/end/error` zamiast `audio.line` (dla `voice.engine=voxcpm2`; `CHARMY_TTS_STREAM=0` wyłącza); Desktop planuje chunki PCM16 na osi WebAudio i startuje dymek + głos od pierwszego chunku; cache dyskowy = 1 chunk (`cached: true`). Nowy scenariusz automatyzacji `stream` + testy (ramki/cache/błąd/tura WS). `CONTRACT.md` v0.3.
- **Pomiary (na żywo):** OpenCode Go `deepseek-v4.1-flash` + VoxCPM2 (ciepły): pierwsza linia 1,76 s → **pierwszy dźwięk 1,81 s** (TTFA 47 ms; 87 chunków); mock: 12–52 ms; cache: 13 ms; Electron: zrzut w trakcie strumienia (`capturedWhileStreaming: true`), 0 `audio.line`. Zimny start workera VoxCPM2: 16,6–20,4 s.
- **NFR-01:** 1,81 s vs cel ≤1,5 s — wąskie gardło to teraz pierwsza linia LLM (`t_llm_first` ~1,3–1,4 s), nie TTS.
- **Testy:** `./scripts/check.sh` → `112 passed, 1 skipped` (core), `tsc --noEmit` OK, build main + Vite OK.
- **Zrzuty ekranu:** `M1-21`…`M1-23` (overlay Kany w trakcie streamingu i z cache, panel) — subagent `docs-screenshots`.
- **Autonomia (dogrywka):** po podniesieniu limitu dyrektora do 900 tokenów na żywo z OpenCode Go `deepseek-v4.1-flash` wszystkie triggery zwracają poprawny JSON: `startup` → `speak=true`, `return` → `speak=true` + dymek, `active_app` → `speak=false`, `idle` → `speak=false`; 0 `parse_error`. Scenariusz `autonomy` re-wysyła syntetyczny kontekst (`keepContext`), bo overlay nadpisuje aktywną aplikację rzeczywistym kontekstem co ~15 s.
- **Nadal otwarte:** testy ręczne z fizycznym mikrofonem/tray/DND, skrócenie pierwszej linii LLM (NFR-01), odsłuch i wybór silnika po klipie użytkownika, M2 (kalibracja sędziego, refy emocji, docelowy awatar).

### Stan po Sesji 2 (2026-12-28)

- **Domyślny mózg postaci:** OpenCode Go (`deepseek-v4.1-flash`) w obu paczkach (`kana`, `shiori`) i w domyślnych wartościach loadera; Ollama jest opcjonalnym providerem/fallbackiem (ADR-024, zrzuty `M1-19`, `M1-20`).
- **Dodane i zweryfikowane:** drugi silnik TTS **VoxCPM2** (`services/tts-voxcpm/`, wybór w panelu „Głos”, benchmark `required` 5/5 i `bakeoff` 7/8) + **cache dyskowy TTS** w Core; **lista modeli OpenCode Go** pobierana na żywo z `/v1/models` (42 modele, dropdown + odświeżanie + fallback bez klucza); **interakcje na żywo** (poke/pat/drag przez prawdziwy kursor X11 `xdotool`, `pat` wygrywa z trwającym `poke`); **autonomia na żywo** (scenariusz `autonomy`: triggery przez `context.update`, decyzje w panelu i `autonomy.jsonl`); **harness ewaluacji persony** `tools/evals/persona_eval.py` + 24 scenariusze; **plan testów M1** `TEST_PLAN.md`; **dedykowany subagent `docs-screenshots`** do dokumentacji wizualnej.
- **Ewaluacja persony:** `tools/evals/persona_eval.py` + 24 scenariusze; pełny przebieg live na 2 modelach (`deepseek-v4.1-flash`, `glm-5.3-flash`: 100% JSON/JA/gloss, 0 assistant-speak/błędów/boundary, 104/120 wywołań) wykrył ucinanie persony Kany (9000 znaków) i limit 6 przykładów → poprawione (`MAX_PERSONA_CHARS=20000`, `MAX_EXAMPLES=20`, zasady anty-powtórkowe; testy `test_prompts.py`); powtórka deepseek po poprawce: char 4,96 / nat 4,88, 100% formatu. Szczegóły: `tools/evals/README.md`, `.docs/RESEARCH.md` §8.8, zrzut `M2-01-persona-eval-report.png`.
- **Testy:** `./scripts/check.sh` → `106 passed, 1 skipped` (core), `tsc --noEmit` OK, build main + Vite OK.
- **Zrzuty ekranu:** 9 z M1 + 10 nowych z Sesji 2 (modele OpenCode z kluczem i bez, VoxCPM2, poke/drag/pat, autonomia, raporty VoxCPM2 i eval) — galeria w [`screenshots/`](screenshots/README.md).
- **Nadal otwarte:** testy ręczne z fizycznym mikrofonem/tray/DND, pełny czat z OpenCode Go (`L-02`), NFR-01 (pierwszy dźwięk ~4,2 s; VoxCPM2 ma strumień, Core jeszcze go nie używa), odsłuch i wybór silnika po klipie użytkownika, 50 scenariuszy eval, `parse_error` dyrektora autonomii przy `active_app`.

### Stan po Sesji 1 (2026-12-28)

- **Działa na żywo (zweryfikowane automatyzacją Electrona + prawdziwy rdzeń/Ollama/Qwen3-TTS/faster-whisper):** panel + przełączanie postaci bez restartu, Live2D (sample Haru) i VRM 3D (VRoid AvatarSample_A), japoński głos TTS (`audio.line` WAV 24 kHz), angielski dymek zsynchronizowany z linią, pamięć faktów/epizodów/stanu relacji z podglądem i edycją, ASR dla `ptt.audio`.
- **Zrzuty ekranu:** 9 plików w [`screenshots/`](screenshots/README.md) (panel, greetings Live2D/VRM, czat, pamięć, ustawienia globalne).
- **Latencje (lokalnie, gemma e4b + TTS 0.6B):** pierwszy token LLM ~0,31 s · pierwsza linia ~0,63 s · **pierwszy dźwięk ~4,2–4,7 s** (wąskie gardło: TTS 0.6B nie-streamingowy, RTF ~0,75). Cel NFR-01 (≤1,5 s) wymaga optymalizacji TTS (flash-attn / streaming / krótsza pierwsza linia).
- **Do zrobienia w następnej sesji:** testy ręczne na pulpicie (OVL-02/03/04/06/08, L2D-07, VRM-06, AUTO-01/03…08), OpenCode Go z kluczem, autonomia na żywo, skrypt raportu latencji, skrypty `scripts/`, `CONTRIBUTING.md`, testy PL/EN ASR, pełny bake-off po klipie użytkownika.

```mermaid
flowchart LR
  M0["M0 Fundamenty + spike"] --> M11["M1.1 Rozmowa tekstem"]
  M11 --> M12["M1.2 PTT + pamięć"]
  M12 --> M13["M1.3 VRM + LLM switch + autonomia"]
  M13 --> M2["M2 Naturalność"]
  M2 --> M3["M3 Paczki i wygoda"]
```

---

## 2. Etapy — szczegóły i bramki

### M0 — Fundamenty + spike głosu (mały)

**Cel:** udowodnić dwa największe ryzyka techniczne (overlay na X11 oraz jakość klonu głosu) i postawić szkielet, zanim napiszemy dużo kodu.

Zakres (szczegóły w CHECKLIST: sekcje A–D):
- GitHub repo (prywatne), `.docs/`, `.gitignore`, README.
- Szkielet: `apps/desktop` (Electron+TS+React), `services/core` (Python 3.12, `uv`, FastAPI+WS), wspólny protokół, loopback+token, logi.
- Spike overlayu: przezroczyste okno, always-on-top, click-through, przeciąganie, tray, hotkey PTT.
- Bake-off TTS: Qwen3-TTS-1.7B/0.6B Base, VoxCPM2, Fun-CosyVoice3-0.5B na jednym klipie; pomiar podobieństwa/naturalności/latencji/VRAM; wybór silnika; worker TTS.
- Placeholder voice, jeśli klip użytkownika jeszcze nie dotarł.

**Bramka demo M0:**
1. Sample Live2D widać na pulpicie Cinnamon; kliknięcia przechodzą przez przezroczyste obszary, a sylwetka jest klikalna/przeciągalna.
2. Istnieje raport `data/voice-bakeoff/report.md` z próbkami i rekomendacją; wybór zapisany w `DECISIONS.md`.
3. Wybrany silnik TTS odpowiada przez `POST /synthesize` na `127.0.0.1`.

### M1.1 — Rozmowa tekstem

Zakres (CHECKLIST: E, F, G/L2D, H):
- Panel startowy: karty 2 postaci (Kana-prototyp + kontrastowa postać z VRM), ustawienia globalne, ustawienia postaci, onboarding.
- Pakiety: loader + walidacja; `kana` (persona draft, przykłady, sample Live2D, głos placeholder, autonomia gentle, dymek EN); druga paczka z sample VRM; nadpisania w `data/`.
- Live2D: idle, blink, oddech, lipsync (amplituda + samogłoski), emocje, ruchy, strefy dotyku, mapping.
- Tura: prompt builder, LLM (najpierw Ollama — działa bez klucza), parser linii JSON, polityka języków, dymek w EN/PL/JA, TTS → audio → WebAudio → lipsync, prefetch linii, latencje w logu.

**Bramka demo M1.1:** tekst po polsku → odpowiedź po japońsku z dymkiem po angielsku (lub PL po zmianie opcji), usta się ruszają, emocja zmienia twarz; przełączenie na drugą postać podmienia awatar/personę/głos/pamięć bez restartu.

### M1.2 — Głos (PTT) i pamięć

Zakres (CHECKLIST: I, J):
- PTT: globalny hotkey hold-to-talk, wskaźnik „słucham", nagrywanie, faster-whisper large-v3-turbo, auto-detekcja PL/EN/JA + wymuszenie języka, błędy.
- Pamięć: SQLite per companion, tabele, krótkotrwała (N tur + streszczenie sesji), fakty/epizody/wątki, retrieval (FTS5 + embeddingi), ekstrakcja po turze, stan relacji, konsolidacja końca sesji, UI pamięci, test restartu i braku przecieków.

**Bramka demo M1.2:** przytrzymanie hotkeya i wypowiedź po polsku → poprawna odpowiedź japońskim głosem; fakt „mam na imię…, lubię…” przetrwał restart; druga postać nie zna tego faktu; wpis usunięty w panelu znika z pamięci.

### M1.3 — VRM, przełączanie LLM, reakcje i autonomia

Zakres (CHECKLIST: G/VRM, H/LLM, K, L):
- VRM: three.js + three-vrm, sample VRM, viseme, ekspresje, ruchy, lookAt, strefy dotyku.
- LLM: provider OpenCode Go (klucz, `x-opencode-session`, streaming, obsługa błędów), lista modeli, wybór per postać, zmiana bez restartu, test połączenia, fallback.
- Reakcje i autonomia v1: poke/drag/pat/idle; źródła X11/MPRIS (aktywna aplikacja, bezczynność, czas, muzyka); reguły z cooldownami/budżetem/DND/mute; dyrektor; log decyzji; ustawienia per postać.
- Testy: jednostkowe, integracyjne, E2E, latencje, prywatność; zrzuty ekranu.

**Bramka demo M1.3 (= M1 done):** patrz §3.

### M2 — Naturalność

- Character bible Kany + 20+ przykładów dobrych/złych odpowiedzi; dopracowanie japońskiego stylu mówienia.
- Ewaluacja persony (50 scenariuszy, metryki z `PROJECT.md` §7.4) — iteracje promptu/modelu.
- Stany: nastrój/energia/sympatia wpływające na ton i wyraz twarzy.
- Reżyseria głosu: wiele klipów referencyjnych na emocje, prerecordowane aizuchi/reakcje, tuning streamingu.
- Pamięć v2 (wagi, wygaszanie, sprzeczności, konsolidacja nocna, otwarte wątki w autonomii).
- Autonomia v2 (dyrektor z historią, tryby skupienia, lepsze triggery) + opcjonalny podgląd ekranu (opt-in, lokalny model wizyjny lub API z ostrzeżeniem).
- Docelowy awatar Kany: VRM z VRoid Studio albo zlecony Live2D; mapowanie, więcej ruchów.

### M3 — Paczki i wygoda

- Import/eksport paczek (zip + manifest, walidacja, bez prywatnych głosów).
- Edytor persony, pełny inspektor mapowań awatara, kreator dodawania głosu (klip → normalizacja/separacja → transkrypt → test → profil).
- Drugi silnik TTS jako opcja w ustawieniach głosu; AppImage/desktop entry/autostart; diagnostyka; backupy; README użytkownika i FAQ.

---

## 3. Mapowanie wymagań użytkownika na M1 (Definition of Done)

| Wymaganie | Gdzie w CHECKLIST | Weryfikacja |
|---|---|---|
| Panel po starcie: postacie + opcje globalne i per postać | `UI-01`…`UI-08` | S1, E2E |
| Lista companionów, przełączanie z osobną personą/głosem/pamięcią/LLM | `PACK-*`, `UI-05` | S6, `QA-06` |
| Live2D + VRM 3D | `L2D-*`, `VRM-*` | S2, S6 |
| Rozmowa tekstem i PTT (PL/EN/JA) | `TURN-*`, `ASR-*` | S3, S4 |
| Zawsze japoński głos, zero-shot z jednego klipu | `TTS-*` | bake-off, test głosu |
| Dymek w języku z opcji (EN/PL/JA) | `TURN-03`, `TURN-06`, `UI-03`, `UI-04` | S4, S10 |
| Pamięć krótko- i długotrwała, osobna per postać, po restarcie | `MEM-*` | S5, `QA-06`, test `MEM-11` |
| OpenCode Go + Ollama, wybór modelu per postać, zmiana bez restartu | `LLM-*` | S9 |
| Reakcje na dotyk/bezczynność | `AUTO-01`, `AUTO-02`, `L2D-07`, `VRM-06` | S7 |
| Lokalna autonomia bez streama | `AUTO-03`…`AUTO-09` | S8 |
| Prywatność klonowanego głosu i danych | `QA-08`, `TTS-*`, `MEM-12` (zasady: `PROJECT.md` §15) | audyt repo i ruchu sieciowego |
| Zrzuty ekranu implementacji i aktualny plan | `DOC-06`, `QA-09` | `.docs/screenshots/` |

**Docelowe metryki M1 (NFR-01):**
- tekst → pierwszy dźwięk: p50 ≤ ~1,5 s (API, krótka odpowiedź), p95 ≤ ~3 s;
- koniec PTT → pierwszy dźwięk: p50 ≤ ~3 s, p95 ≤ ~5 s.

---

## 4. Zależności i rzeczy po stronie użytkownika

| Rzecz | Kiedy potrzebna | Blokuje? |
|---|---|---|
| Klip referencyjny głosu (8–15 s, czysty, transkrypt; opcjonalnie warianty emocji) | bake-off M0 i podpięcie Kany | Nie blokuje startu — do bake-offu służy klip testowy, potem podmiana |
| Konto OpenCode Console: subskrypcja Go ($10/mc) lub balance + personal API key | M1.3 (wcześniej można testować Ollama) | Nie blokuje M0–M1.2 |
| Decyzja o drugiej postaci testowej (mogę zaproponować oryginalną, dorosłą, kontrastową) | M1.1 | Nie — przyjmuję propozycję domyślną |
| Czas na odsłuch bake-offu i testy persony | M0, M2 | Nie blokuje kodowania |
| Decyzja: docelowy awatar Kany — VRM z VRoid (darmowe) czy zlecony Live2D (koszt) | M2 | Nie blokuje M1 (sample) |
| Decyzja o licencji repo | M3 / przed upublicznieniem | Nie |

---

## 5. Rytm pracy i zasady aktualizacji

1. **Start sesji:** przeczytaj `PLAN.md` → `CHECKLIST.md` (sekcja bieżącego etapu) → `PROGRESS.md` (ostatni wpis).
2. **W trakcie:** zadanie w toku oznacz `[~]`; jeśli coś jest zablokowane — `[!]` z powodem.
3. **Koniec sesji:**
   - odhacz `[x]` w `CHECKLIST.md`,
   - dopisz wpis w `PROGRESS.md` (data, zrobione, decyzje, problemy, następny krok),
   - dodaj screenshoty do `.docs/screenshots/` i ich wpisy w indeksie (jeśli dotyczy),
   - zmień status w tabeli roadmapy, jeśli etap się zamknął,
   - nowa decyzja architektoniczna → `DECISIONS.md`,
   - nowy research → `RESEARCH.md`.
4. **Commity:** Conventional Commits, np. `docs: ...`, `feat(core): ...`, `feat(desktop): ...`, `test: ...`, `chore: ...`; w treści ID zadania, np. `feat(core): turn orchestrator (TURN-04)`.

---

## 6. Ryzyka planu (skrót — pełna lista w `PROJECT.md` §17)

| Ryzyko | Wpływ na plan | Mitigacja |
|---|---|---|
| Jakość klonu z jednego klipu | Może wymusić zmianę silnika po M0 | Bake-off 3 silników, kilka refów na emocje, prep_ref |
| Go „pod kodowanie” i limity | Może uziemić główny mózg | Ollama zawsze jako fallback; ewentualnie Console balance |
| VRAM 16 GB w trybie lokalnym | Wolne odpowiedzi przy 27B | Profile local-fast / api, ostrzeżenia w panelu |
| Rozjazd zakresu M1 | Późniejszy efekt | Cienki plaster z bramkami M1.1–M1.3; M2/M3 osobno |
| X11-only | Brak działania na Waylandzie | Kod X11 w jednym module; decyzja świadoma |

---

## 7. Historia zmian planu

| Data | Zmiana |
|---|---|
| 2026-12-28 | Wersja 1.0: plan M0–M3 na podstawie ustaleń z sesji planowania; dodano M1.1–M1.3, bramki demo, mapowanie DoD, zależności |
| 2026-12-28 | Sesja 1: M0 ✅, M1.1 ✅, M1.2/M1.3 🟡; dodano sekcję „Stan po Sesji 1” z wynikami E2E, latencjami i listą testów ręcznych |
