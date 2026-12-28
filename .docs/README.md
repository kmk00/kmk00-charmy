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

## Stan bieżący (2026-12-28, po Sesji 5)

- **M0 ✅, M1.1 ✅, M1.2 🟡, M1.3 🟡 — M1 gotowy poza testami ręcznymi; M2 🟡.** Działa pionowy wycinek: panel z 2 postaciami, overlay Live2D + VRM 3D, japoński głos Qwen3-TTS (placeholder + klon zero-shot) oraz VoxCPM2 (wybór per postać, **streaming end-to-end** `audio.stream.*` → WebAudio od pierwszego chunku, **refy emocji** neutral/teasing/angry/soft wybierane po `emotion` linii), cache dyskowy TTS, domyślny mózg **OpenCode Go** (`deepseek-v4.1-flash`, lista modeli live z `/v1/models`) z opcjonalną Ollamą, pamięć SQLite per postać, ASR dla PTT, reakcje na dotyk (poke/pat/drag) i autonomia z potwierdzonymi triggerami (`return`, `startup`, `active_app`, `idle`).
- **NFR-01 spełniony:** wyłączone ukryte rozumowanie w OpenCode Go (`thinking: {"type": "disabled"}` dla rodzin deepseek/glm/qwen/mimo/minimax/kimi) + krótka pierwsza linia → ciepły E2E z VoxCPM2: pierwszy dźwięk **1,23–1,41 s** (`deepseek-v4.1-flash`; było 1,81 s), **0,68–1,00 s** (`deepseek-v4.1-flash-fast`). Zimny start workera VoxCPM2: 15–20 s (pierwsze uruchomienie procesu TTS).
- **Ewaluacja persony (M2-03):** sędzia skalibrowany (`strict-v2` + `anti_patterns`, 14 fixture'ów, tryb `--judge-calibrate`, PASS dla deepseek i glm: good 4,20 vs bad 1,00–2,00); pełny eval 24 scenariuszy: `deepseek-v4.1-flash` char 4,12 / nat 4,17, `deepseek-v4.1-flash-fast` 4,00 / 4,04, 100% JSON, 0 błędów.
- **Refy emocji (M2-05):** `tools/voice/emotion_refs.py` (Qwen 1.7B `instruct` → 4 refy; walidacja VoxCPM2: TTFA 31,6–33,5 ms, RTF 0,364–0,370, ASR CER 0,000) + wybór refu w Core po `emotion` linii; odsłuch i refy z klipu użytkownika — do zrobienia.
- Zrzuty ekranu: [`screenshots/README.md`](screenshots/README.md). Dziennik i pomiary: [`PROGRESS.md`](PROGRESS.md). Plan testów M1: [`TEST_PLAN.md`](TEST_PLAN.md).
- Następny krok: testy ręczne na pulpicie (mikrofon/PTT, tray, DND), klip referencyjny użytkownika + odsłuch (Qwen3-TTS vs VoxCPM2 i refy emocji), M2: character bible/examples, stany postaci, bank aizuchi, pamięć v2, autonomia v2, docelowy awatar (wymaga użytkownika), 50 scenariuszy eval. Szczegóły w [`PLAN.md`](PLAN.md) i [`CHECKLIST.md`](CHECKLIST.md).
