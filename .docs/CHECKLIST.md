# Szczegółowa checklista implementacji

| Pole | Wartość |
|---|---|
| Ostatnia aktualizacja | 2026-12-28 |
| Bieżący etap | M0 — przed startem implementacji |
| Legenda | `[ ]` do zrobienia · `[~]` w toku · `[x]` zrobione · `[!]` zablokowane (z powodem) · `[-]` odłożone/odrzucone |

Zasady: każde zadanie ma ID `OBSZAR-NN`; ID używamy w commitach i w [`PROGRESS.md`](PROGRESS.md). Po ukończeniu zadania zmieniamy `[ ]` na `[x]` i dopisujemy wpis w dzienniku. Nowe zadania dodajemy na końcu swojej sekcji z kolejnym numerem (nie zmieniamy istniejących ID). Szczegóły wymagań: [`PROJECT.md`](PROJECT.md); kolejność i bramki: [`PLAN.md`](PLAN.md).

---

## A. Repozytorium, dokumentacja, proces

- [x] **DOC-01** Utworzyć prywatne repozytorium GitHub `kmk00/kmk00-charmy`, podpiąć `origin`, wypchnąć pierwszy commit. (2026-12-28)
- [x] **DOC-02** Struktura `.docs/`: `README.md`, `PROJECT.md`, `PLAN.md`, `CHECKLIST.md`, `PROGRESS.md`, `RESEARCH.md`, `DECISIONS.md`, `SETUP.md`, `screenshots/`.
- [x] **DOC-03** Root `README.md` i `.gitignore` (dane lokalne, modele, sekrety, zależności).
- [x] **DOC-04** Opisać w dokumentacji cały projekt, roadmapę M0–M3, szczegółową checklistę i zasady aktualizacji.
- [ ] **DOC-05** Ustalić licencję repozytorium (decyzja użytkownika; domyślnie brak licencji = wszystkie prawa zastrzeżone).
- [ ] **DOC-06** Utrzymywać rytuał końca sesji: checklista + `PROGRESS.md` + screenshoty + decyzje/research.
- [ ] **DOC-07** Uzupełnić `SETUP.md` i root `README.md` o realne komendy uruchomienia po M0.
- [ ] **DOC-08** Opisać konwencję commitów (Conventional Commits + ID zadania) w `CONTRIBUTING.md`.
- [ ] **DOC-09** Dodać `CHANGELOG.md` (Keep a Changelog) przed pierwszym wydaniem / kamieniem M1.

---

## B. Szkielet techniczny `[M0]`

- [ ] **CORE-01** Struktura monorepo: `apps/desktop/`, `services/core/`, `services/tts-*/`, `packs/companions/`, `tools/`, `scripts/`, `data/` (gitignored).
- [ ] **CORE-02** `services/core`: `uv` + Python 3.12 (`.python-version`), FastAPI, uvicorn, pydantic v2, structlog, pytest, ruff; komenda `uv run charmyd`.
- [ ] **CORE-03** `apps/desktop`: Electron + TypeScript + Vite + React; `npm run dev`; osobne wejście main/preload/renderer; CSP; `contextIsolation: true`, `nodeIntegration: false`.
- [ ] **CORE-04** Wspólny protokół WS v1 (`PROJECT.md` §4.3): definicje w `services/core/.../protocol.py` i `apps/desktop/src/shared/protocol.ts`; test zgodności kształtu zdarzeń.
- [ ] **CORE-05** Bezpieczeństwo lokalne: Core losuje port + token, zapisuje `data/runtime.json` (0600); WS akceptuje tylko po `hello` z tokenem; Electron czyta plik; obcy `Origin` odrzucany.
- [ ] **CORE-06** Logi strukturalne z `turn_id` i czasami; rotacja w `data/logs/`; brak sekretów w logach; `latency.jsonl`.
- [ ] **CORE-07** Skrypty: `scripts/dev.sh` (core + electron w watch), `scripts/run.sh`; endpoint `GET /health` w Core.
- [ ] **CORE-08** Jakość kodu: `ruff format/check`, `eslint` + `prettier`, wspólny `npm run check` / `scripts/check.sh`.
- [ ] **CORE-09** Testy: `pytest` (core) i `vitest` (desktop) z co najmniej jednym testem każdy; uruchamiane skryptem.
- [ ] **CORE-10** Zarządzanie procesami: Electron spawnuje Core (z tokenem/portem), czeka na `/health`, zamyka po `shutdown`; restart z backoffem po crashu; obsługa sytuacji „port zajęty”.

---

## C. Overlay i okna Electron `[M0]`

- [ ] **OVL-01** Okno overlay: `transparent`, `frame:false`, `alwaysOnTop:true`, `skipTaskbar:true`, `hasShadow:false`, `focusable:false`, `visibleOnAllWorkspaces:true`, przezroczyste tło HTML (`background: transparent`).
- [ ] **OVL-02** Click-through poza sylwetką: domyślnie `setIgnoreMouseEvents(true, {forward:true})`; renderer wykrywa hover nad sylwetką/dymkiem/interaktywnym paskiem → IPC `overlay.setInteractive(true/false)`; test „sticky” i powrotu po opuszczeniu.
- [ ] **OVL-03** Przeciąganie postaci: hold na sylwetce → okno idzie za kursorem; zapis pozycji per postać w `data/companions/<id>/overlay.json`; przywracanie; klamrowanie do obszaru roboczego monitora.
- [ ] **OVL-04** Tray: ikona, menu (Pokaż panel, Aktywna postać → lista, Wycisz 15/30/60 min, Ustawienia, Zakończ); zamknięcie panelu ukrywa do tray; „Zakończ” zamyka Core i workery.
- [ ] **OVL-05** Panel jako osobne okno (~960×680, ciemny motyw), otwierane przy starcie; przycisk ukrycia; zapamiętanie rozmiaru/pozycji.
- [ ] **OVL-06** Globalny hotkey PTT (keydown/keyup, `uiohook-napi` lub równoważne): działa bez fokusa overlayu, konfigurowalny, wykrywanie konfliktu; przechwytywanie klawisza w UI („naciśnij nowy skrót”).
- [ ] **OVL-07** Subtelny wskaźnik stanu (listening/thinking/speaking) dostępny dla sceny i dymka.
- [ ] **OVL-08** Test na Cinnamon/X11: przezroczystość, compositing, brak artefaktów, wymagane flagi Electron/GPU; wynik opisać w `RESEARCH.md`/`PROGRESS.md`.
- [ ] **OVL-09** Multi-monitor i skalowanie DPI: pozycjonowanie overlayu i dymka, klamrowanie do właściwego monitora.
- [ ] **OVL-10** Zrzut ekranu overlayu w `.docs/screenshots/` + wpis w indeksie.

---

## D. Spike głosu i bake-off TTS `[M0]`

- [ ] **TTS-01** `tools/voice/prep_ref.py`: normalizacja głośności, odszumienie, opcjonalna separacja wokalu (UVR5/MVSEP), eksport 16–24 kHz mono WAV + instrukcja w `SETUP.md`.
- [ ] **TTS-02** Pozyskać od użytkownika klip referencyjny (8–15 s, czysta mowa, transkrypt); do czasu dostarczenia przygotować klip testowy z karty modelu (niecommitowany).
- [ ] **TTS-03** Środowisko `services/tts-qwen` (uv, Python 3.12): Qwen3-TTS-12Hz-1.7B-Base i 0.6B-Base; skrypt syntezy z klipu referencyjnego; pomiar czasu startu.
- [ ] **TTS-04** Środowisko `services/tts-voxcpm` (uv): VoxCPM2; skrypt syntezy; pomiar.
- [ ] **TTS-05** Środowisko `services/tts-cosyvoice` (uv, Python 3.10): Fun-CosyVoice3-0.5B-2512; skrypt syntezy; pomiar.
- [ ] **TTS-06** Stały zestaw 8 zdań japońskich (neutralne, złośliwe, złe, miękkie, ekscytacja, długa kwestia) + 1–3 klipy referencyjne do testu.
- [ ] **TTS-07** `tools/voice/bakeoff.py`: generuje WAV-y, mierzy czas do pierwszego dźwięku, RTF, VRAM, zapisuje `data/voice-bakeoff/report.md` i próbki (poza repo, jeśli klip prywatny).
- [ ] **TTS-08** Odsłuch użytkownika (podobieństwo, naturalność, akcent/intonacja japońska, stabilność) → wybór silnika głównego i zapasowego w `DECISIONS.md`.
- [ ] **TTS-09** TTS worker wybranego silnika: lokalne HTTP `127.0.0.1` (`GET /health`, `POST /synthesize`, opcjonalnie `/warmup`, `/unload`), cache promptu klonu, zwalnianie VRAM, logi czasów.
- [ ] **TTS-10** Głos placeholder: wbudowany żeński głos japoński (Qwen3-TTS CustomVoice „Ono_Anna”) lub przykładowy klip — używany, gdy brak klipu użytkownika.
- [ ] **TTS-11** (opcjonalnie, po bake-offie) Drugi silnik TTS podłączony jako alternatywa wybierana w ustawieniach głosu.

---

## E. Pakiety companionów `[M1.1]`

- [ ] **PACK-01** Schemat paczki (`pack.yaml`, `avatar.yaml`, `events.yaml`) + walidacja Pydantic z czytelnymi błędami; reguła `romance` tylko przy `adult: true` i `canon: original`.
- [ ] **PACK-02** Loader paczek: skan `packs/companions/*`, scalanie z `data/settings.json` i `data/companions/<id>/settings.json`, cache i unieważnianie.
- [ ] **PACK-03** Paczka `kana`: `persona.md` (draft), `examples.jsonl` (min. 8), sample Live2D + `avatar.yaml`, głos placeholder, `autonomy: gentle`, `bubble: en`, powitanie; `relationship.mode: friend`.
- [ ] **PACK-04** Druga paczka testowa (oryginalna, dorosła, kontrastowa — propozycja: spokojna, uprzejma, nieco kuudere) z sample VRM; osobne ustawienia i pamięć; służy do testu przełączania.
- [ ] **PACK-05** Overrides ustawień per postać (język dymka, provider/model, głos, autonomia, awatar) zapisywane w `data/companions/<id>/settings.json`.
- [ ] **PACK-06** Miniatury kart: plik `thumbnail.png` lub generowana miniaturka; sensowny fallback.
- [ ] **PACK-07** Dokumentacja tworzenia paczki + przykład w `PROJECT.md` (aktualizacja, jeśli format się zmieni).
- [ ] **PACK-08** Walidacja granic w prompcie (np. Kana: bez romansu i treści seksualnych) + test promptu.

---

## F. Panel startowy i ustawienia `[M1.1]`

- [ ] **UI-01** Ekran startowy: siatka kart postaci (miniatura, imię, tagline, badge: język dymka / LLM / silnik głosu, oznaczenie „Aktywna”).
- [ ] **UI-02** Akcje karty: „Uruchom / Aktywuj”, „Ustawienia postaci”, „Otwórz folder paczki”.
- [ ] **UI-03** Ustawienia globalne — zakładki: Konta i API (klucz Go maskowany + test), Język dymka, Wejście (hotkey PTT, tryb ASR), Audio (mikrofon, wyjście, głośność), Autonomia (master, DND, budżety), Aplikacja (autostart, start z panelem, tray), Prywatność i dane, Silniki (status/health/VRAM).
- [ ] **UI-04** Ustawienia postaci — zakładki: Persona, Język dymka (dziedzicz/EN/PL/JA), Głos (profil, refy, transkrypt, test), Mózg (provider, model, temperatura, max linii, fallback, test), Awatar (typ, model, skala, pozycja, podgląd), Autonomia (poziom, triggery, cooldowny, aplikacje), Pamięć.
- [ ] **UI-05** Przełączanie aktywnej postaci z panelu i tray bez restartu; stan „ładowanie sceny”; obsługa błędu ładowania modelu.
- [ ] **UI-06** Persistencja ustawień: atomowy zapis, walidacja, `schemaVersion` + migracje; ustawienia przetrwają restart.
- [ ] **UI-07** Kreator pierwszego uruchomienia (onboarding): postać → mózg (Ollama/Go) → głos (placeholder/klip) → gotowe.
- [ ] **UI-08** Czytelne komunikaty błędów (brak klucza, 401/402/403/429, brak Ollama, brak silnika/modelu TTS, brak modelu awatara, brak mikrofonu) z podpowiedzią „co zrobić”.
- [ ] **UI-09** Spójny ciemny motyw, czytelne stany fokusu, obsługa klawiatury w panelu; teksty PL (ewentualnie EN).
- [ ] **UI-10** Zrzuty ekranu panelu (start, ustawienia globalne, ustawienia postaci, onboarding) w `.docs/screenshots/` + wpis w indeksie.

---

## G. Scena: Live2D `[M1.1]`

- [ ] **L2D-01** Interfejs `Stage` w TS (`PROJECT.md` §11.1) + fabryka backendów wg `avatar.type`; wspólne typy emocji/ruchów/stref.
- [ ] **L2D-02** Backend Live2D: `pixi-live2d-display` + Cubism Core, ładowanie sample modelu w overlayu, przezroczyste tło WebGL, obsługa błędów ładowania.
- [ ] **L2D-03** Idle: oddech, mruganie (losowe interwały + podwójne), delikatne kołysanie głowy; brak „zamrożenia” po zakończeniu ruchu.
- [ ] **L2D-04** Lipsync: tryb `vowels` (tekst JP → kana → samogłoski a/i/u/e/o rozłożone w czasie) + amplituda z WebAudio; tryb `amplitude`; przełącznik w ustawieniach; wygładzanie.
- [ ] **L2D-05** Emocje → wyrażenia/parametry wg `mapping.yaml` (neutral, happy, teasing, soft, annoyed, angry, sad, surprised, shy, thinking, pout); cross-fade; nieznana emocja → neutral.
- [ ] **L2D-06** Ruchy: greet, nod, laugh, tease, turn_away, pout, think — mapowanie na dostępne motiony sample; nieznany ruch ignorowany.
- [ ] **L2D-07** Strefy dotyku (head, cheek, body) z `mapping.yaml`; hover → interaktywne okno; zdarzenia `poke`/`pat`/`drag_start`/`drag_end` do Core.
- [ ] **L2D-08** Podgląd deweloperski parametrów/ekspresji modelu (lista parametrów, test wyrażeń) do tworzenia mapowań.
- [ ] **L2D-09** Dymek nad głową: pozycjonowanie względem modelu, ogonek, max-width, czytelność na jasnym/ciemnym tle, animacje pojawiania/zanikania, wskaźnik „thinking”.

## G2. Scena: VRM 3D `[M1.3]`

- [ ] **VRM-01** Backend VRM: three.js + `@pixiv/three-vrm`, renderer `alpha:true`, kamera, światło, pętla renderowania, obsługa utraty kontekstu WebGL.
- [ ] **VRM-02** Ładowanie sample VRM (VRM 0.x/1.0), spring bones, idle proceduralny (oddech, kołysanie, mruganie), czyszczenie zasobów przy `unload`.
- [ ] **VRM-03** Viseme `aa/ih/ou/ee/oh` z tego samego toru samogłosek + amplituda.
- [ ] **VRM-04** Ekspresje `happy/angry/sad/relaxed/surprised` mapowane z emocji; `lookAt` za kursorem (albo idle).
- [ ] **VRM-05** Ruchy: VRMA lub proceduralne (greet, nod, laugh, tease, turn_away, pout); `mapping.yaml`.
- [ ] **VRM-06** Strefy dotyku przez raycast/bounding (head, body); te same zdarzenia co Live2D.
- [ ] **VRM-07** Test przełączania Live2D ↔ VRM (dwie paczki) bez restartu; zrzut ekranu VRM w `.docs/screenshots/`.

---

## H. Tura rozmowy, LLM, dymek, TTS `[M1.1 → M1.3]`

- [ ] **TURN-01** Prompt odpowiedzi: format linii JSON (`ja`, `gloss`, `emotion`, `intensity`, `motion`), zasady długości, TTS-friendly japoński, zakaz didaskaliów; przykłady w prompcie.
- [ ] **TURN-02** Strumieniowy parser linii JSON: bufor, płotki markdown, naprawa typowych błędów, fallback tekstowy; pełne pokrycie testami jednostkowymi.
- [ ] **TURN-03** Polityka języków: wejście PL/EN/JA, odpowiedź zawsze `ja`, `gloss` w języku dymka (EN/PL/JA); instrukcja w prompcie zależna od ustawień; testy na 3 językach.
- [ ] **TURN-04** Orkiestrator tury: stany idle→listening→transcribing→thinking→speaking→idle; kolejka linii; anulowanie przy nowym wejściu; nowy `turnId`.
- [ ] **TURN-05** Pipeline TTS: linia N → worker → audio → kolejka w rendererze; prefetch N+1; pierwsza linia priorytetowo; brak wyścigów przy anulowaniu.
- [ ] **TURN-06** Dymek: pokazuje `gloss` (lub `ja` w trybie JA) zsynchronizowany z linią (typewriter), zmiana przy kolejnej linii, znika po ~1,5 s od końca; stan „myśli…”.
- [ ] **TURN-07** Odtwarzanie audio w rendererze (WebAudio): wybór urządzenia wyjścia, głośność, mute, analiza amplitudy dla lipsyncu, sprzątanie po turze.
- [ ] **TURN-08** (M2) Bank aizuchi / prerecordowanych krótkich reakcji; w M1.1 tylko interfejs/hak.
- [ ] **TURN-09** Obsługa błędów tury: timeout LLM, pusty strumień, błąd TTS, błąd sieci → komunikat + powrót do idle; log z `turnId`.
- [ ] **TURN-10** Telemetria: czasy (wejście→pierwszy token LLM→pierwsza linia→start TTS→pierwszy dźwięk→koniec), rozmiary promptu; `latency.jsonl` + podsumowanie.

### H2. Providerzy LLM `[M1.1 / M1.3]`

- [ ] **LLM-01** Interfejs `LLMProvider` (streaming, opcje, błędy) + wspólny format wiadomości; rejestr profili.
- [ ] **LLM-02** Provider Ollama: `http://127.0.0.1:11434/v1`, streaming, timeout, lista modeli z `/api/tags`, obsługa „Ollama nie działa”.
- [ ] **LLM-03** Provider OpenCode Go: endpoint z dokumentacji Go, Bearer key, nagłówek `x-opencode-session` (stabilny per rozmowa/postac), własny User-Agent, streaming; mapowanie błędów 401/402/403/429/5xx na komunikaty.
- [ ] **LLM-04** Lista modeli i „Testuj połączenie” w panelu (Go i Ollama); maskowanie klucza; zapis klucza w `data/secrets.json` (0600).
- [ ] **LLM-05** Wybór providera + modelu per postać; zmiana obowiązuje od następnej tury bez restartu; zapis w ustawieniach postaci.
- [ ] **LLM-06** Fallback (opcjonalny): lista profili zapasowych; przełączenie przy błędzie przed pierwszym tokenem + informacja w UI.
- [ ] **LLM-07** Wywołania pomocnicze: memory extractor i autonomy director (krótki JSON, własne timeouty, nie blokują odpowiedzi).
- [ ] **LLM-08** Prompt builder: warstwy 1–7 z `PROJECT.md` §7.1, budżety tokenów, przycinanie historii/pamięci, cache prefiksu (jeśli wspierany).
- [ ] **LLM-09** Testy jakości formatu i persony na 2–3 modelach Go i 2–3 lokalnych; wyniki w `data/evals/` i `DECISIONS.md`.

---

## I. Push-to-talk i ASR `[M1.2]`

- [ ] **ASR-01** Hold-to-talk: `ptt.start` (hotkey w dół) → wskaźnik „słucham”, `ptt.stop` (hotkey w górę) → wysyłka; krótkie kliknięcia (<300 ms) ignorowane.
- [ ] **ASR-02** Nagrywanie dźwięku po stronie Core (`sounddevice`/PipeWire) z konfigurowalnym urządzeniem wejścia; bufor → WAV; czyszczenie plików tymczasowych; brak sprzężenia z własnym głosem (mikrofon nie słucha w trakcie mówienia postaci — kolejka/„half-duplex”).
- [ ] **ASR-03** Worker ASR: `faster-whisper large-v3-turbo`, int8, wybór urządzenia (GPU/CPU) zależny od aktywnego profilu; lazy start; `/health`.
- [ ] **ASR-04** Język: auto-detekcja PL/EN/JA z progiem pewności; fallback do języka domyślnego z ustawień dla krótkich wypowiedzi; wymuszenie języka (auto/pl/en/ja) w ustawieniach globalnych.
- [ ] **ASR-05** Błędy: brak mikrofonu/uprawnień, puste nagranie, timeout, błąd workera → komunikat, powrót do idle.
- [ ] **ASR-06** Log latencji: koniec PTT → transkrypcja → pierwszy dźwięk (do `latency.jsonl`).
- [ ] **ASR-07** Test jakości na 5 zdaniach PL, 5 EN, 5 JA; wyniki i uwagi w `PROGRESS.md`.

---

## J. Pamięć `[M1.2]`

- [ ] **MEM-01** `data/companions/<id>/memory.db` + migracje (`PRAGMA user_version`), WAL, kopia przy starcie.
- [ ] **MEM-02** Tabele: `sessions`, `turns`, `facts`, `episodes`, `open_loops`, `state` + `facts_fts`, `episodes_fts` (FTS5); repozytorium w kodzie + testy.
- [ ] **MEM-03** Pamięć krótkotrwała: ostatnie N tur + streszczenie bieżącej sesji aktualizowane co X tur i na koniec sesji.
- [ ] **MEM-04** Retrieval: FTS5 + embeddingi (`fastembed`, wielojęzyczny model na CPU, cosine w numpy), wagi trafność/świeżość/ważność/pewność, top-k, limit tokenów, brak duplikatów.
- [ ] **MEM-05** Zapis po turze: memory extractor → walidacja JSON → deduplikacja → fakty/epizody/wątki; sprzeczny fakt zamyka poprzedni (`valid_to`); źródło `turn_id`.
- [ ] **MEM-06** Stan relacji i nastroju (`affinity`, `trust`, `annoyance`, `energy`, `valence`): delta z ekstraktora + reguły; wpływ na prompt i domyślny wyraz twarzy; trwałość.
- [ ] **MEM-07** Otwarte wątki: tworzenie, domykanie, zaległe wątki trafiają do promptu i dyrektora autonomii.
- [ ] **MEM-08** Konsolidacja: na koniec sesji (bezczynność > 10 min / zamknięcie) i przy starcie; streszczenie sesji, scalanie, wygaszanie; log.
- [ ] **MEM-09** Zasady promptu: nie recytuj pamięci, nie wymyślaj wspomnień, ufaj nowszym faktom; testy scenariuszowe.
- [ ] **MEM-10** UI pamięci: fakty, epizody, wątki, stan relacji (podgląd + reset), wyszukiwanie, edycja, usuwanie, eksport JSON, „Wyczyść wszystko” z potwierdzeniem.
- [ ] **MEM-11** Testy: „przedstaw się → restart → pytanie”; brak przecieków między postaciami (mock LLM zapisuje prompty); usunięcie wpisu znika z promptu.
- [ ] **MEM-12** Prywatność: pliki 0600, brak embeddingów w API, do promptu tylko wybrane wpisy; sekcja „Pamięć” w audycie `QA-08`.

---

## K. Reakcje i autonomia `[M1.3]`

- [ ] **AUTO-01** Zdarzenia interakcji z overlayu: poke (head/cheek/body), pat (licznik w oknie 1,5 s), drag_start/drag_end, idle; wysyłane do Core.
- [ ] **AUTO-02** Reakcje natychmiastowe z `events.yaml`: min. 3 warianty na strefę, losowanie bez powtórek, emocja + ruch + głos (przez TTS), cooldown per strefa; bez udziału LLM.
- [ ] **AUTO-03** Kontekst X11/MPRIS: aktywna aplikacja (klasa + tytuł), bezczynność użytkownika, pora dnia, muzyka (`playerctl metadata`), start aplikacji; degradacja przy braku narzędzi.
- [ ] **AUTO-04** Silnik autonomii: tick 30–60 s + zdarzenia; filtr reguł (master, DND, poziom, trigger, cooldown, budżet godzinowy/dzienny, wyciszone aplikacje); log decyzji `autonomy.jsonl`.
- [ ] **AUTO-05** Dyrektor: krótki prompt z kontekstem, stanem i wątkami → `{"speak": false}` albo linia odpowiedzi; domyślna cisza, limit długości, własny timeout.
- [ ] **AUTO-06** Triggery v1: startup greeting, return, idle, late_night, active_app (lista aplikacji), music (opcjonalnie), open_loop; cooldowny wg `PROJECT.md` §12.1.
- [ ] **AUTO-07** Ustawienia per postać: poziom (off/gentle/active), włączniki triggerów, cooldowny, lista aplikacji, muzyka on/off; zapis i natychmiastowe działanie.
- [ ] **AUTO-08** Tray: DND 15/30/60 min, „Wycisz” (tylko reakcje wizualne), wskaźnik aktywnej autonomii/DND; automatyczne DND (opcjonalnie pełny ekran).
- [ ] **AUTO-09** Test „nie irytuje”: symulacja 30–60 min pracy → brak lawiny; podgląd ostatnich decyzji autonomii w panelu („dlaczego się odezwała / milczała”).
- [ ] **AUTO-10** (M2) Opcjonalny podgląd ekranu: opt-in per postać, wyraźny wskaźnik, zrzut na żądanie → lokalny model wizyjny lub API z ostrzeżeniem; domyślnie wyłączone.

---

## L. Testy, jakość, E2E `[M1]`

- [ ] **QA-01** Testy jednostkowe: parser linii, polityka języków, walidacja paczek, pamięć (zapis/dedupe/retrieval/sprzeczności), reguły autonomii, mapowanie ustawień.
- [ ] **QA-02** Test integracyjny Core: mock LLM/TTS/ASR → pełna tura przez WS → poprawna kolejność zdarzeń, anulowanie, błąd providera → fallback.
- [ ] **QA-03** Smoke test Electron (vitest/Playwright lub skrypt): start panelu, aktywacja postaci, brak błędów w konsoli; test ładowania sample Live2D i VRM.
- [ ] **QA-04** Spisać i przejść E2E M1 (scenariusze S1–S11 z `PROJECT.md` §2) na żywo; wynik w `PROGRESS.md` + zrzuty ekranu.
- [ ] **QA-05** `tools/reports/latency_report.py`: p50/p95 dla „tekst → pierwszy dźwięk” i „koniec PTT → pierwszy dźwięk” z `latency.jsonl`; porównanie z NFR-01.
- [ ] **QA-06** Test przełączania postaci (2 × w sesji) i restartu: pamięć osobno, ustawienia zachowane, brak wycieków VRAM (logi unload).
- [ ] **QA-07** Test błędów: brak internetu, zły klucz, wyłączona Ollama, brak silnika TTS, brak mikrofonu, uszkodzony plik modelu → brak crasha, czytelny komunikat.
- [ ] **QA-08** Audyt prywatności: `git grep`/skan repo pod kątem kluczy, WAV-ów, DB; `git status` czysty; WS tylko loopback; logi bez sekretów i bez pełnych tytułów okien.
- [ ] **QA-09** Zrzuty ekranu wszystkich kamieni milowych w `.docs/screenshots/` + aktualny indeks i wpisy w `PROGRESS.md`.
- [ ] **QA-10** Uzupełnić `SETUP.md` o aktualne komendy i znane problemy (Cinnamon/X11, GPU, wersje Pythona).

---

## M. M2 — Naturalność

- [ ] **M2-01** Character bible Kany + `persona.md` v1 (tożsamość, wartości, lęki, styl mówienia, granice, relacja); przegląd japońskiego rejestru.
- [ ] **M2-02** 20+ przykładów dobrych i złych odpowiedzi (JP + gloss EN/PL, emocje, ruchy) + zasady „naturalności” z `PROJECT.md` §7.3.
- [ ] **M2-03** Ewaluacja persony: 50 scenariuszy, skrypt + raport metryk (asystent-speak, powtarzalność, OOC, długość, kontekst, pamięć); porównanie 2–3 modeli.
- [ ] **M2-04** Stany postaci (mood/energy/affinity) z opisem wpływu na ton, długość i wyraz twarzy; testy stabilności.
- [ ] **M2-05** Reżyseria głosu: kilka refów (neutral/teasing/angry/soft) wybieranych po `emotion`; testy odsłuchowe; ewentualnie drugi silnik TTS.
- [ ] **M2-06** Bank aizuchi/reakcji (JP, per głos) + odtwarzanie natychmiastowe zamiast TTS dla krótkich wtrętów.
- [ ] **M2-07** Pamięć v2: wagi i wygaszanie, sprzeczności, konsolidacja nocna, otwarte wątki w autonomii; zestaw testów trafności.
- [ ] **M2-08** Autonomia v2: dyrektor z historią decyzji, tryby skupienia (praca/gra/film), inteligentniejsze triggery i antycypacja.
- [ ] **M2-09** Opcjonalny podgląd ekranu (opt-in) z lokalnym modelem wizyjnym lub API + wyraźnym wskaźnikiem.
- [ ] **M2-10** Docelowy awatar Kany: VRM z VRoid Studio albo zlecony Live2D; mapowanie, więcej ruchów, strefy dotyku, testy.
- [ ] **M2-11** Zrzuty ekranu M2 + aktualizacja dokumentacji i metryk.

---

## N. M3 — Paczki i wygoda

- [ ] **M3-01** Import/eksport paczek (zip + manifest, walidacja, podgląd, blokada prywatnych głosów).
- [ ] **M3-02** Edytor persony w UI (pola, przykłady, test promptu).
- [ ] **M3-03** Pełny inspektor mapowań awatara (Live2D/VRM) z podglądem na żywo.
- [ ] **M3-04** Kreator dodawania głosu: klip → normalizacja/separacja → auto-transkrypt → test syntezy → profil głosu.
- [ ] **M3-05** Drugi silnik TTS wybierany w ustawieniach głosu.
- [ ] **M3-06** Pakowanie: AppImage/deb + desktop entry + autostart; skrypty instalacji środowisk `uv`.
- [ ] **M3-07** Diagnostyka: ekran zdrowia (silniki, modele, dysk, VRAM), eksport logów bez sekretów.
- [ ] **M3-08** Backupy/eksport pamięci wszystkich postaci; import.
- [ ] **M3-09** Dokumentacja użytkownika (README, SETUP, FAQ) + `CHANGELOG.md`.
