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
| [`CONTRACT.md`](CONTRACT.md) | Kontrakt integracyjny Core ↔ Desktop ↔ TTS worker ↔ paczki (wersja 0.14: `llm.models`, workery Qwen3-TTS/VoxCPM2, cache TTS, streaming, `pack.create` i in.) | Gdy zmienia się protokół WS, format paczki lub API workera |
| [`screenshots/README.md`](screenshots/README.md) | Indeks i galeria zrzutów ekranu z implementacji (66 plików: M1, M2, M3 — w tym Resonance Terminal, Panel administracyjny i Kreator postaci) | Po każdym ukończonym kamieniu milowym lub widocznej zmianie UI |

## Konwencje

- Język dokumentacji: polski; identyfikatory techniczne, nazwy plików i pól: angielski.
- Statusy w `CHECKLIST.md`: `[ ]` do zrobienia, `[~]` w toku, `[x]` zrobione, `[!]` zablokowane (z powodem), `[-]` odłożone/odrzucone.
- Każde zadanie ma ID `OBSZAR-NN` (np. `TTS-03`, `MEM-05`). ID używamy w commitach i w `PROGRESS.md`.
- Zrzuty ekranu trafiają do `.docs/screenshots/` i są osadzane (obrazki Markdown, nie tylko linki) w `screenshots/README.md` oraz w podglądzie `README.md`, żeby były widoczne wprost na GitHubie. Każdą nową rzecz screenshotuje dedykowany subagent `docs-screenshots` (`.opencode/agents/docs-screenshots.md`) — zasada w `CONTRIBUTING.md`.
- Sekrety, klipy głosu, modele i dane lokalne **nigdy** nie trafiają do repozytorium (patrz `.gitignore`). Zrzuty robimy na izolowanym `CHARMY_DATA_DIR` w `/tmp` i bez kluczy/e-maili na obrazku.

## Stan bieżący (2026-12-28, po Sesji 14)

- **M0 ✅, M1 ✅ poza testami ręcznymi, M2 🟡, M3 ✅.** Działa pionowy wycinek: panel z 2 postaciami, overlay Live2D + VRM 3D, japoński głos Qwen3-TTS i VoxCPM2 (streaming end-to-end, refy emocji po `emotion`, aizuchi 10 klipów odtwarzanych natychmiast), cache TTS, domyślny mózg **OpenCode Go** (`deepseek-v4.1-flash`, NFR-01: pierwszy dźwięk 1,23–1,41 s), pamięć SQLite per postać, ASR/PTT, reakcje na dotyk, autonomia (triggery `return`/`startup`/`active_app`/`idle`, dyrektor z historią decyzji, tryby skupienia).
- **M3 ✅:** import/eksport paczek (M3-01 ✅), edytor persony (M3-02 ✅), inspektor mapowań awatara z podglądem na żywo (M3-03 ✅), kreator głosu w panelu (M3-04 ✅), drugi silnik TTS (M3-05 ✅), integracja z pulpitem + autostart + paczki AppImage/deb + skrypty środowisk (M3-06 ✅), diagnostyka + logi/backupy pamięci (M3-07/08 ✅), CHANGELOG + FAQ + SETUP (M3-09 ✅), kreator nowej postaci `pack.create` (M3-10 ✅), przebudowa UI Resonance Terminal w stylu Wuthering Waves + Panel administracyjny (M3-11 ✅).
- **M2:** sędzia strict-v2 + eval 50 scenariuszy (M2-03 ✅), 20 przykładów few-shot + reguła otwarć + iteracja anty-kopiowania (M2-02 ✅), character bible Kany + przegląd rejestru/otwarć z pełnym evalem (M2-01 ✅), stany postaci — 7 nastrojów (M2-04 ✅), pamięć v2 — wagi/wygaszanie, sprzeczności, konsolidacja nocna, otwarte wątki w autonomii (M2-07 ✅), autonomia v2 — historia decyzji, tryby skupienia, inteligentniejsze triggery (M2-08 ✅), refy emocji, bank aizuchi (M2-06 ✅). Zostają: opcjonalny podgląd ekranu (M2-09) i docelowy awatar (M2-10 — wymaga użytkownika).
- **Zrzuty ekranu:** [`screenshots/README.md`](screenshots/README.md) (66 plików). Dziennik i pomiary: [`PROGRESS.md`](PROGRESS.md). FAQ: [`FAQ.md`](FAQ.md). Zmiany: [`CHANGELOG.md`](../CHANGELOG.md). Uruchamianie (dwuklik / skrót na pulpicie): sekcja „Uruchomienie — najprościej” w [`../README.md`](../README.md), [`SETUP.md`](SETUP.md) §3.3/§3.9.
- **Następny krok:** testy ręczne użytkownika (mikrofon/PTT, tray/DND), klip referencyjny + odsłuch, `dpkg -i` na czystym systemie, opcjonalnie kolejny eval, M2-09/M2-10 (wymagają decyzji użytkownika). Szczegóły w [`PLAN.md`](PLAN.md) i [`CHECKLIST.md`](CHECKLIST.md).
