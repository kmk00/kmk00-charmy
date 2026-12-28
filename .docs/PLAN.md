# Plan projektu Charmy

| Pole | Wartość |
|---|---|
| Status projektu | **M0 — dokumentacja gotowa, implementacja przed startem** |
| Ostatnia aktualizacja | 2026-12-28 |
| Następny krok | M0: szkielet repo → spike overlayu → bake-off TTS |
| Dokumenty powiązane | [`PROJECT.md`](PROJECT.md) · [`CHECKLIST.md`](CHECKLIST.md) · [`PROGRESS.md`](PROGRESS.md) |

## Jak czytamy i aktualizujemy ten plan

- **Ten plik** = roadmapa i bramki. Statusy etapów: ⬜ nierozpoczęte, 🟡 w toku, ✅ ukończone, ⛔ zablokowane.
- **[`CHECKLIST.md`](CHECKLIST.md)** = szczegółowe zadania z ID (`TTS-03`, `MEM-05`…). To tam odhaczamy pracę.
- Po każdej sesji: aktualizacja checkboxów → wpis w [`PROGRESS.md`](PROGRESS.md) (data, co zrobione, decyzje, screenshoty, następny krok) → ewentualna korekta tego planu i [`DECISIONS.md`](DECISIONS.md).
- Każdy ukończony kamień milowy lub widoczna zmiana UI → zrzut ekranu do `.docs/screenshots/` + wpis w [`screenshots/README.md`](screenshots/README.md).

---

## 1. Roadmapa

| Etap | Cel | Status | Bramka demo (DoD) |
|---|---|---|---|
| **M0** | Fundamenty + spike ryzyka | 🟡 dokumentacja gotowa, kod przed startem | Sample Live2D w przezroczystym overlayu na Cinnamon/X11 + raport bake-offu TTS + wybrany silnik odpowiada przez lokalne API |
| **M1.1** | Rozmowa tekstem | ⬜ | Panel z 2 postaciami, przełączanie bez restartu; tekst → LLM (Ollama/Go) → dymek EN/PL/JA → japoński głos z klipu → lipsync/emocje na Live2D |
| **M1.2** | Głos i pamięć | ⬜ | PTT (PL/EN/JA) działa; fakt zapamiętany przed restartem jest odzyskany; podgląd/edycja/usuwanie pamięci w panelu |
| **M1.3** | VRM, przełączanie LLM, reakcje, autonomia | ⬜ | Sample VRM działa; OpenCode Go ↔ Ollama i modele zmieniane bez restartu; poke/drag/pat/idle; autonomia v1 z cooldownami i DND |
| **M1** | Cienki plaster wszystkiego | ⬜ | Wszystkie punkty z tabeli §3 przechodzą spisany test E2E; zmierzone p50/p95 latencji |
| **M2** | Naturalność | ⬜ | Ewaluacja 50 scenariuszy, character bible Kany, refy emocji + aizuchi, pamięć v2, autonomia v2, docelowy awatar |
| **M3** | Paczki i wygoda | ⬜ | Import/eksport paczek, edytor persony, inspektor mapowań, kreator głosu, AppImage/autostart, diagnostyka |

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
