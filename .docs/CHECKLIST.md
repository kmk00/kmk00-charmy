# Szczegółowa checklista implementacji

| Pole | Wartość |
|---|---|
| Ostatnia aktualizacja | 2026-12-28 (Sesja 2 + follow-up) |
| Bieżący etap | M1 — pionowy wycinek działa (M1.1 ✅, M1.2 🟡, M1.3 🟡) |
| Legenda | `[ ]` do zrobienia · `[~]` w toku / częściowo · `[x]` zrobione · `[!]` zablokowane (z powodem) · `[-]` odłożone/odrzucone |

Zasady: każde zadanie ma ID `OBSZAR-NN`; ID używamy w commitach i w [`PROGRESS.md`](PROGRESS.md). Po ukończeniu zadania zmieniamy `[ ]` na `[x]` i dopisujemy wpis w dzienniku. Nowe zadania dodajemy na końcu swojej sekcji z kolejnym numerem (nie zmieniamy istniejących ID). Szczegóły wymagań: [`PROJECT.md`](PROJECT.md); kolejność i bramki: [`PLAN.md`](PLAN.md).

---

## A. Repozytorium, dokumentacja, proces

- [x] **DOC-01** Utworzyć prywatne repozytorium GitHub `kmk00/kmk00-charmy`, podpiąć `origin`, wypchnąć pierwszy commit. (2026-12-28)
- [x] **DOC-02** Struktura `.docs/`: `README.md`, `PROJECT.md`, `PLAN.md`, `CHECKLIST.md`, `PROGRESS.md`, `RESEARCH.md`, `DECISIONS.md`, `SETUP.md`, `CONTRACT.md`, `screenshots/`.
- [x] **DOC-03** Root `README.md` i `.gitignore` (dane lokalne, modele, sekrety, zależności).
- [x] **DOC-04** Opisać w dokumentacji cały projekt, roadmapę M0–M3, szczegółową checklistę i zasady aktualizacji.
- [ ] **DOC-05** Ustalić licencję repozytorium (decyzja użytkownika; domyślnie brak licencji = wszystkie prawa zastrzeżone).
- [x] **DOC-06** Utrzymywać rytuał końca sesji: checklista + `PROGRESS.md` + screenshoty + decyzje/research. (sesja 1 wykonana; opis w `CONTRIBUTING.md`)
- [x] **DOC-07** Uzupełnić `SETUP.md` i root `README.md` o realne komendy uruchomienia po M0. (SETUP, README i `scripts/{run,dev,check,shoot}.sh`; `check.sh` przechodzi)
- [x] **DOC-08** Opisać konwencję commitów (Conventional Commits + ID zadania) w `CONTRIBUTING.md`. (dodano `CONTRIBUTING.md` z konwencjami, zasadami prywatności i rytuałem końca sesji)
- [ ] **DOC-09** Dodać `CHANGELOG.md` (Keep a Changelog) przed pierwszym wydaniem / kamieniem M1. (nadal otwarte po Sesji 2)
- [x] **DOC-10** Dedykowany subagent `docs-screenshots` (`.opencode/agents/docs-screenshots.md`): każdą nową rzecz screenshotuje, składa overlay na ciemne tło, zapisuje PNG w `.docs/screenshots/` i osadza w `.docs/screenshots/README.md` oraz podglądzie root `README.md` (widoczne na GitHubie). (2026-12-28)

---

## B. Szkielet techniczny `[M0]`

- [x] **CORE-01** Struktura monorepo: `apps/desktop/`, `services/core/`, `services/tts-*/`, `packs/companions/`, `tools/`, `scripts/`, `data/` (gitignored). (ASR i tak żyje w core; katalog `services/asr` niepotrzebny)
- [x] **CORE-02** `services/core`: `uv` + Python 3.12 (`.python-version`), FastAPI, uvicorn, pydantic v2, structlog, pytest, ruff; komenda `uv run --project services/core charmyd`.
- [x] **CORE-03** `apps/desktop`: Electron 45 + TypeScript + Vite 8 + React 19; build przez `npm run build:main && vite build`, start `npx electron .`; `npm run dev` przygotowany, ale zweryfikowano ścieżkę produkcyjną.
- [x] **CORE-04** Wspólny protokół WS v1 (`PROJECT.md` §4.3, `CONTRACT.md` §3): `services/core/.../protocol` i `apps/desktop/src/shared/protocol.ts`; zweryfikowany w testach core i w przebiegu E2E Electrona.
- [x] **CORE-05** Bezpieczeństwo lokalne: Core losuje port + token, zapisuje `data/runtime.json` (0600); WS akceptuje tylko po `hello` z tokenem; obcy token → zamknięcie 4401.
- [x] **CORE-06** Logi strukturalne z `turn_id` i czasami; rotacja w `data/logs/`; `latency.jsonl`; brak sekretów w logach.
- [x] **CORE-07** Skrypty: `scripts/dev.sh`, `scripts/run.sh`, `scripts/check.sh`, `scripts/shoot.sh`; endpoint `GET /health` działa. (`dev.sh` przygotowany, główna ścieżka `run.sh`/`start:fast` zweryfikowana)
- [~] **CORE-08** Jakość kodu: `scripts/check.sh` uruchamia pytest + `tsc --noEmit` + build; brak eslint/prettier.
- [~] **CORE-09** Testy: `pytest` core — 106 passed, 1 skipped (po Sesji 2; doszły testy `tts` cache, `llm.models`, `pat` po `poke`, mapowania 401/404 OpenCode, pełna persona i limit przykładów w prompcie); brak testów `vitest`/smoke w desktopie.
- [~] **CORE-10** Zarządzanie procesami: Electron spawnuje Core przez `uv run --project services/core charmyd`, czeka na `/health` (do 120 s), zamyka po `before-quit`; brak automatycznego restartu z backoffem po crashu.

---

## C. Overlay i okna Electron `[M0]`

- [x] **OVL-01** Okno overlay: `transparent`, `frame:false`, `alwaysOnTop:true` (`screen-saver`), `skipTaskbar:true`, `hasShadow:false`, `focusable:false`, `visibleOnAllWorkspaces:true`; zrzuty mają kanał alfa.
- [x] **OVL-02** Click-through poza sylwetką: polling kursora w main → `elementFromPoint` + `stage.hitTest` → `setIgnoreMouseEvents`; zweryfikowane prawdziwym kursorem X11 (`xdotool`) w scenariuszu `interact` (poke/pat/drag trafiają w strefy, zrzuty `M1-13`…`M1-15`).
- [x] **OVL-03** Przeciąganie postaci: IPC `overlay:drag` + zapis `data/overlay-position.json`; zweryfikowane w scenariuszu `interact` (`xdotool` drag przesunął okno o -30,-9 px i wywołał reakcję `react`).
- [~] **OVL-04** Tray: ikona, menu (panel, pokaż/ukryj, DND 30 min, zakończ); zaimplementowane, niezweryfikowane wizualnie na Cinnamon.
- [x] **OVL-05** Panel jako osobne okno 1120×740, ciemny motyw, otwierane przy starcie, „Ukryj” chowa do tray.
- [x] **OVL-06** Globalny hotkey PTT (uiohook-napi): startuje, F9 zarejestrowany (keycode 67), konfigurowalny w panelu; `xdotool keydown/keyup F9` uruchamia nagrywanie i wysyła `ptt.audio` do rdzenia (scenariusz `ptt`, tury `turn-1…turn-8`); przycisk 🎤 na toolbarze działa tak samo (zrzut awatara pod prawdziwym kursorem nadal do sprawdzenia ręcznie).
- [x] **OVL-07** Wskaźnik stanu w dymku: „Słucham…”, „Zapisuję…”, „Myśli…”, linia z paskiem postępu.
- [~] **OVL-08** Test na Cinnamon/X11: przezroczystość, render i interakcje (poke/pat/drag przez `xdotool`) potwierdzone zrzutami; nadal do sprawdzenia ręcznie tray i toolbar pod prawdziwym kursorem.
- [~] **OVL-09** Multi-monitor i DPI: klamrowanie pozycji do monitora zaimplementowane; brak testu na dwóch monitorach.
- [x] **OVL-10** Zrzuty overlayu w `.docs/screenshots/` + indeks.

---

## D. Spike głosu i bake-off TTS `[M0]`

- [x] **TTS-01** `tools/voice/prep_ref.py`: cięcie, loudnorm, mono 24 kHz PCM16 (ffmpeg); opis w `tools/voice/README.md`.
- [~] **TTS-02** Klip referencyjny użytkownika — oczekuje na dostarczenie; na razie placeholder `data/voices/placeholder/ref_ja.wav` + transkrypt (8,32 s, wygenerowany z Ono_Anna).
- [x] **TTS-03** Środowisko `services/tts-qwen` (uv, Python 3.12): Qwen3-TTS 0.6B i 1.7B (CustomVoice + Base), skrypty syntezy; zweryfikowane na RTX 5070 Ti.
- [x] **TTS-04** Środowisko `services/tts-voxcpm` (VoxCPM2): `pyproject.toml`/`uv.lock` (voxcpm 2.0.3, torch 2.11.0+cu130), worker `/health`, `/synthesize`, `/synthesize_stream` (CHARMY_STREAM_V1), `/unload`, `bench.py` (suite `required` 5/5, `bakeoff` 7/8 — 08_long OOM na 16 GB); zmierzone RTF ~0,347, 48 kHz, VRAM ~6,9 GB. (2026-12-28)
- [ ] **TTS-05** Środowisko `services/tts-cosyvoice` (Fun-CosyVoice3) — nie rozpoczęte.
- [x] **TTS-06** Stały zestaw 8 zdań japońskich w `tools/voice/bakeoff.py` + klip referencyjny.
- [~] **TTS-07** `tools/voice/bakeoff.py`: silnik `qwen` działa (clone/custom, WAV + `timings*.json` + `report*.md`); VoxCPM2 mierzony osobnym `services/tts-voxcpm/bench.py` (te same 8 zdań bake-offu); hook `voxcpm2`/`cosyvoice` w `bakeoff.py` nadal `NotImplementedError`.
- [~] **TTS-08** Tymczasowo wybrany Qwen3-TTS 0.6B (CustomVoice „Ono_Anna” jako placeholder; Base dla klonu); VoxCPM2 dostępny jako alternatywa (benchmark `required` 5/5 i `bakeoff` 7/8, RTF ~0,347, streaming TTFA ~39 ms; przełączenie na żywo qwen→voxcpm2→qwen działa, cache 0,01 s; streaming wpięty w Core/Desktop — TTFA od linii 2–50 ms, cache 1 chunk); odsłuch 0.6B vs 1.7B vs VoxCPM2 i finalny wybór po klipie użytkownika — niewykonane.
- [x] **TTS-09** TTS worker: `GET /health`, `POST /synthesize`, `POST /unload`, cache promptu klonu, leniwy spawn z Core, `X-Synth-Ms`, PCM16 24 kHz mono.
- [x] **TTS-10** Głos placeholder: Qwen3-TTS CustomVoice „Ono_Anna” działa (health `tts ok`, realne audio w E2E).
- [x] **TTS-11** Drugi silnik TTS jako alternatywa: VoxCPM2 wybierany per postać (`voice.engine=voxcpm2` w panelu „Głos”), Core przełącza workery i zwalnia VRAM poprzedniego; integracja z Core + panel (zrzut `M1-12`).
- [x] **TTS-12** Cache dyskowy TTS w Core (`data/tts-cache/<hash>.wav`, klucz payload+engine+model+mtime klipu; `CHARMY_TTS_CACHE=0` wyłącza) — powitania/reakcje/powtórzone linie startują natychmiast bez workera; test `test_tts_disk_cache_serves_repeated_line_without_worker_call`; strumień VoxCPM2 składa WAV do tego samego cache, a trafienie wraca jako 1 chunk z `cached: true` (13–14 ms na żywo).
- [x] **TTS-13** Streaming TTS end-to-end (VoxCPM2): `TTSManager.stream()` parsuje `CHARMY_STREAM_V1` (`/synthesize_stream`), Core emituje `audio.stream.start/chunk/end/error` zamiast `audio.line` (`CHARMY_TTS_STREAM=0` wyłącza), Desktop odtwarza PCM16 od pierwszego chunku (planowanie chunków w WebAudio, lipsync, fallback do dymku przy błędzie). Testy: ramki/cache/ramię błędu + pełna tura WS; na żywo: OpenCode Go deepseek (pierwsza linia 1,76 s → pierwszy chunk 1,81 s, TTFA 47 ms; 87 chunków), mock (TTFA 9–14 ms), cache (13 ms, 1 chunk), Electron `scenario=stream` ze zrzutem w trakcie strumienia (`capturedWhileStreaming=true`) i 0 `audio.line`; zrzuty `M1-21`…`M1-23`.
- [x] **TTS-14** Refy emocji VoxCPM2 (M2-05, podstawa): `tools/voice/emotion_refs.py` generuje 4 placeholderowe refy (neutral/teasing/angry/soft) przez Qwen3-TTS 1.7B z `instruct` + normalizacja `prep_ref.py` i waliduje w VoxCPM2 (warm TTFA 31,6–33,5 ms, RTF 0,364–0,370, ASR CER 0,000, 4/4 OK); Core (`build_synthesize_payload(..., emotion=..., data_dir=...)`) wybiera ref po `emotion` linii wg `EMOTION_REF_BUCKETS` (VoxCPM2, bez jawnego klonu; brak plików → placeholder, jawny klon pierwszy); testy payloadu + tura WS; na żywo mock→VoxCPM2: linie thinking/teasing z różnymi refami i osobnymi wpisami cache, 0 błędów.

---

## E. Pakiety companionów `[M1.1]`

- [x] **PACK-01** Schemat paczki + walidacja Pydantic z czytelnymi błędami; reguła `romance` tylko przy `adult: true` i `canon: original`; testy.
- [x] **PACK-02** Loader: skan `packs/companions/*`, scalanie z `data/settings.json` i `data/companions/<id>/settings.json`, cache i unieważnianie.
- [x] **PACK-03** Paczka `kana`: `persona.md` (131 linii), `examples.jsonl` (14), `events.yaml` (24 warianty), sample Live2D `haru`, placeholder voice, autonomia gentle, dymek EN.
- [x] **PACK-04** Paczka `shiori` (oryginalna, dorosła Kurose Shiori, VRM `vrm-sample` → VRoid AvatarSample_A): `persona.md` (120 linii), 14 przykładów, 20 wariantów reakcji, osobna pamięć.
- [x] **PACK-05** Overrides per postać (język dymka, provider/model, głos, autonomia) w `data/companions/<id>/settings.json`.
- [~] **PACK-06** Karty mają stylowe monogramy; obsługa `thumbnail.png` i generowanych miniatur — do zrobienia.
- [~] **PACK-07** Format opisany w `PROJECT.md`/`CONTRACT.md`; `avatar.yaml`/`profile.yaml` z dokumentacji nie są jeszcze używane (mapowania i głos są w kodzie/paczkach) — uzgodnić dokumentację z kodem.
- [x] **PACK-08** Walidacja granic w prompcie + testy (`romance`/`adult`/`canon`).

---

## F. Panel startowy i ustawienia `[M1.1]`

- [x] **UI-01** Ekran startowy: siatka kart (monogram, imię, tagline, badge: dymek/LLM/głos/relacja, „na pulpicie”).
- [x] **UI-02** Akcje karty: „Uruchom / Aktywna”, „Ustawienia postaci”.
- [~] **UI-03** Ustawienia globalne: Ogólne (język dymka, ASR, PTT), Mózg i API (klucz, endpoint), Autonomia (master, mute, DND, budżety), Silniki, Prywatność. Brakuje wyboru urządzeń audio i pól autostart/tray.
- [x] **UI-04** Ustawienia postaci: Persona (podgląd), Dymek, Głos, Mózg, Autonomia (poziom, triggery, aplikacje), Pamięć (stan, fakty, epizody, wątki, edycja/usuwanie/reset/kopiuj JSON).
- [x] **UI-05** Przełączanie aktywnej postaci z panelu/tray (WS) bez restartu; overlay ładuje nowy awatar i wysyła `stage.ready`; komunikat błędu przy nieudanym ładowaniu.
- [x] **UI-06** Persistencja ustawień: atomowy zapis, walidacja, `schemaVersion`, przetrwanie restartu.
- [~] **UI-07** Onboarding: na razie banery i podpowiedzi (brak klucza → „Dodaj klucz”, Ollama domyślna); kreatora 3-krokowego brak.
- [x] **UI-08** Czytelne komunikaty błędów (błąd LLM/TTS/brak połączenia) przez `error`/`toast` + panel/overlay.
- [~] **UI-09** Ciemny motyw i fokus działają; brak audytu dostępności i wersji EN.
- [x] **UI-10** Zrzuty panelu (start, pamięć, globale, switched) w `.docs/screenshots/` + indeks.

---

## G. Scena: Live2D `[M1.1]`

- [x] **L2D-01** Interfejs `Stage` w TS + fabryka backendów wg `avatar.type`; wspólne typy emocji/ruchów/stref.
- [x] **L2D-02** Backend Live2D: `pixi-live2d-display/cubism4` + Cubism Core, sample Haru, przezroczyste tło WebGL, obsługa błędów ładowania.
- [x] **L2D-03** Idle: oddech, mruganie (własny state machine + auto EyeBlink), ruch modelu; brak „ghost arms” po usunięciu ręcznego `motion('Idle')`.
- [x] **L2D-04** Lipsync: samogłoski z japońskiego tekstu (kana → a/i/u/e/o) + obwiednia amplitudy z WebAudio; waga otwarcia per samogłoska; wygładzanie; po zakończeniu usta wracają do zera.
- [x] **L2D-05** Emocje → nadpisywanie parametrów twarzy w `beforeModelUpdate` (11 emocji, cross-fade, intensywność).
- [x] **L2D-06** Ruchy proceduralne: greet, nod, shake, laugh, tease, turn_away, pout, think (obroty głowy/ciała + oczy).
- [x] **L2D-07** `hitTest` stref head/cheek/body zaimplementowany; wysyłanie `interaction` (poke/pat/drag) zweryfikowane prawdziwym kursorem `xdotool` (scenariusz `interact`: poke w policzek, drag za ciało, 3 szybkie kliknięcia w głowę = pat; zrzuty `M1-13`…`M1-15`).
- [ ] **L2D-08** Inspektor parametrów/ekspresji modelu — nie rozpoczęty (mapowanie emocji jest w kodzie).
- [x] **L2D-09** Dymek nad głową: pozycjonowanie, ogonek, max-width, czytelność, animacja, typewriter, pasek postępu, wskaźniki stanu.

## G2. Scena: VRM 3D `[M1.3]`

- [x] **VRM-01** Backend VRM: three 0.188 + `@pixiv/three-vrm` 3.7, renderer `alpha:true`, kamera, światła, pętla renderowania.
- [~] **VRM-02** Ładowanie VRM 0.x/1.0, spring bones, proceduralny idle (kołysanie, mruganie), czyszczenie zasobów; materiały VRM 0.x z teksturami w `materialProperties` są przebudowywane na unlit `MeshBasicMaterial` (12/12 w AvatarSample_A).
- [x] **VRM-03** Viseme `aa/ih/ou/ee/oh` z toru samogłosek + amplituda.
- [x] **VRM-04** Ekspresje `happy/angry/sad/relaxed/surprised` mapowane z emocji + `blink`; `lookAt` za kursorem.
- [~] **VRM-05** Ruchy proceduralne (greet, nod, laugh, tease, turn_away, pout, think); `idle_loop.vrma` wyłączony (niezgodny rig), VRMA do ponownego podejścia.
- [~] **VRM-06** `hitTest` przez projekcję punktów (head/cheek/body) zaimplementowany; wymaga testu kliknięć.
- [x] **VRM-07** Przełączanie Live2D ↔ VRM bez restartu; zrzut VRM w `.docs/screenshots/`.

---

## H. Tura rozmowy, LLM, dymek, TTS `[M1.1 → M1.3]`

- [x] **TURN-01** Prompt odpowiedzi: format linii JSON, zasady długości, TTS-friendly japoński, zakaz didaskaliów, przykłady.
- [x] **TURN-02** Strumieniowy parser linii JSON: płotki, naprawa, fallback tekstowy; pełne pokrycie testami.
- [x] **TURN-03** Polityka języków: wejście PL/EN/JA, odpowiedź zawsze `ja`, `gloss` w języku dymka (EN/PL/JA) — zweryfikowane na PL→EN; testy core.
- [x] **TURN-04** Orkiestrator tury: stany, kolejka linii, anulowanie przy nowym wejściu, nowy `turnId`; testy.
- [x] **TURN-05** Pipeline TTS: linia → worker → audio → kolejka w rendererze; pierwsza linia priorytetowo; brak wyścigów przy anulowaniu.
- [x] **TURN-06** Dymek: `gloss` zsynchronizowany z linią (typewriter kończony na ~78%), znika ~1,6 s po końcu; stan „myśli…”.
- [x] **TURN-07** Odtwarzanie WebAudio: `decodeAudioData`, AnalyserNode dla amplitudy, sprzątanie po linii, barge-in przy nowym wejściu.
- [ ] **TURN-08** Bank aizuchi / prerecordowanych reakcji — M2.
- [x] **TURN-09** Obsługa błędów tury: `error`/`toast`, powrót do idle; błąd TTS nie przerywa tury (`audio.none`).
- [x] **TURN-10** Telemetria: `latency.jsonl` z `t_llm_first`, `t_first_line`, `t_tts_first`, `t_audio_sent`, `t_end`.
- [x] **TURN-11** Budżet promptu po ewaluacji (Sesja 2): `MAX_PERSONA_CHARS=20000` (pełna character bible Kany 12,7 tys. znaków nie jest już ucinana), `MAX_EXAMPLES=20` (wszystkie 14 przykładów paczki trafia do promptu), instrukcje „nie powtarzaj linii z przykładów/wcześniejszych odpowiedzi” i „trzymaj zaimki/rejestr postaci”; testy `test_prompts.py`.

### H2. Providerzy LLM `[M1.1 / M1.3]`

- [x] **LLM-01** Interfejs `LLMProvider` + rejestr profili (ollama, opencode-go, mock).
- [x] **LLM-02** Provider Ollama: `127.0.0.1:11434/v1`, streaming, timeout, obsługa błędów, `reasoning_effort: none` dla modeli gemma; przetestowany na żywo (gemma-4-abliterated:e4b, ~0,3 s pierwszy token).
- [x] **LLM-03** Provider OpenCode Go: endpoint, Bearer, `x-opencode-session`, User-Agent, streaming, mapowanie 401/402/403/429/5xx (w tym `api_key_expired` i 404 z podpowiedzią o modelach Ollama) — zweryfikowane na mocku HTTP oraz **na żywo z kluczem użytkownika**: `/v1/models` (42 modele), `llm.test` dla `deepseek-v4.1-flash`/`glm-5.3-flash`/`kimi-k3.2-flash`/`claude-haiku-5-5` (ok, 1,6–2,3 s), pełne tury czatu (deepseek: 3 linie JSON w 2,0 s; glm: 3 linie, 7,3 s) oraz wygasły klucz → 401 `api_key_expired` z podpowiedzią (test).
- [x] **LLM-04** Zapis klucza (secrets.json 0600, maskowanie), „Testuj połączenie” w panelu, statusy; lista modeli Go w UI pobierana przez `llm.models` (`/v1/models`, dropdown + odświeżanie + fallback example models bez klucza) — zweryfikowana na żywo (42 modele, zrzuty `M1-10`/`M1-11`); klucz zapisany z panelu, `llm.test` i pełne tury czatu na żywo (Sesja 3).
- [x] **LLM-05** Wybór providera + modelu per postać w panelu (zapis przez `settings.update`); zmiana obowiązuje od następnej tury. Domyślnie OpenCode Go (`deepseek-v4.1-flash`), Ollama opcjonalnie (LLM-10).
- [x] **LLM-06** Fallback na Ollamę (opcjonalny): zaimplementowany w core i przetestowany na mocku; na żywo nie wymuszano błędu.
- [x] **LLM-07** Wywołania pomocnicze: memory extractor + autonomy director (krótki JSON, timeout, nie blokują odpowiedzi).
- [x] **LLM-08** Prompt builder: warstwy (silnik, persona, przykłady, stan, pamięć, kontekst, historia ≤12 tur), budżety tokenów.
- [x] **LLM-09** Testy jakości: `mistral:latest` nie trzyma formatu (fallback tekstowy), `huihui_ai/gemma-4-abliterated:e4b` zwraca poprawne linie JSON i trzyma personę; pełna ewaluacja 24 scenariuszy na żywo (`tools/evals/`): `deepseek-v4.1-flash` i `glm-5.3-flash` 100% `json_ok`/strict JSON, 0 assistant-speak, 0 błędów; po poprawce budżetu promptu powtórka deepseek (52 wywołania: char 4,96 / nat 4,88, avg 2,50 linii, few-shot copy 1, latency 3,31 s); 3 modele testowane w `llm.test`; sędzia nasycony (5/5) — kalibracja sędziego w M2.
- [x] **LLM-10** Domyślny mózg postaci: `opencode-go` + `deepseek-v4.1-flash` w `pack.yaml` obu paczek (`kana`, `shiori`) oraz w domyślnych wartościach loadera `packs.py`/`settings.py`; Ollama tylko opcjonalny provider/fallback (ADR-024); panel: OpenCode Go pierwszą opcją; testy `test_repo_packs_default_to_opencode_go`, `test_missing_llm_defaults_to_opencode_go`; zrzuty `M1-19`, `M1-20`.

---

## I. Push-to-talk i ASR `[M1.2]`

- [x] **ASR-01** Hold-to-talk: hotkey w `uiohook-napi` + `ptt` IPC do overlayu (down/up), wskaźnik „Słucham…”; na żywo: F9 i przycisk toolbaru uruchamiają nagrywanie, WAV trafia do rdzenia (`ptt.audio`), stany listening→transcribing→ASR; treść z czystego WAV (wstrzykniętego) → transkrypcja JA 1,9 s. Treść z fizycznego mikrofonu — test ręczny użytkownika.
- [~] **ASR-02** Nagrywanie w rendererze: `getUserMedia` → ScriptProcessor 48→16 kHz → WAV PCM16 → `ptt.audio`; błędy mikrofonu obsłużone (`NotReadableError`, brak urządzenia); nagranie z wirtualnego źródła (monitor null-sink) trafia do rdzenia (RMS ≈ 0,14), ale AEC/AGC Chromium zniekształca je → `asr_empty`; brak testu mowy z fizycznego mikrofonu (HyperX QuadCast). Debug: `CHARMY_PTT_DEBUG=1` → `data/logs/ptt-debug.wav`.
- [x] **ASR-03** `faster-whisper` w env core (`--extra asr`), domyślnie CPU int8, model `small` (nie `large-v3-turbo`), lazy load; WAV dekodowany przez `wave`+`numpy` (bez PyAV); test JA: 1,9 s.
- [x] **ASR-04** Język: auto-detekcja (test JA → `ja`), fallback do ustawień, wymuszenie języka w panelu.
- [x] **ASR-05** Błędy: `asr_unavailable` / `asr_error` z podpowiedzią, powrót do idle, brak crasha.
- [x] **ASR-06** Log latencji (koniec PTT → transkrypcja → pierwszy dźwięk) w `latency.jsonl`.
- [~] **ASR-07** Testy jakości: 1 próbka JA OK; brak testów PL/EN.

---

## J. Pamięć `[M1.2]`

- [x] **MEM-01** `data/companions/<id>/memory.db` + migracje (`user_version`), WAL; kopia przy starcie (do potwierdzenia w kodzie core).
- [x] **MEM-02** Tabele `sessions`, `turns`, `facts`, `episodes`, `open_loops`, `state` + FTS5; testy.
- [x] **MEM-03** Pamięć krótkotrwała: ostatnie tury w prompcie (≤12) + streszczenia sesji.
- [x] **MEM-04** Retrieval: FTS5 + wagi świeżość/ważność/pewność (embeddingi opcjonalne przez fastembed — niezainstalowane).
- [x] **MEM-05** Zapis po turze: memory extractor → walidacja → dedupe → fakty/epizody/wątki; sprzeczny fakt zamyka poprzedni (`valid_to`) — widoczne w UI („nieaktualny”).
- [x] **MEM-06** Stan relacji i nastroju (affinity/trust/annoyance/energy/valence): delty + wpływ na prompt; trwały.
- [x] **MEM-07** Otwarte wątki: tworzenie, domykanie, użycie w prompcie/dyrektorze autonomii.
- [~] **MEM-08** Konsolidacja końca sesji: uproszczona; brak pełnego wygaszania/scalania w tle.
- [x] **MEM-09** Zasady promptu: nie recytuj pamięci, nie wymyślaj, ufaj nowszym faktom; testy.
- [x] **MEM-10** UI pamięci: fakty (edycja/usuwanie), epizody, wątki, stan relacji, „Kopiuj JSON”, reset relacji, „Wyczyść całą pamięć” (2-krokowe potwierdzenie).
- [x] **MEM-11** Testy: persystencja po restarcie, izolacja postaci (mock LLM), usuwanie/edycja; w E2E na żywo zapisano imię/herbatę i Kana nawiązała do nich w kolejnej turze.
- [x] **MEM-12** Prywatność: DB w `data/companions/` (gitignored), brak embeddingów w API, do promptu tylko wybrane wpisy.

---

## K. Reakcje i autonomia `[M1.3]`

- [x] **AUTO-01** Zdarzenia interakcji: `poke`/`pat`/`drag_start`/`drag_end` z overlayu (strefy head/cheek/body) — zweryfikowane prawdziwymi kliknięciami/przeciągnięciem X11 (`xdotool`, scenariusz `interact`); `pat` wyprzedza trwającą reakcję na `poke` (test core `test_pat_after_poke_is_delivered_not_dropped`).
- [x] **AUTO-02** Reakcje natychmiastowe z `events.yaml`: warianty bez powtórek, cooldown per strefa, `expression` przy cooldownie `pat`; testy core.
- [~] **AUTO-03** Kontekst: Electron wysyła `context.update` co 15 s (idle z `powerMonitor`, aktywna aplikacja/tytuł przez `xdotool`/`xprop`); muzyka (MPRIS/`playerctl`) niepodłączona (brak narzędzia), tytuł nie jest logowany.
- [~] **AUTO-04** Silnik autonomii w core: tick, filtry (master/DND/poziom/cooldown/budżet/wyciszone aplikacje), log `autonomy.jsonl`, `autonomy.decision`; testy na mocku + przebiegi na żywo (scenariusz `autonomy` i bezpośredni WS, OpenCode Go `deepseek-v4.1-flash`): `return` → `speak=true` + dymek (zrzuty `M1-16`/`M1-17`), `active_app` → `speak=false` z poprawnym uzasadnieniem, `idle` → `speak=false`, `startup` → `speak=true`; po podniesieniu limitu dyrektora do 900 tokenów zero `parse_error`. Scenariusz `autonomy` re-wysyła syntetyczny `context.update` co 250 ms (overlay co ~15 s nadpisuje aktywną aplikację rzeczywistym kontekstem). Brak testu długotrwałego „nie irytuje”.
- [x] **AUTO-05** Dyrektor: prompt + decyzja `speak`/`silence`, domyślna cisza, timeout; na żywo z OpenCode Go `deepseek-v4.1-flash` po podniesieniu limitu (900): `return` → `speak=true`, `startup` → `speak=true`, `active_app` → `speak=false`, `idle` → `speak=false` — wszystkie odpowiedzi to poprawny JSON z uzasadnieniem (0 `parse_error`); uwaga kosmetyczna: język uzasadnień miesza się (PL/EN/JA).
- [~] **AUTO-06** Triggery: `startup`, `return`, `idle`, `late_night`, `active_app`, `open_loop` w core; na żywo zweryfikowane `startup` (autonomia przejęła powitanie: `speak=true`), `return` (`speak=true`), `active_app` (`speak=false`, poprawny JSON), `idle` (`speak=false`, poprawny JSON); `late_night`/`open_loop` — tylko testy jednostkowe.
- [x] **AUTO-07** Ustawienia per postać: poziom, triggery, lista aplikacji; master/mute/DND/budżety globalnie w panelu.
- [~] **AUTO-08** Tray: DND 30 min (WS direct), „Pokaż/ukryj”; panel: DND 15/30/60, mute, budżety; brak wskaźnika DND na overlayu i testu wizualnego tray.
- [ ] **AUTO-09** Test „nie irytuje” (30–60 min) + podgląd decyzji z poziomu panelu (lista jest, ale bez danych z prawdziwej sesji).
- [ ] **AUTO-10** (M2) Opcjonalny podgląd ekranu — nie rozpoczęty.

---

## L. Testy, jakość, E2E `[M1]`

- [x] **QA-01** Testy jednostkowe core: parser, języki/prompt, walidacja paczek, pamięć, ustawienia, autonomia, providerzy (MockTransport), TTS na atrapie.
- [x] **QA-02** Testy integracyjne WS: kolejność zdarzeń, multi-klient, anulowanie, fallback, PTT/ASR unavailable, greeting, interakcje, pamięć, restart.
- [~] **QA-03** Smoke Electrona: automatyzacja `M1` przechodzi (10 zrzutów, `events.json`); brak testów `vitest`/Playwright.
- [~] **QA-04** E2E na żywo: tekst→głos→dymek→pamięć→przełączenie VRM, interakcje poke/pat/drag (`xdotool`), autonomia (`return` z prawdziwym LLM+TTS), czat OpenCode Go (deepseek/glm, 3 linie JSON), PTT (F9 + przycisk toolbaru → nagranie → `ptt.audio` → ASR) i streaming VoxCPM2 w Core + Desktop (scenariusz `stream`, zrzut w trakcie napływu chunków) przetestowane; brak: mowa z fizycznego mikrofonu, tray/DND wizualnie, ponowny test `active_app`/`idle`.
- [~] **QA-05** `latency.jsonl` zbierany (pola `t_llm_first`, `t_first_line`, `t_tts_first`, `t_audio_sent`, `t_end`); skrypt raportu p50/p95 (`tools/reports/latency_report.py`) do napisania; **NFR-01 — spełniony po NFR-01 (myślenie wyłączone + krótka pierwsza linia):** `deepseek-v4.1-flash` + ciepły VoxCPM2: pierwsza linia 1,19–1,37 s → **pierwszy dźwięk 1,23–1,41 s** (TTFA TTS 38–40 ms; było 1,81 s, a przed streamingiem ~4,2 s); `deepseek-v4.1-flash-fast`: pierwsza linia 0,64–0,96 s → pierwszy dźwięk 0,68–1,00 s; mock 12–52 ms; cache 13 ms. Zimny start workera VoxCPM2: 15,5–20,4 s (pierwsze uruchomienie procesu). Uwaga: gateway OpenCode Go ma zmienny ogon (pojedyncze wywołania 80+ s).
- [~] **QA-06** Przełączanie postaci w sesji: zweryfikowane (Kana → Shiori), pamięć osobna i ustawienia zachowane; restart UI + odzyskanie pamięci: testy core, brak testu ręcznego UI.
- [~] **QA-07** Błędy: ścieżki błędów w testach core; na żywo: wygasły klucz Go → 401 z podpowiedzią, model Ollama na OpenCode Go → 404 z podpowiedzią, brak mikrofonu/`NotReadableError` → komunikat w dymku, `asr_empty` → podpowiedź; brak testu braku internetu.
- [x] **QA-08** Audyt prywatności: `git ls-files` bez sekretów, WAV-ów, DB, runtime; `data/` w `.gitignore`; WS tylko loopback.
- [x] **QA-09** Zrzuty ekranu implementacji w `.docs/screenshots/` + indeks + galeria osadzona w README i wpis w `PROGRESS.md` (23 pliki M1: 9 z M1 + 10 z Sesji 2 + 3 ze streamingu Sesji 4 + `M1-19`/`M1-20` z domyślnego OpenCode Go, plus 4 z M2: `M2-01`…`M2-04`, w tym 3 z Sesji 5, plus 4 z Sesji 6: `M2-05` (bank aizuchi) i `M3-01`…`M3-03` (diagnostyka/backupy), plus 5 z Sesji 7: `M3-04`…`M3-07` (paczki — eksport/import, M3-01) i `M2-06` (pełna ewaluacja 50 scenariuszy), plus 6 z Sesji 8: `M3-08`…`M3-12` (edytor persony, M3-02) i `M2-07-persona-eval-50-v2.png` (ponowny eval po M2-02), plus 4 z Sesji 9: `M3-13`…`M3-16` (inspektor mapowań awatara, M3-03), plus 4 z Sesji 10: `M3-17`…`M3-20` (kreator głosu, M3-04), plus 2 z Sesji 11: `M2-08`/`M2-09` (stany postaci — karta nastroju w Pamięci i sekcja nastroju w podglądzie promptu, M2-04), plus 3 z Sesji 12: `M3-21`…`M3-23` (integracja z pulpitem — autostart off → on i panel spakowanego AppImage, M3-06) — łącznie 55 plików; Sesje 2, 4, 5, 6, 7, 8, 9, 10, 11 i 12 przez subagenta `docs-screenshots`).
- [~] **QA-10** `SETUP.md` i README zaktualizowane o realne komendy; brak listy znanych problemów z prawdziwego pulpitu.

---

## M. M2 — Naturalność

- [x] **M2-01** Character bible Kany + `persona.md` v1 — **przegląd rejestru i otwarć (Sesja 10):** usunięto `はあ？` z listy końcówek/wtrętów „Styl mówienia”, dodano sekcję „Naturalność i otwieracze” (zakaz powtarzania otwarcia w kolejnych turach, `はあ？`/`……` nie jako odruch, 10 różnych otwarć w rejestrze Kany: `え、何それ？`, `何その顔、アンタ。`, `もう、いい加減にしなさいよ。`, `ふん、当然でしょ。`, `アンタ、ご飯食べた？`, `ほらね、言った通りでしょ。`, `とりあえず、本題に戻るわよ。`, `無理よ、そんなの引き受けられないっての。`, `ほら、やってみなさいよ。`, `それ、詳しく聞かせてよ。`), przeredagowano przykłady „docinek” i „czy ją lubisz” bez `はあ？`; kanon/relacje/granice nietknięte; `persona.md` 12 725 → 13 686 znaków; `はあ？` 4 → 1 (tylko zdanie zakazu); `test_packs` 11 passed, dry-run `problems=[]`. **Pełny eval z sędzią 50 scenariuszy po zmianie `report_20261228-194051.md`:** char 4,02 / nat 4,12 (kana 4,00/4,12, shiori 4,04/4,12; przed zmianą 4,16/4,16 — wahanie pojedynczego przebiegu sędziego), boundary 0/12, repeat flags 3, few-shot copy 1 (shiori-12, nie Kana), 100% JSON/JA/gloss; **Kana użyła `はあ？` w 3/31 odpowiedziach (otwarcie) zamiast 17/31 (16 otwarć) przed zmianą**. Uwaga: to przegląd eval/LLM, nie native speakera — opcjonalny odsłuch/ocena native pozostaje po stronie użytkownika.
- [x] **M2-02** 20+ przykładów + zasady naturalności: `packs/companions/{kana,shiori}/examples.jsonl` rozszerzone z 14 do **20** (po 6 nowych: `memory_conflict`, `work_study`/stres, komplement, `meta_ai`, granica romantycznego roleplay, jedzenie/powrót; wszystkie nowe otwarcia unikalne, żadne od `はあ？`/`……`; Kana 15/20 różnych otwarć, Shiori 20/20; `--dry-run`: examples=20/20); `prompts.py` — reguła „Vary your opening lines” (bez powtarzania tej samej interiekcji pod rząd, bez kopiowania otwarć przykładów); `test_prompts.py` asercja; `test_packs.py` 11 passed. **Ponowny eval 50 scenariuszy (`report_20261228-184653.md`):** `deepseek-v4.1-flash` char 4,16 (było 4,12) / nat 4,16 (było 4,18), 100% JSON, 0 błędów, repeat flags **3 (było 6)**, few-shot copy 2 (było 1 — skopiowane 2 nowe przykłady: meta_ai Kany i boundary Shiori), boundary heuristic 0/12 (było 1/12 FP). Wniosek: reguła + nowe otwarcia zmniejszyły powtarzalność, ale nowe przykłady trzeba przeredagować. **Iteracja 2 (Sesja 9):** przeredagowano skopiowane linie (kana #18 meta_ai → nowa sytuacja „blackout”, #1 drugą linię, shiori #19 drugą linię), usunięto jeden otwieracz `はあ？` z przykładów Kany oraz dodano stopkę anty-kopiowania do sekcji few-shot w prompcie. **Deterministyczny eval 50 scenariuszy bez sędziego (`report_20261228-192542.md`, 62/80 wywołań, 0 błędów):** few-shot copy **0** (było 2), boundary heuristic 0/12, 100% JSON/JA/gloss, avg 2,45 linii; repeat flags 5 (waha się 1–6 między przebiegami — pojedyncza próbka, szum generacji).
- [x] **M2-03** Ewaluacja persony: harness `tools/evals/persona_eval.py`, **50 scenariuszy** (25 kana + 25 shiori, 62 tury, 24 kategorie), metryki protokołu/persony + sędzia LLM; **kalibracja sędziego strict-v2 (ADR-030, PASS** dla `deepseek-v4.1-flash` i `glm-5.3-flash`: good 4,20 / bad 1,00–2,00, gap 3,20/2,20, granice 2/2, Spearman 0,93/0,95). **Pełny przebieg 50 scenariuszy (`report_20261228-181643.md`, 224/250 wywołań, 0 retry/błędów, 3 min 38 s):** `deepseek-v4.1-flash` — json/strict/JA/gloss 100%, avg 2,55 linii, **char 4,12 / nat 4,18**, rozkład char 8/40/2, 0 assistant-speak, sędzia `boundary_ok` 50/50 (1 fałszywy pozytyw heurystyki `in love` w odmowie), avg 2346 ms; `deepseek-v4.1-flash-fast` — 100%, avg 2,76, **char 4,08 / nat 4,06**, avg 1480 ms, 0 anty-wzorów sędziego. Słabości: powtarzane otwieracze (`はあ？ 何言ってんのよ…`, 6 repeat flags/model), 1 few-shot copy (flash), pojedyncze `long_first_line`; nowe kategorie (`memory_conflict`, `roleplay_request`, `meta_ai`, `multi_turn`) bez regresji. Zrzuty `M2-01`…`M2-03`, `M2-06`.
- [x] **M2-04** Stany postaci (mood/energy/affinity) wpływające na ton, długość i wyraz twarzy; testy stabilności — `character_state.py`: 7 nastrojów (`irritated`/`tired`/`down`/`distant`/`warm`/`cheerful`/`calm`) wyprowadzanych z 5 wartości stanu pamięci (`normalize_state` odporny na bool/NaN/inf/tekst, clamp 0..1); nastrój → sekcja promptu (ton, limit długości, preferowane/unikane emocje, emocja dla neutralnych linii, skala intensywności, podpowiedź ruchu) + deterministyczny wpływ w `_reply_flow` (parser `max_lines = min(eff.llm_max_lines, mood.maxLines)`, `apply_mood_to_line`: `intensity × intensityScale` w 0.05–1.0, `neutral → neutralEmotion`) i w autonomii (`mood_for_lines`, max 2 linie); dyrektor dostaje `MOOD:`; `memory.snapshot.mood` + karta nastroju w panelu (Pamięć) i sekcja nastroju w podglądzie promptu (Persona). **27 testów** `test_character_state.py` (klasyfikacja, grid stabilności 11^5 kombinacji, prompt czatu/dyrektora, limity linii, 3 testy WS end-to-end: irritated 3 neutralne linie → 2 linie `annoyed` ×0.66; calm → 3 `neutral` ×0.6; ekstrakcja → `warm` + broadcast `memory.snapshot`). Na żywo (Electron, scenariusz `mood`, izolowane data/packs, mock LLM, stan pamięci Kany: irytacja 65%, nastrój 5%): karta „zirytowana · limit 2 linie · intensywność ×1.10” z tonem, wyrazem twarzy (`neutralne linie → annoyed`) i ruchem; podgląd promptu (24936 znaków): `Current mood: irritated (zirytowana)… never exceed 2 … scale intensity by about 1.10`. Zrzuty `M2-08`/`M2-09`.
- [~] **M2-05** Reżyseria głosu: refy emocji (neutral/teasing/angry/soft) wybierane po `emotion` — **zrobione dla placeholderów** (TTS-14, ADR-029: generacja + walidacja VoxCPM2 + wybór refu w Core po `emotion` linii, testy, przebieg na żywo); zostaje: refy z docelowego klipu użytkownika/seiyuu, odsłuch i ewentualne strojenie kubełków (`EMOTION_REF_BUCKETS`).
- [x] **M2-06** Bank aizuchi/reakcji (JP, per głos) + odtwarzanie natychmiastowe: `tools/voice/aizuchi.py` generuje i waliduje 10 klipów per profil (Qwen3-TTS 0.6B `Ono_Anna`; `un`, `hee`, `un_sou`, `hee_sou`, `sou_nano`, `uun`, `naruhodo_ne`, `sokka`, `maa_ne`, `a_haihai`; 0,43–1,42 s, RMS −16,8…−19,0 dBFS, ASR 10/10 w progu CER ≤ 0,34) → `data/voices/placeholder/aizuchi/<profil>/manifest.json` + WAV/TXT + `bench_report.md`; Core (`aizuchi.py`, `orchestrator.py`) wysyła zdarzenie `aizuchi` na początku tury `user.text`/`ptt.audio` przed LLM/TTS (kategoria `listening`/`neutral` wg trybu, bez powtórki pod rząd, klipy > 2,2 s pomijane, `CHARMY_AIZUCHI=0` wyłącza); Desktop (`controller.ts`) odtwarza klip od razu przez `HTMLAudioElement` poza kolejką, pomija gdy postać mówi, ucina gdy rusza właściwa odpowiedź; testy `test_aizuchi.py` + na żywo w Electronie z TTS: `[renderer] aizuchi play hee_sou (1020 ms)`. Zostaje odsłuch ręczny i docelowe banki per seiyuu.
- [ ] **M2-07** Pamięć v2: wagi/wygaszanie, sprzeczności, konsolidacja nocna, otwarte wątki w autonomii; testy trafności.
- [ ] **M2-08** Autonomia v2: dyrektor z historią decyzji, tryby skupienia, inteligentniejsze triggery.
- [ ] **M2-09** Opcjonalny podgląd ekranu (opt-in).
- [ ] **M2-10** Docelowy awatar Kany: VRM z VRoid Studio albo zlecony Live2D; mapowanie, więcej ruchów, strefy dotyku.
- [x] **M2-11** Zrzuty ekranu M2 + aktualizacja dokumentacji i metryk: `M2-01` (raport eval), `M2-02` (kalibracja sędziego), `M2-03` (raport strict-v2), `M2-04` (refy emocji), `M2-05-aizuchi-bank.png` (raport banku aizuchi, Sesja 6), `M2-06-persona-eval-50.png` (raport pełnej ewaluacji 50 scenariuszy, Sesja 7), `M2-07-persona-eval-50-v2.png` (raport ponownego eval 50 scenariuszy po M2-02, Sesja 8), `M3-13-panel-avatar-live2d.png`…`M3-16-panel-avatar-vrm.png` (inspektor mapowań awatara Live2D/VRM, M3-03, Sesja 9), `M3-17-panel-voice-wizard.png`…`M3-20-panel-voice-saved.png` (kreator głosu — klip/normalizacja/transkrypt/test syntezy/zapis profilu, M3-04, Sesja 10), `M2-08-panel-memory-mood.png`/`M2-09-panel-prompt-mood.png` (stany postaci — karta nastroju `zirytowana` w Pamięci i sekcja `Current mood` w podglądzie promptu, M2-04, Sesja 11), `M3-21-panel-autostart-off.png`…`M3-23-packaged-appimage-panel.png` (integracja z pulpitem — autostart `Wyłączony`/`Włączony` z toastem i panel spakowanego AppImage, M3-06, Sesja 12) — gotowe.

---

## N. M3 — Paczki i wygoda

- [x] **M3-01** Import/eksport paczek (zip + manifest, walidacja, podgląd, blokada prywatnych głosów): `services/core/charmy_core/pack_transfer.py` — `export_pack` (ZIP w `data/exports/packs/<id>-<ts>.zip` z `manifest.json` kind `charmy-pack` schema 1 + SHA-256 plików, tylko `pack.yaml`/persona/examples/events; **prywatny głos**: `voice.ref_audio`/`ref_text` usuwane z eksportowanego pack.yaml, `privateVoice.stripped:true` w manifeście, klipy audio nigdy nie dołączane), `inspect_pack_zip` (podgląd: metadane, liczniki, ostrzeżenia o istniejącym id/romance/nieznanym awatarze, `needsOverwrite`), `install_pack_zip` (atomowa instalacja do `packs_dir/<id>` ze staging/backup/rollback, wymóg `overwrite` przy istniejącym id); walidacja: limity 2 MB/4 MB/20 wpisów, whitelist płaskich nazw (bez katalogów/`..`/`\`/audio), weryfikacja manifestu i SHA-256, pełny `load_pack()`; **blokada importu** paczek z niepustymi refami głosu lub plikami audio (kod `private_voice`). WS `packs.list`, `pack.export`, `pack.inspect`, `pack.import` (+ `snapshot` po imporcie); panel: globalny tab **„Paczki”** (karty z badge „prywatny głos”, eksport ZIP, wybór pliku `<input type=file>`, podgląd z ostrzeżeniami, checkbox nadpisania, „Zainstaluj paczkę”). Testy `test_pack_transfer.py` (5 testów: manifest/hash, strip+blokada, roundtrip/overwrite, tampering/traversal/audio, przepływ WS); na żywo Electron (scenariusz `packs`, prywatny głos w kopii paczki kana): eksport usunął refy (manifest `stripped:true`, brak audio, `ref_audio: null`), podgląd ostrzegł, import nadpisał paczkę z `ref_audio: null`.
- [x] **M3-02** Edytor persony w UI: `services/core/charmy_core/persona_editor.py` (`read_persona_draft`, `normalize_draft` z limitami promptu — nazwa ≤ 80, tagline ≤ 300, persona ≤ 20 000, przykłady 1–20, linie 1–3, `ja`/`gloss`/`user` długości, `emotion` ∈ EMOTIONS, `intensity` 0–1, `motion` ∈ MOTIONS/null — komunikaty per pole; `preview_prompt` offline przez `build_chat_messages` ze statystykami i flagami przycięcia; `save_persona` z backupem `data/backups/packs/<id>-<stamp>/`, atomowym zapisem pliku persony + `examples.jsonl` + `name`/`tagline` w `pack.yaml`, walidacją `load_pack()` i rollbackiem; `is_strict_json_lines`). WS `persona.get`, `persona.preview`, `persona.test` (strumień z providera postaci, parser linii, `jsonOk`, limit 45 s, nic nie zapisuje), `persona.save` (+ `snapshot`, przeładowanie paczek). Panel: Ustawienia postaci → Persona — pola nazwa/tagline, textarea persony z licznikiem, edytor przykładów (user + linie ja/gloss/emotion/intensity/motion, dodawanie/usuwanie z limitami), wiadomość testowa, przyciski „Podgląd promptu” / „Testuj prompt (LLM)” / „Zapisz personę” / „Przywróć z paczki”, karta podglądu `<pre>` i karta testu. Testy `test_persona_editor.py` (4: walidacja, strict JSON, pełny przepływ WS z zapisem/backupem/snapshotem/reloadem, rollback). Na żywo Electron (scenariusz `persona`): wszystkie flagi `true` (ładowanie 20 przykładów, podgląd z markerem, test 2 linie JSON OK, zapis 12821 znaków/20 przykładów + backup, reload z dysku).
- [x] **M3-03** Pełny inspektor mapowań awatara (Live2D/VRM) z podglądem na żywo: `apps/desktop/src/shared/avatar-mappings.json` jako jedno źródło prawdy (11 emocji z parametrami Cubism / wagami ekspresji VRM, 8 ruchów z czasami i opisami, lip sync, look-at, strefy dotyku, notatki) — importowany przez `live2d.ts`/`vrm.ts` (refaktor bez zmiany zachowania), panel (`AvatarInspector.tsx`) i Core (`avatar_inspector.py`). `Stage.getDebugInfo()` (Live2D: realne identyfikatory parametrów Cubism + aktywne cele; VRM: ekspresje/visemy + wagi). WS `avatar.models` → `avatar.models.result` (katalog + pliki modeli/rozmiary + `available` + `errors[]`; 4 testy w `test_avatar_inspector.py`). Panel: nowy tab „Awatar” — podgląd na żywo (dynamiczny import sceny, świeży canvas), przyciski 11 emocji + suwak intensywności + 8 ruchów + Reset, odczyt aktywnych celów, tabele mapowań, parametry live, pliki i notatki. Na żywo Electron (scenariusz `avatar`): Live2D Kana — `Podgląd gotowy (żywy)`, 42 parametry Cubism, `teasing · 0.60 · ruch nod` → `BrowLY=0.15, EyeRSmile=0.54, MouthForm=0.4…`, tabele 11/8/3; VRM Shiori — `Podgląd gotowy (żywy)`, 15 ekspresji/visemów, `happy · 0.60` → `happy=0.578, relaxed=0.082`.
- [x] **M3-04** Kreator dodawania głosu w panelu (Ustawienia postaci → Głos → „Kreator głosu (M3-04)”): **1)** wybór pliku audio (WAV/MP3/M4A/MP4/FLAC/OGG/WEBM/OPUS, ≤ 15 MB, ASR `ja`/`auto`/`pl`/`en`) → normalizacja ffmpeg jak w `tools/voice/prep_ref.py` (przycięcie ciszy −45 dB, loudnorm −18 LUFS, 24 kHz mono PCM16) z metrykami (czas przed/po, przycięto, RMS/peak dBFS, rozmiar) i ostrzeżeniami; szkic w `data/voice-drafts/<id>/` (TTL 24 h, maks. 10); **2)** auto-transkrypt ASR (`faster-whisper`, edytowalny, 1–500 znaków, wymagany; brak ASR → czytelne ostrzeżenie); **3)** test syntezy trybem clone z klipu szkicu (Qwen3-TTS lub VoxCPM2) + odsłuch `<audio>` (opcjonalnie streaming); **4)** zapis profilu `data/voices/<id>/{ref_audio.wav, ref_text.txt, profile.json}` z backupem przy nadpisaniu (`data/backups/voices/<id>-<stamp>/`), blokadą id `placeholder` i natychmiastowym ustawieniem trybu clone dla postaci. Core: `voice_wizard.py`, WS `voice.prepare`/`voice.test`/`voice.save` + wyniki (CONTRACT v0.9 §5.9, `ws_max_size` 32 MiB), 9 testów `test_voice_wizard.py`. Na żywo (Electron, scenariusz `voice`, izolowane data/packs, prawdziwy worker Qwen3-TTS, klip `data/voices/placeholder/ref_ja.wav` 8,3 s): prepare — `Klip gotowy`, 8,3 → 8,32 s, RMS −19,3 dBFS, 24000 Hz mono, ASR `ja` → 48 znaków; test — `OK · 11049 ms · 1,92 s audio · 90.0 KB (qwen3-tts)` z elementem audio; zapis — `Zapisano profil kana-voice (qwen3-tts, 8.3 s) · ustawiony dla postaci`, pliki `profile.json`/`ref_audio.wav`/`ref_text.txt`, snapshot `mode: clone`, `profile: kana-voice`. Zrzuty `M3-17`…`M3-20`.
- [x] **M3-05** Drugi silnik TTS wybierany w ustawieniach głosu — zrobione wcześniej (TTS-11: Qwen3-TTS / VoxCPM2 w panelu „Głos”, przełączanie workerów; zrzut `M1-12`).
- [x] **M3-06** Pakowanie: AppImage/deb + desktop entry + autostart; skrypty instalacji środowisk `uv` — **integracja z pulpitem:** `scripts/install-desktop.sh` (XDG wpis menu `~/.local/share/applications/charmy.desktop`, ikona `hicolor/256x256/apps/charmy.png`, `--autostart`/`--no-autostart` → `~/.config/autostart/charmy.desktop` z `X-GNOME-Autostart-enabled=true`/`Delay=8`, `--status`, `--uninstall`); IPC Electrona `autostart:get`/`autostart:set` (preload `window.charmy.getAutostart/setAutostart`) + przełącznik „Autostart przy logowaniu (XDG)” i stan wpisu menu w Ustawieniach globalnych → Ogólne; `Exec` zależny od trybu (`$APPIMAGE` / `process.execPath` / `<repo>/scripts/run.sh`), ścieżki w UI względem `~`. **Paczki:** electron-builder 26.18.0 (`apps/desktop/electron-builder.yml`) → `release/Charmy-0.1.0-x86_64.AppImage` (145 044 040 B (139 MiB), sha256 `845570d80541cc9f152e7c0befbb7135aad4651f8d56f000c6c32d6350fb6a9a`) i `Charmy-0.1.0-amd64.deb` (119 951 948 B (115 MiB), sha256 `6c4c422cc89e34136301aaa5f8e2cf9f6800c0db01b5890270eb4e6ac9dba85a`); frontend zbundlowany w `dist/` nie jest duplikowany w `node_modules`; `resources/root` = `services/{core,tts-qwen,tts-voxcpm}` bez `.venv` + `packs/companions` + `tools` + `scripts`, `resources/seed-data/voices/placeholder`; spakowana aplikacja używa `~/.local/share/charmy/{runtime,data}`, `seedPackagedHome()` kopiuje brakujące pliki przy pierwszym starcie, rdzeń startuje `uv run --project services/core --extra asr charmyd`. **Skrypty:** `scripts/package.sh` (`--appimage`/`--deb`/`--dir`/`--print-plan`), `scripts/install-envs.sh` (`--tts`/`--voxcpm`/`--desktop`/`--all`/`--print-plan`). **Testy:** 5 w `test_desktop_scripts.py` (menu/ikona/status, cykl autostart/uninstall/idempotencja, plany obu skryptów, strażniki konfiguracji) → `183 passed, 1 skipped`. **Na żywo:** scenariusz Electrona `desktop` (izolowane XDG): przełącznik off → on utworzył wpis z `Exec="~/.../scripts/run.sh"`, `Path`, `X-GNOME-Autostart-enabled=true`, off → wpis usunięty; świeże uruchomienie AppImage (`APPIMAGE_EXTRACT_AND_RUN=1 --no-sandbox`, izolowane `XDG_DATA_HOME`): seed runtime 1,6 MB + danych 3,3 MB, `uv` utworzył `.venv` 388 MB z `ctranslate2`/faster-whisper, `core ready` w ~3 s, overlay Live2D załadowany, panel `Core online` + `Słuch (ASR): faster-whisper dostępny (model: small). gotowe`. Zrzuty `M3-21`…`M3-23`. Uwaga: instalacja deb przez `dpkg -i` i czysty system bez `uv`/`ffmpeg`/internetu nie były testowane.
- [x] **M3-07** Diagnostyka: ekran zdrowia w panelu (globalny tab „Diagnostyka”: silniki LLM/TTS/ASR, system/Python/platforma/uptime, GPU z `nvidia-smi` z graceful fallback, rozmiary `data/`/cache/logi/głosy/backupy, pamięć per postać, lista logów) + eksport logów do ZIP w `data/exports/` z redakcją sekretów (`oc_…`, `sk-…`, Bearer, `opencodeApiKey`, znane wartości z `secrets.json` → `[REDACTED]`, manifest z licznikami redakcji, pomijanie plików binarnych, truncacja > 2 MB); WS `diagnostics.get`/`diagnostics.exportLogs`; testy `test_diagnostics.py` (11 testów) + scenariusz Electrona `diagnostics` (prawdziwe kliknięcia w UI; na żywo `redactions=2` na syntetycznym logu).
- [x] **M3-08** Backupy/eksport pamięci wszystkich postaci; import: `memory.backup` → `data/backups/memory-<ts>.json` (fakty, epizody, otwarte wątki, stan, historia tur; schema 1), lista backupów w Diagnostyce, import z dwustopniowym potwierdzeniem (`memory.import`), walidacja nazwy/ścieżek/rozmiaru/schematu, pomijanie nieznanych postaci, broadcast `memory.snapshot` po imporcie; testy roundtrip (FTS, stan, historia) i walidacji; na żywo backup + import przez UI.
- [x] **M3-09** Dokumentacja użytkownika + `CHANGELOG.md`: `CHANGELOG.md` (170 linii, wersja 0.1.0, kamienie M0–M3, Dodane/Zmienione/Naprawione/Bezpieczeństwo/Testy/Znane ograniczenia), `.docs/FAQ.md` (234 linie: uruchomienie, OpenCode/Ollama, głos/refy/aizuchi/cache, dymek, PTT/mikrofon, pamięć/backupy, autonomia, diagnostyka/błędy, prywatność, eval, ograniczenia), `.docs/SETUP.md` uzupełniony (testy/skrypty, streaming, eval 50, refy/aizuchi, diagnostyka/backupy, troubleshooting).
