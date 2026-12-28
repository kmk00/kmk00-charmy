# Współpraca / konwencje

Projekt jest prywatny, ale trzymamy go w uporządkowany sposób — dokumentacja w `.docs/` jest częścią kodu.

## Commity

Konwencja: [Conventional Commits](https://www.conventionalcommits.org/) + ID zadania z `.docs/CHECKLIST.md` w treści.

Typy: `feat`, `fix`, `docs`, `test`, `refactor`, `chore`, `perf`.

Przykłady:

```
feat(core): turn orchestrator with cancellation (TURN-04)
fix(desktop): stop double idle motion on Live2D (L2D-03)
docs: screenshots from M1 automation run (QA-09)
test(core): memory persistence across restarts (MEM-11)
```

Zakres (`scope`): `core`, `desktop`, `overlay`, `panel`, `tts`, `packs`, `docs`, `tools`.

## Gałęzie i push

- Główna gałąź: `main` (push po każdym działającym kamieniu; nie zostawiamy długo niezacommitowanych zmian).
- Większe funkcje mogą iść przez gałąź `feat/<nazwa>` i PR, ale nie jest to wymagane.

## Zasady bezpieczeństwa danych

- **Nigdy** nie commituj: `data/` (poza `data/.gitkeep`), kluczy API, `secrets.json`, `runtime.json`, klipów głosu, wygenerowanych próbek, baz `memory.db`, logów, modeli.
- Sprawdź przed commitem: `git status --short` i `git ls-files | grep -iE 'secret|\.wav$|\.env|runtime\.json|memory\.db'` (powinno być pusto).
- Sekrety tylko w `data/secrets.json` (0600) lub w keyringu; w kodzie wyłącznie przez zmienne środowiskowe lub panel.

## Rytuał końca sesji

1. Odhacz zadania w `.docs/CHECKLIST.md` (`[x]`, `[~]` z krótkim stanem, `[!]` z powodem).
2. Dopisz wpis w `.docs/PROGRESS.md` (data, zrobione, weryfikacja, problemy, następny krok).
3. Dodaj zrzuty ekranu do `.docs/screenshots/` i wpis w indeksie, jeśli zmieniło się UI — **zawsze przez subagenta `docs-screenshots`** (`.opencode/agents/docs-screenshots.md`), który robi zrzuty, osadza je w `.docs/screenshots/README.md` i podglądzie `README.md` (widoczne wprost na GitHubie).
4. Nowa decyzja architektoniczna → `.docs/DECISIONS.md`; nowy research/pomiar → `.docs/RESEARCH.md`; zmiana protokołu → `.docs/CONTRACT.md`.
5. `scripts/check.sh` (pytest + typecheck + build) i commit + push.

## Środowisko

- Python: tylko przez `uv` (`services/core`, `services/tts-qwen`); nie używaj systemowego Pythona 3.14.
- Node: 22.x, `apps/desktop` (Electron + Vite + React).
- Wszystkie komendy uruchamiaj z katalogu repo; skrypty w `scripts/` są idempotentne.
