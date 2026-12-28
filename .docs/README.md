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

## Stan bieżący (2026-12-28, po Sesji 4)

- **M0 ✅, M1.1 ✅, M1.2 🟡, M1.3 🟡** — działa pionowy wycinek: panel z 2 postaciami, overlay Live2D + VRM 3D, japoński głos Qwen3-TTS (placeholder + klon zero-shot) oraz VoxCPM2 (drugi silnik, wybór per postać), cache dyskowy TTS, domyślny mózg **OpenCode Go** (`deepseek-v4.1-flash`, lista modeli pobierana na żywo z `/v1/models`) z opcjonalną Ollamą (`huihui_ai/gemma-4-abliterated:e4b`) jako fallbackiem, pamięć SQLite per postać, ASR dla PTT, reakcje na dotyk (poke/pat/drag) i autonomia, a od Sesji 4 również **streaming VoxCPM2 end-to-end** (`audio.stream.*` w WS → odtwarzanie PCM16 w WebAudio od pierwszego chunku; ciepły E2E z OpenCode Go deepseek: pierwszy dźwięk 1,81 s, TTFA TTS 47 ms; cache = 1 chunk). Ewaluacja persony: harness `tools/evals/` (24 scenariusze, przebieg 2 modeli + poprawka budżetu promptu; patrz `PROGRESS.md` i `tools/evals/README.md`).
- Zrzuty ekranu: [`screenshots/README.md`](screenshots/README.md). Dziennik i pomiary: [`PROGRESS.md`](PROGRESS.md). Plan testów M1: [`TEST_PLAN.md`](TEST_PLAN.md).
- Następny krok: skrócenie pierwszej linii LLM (NFR-01: 1,81 s → cel ≤1,5 s) i opcjonalne preładowanie workera VoxCPM2 (zimny start 16,6–20,4 s), testy ręczne na pulpicie (mikrofon/PTT, tray, DND), autonomia `active_app`/`idle` po podniesieniu budżetu tokenów, klip referencyjny użytkownika i odsłuch bake-offu (Qwen3-TTS vs VoxCPM2). Szczegóły w [`PLAN.md`](PLAN.md) i [`CHECKLIST.md`](CHECKLIST.md).
