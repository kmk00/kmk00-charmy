# Dokumentacja projektu Charmy

To jest centrum dokumentacji projektu. Wszystkie dokumenty są utrzymywane razem z kodem i aktualizowane po każdej sesji implementacji.

## Indeks

| Dokument | Rola | Kiedy aktualizować |
|---|---|---|
| [`PROJECT.md`](PROJECT.md) | Pełny opis projektu: wizja, wymagania, architektura, formaty, pamięć, głos, LLM, awatary, autonomia, UI, prywatność, ryzyka, słownik | Gdy zmienia się wymaganie, architektura lub format danych |
| [`PLAN.md`](PLAN.md) | Roadmapa M0–M3, status, bramki demo, kryteria ukończenia, mapowanie wymagań na M1 | Po ukończeniu etapu lub zmianie zakresu |
| [`CHECKLIST.md`](CHECKLIST.md) | Szczegółowa checklista implementacji z ID zadań i statusami | Po każdym ukończonym zadaniu (na bieżąco) |
| [`PROGRESS.md`](PROGRESS.md) | Dziennik postępu: daty, co zrobione, decyzje, screenshoty, następny krok | Po każdej sesji pracy |
| [`RESEARCH.md`](RESEARCH.md) | Research: projekty referencyjne, modele, sprzęt, źródła, kwestie prawne | Gdy pojawia się nowy research lub wynik bake-offu |
| [`DECISIONS.md`](DECISIONS.md) | Log decyzji architektonicznych (ADR) | Przy każdej istotnej decyzji |
| [`SETUP.md`](SETUP.md) | Co przygotować (klucze, klip głosu), jak uruchomić, testować i naprawiać problemy | Gdy zmienia się środowisko lub proces uruchamiania |
| [`CONTRACT.md`](CONTRACT.md) | Kontrakt integracyjny Core ↔ Desktop ↔ TTS worker ↔ paczki (wersja 0.1, zaimplementowany) | Gdy zmienia się protokół WS, format paczki lub API workera |
| [`screenshots/README.md`](screenshots/README.md) | Indeks zrzutów ekranu z implementacji (9 zrzutów z M1) | Po każdym ukończonym kamieniu milowym lub widocznej zmianie UI |

## Konwencje

- Język dokumentacji: polski; identyfikatory techniczne, nazwy plików i pól: angielski.
- Statusy w `CHECKLIST.md`: `[ ]` do zrobienia, `[~]` w toku, `[x]` zrobione, `[!]` zablokowane (z powodem), `[-]` odłożone/odrzucone.
- Każde zadanie ma ID `OBSZAR-NN` (np. `TTS-03`, `MEM-05`). ID używamy w commitach i w `PROGRESS.md`.
- Zrzuty ekranu trafiają do `.docs/screenshots/` i są linkowane w `screenshots/README.md` oraz w `PROGRESS.md`.
- Sekrety, klipy głosu, modele i dane lokalne **nigdy** nie trafiają do repozytorium (patrz `.gitignore`).

## Stan bieżący (2026-12-28, po Sesji 1)

- **M0 ✅, M1.1 ✅, M1.2 🟡, M1.3 🟡** — działa pionowy wycinek: panel z 2 postaciami, overlay Live2D + VRM 3D, japoński głos Qwen3-TTS (placeholder + klon zero-shot), Ollama (`huihui_ai/gemma-4-abliterated:e4b`), pamięć SQLite per postać, ASR dla PTT.
- Zrzuty ekranu: [`screenshots/README.md`](screenshots/README.md). Dziennik i pomiary: [`PROGRESS.md`](PROGRESS.md).
- Następny krok: testy ręczne na pulpicie (kliknięcia, mikrofon, autonomia), klucz OpenCode Go, optymalizacja TTS (pierwszy dźwięk ~4,2 s), klip referencyjny użytkownika i bake-off. Szczegóły w [`PLAN.md`](PLAN.md) i [`CHECKLIST.md`](CHECKLIST.md).
