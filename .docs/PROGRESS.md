# Dziennik postępu

Chronologiczny zapis pracy nad projektem. Każdy wpis: data, zrobione, decyzje, screenshoty, problemy, następny krok. Najnowsze wpisy na górze.

## Szablon wpisu

```md
## RRRR-MM-DD — <krótki tytuł sesji>
**Zrobione:**
- ...

**Zmienione pliki / zadania (CHECKLIST):**
- `ID-01`, ...

**Decyzje / problemy:**
- ...

**Screenshoty:**
- `screenshots/<plik>.png` — opis (jeśli dotyczy)

**Następny krok:**
- ...
```

---

## 2026-12-28 — Dzień 0: dokumentacja, plan, repozytorium

**Zrobione:**
- Ustalono wymagania i architekturę w sesji planowania (lista postaci, osobna pamięć per companion, zero-shot klon głosu z jednego klipu, Live2D + VRM, OpenCode Go + Ollama, PTT + tekst, lokalna autonomia, język dymka z opcji).
- Zebrano research: projekty referencyjne (Open-LLM-VTuber, AIRI), kandydaci zero-shot TTS (Qwen3-TTS, VoxCPM2, Fun-CosyVoice3, MOSS-TTS-Realtime, Chatterbox), OpenCode Inference/Go, Ollama, sprzęt użytkownika.
- Powstała pełna dokumentacja w `.docs/`: opis projektu, plan M0–M3, szczegółowa checklista, research, decyzje, setup, dziennik, indeks screenshotów.
- Utworzono repozytorium GitHub `kmk00/kmk00-charmy` (prywatne) i wypchnięto pierwszy commit.

**Zmienione pliki / zadania (CHECKLIST):**
- `DOC-01`…`DOC-04` (repo, struktura `.docs/`, README + `.gitignore`, opis projektu/plan/checklista).

**Decyzje / problemy:**
- Repozytorium na start **prywatne** — ze względu na prywatny charakter persony, plany klonu głosu i przyszłe dane; można upublicznić później świadomie.
- Brak licencji do decyzji użytkownika (`DOC-05`).
- Otwarte potrzeby (nie blokują M0): klip referencyjny głosu, konto/klucz OpenCode Go, decyzja o drugiej postaci testowej, docelowy awatar Kany.

**Screenshoty:**
- Brak — brak implementacji. Pierwsze zrzuty planowane w M0 (`OVL-10`).

**Następny krok:**
- M0: szkielet `apps/desktop` + `services/core` (`CORE-01`…`CORE-10`), spike overlayu na Cinnamon/X11 (`OVL-01`…`OVL-10`), bake-off TTS (`TTS-01`…`TTS-10`).
