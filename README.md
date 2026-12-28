# Charmy — desktop anime companion

Prywatny, lokalny companion na pulpit: postać anime (Live2D lub VRM 3D), która mówi po japońsku (klonowany głos TTS, zero-shot), pokazuje to, co mówi, w dymku w wybranym języku (EN/PL/JA), ma osobowość, pamięć krótko- i długotrwałą oraz reaguje na dotyk, bezczynność i kontekst komputera.

> **Status:** dokumentacja i plan gotowe, implementacja startuje od etapu M0. Szczegóły w [`.docs/PLAN.md`](.docs/PLAN.md).

## Dokumentacja

Cała dokumentacja projektu żyje w [`.docs/`](.docs/README.md):

| Dokument | Co zawiera |
|---|---|
| [`.docs/PROJECT.md`](.docs/PROJECT.md) | Pełny opis projektu: wymagania, architektura, formaty, pamięć, głos, LLM, awatary, autonomia, UI, prywatność |
| [`.docs/PLAN.md`](.docs/PLAN.md) | Roadmapa M0–M3, status, bramki demo, kryteria ukończenia |
| [`.docs/CHECKLIST.md`](.docs/CHECKLIST.md) | Szczegółowa, żywa checklista implementacji (aktualizowana na bieżąco) |
| [`.docs/PROGRESS.md`](.docs/PROGRESS.md) | Dziennik postępu: co zrobione, decyzje, następne kroki |
| [`.docs/RESEARCH.md`](.docs/RESEARCH.md) | Wyniki researchu: projekty referencyjne, modele TTS/LLM, sprzęt, źródła |
| [`.docs/DECISIONS.md`](.docs/DECISIONS.md) | Log decyzji architektonicznych (ADR) |
| [`.docs/SETUP.md`](.docs/SETUP.md) | Co trzeba przygotować i jak uruchomić projekt |
| [`.docs/screenshots/`](.docs/screenshots/README.md) | Zrzuty ekranu z implementacji i ich indeks |

## Planowany stack (skrót)

- **Desktop:** Electron + TypeScript + React; overlay Live2D (`pixi-live2d-display`) i VRM (`three.js` + `@pixiv/three-vrm`).
- **Rdzeń:** Python 3.12 (`uv`), FastAPI + WebSocket; silniki TTS/ASR w osobnych środowiskach.
- **Mózg:** OpenCode Go oraz lokalna Ollama — wybierane per postać, przełączane bez restartu.
- **Głos:** zero-shot TTS z jednego klipu referencyjnego (bake-off: Qwen3-TTS, VoxCPM2, Fun-CosyVoice3), zawsze po japońsku.
- **Pamięć:** SQLite per companion (FTS5 + lokalne embeddingi), bez zewnętrznej bazy wektorowej.
- **Autonomia:** lokalne zdarzenia X11/MPRIS (aktywna aplikacja, bezczynność, pora dnia, muzyka) z cooldownami i trybem DND.

## Zasady

- **Prywatność:** dźwięk, klipy głosu i pamięć zostają na dysku. Do chmury trafia wyłącznie tekst promptu w trybie API.
- **Klon głosu:** wyłącznie zero-shot, bez fine-tuningu; klon prawdziwej seiyuu tylko prywatnie, nigdy w publicznym streamie ani w paczce.
- **Kanon:** postacie z canonu (np. Kana) są przyjacielskie/mentorskie; romans wyłącznie dla dorosłych, oryginalnych postaci.

## Licencja

Jeszcze nieustalona (domyślnie: wszystkie prawa zastrzeżone). Decyzja należy do właściciela repozytorium.
