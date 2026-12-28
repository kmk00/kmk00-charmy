# Dokumentacja projektu Charmy

To jest centrum dokumentacji projektu. Wszystkie dokumenty są utrzymywane razem z kodem i aktualizowane po każdej sesji implementacji.

## Indeks

| Dokument | Rola | Kiedy aktualizować |
|---|---|---|
| [`PROJECT.md`](PROJECT.md) | Pełny opis projektu: wizja, wymagania, architektura, formaty, pamięć, głos, LLM, awatary, autonomia, UI, prywatność, ryzyka, słownik | Gdy zmienia się wymaganie, architektura lub format danych |
| [`PLAN.md`](PLAN.md) | Roadmapa M0–M3, status, bramki demo, kryteria ukończenia, mapowanie wymagań na M1 | Po ukończeniu etapu lub zmianie zakresu |
| [`TEST_PLAN.md`](TEST_PLAN.md) | Plan testów M1: automatyzacja, scenariusze P0/P1/P2, dane izolowane, kryteria wyjścia i szablon raportu | Po sesji testów lub zmianie zakresu M1 |
| [`CHECKLIST.md`](CHECKLIST.md) | Szczegółowa checklista implementacji z ID zadań i statusami | Po każdym ukończonym zadaniu (na bieżąco) |
| [`PROGRESS.md`](PROGRESS.md) | Dziennik postępu: daty, co zrobione, decyzje, screenshoty, następny krok | Po każdej sesji pracy |
| [`RESEARCH.md`](RESEARCH.md) | Research: projekty referencyjne, modele, sprzęt, źródła, kwestie prawne | Gdy pojawia się nowy research lub wynik bake-offu |
| [`DECISIONS.md`](DECISIONS.md) | Log decyzji architektonicznych (ADR) | Przy każdej istotnej decyzji |
| [`SETUP.md`](SETUP.md) | Co przygotować (klucze, klip głosu), jak uruchomić, testować i naprawiać problemy | Gdy zmienia się środowisko lub proces uruchamiania |
| [`CONTRACT.md`](CONTRACT.md) | Kontrakt integracyjny Core ↔ Desktop ↔ TTS worker ↔ paczki (wersja 0.2: `llm.models`, workery Qwen3-TTS/VoxCPM2, cache TTS) | Gdy zmienia się protokół WS, format paczki lub API workera |
| [`screenshots/README.md`](screenshots/README.md) | Indeks i galeria zrzutów ekranu z implementacji (M1 + Sesja 2: modele OpenCode, VoxCPM2, interakcje, autonomia, raporty, domyślny OpenCode Go) | Po każdym ukończonym kamieniu milowym lub widocznej zmianie UI |

## Konwencje

- Język dokumentacji: polski; identyfikatory techniczne, nazwy plików i pól: angielski.
- Statusy w `CHECKLIST.md`: `[ ]` do zrobienia, `[~]` w toku, `[x]` zrobione, `[!]` zablokowane (z powodem), `[-]` odłożone/odrzucone.
- Każde zadanie ma ID `OBSZAR-NN` (np. `TTS-03`, `MEM-05`). ID używamy w commitach i w `PROGRESS.md`.
- Zrzuty ekranu trafiają do `.docs/screenshots/` i są osadzane (obrazki Markdown, nie tylko linki) w `screenshots/README.md` oraz w podglądzie `README.md`, żeby były widoczne wprost na GitHubie. Każdą nową rzecz screenshotuje dedykowany subagent `docs-screenshots` (`.opencode/agents/docs-screenshots.md`) — zasada w `CONTRIBUTING.md`.
- Sekrety, klipy głosu, modele i dane lokalne **nigdy** nie trafiają do repozytorium (patrz `.gitignore`). Zrzuty robimy na izolowanym `CHARMY_DATA_DIR` w `/tmp` i bez kluczy/e-maili na obrazku.

## Stan bieżący (2026-12-28, po Sesji 7)

- **M0 ✅, M1 ✅ poza testami ręcznymi, M2 🟡, M3 🟡.** Działa pionowy wycinek: panel z 2 postaciami, overlay Live2D + VRM 3D, japoński głos Qwen3-TTS i VoxCPM2 (streaming end-to-end, refy emocji po `emotion`, aizuchi 10 klipów odtwarzanych natychmiast), cache TTS, domyślny mózg **OpenCode Go** (`deepseek-v4.1-flash`, NFR-01: pierwszy dźwięk 1,23–1,41 s), pamięć SQLite per postać, ASR/PTT, reakcje na dotyk, autonomia (zweryfikowane triggery `return`/`startup`/`active_app`/`idle`).
- **M3 w toku:** **import/eksport paczek ZIP + manifest z blokadą prywatnych głosów (M3-01)**, tab **Diagnostyka** (silniki, GPU, dysk, pamięć, logi) z eksportem logów z redakcją sekretów i backupem/importem pamięci (M3-07/08), drugi silnik TTS w ustawieniach (M3-05), **`CHANGELOG.md` + FAQ + SETUP (M3-09)**.
- **Ewaluacja (M2-03 ✅):** 50 scenariuszy, sędzia strict-v2 skalibrowany; pełny przebieg: `deepseek-v4.1-flash` char 4,12 / nat 4,18, `-fast` 4,08 / 4,06, 100% JSON, 0 błędów.
- **Zrzuty ekranu:** [`screenshots/README.md`](screenshots/README.md). Dziennik i pomiary: [`PROGRESS.md`](PROGRESS.md). FAQ: [`FAQ.md`](FAQ.md). Zmiany: [`CHANGELOG.md`](../CHANGELOG.md).
- **Następny krok:** testy ręczne użytkownika (mikrofon/PTT, tray/DND), klip referencyjny + odsłuch (Qwen3-TTS vs VoxCPM2, refy emocji, aizuchi), M3: edytor persony (M3-02), inspektor mapowań (M3-03), kreator głosu (M3-04), AppImage/autostart (M3-06); M2: character bible/examples, stany postaci, pamięć/autonomia v2, docelowy awatar (wymaga użytkownika). Szczegóły w [`PLAN.md`](PLAN.md) i [`CHECKLIST.md`](CHECKLIST.md).
