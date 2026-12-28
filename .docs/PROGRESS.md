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

## 2026-12-28 — Resonance Terminal: przebudowa UI (Wuthering Waves) + kreator nowej postaci (M3-10, M3-11)

**Zrobione:**
- **Kreator postaci — Core (`M3-10`):** `services/core/charmy_core/pack_creator.py` + WS `pack.create` → `pack.create.result` (CONTRACT §5.13, v0.14). Waliduje id/imię/tagline/relację (romans tylko `adult=true` + `canon=original`), awatar (`live2d/haru` lub `vrm/vrm-sample`), silnik głosu (`qwen3-tts`/`voxcpm2`), provider LLM (`opencode-go`/`ollama`), język dymka, archetyp (`spokojna`/`energiczna`/`tsundere`/`mentorka`/`tajemnicza`/`zartobliwa`) i powitanie; generuje `pack.yaml`, `persona.md` (auto z archetypu/tła albo własna ≤ 20 000 znaków), `examples.jsonl` (4 startowe przykłady lub własne), `events.yaml` (6 reakcji × 3 warianty); walidacja `load_pack()`, zapis atomowy (staging + backup + rollback), kolizja id → `pack_exists` + `needsOverwrite` (wymaga `overwrite: true`); po sukcesie reload paczek + broadcast `snapshot`.
- **Kreator postaci — UI:** `apps/desktop/src/panel/CharacterCreator.tsx` — modal `CONVENE // KREATOR POSTACI` z 5 sekcjami (01 Tożsamość rezonansu, 02 Forma awatara, 03 Osobowość i głos postaci, 04 Głos/mózg/dymek, 05 Powitanie), podglądem karty na żywo (monogram, chipy, meta), auto-id z imienia, walidacją romansu, potwierdzeniem nadpisania istniejącego id i opcją „Ustaw nową postać jako aktywną”; otwierany z hero, kafelka „Nowa postać”, sekcji Postacie i zakładki Paczki w panelu administracyjnym. Zdarzenie `pack.create.result` w `App.tsx`: toast, odświeżenie listy paczek, zamknięcie modala, opcjonalna aktywacja nowej postaci.
- **Przebudowa UI (`M3-11`, inspiracja Wuthering Waves):** nowy motyw „Resonance Terminal” w `panel.css` + nowa struktura w `App.tsx`: obsydian + akwamaryn + złoto, ścięte narożniki, orbity/pole gwiazd/siatka, topbar z nawigacją `Terminal / Postacie / Diagnostyka / Ustawienia` i przyciskiem `Panel admina`; hero „Obudź nowy rezonans” z 4 metrykami (aktywny rezonans, liczba rezonatorów, mózg, głos/słuch); pionowe karty „Rezonatorów” (portret z rangami ★, badge Live2D/VRM, statystyki MÓZG/GŁOS, akcje) + kafelek „Nowa postać”; `Panel administracyjny` z numerowanymi zakładkami 01–07; restyling formularzy, przycisków, toggle, kart, paczek, pamięci, diagnostyki, toastów. Zachowane wszystkie klasy/`data-*` używane przez automatyzację Electrona; nowe elementy kreatora mają `data-creator-*`.
- **Testy:** `services/core/tests/test_pack_creator.py` (4 testy: generator + `load_pack`, archetypy/powitanie/własna persona, walidacja + overwrite, przepływ WS `pack.create` z `snapshot` i `pack_exists`/`overwrite`).
- **Dokumentacja:** `CONTRACT.md` v0.14 (§5.13 + komunikaty), `DECISIONS.md` ADR-044, `CHECKLIST.md` M3-10/M3-11, `FAQ.md`, `SETUP.md`, `CHANGELOG.md`, `PLAN.md`, `README.md`, `.docs/README.md`, `.docs/PROGRESS.md`.

**Weryfikacja:** `uv run --project services/core pytest -q` → **`206 passed, 1 skipped`**; `cd apps/desktop && npx tsc --noEmit -p tsconfig.json` OK; `npx vite build` OK. Na żywo (Electron z izolowanym `CHARMY_DATA_DIR=/tmp/charmy-ww-data` i `CHARMY_PACKS_DIR=/tmp/charmy-ww-packs`, prawdy rdzeń + kopia `secrets.json`): wypełniono kreator (`Yuki Amamiya`, `yuki-amamiya`, tagline, tło, Live2D/Spokojna, dymek PL, OpenCode Go `deepseek-v4.1-flash`, Qwen3-TTS), podgląd karty aktualny, „Utwórz postać” → nowa postać utworzona, panel pokazał 3 rezonatory, `Yuki Amamiya` aktywna, paczka w izolowanym katalogu zawiera `pack.yaml`, `persona.md`, `examples.jsonl`, `events.yaml`.

**Screenshoty (subagent `docs-screenshots`):**
- `M3-25-panel-terminal-ww.png` — nowy główny Terminal (hero, karty Kana/Shiori, kafelek „Nowa postać”).
- `M3-26-panel-admin-settings-ww.png` — Panel administracyjny → Ogólne.
- `M3-27-panel-admin-packs-ww.png` — Panel administracyjny → Paczki (lista + `+ Nowa postać` + import ZIP).
- `M3-28-creator-postaci-ww.png` — wypełniony Kreator postaci z podglądem karty.
- `M3-29-panel-nowa-postac-ww.png` — Terminal po utworzeniu `Yuki Amamiya` (3 rezonatory, nowa postać aktywna).

**Następny krok:** testy ręczne kreatora (np. utworzenie postaci z relacją romance/mentor, nadpisanie istniejącej paczki, aktywacja/odświeżenie overlayu nowej postaci), ew. kreator w wersji EN, edycja `examples.jsonl` nowej postaci w edytorze persony.

---

## 2026-12-28 — Uruchamianie dwuklikiem: skrót „Charmy” na pulpicie + instrukcje (M3-06)

**Zrobione:**
- **`scripts/install-desktop.sh`:** domyślnie instaluje też skrót na pulpicie `<katalog z xdg-user-dir DESKTOP>/Charmy.desktop` (tutaj `~/Pulpit/Charmy.desktop`), z `chmod 0755`, `gio set metadata::trusted true` i bezwzględną ścieżką ikony; nowe flagi `--no-desktop` / `--desktop`, `--status` raportuje skrót, `--uninstall` go usuwa; `XDG_DESKTOP_DIR`/`CHARMY_DESKTOP_DIR` ułatwia testy.
- **`scripts/run.sh`:** przyjazny dla dwukliku (`.desktop` z `Terminal=false`): dokłada typowe ścieżki GUI do `PATH` (`~/.local/bin`, pi-node/nvm/fnm), loguje start/błędy do `data/logs/run.log`, przy błędzie bez terminala pokazuje `zenity`/`notify-send`, robi `npm install` gdy brak `node_modules`, buduje main + Vite i startuje Electrona.
- **Instrukcje:** nowa sekcja „Uruchomienie — najprościej” na górze `README.md` (pierwszy raz, dwuklik na pulpicie/menu, terminal, opcje integracji z pulpitem, AppImage/deb); zaktualizowane `.docs/SETUP.md` §3.3/§3.9, `.docs/FAQ.md`, `CHANGELOG.md`, `CHECKLIST.md`.
- **Testy:** nowy `test_install_desktop_shortcut_for_double_click` w `services/core/tests/test_desktop_scripts.py` (skrót wykonywalny, `Exec`/`Path`/`Icon`, `--status`, `--uninstall`, `--no-desktop`).
- **Na tej maszynie:** uruchomiono `./scripts/install-desktop.sh` — wpis w menu, ikona i skrót `~/Pulpit/Charmy.desktop` zainstalowane, `desktop-file-validate` OK, `gio metadata::trusted: true`.

**Weryfikacja:** `./scripts/check.sh` → **`202 passed, 1 skipped`**, `tsc --noEmit` OK, build OK; `test_install_desktop_shortcut_for_double_click` (skrót wykonywalny, `Exec`/`Path`/`Icon`, `--status`, `--uninstall`, `--no-desktop`); instalacja w izolowanym `HOME`/`XDG_*` i na realnym pulpicie (`~/Pulpit/Charmy.desktop`, `desktop-file-validate` OK, `gio metadata::trusted: true`); start przez wpis `.desktop` (`gio launch` z izolowanym `CHARMY_DATA_DIR`/`XDG_CONFIG_HOME`/`CHARMY_SHOT_SCENARIO=panel`) zbudował UI, wystartował Electron + rdzeń i zapisał `panel.png` 1120×820 do `/tmp/charmy-launch-shots` (log: `data/logs/run.log`).

**Screenshoty:** `M3-24-desktop-shortcut.png` — skrót „Charmy” na pulpicie (zrobione przez subagenta `docs-screenshots`, osadzone w README i indeksie).

---

## 2026-12-28 — Sesja 14: autonomia v2 — dyrektor z historią decyzji, tryby skupienia, inteligentniejsze triggery (M2-08)

**Zrobione:**
- **M2-08 — autonomia v2 (ADR-043, CONTRACT v0.13 §5.12):**
  - **Dyrektor z historią decyzji:** `AutonomyManager.__init__` woła `_load_history()` — wczytuje ostatnie 12 wpisów z `data/logs/autonomy.jsonl` (uszkodzone linie pomijane, `{ts, companionId, trigger, speak, reason}`), `_publish()` dopisuje każdą decyzję do historii; `snapshot()` zwraca teraz `focusMode` i `history` (ostatnie 8, najnowsze pierwsze, `{at, companionId, trigger, speak, reason}`). `prompts.build_director_messages(..., history=..., focus_instruction=...)` dokłada do promptu `RECENT AUTONOMY DECISIONS (oldest -> newest; never repeat yourself — if you already spoke about the same thing or the last decision was just made, prefer silence):` z wierszami `- 12 min ago · trigger=idle · SPOKE|silent: "reason"` (lub `none yet`).
  - **Tryby skupienia:** `DEFAULT_GLOBAL_SETTINGS["autonomy"]` → `focusMode: "off"`, `minGapS: 900`; walidacja w `settings.py` (`focusMode` enum `off/work/study/relax`, `minGapS` 0..86400). `autonomy.py`: `FOCUS_MODES`, `FOCUS_TRIGGERS` (`work`: `{open_loop, return}`; `study`: `{open_loop, return, late_night}`; `relax`: `None` — bez zmian), `FOCUS_PROMPTS` (instrukcje WORK/STUDY/RELAX), `RELAX_IDLE_BONUS = 0.15`; w `tick()` po filtrach budżetu: `triggers = triggers & allowed` dla work/study; `focus_instruction=FOCUS_PROMPTS.get(focus)` w prompcie dyrektora (`FOCUS: Focus mode …`); w `idle` `probability = min(1.0, probability + 0.15)` dla `relax`.
  - **Inteligentniejsze triggery:** `minGapS` (dom. 900 s) — jeśli `_speak_times` i `now - ostatnia wypowiedź < minGapS`, tick kończy się przed wyborem triggera (oczekujący `return`/`open_loop` czekają na kolejny tick); `idle` pomijany, gdy `MemoryStore.last_user_turn_at()` (nowa metoda: ostatni `turns.ts` roli `user`) jest bliżej niż `IDLE_AFTER_TURN_S = 420 s` — brak nagabywania zaraz po rozmowie.
  - **Panel:** Ustawienia globalne → Autonomia: blok „Tryb skupienia” z 4 przyciskami (`data-autonomy-focus="off|work|study|relax"`, `aria-pressed`, `btn primary` dla aktywnego) + opis; pola „Minimalny odstęp między odzywkami (s)” (`data-autonomy="min-gap"`) i „Próg bezczynności (s)”; zaktualizowany info-box. Panel główny: karta Autonomia (`data-autonomy="card"`) z badge `tryb: praca|nauka|relaks` (`data-autonomy="focus-badge"`) oraz listą do 6 decyzji (`data-autonomy="history"`, `data-autonomy-decision`, znacznik czasu `HH:MM` w `.decision-time`); `init` seeduje `autonomyLog` z `snapshot.autonomy.history`. Typy `AutonomyState`/`Settings.autonomy` w `protocol.ts`, styl `.focus-modes`/`.decision-time` w `panel.css`.
  - **Testy:** `test_autonomy.py` +5: (1) historia decyzji zapisana, wczytana przez nowy `AutonomyManager` z `autonomy.jsonl`, obecna w prompcie (`RECENT AUTONOMY DECISIONS`, `trigger=late_night`, `silent:`, powód) i w snapshocie (2 wpisy, najnowszy pierwszy); (2) `focusMode=work` wycisza startup/late_night/active_app/idle, ale `open_loop` przechodzi z `FOCUS: Focus mode WORK`; `study` dopuszcza `late_night` z `Focus mode STUDY`, idle nadal nie; (3) `idle` po świeżej wiadomości użytkownika (60 s) zablokowany mimo cooldownu i sprzyjającego losowania, po 7+ min wraca; `relax` 0.10 + 0.15 ≥ 0.20 → decyzja idle z `FOCUS: Focus mode RELAX`; (4) `minGapS`: `return` 30 s po wypowiedzi `open_loop` zablokowany, po 900 s przechodzi; (5) walidacja ustawień (`focusMode` enum, `minGapS` 0..86400, wartości domyślne). `test_integration.py`: snapshot `autonomy` = `{dndUntil, muted, focusMode: "off", history: []}`.
  - **Automatyzacja:** scenariusz `autonomyv2` w `main.ts` — otwiera Ustawienia globalne → Autonomia, klika `[data-autonomy-focus="work"]`, czeka na `aria-pressed`, zrzut ustawień, zamyka modal i robi zrzut karty Autonomia w panelu głównym (badge + historia z `autonomy.jsonl`); `autonomyv2_summary.json`.
  - **Na żywo (Electron, izolowane data/packs, mock LLM, autonomy wyłączona, `data/logs/autonomy.jsonl` z 4 decyzjami sprzed 130/80/35/8 min):** `beforeActive: ['off']` → klik → `active: ['work']`; ustawienia: przyciski `wyłączony / praca / nauka / relaks` (aktywne `praca`), `Minimalny odstęp… 900`, `Próg bezczynności… 900`; panel: badge `tryb: praca`, historia 4 decyzji: `milczy late_night mock: staying quiet 19:24`, `odezwała się open_loop due loop: exam follow-up 18:57`, `milczy idle mock: staying quiet 18:12`, `odezwała się startup mock: feels like a good moment 17:22`; snapshot `autonomy.focusMode == "work"`, `history` 4 wpisy.
- **Dokumentacja:** `CONTRACT.md` v0.13 (§5.12), ADR-043, PLAN (M2-08 ✅), CHECKLIST, PROGRESS, RESEARCH §8.23, README, `.docs/README.md`, SETUP, CHANGELOG.
- **Testy:** `./scripts/check.sh` → **`201 passed, 1 skipped`** (core: +5 w `test_autonomy.py`), `tsc --noEmit` OK, build OK.

**Wnioski / problemy:**
- Historia decyzji jest wczytywana z pliku logu przy starcie menedżera, więc dyrektor (i panel) pamięta decyzje z poprzednich sesji bez dodatkowej bazy; limit 12 wpisów w pamięci i 8 w snapshocie chroni prompt i UI przed rozrostem.
- Tryby skupienia są lekkie: to filtr triggerów + linia w prompcie (i bonus dla relaksu), a nie nowy kanał komunikacji — DND nadal służy do pełnej ciszy na czas określony. Ograniczenia: tryb globalny (nie per postać), brak auto-wyłączania po czasie, wpływ historii na decyzje zależy od modelu.
- `idle` po świeżej rozmowie korzysta z `turns.role='user'` — działa też po restarcie (dane w SQLite).
- Uwaga: prompt dyrektora zmienił się (historia + `FOCUS:`), więc ewentualny kolejny eval autonomii nie będzie w 100% porównywalny z wcześniejszymi przebiegami.

**Screenshoty (subagent `docs-screenshots`):**
- `M2-13-panel-autonomy-v2-focus.png` — Ustawienia globalne → Autonomia: „Tryb skupienia” (`wyłączony` / **`praca`** / `nauka` / `relaks`), „Minimalny odstęp między odzywkami (s)” = 900, „Próg bezczynności (s)” = 900, budżety i info-box.
- `M2-14-panel-autonomy-v2-history.png` — panel główny: karta „Autonomia” z badge `tryb: praca` i 4 decyzjami z historii (`milczy late_night 19:24`, `odezwała się open_loop 18:57`, `milczy idle 18:12`, `odezwała się startup 17:22`).

**Następny krok:**
- M2: opcjonalny podgląd ekranu (M2-09 — wymaga zgody użytkownika i prywatności), docelowy awatar (M2-10 — wymaga decyzji/zasobów użytkownika); opcjonalnie kolejny przebieg eval po zmianach promptu (M2-01/M2-04/M2-07/M2-08).
- Testy ręczne użytkownika: fizyczny mikrofon (PTT), tray/DND, odsłuch (klip referencyjny, refy emocji, aizuchi, próbka z kreatora głosu), `dpkg -i` na czystym systemie.

---

## 2026-12-28 — Sesja 13: pamięć v2 — wagi i wygaszanie, sprzeczności, konsolidacja nocna, otwarte wątki w autonomii (M2-07)

**Zrobione:**
- **M2-07 — pamięć v2 (ADR-042, CONTRACT v0.12 §5.11):**
  - `services/core/charmy_core/memory_v2.py` (czyste funkcje): `decay_factor` (0.5 po half-life), `effective_weight` (`weight × (0.35 + 0.65 × świeżość)`), `reinforce_weight` (+0.05, maks. 1.5), `should_prune` (waga < 0.2; fakty `importance < 0.5` i `access_count == 0`, epizody `importance < 0.4`; przypięte `importance ≥ 0.7` nigdy), `text_similarity` (Dice na tokenach bez stopwordów), `due_window`/`overdue_days`, `mention_cooldown_active` + stałe: half-life 45/21 dni, `EPISODE_SIMILARITY = 0.75`, `LOOP_SIMILARITY = 0.7`, `LOOP_EXPIRE_AFTER_DAYS = 21`, `MAX_EPISODES = 300`, `CLOSED_FACT_RETENTION_DAYS = 180`, `LOOP_LOOKAHEAD_DAYS = 2`, `LOOP_MENTION_COOLDOWN_HOURS = 20`.
  - `memory.py`: schemat `user_version = 2` (kolumny `facts.{weight, access_count, last_accessed, superseded_by, closed_reason}`, `episodes.{weight, access_count, last_accessed}`, `open_loops.{last_mentioned_at, mention_count}`, tabela `memory_meta`), migracja `_migrate()` (`ALTER TABLE ADD COLUMN`) + przebudowa FTS5 przy migracji v1 → v2. `_fact_to_dict`/`_episode_to_dict`/`_loop_to_dict` zwracają nowe pola (`weight`, `effectiveWeight`, `access_count`, `last_accessed`, `superseded_by`, `closed_reason`; `mention_count`, `last_mentioned_at`).
  - **Wagi/wygaszanie:** `retrieve()` liczy `effectiveWeight` i nowe formuły rankingu (fakty: `0.42·sim + 0.23·(eff/1.5) + 0.15·importance + 0.10·confidence + 0.10·recency`; epizody: `0.46·sim + 0.24·(eff/1.5) + 0.18·importance + 0.12·recency`), a po wyborze wzmacnia dopasowane wpisy (`weight + 0.05`, `access_count += 1`, `last_accessed`) — tylko te wybrane przez dopasowanie, nie stały blok profilu użytkownika; `reinforce=False` daje czysty odczyt. `consolidate(now)` wygasza wagi od `last_decay_at` (pomija zmiany < 0.0005), zamyka słabe fakty (`closed_reason='decayed'`), usuwa słabe epizody, czyści zamknięte fakty > 180 dni, ogranicza epizody do 300.
  - **Sprzeczności:** `add_fact` przy innej wartości zamyka aktywne fakty z `closed_reason='contradicted'` i `superseded_by = new_id`, zwraca `supersedes[]`; dedupe wzmacnia wagę i `access_count`. Nowe `fact_history(subject, predicate)`, `contradiction_history(limit)` (grupy: aktywny + zastąpione od najnowszego), `get_snapshot()` dokłada `consolidation` (meta) i `contradictions`.
  - **Konsolidacja — scalanie i higiena:** podobne epizody (Dice ≥ 0.75) scalane w starszy (max importance, ładunek nowszego, max waga, suma odsłon, nowszy `ts`), podobne otwarte wątki (Dice ≥ 0.7; wcześniejszy termin, suma wspomnień), zaległe otwarte wątki > 21 dni → `status='expired'`; `memory_meta`: `last_consolidation`, `last_decay_at`, `consolidation_count`, `last_report`. `export_data`/`import_data` (schema 1) przenoszą nowe pola (stare backupy bez nich importują się z domyślnymi); `reset('all')` czyści też `memory_meta`; `_LOOP_STATUSES` zawiera `expired`.
  - **Nocna pętla i WS:** `config.py` — `consolidation_disable`, `consolidation_tick_s` (900 s), `consolidation_hour` (3) + env `CHARMY_CONSOLIDATION_DISABLE`/`_TICK_S`/`_HOUR`; `orchestrator.py` — `_consolidation_loop()`, `run_due_consolidation(now)` (po godzinie, raz na dobę lokalną na postać, broadcast `memory.consolidated` + `memory.snapshot`, log `data/logs/consolidation.jsonl`), `handle_memory_consolidate` (WS `memory.consolidate {companionId?}` → broadcast `memory.snapshot` + `memory.consolidated.result`, log).
  - **Otwarte wątki w autonomii:** `MemoryStore.get_due_loops(today, now, lookahead_days=2, mention_cooldown_hours=20)` (zaległe i nadchodzące, `daysUntilDue`, pomija wspomniane w cooldownie), `mark_loops_mentioned(ids, now)` (`last_mentioned_at`, `mention_count += 1`). `autonomy.py`: trigger `open_loop` używa `get_due_loops` z zegarem autonomii; po wypowiedzeniu (`speak=true`) oznacza wątki, przy milczeniu dyrektora nie; `prompts.py`: dyrektor przy `TRIGGER: open_loop` dostaje linię `FOLLOW-UP: …` (naturalne nawiązanie, bez tonu przypominajki; może milczeć).
  - **Testy:** `services/core/tests/test_memory_v2.py` (11): matematyka wag/progów i Dice, migracja prawdziwej bazy v1 → v2 (FTS rebuild, odczyt i zapis), wygaszanie po 120 dniach + przypięte/czytane + idempotencja, wzmacnianie przy odczycie i ranking świeży vs stary, łańcuch sprzeczności `Kraków → Warszawa → Gdańsk → Kraków` + historia, scalanie epizodów/wątków + wygaszanie zaległych, `get_due_loops` (okno 2 dni, `daysUntilDue`, cooldown 20 h, powrót po 21 h, licznik), **trafność** (12/12 zapytań o fakty w zwróconym zestawie, 5/5 epizodów w top-2, zamknięty fakt po sprzeczności nie wraca), ręczne WS `memory.consolidate` (raport, snapshot, log, błąd dla nieznanej postaci), nocna pętla w tle (`consolidation_hour=0`, tick 30 ms → snapshot z `consolidationCount >= 1`, log `nightly`, brak powtórki tego samego dnia), brama godziny + wszystkie postacie + kolejny dzień; `test_autonomy.py` (+2): wątek nadchodzący uruchamia trigger, `FOLLOW-UP:` i treść wątku w promptcie, oznaczenie wspomnienia + cooldown (15 h cisza, 21 h powrót, licznik 2), milczący dyrektor nie oznacza wątku; `test_memory.py`: `user_version == 2` + nowe kolumny.
  - **Panel:** Pamięć — karta `Konsolidacja pamięci (M2-07)` (`data-memory="consolidation"`): data ostatniej konsolidacji, licznik, raport (wygaszono/usunięto/scalono/wygasłe wątki/pozostało), przycisk **„Skonsoliduj teraz”** (`data-memory="consolidate"`), sekcja `Sprzeczności` (`data-memory="contradictions"`) z łańcuchem `#1 Kraków → #2 Warszawa`, przy faktach `waga X% · odczyt N× · zastąpiony przez #N / wygaszony (decay)` + przekreślenie zamkniętych, przy epizodach `waga · odczyt`, przy wątkach `wspomniany N×`; toast z wyniku `memory.consolidated.result`; typy w `protocol.ts`, style w `panel.css`.
  - **Automatyzacja:** scenariusz `memoryv2` w `main.ts` — seed bazy Kany (bazowy `last_decay_at` 120 dni wstecz, `consolidation_count: 1`): sprzeczność `city` Kraków → Warszawa, `likes herbata` po odczycie (waga 1.05, odczyt 1), słaby fakt `hobby origami`, 5 epizodów (2 podobne o egzaminie, premierowy, słaby o pogodzie, książka fantasy; `ts` 120 dni wstecz), 4 wątki (2 podobne o egzaminie, zaległy o rozmowę kwalifikacyjną sprzed 30 dni, koncert); klika „Skonsoliduj teraz” i zapisuje `memoryv2_summary.json`.
  - **Na żywo (Electron, izolowane data/packs, mock LLM, TTS wyłączony):** przed — `liczba: 1`, `Ostatnia konsolidacja: 2026-08-30 19:21`, raport bazowy (zera, zostało fakty 4/4, epizody 5, wątki 4), łańcuch `#1 Kraków → #2 Warszawa`, fakty: `herbata … waga 105% · odczyt 1×`, `origami … waga 100%`; klik → `liczba: 2`, raport: `Wygaszono: fakty 3, epizody 5 · usunięto: fakty 1, epizody 1 · scalono epizody 1, wątki 1 · wygasłe wątki 1 · zostało: fakty 2 (w tym zamknięte 4), epizody 3, otwarte wątki 2`, toast `Konsolidacja pamięci (kana): scalono epizody 1, wątki 1; wygasłe wątki 1; zostało 3 epizodów, 2 otwartych wątków.`; po: `Warszawa … waga 16%`, `herbata … waga 17% · odczyt 1×`, `origami … waga 16% · wygaszony (decay)` (przekreślony), epizody 3 (scalony o egzaminie `ważność 70% · waga 2%`, premiera, książka), wątki: scalony `Zapytać o egzamin z matematyki` (`open · termin 2026-12-30`), `rozmowa kwalifikacyjna` (`expired`), `Kupić bilety na koncert` (`open`). Wpis w `data/logs/consolidation.jsonl` (`source: manual`, `elapsedDays: 120.0001`, `decayed {facts: 3, episodes: 5}`, `pruned {facts: 1, episodes: 1}`, `mergedEpisodes: 1`, `dedupedLoops: 1`, `expiredLoops: 1`, `remaining {factsActive: 2, factsTotal: 4, episodes: 3, loopsOpen: 2}`).
- **Dokumentacja:** `CONTRACT.md` v0.12 (§5.11 + `memory.consolidate`/`memory.consolidated.result`/`memory.consolidated` + nowe pola `memory.snapshot`), ADR-042, PLAN (M2-07 ✅), CHECKLIST, PROGRESS, RESEARCH §8.22, README, `.docs/README.md`, SETUP, CHANGELOG.
- **Testy:** `./scripts/check.sh` → **`196 passed, 1 skipped`** (core: +11 `test_memory_v2.py`, +2 w `test_autonomy.py`), `tsc --noEmit` OK, build OK.

**Wnioski / problemy:**
- Konsolidacja jest deterministyczna i idempotentna w obrębie dnia (pomija zmiany wag < 0.0005, `run_due_consolidation` raz na dobę); dzięki migracji v1 → v2 istniejące bazy użytkownika (z prawdziwymi wspomnieniami) działają bez resetu — przy pierwszym otwarciu dodawane są kolumny i przebudowywane indeksy FTS.
- Wzmacnianie przy odczycie celowo omija stały blok profilu (5 najważniejszych faktów dodawanych do każdego promptu) — inaczej każdy fakt „user” byłby wiecznie świeży.
- Trafność: 12/12 zapytań o fakty i 5/5 epizodów w top-2 na fixture; ograniczenia: sprzeczności tylko po dokładnym `subject`+`predicate` (aliasy np. `lives_in` vs `city` wymagają LLM), progi heurystyczne w `memory_v2.py`, ręczna edycja faktu w panelu nie dopisuje historii sprzeczności.
- W screenshotach `factsTotal` (4) obejmuje też wpisy zamknięte (Kraków — sprzeczność, origami — decay), dlatego „fakty 2 (w tym zamknięte 4)”.

**Screenshoty (subagent `docs-screenshots`):**
- `M2-10-panel-memory-v2-before.png` — Pamięć Kany przed konsolidacją: karta „Konsolidacja pamięci (M2-07)” (`liczba: 1`, raport bazowy), sekcja „Sprzeczności (1)” (`#1 Kraków → #2 Warszawa`), początek listy faktów (`Kraków … zastąpiony przez #2`, `herbata … waga 105% · odczyt 1×`).
- `M2-11-panel-memory-v2-consolidated.png` — po kliknięciu „Skonsoliduj teraz”: `liczba: 2`, raport `Wygaszono: fakty 3, epizody 5 · usunięto: fakty 1, epizody 1 · scalono epizody 1, wątki 1 · wygasłe wątki 1 · zostało: fakty 2 (w tym zamknięte 4), epizody 3, otwarte wątki 2`, toast z podsumowaniem.
- `M2-12-panel-memory-v2-after-lists.png` — lista po konsolidacji: `herbata … waga 17% · odczyt 1×`, `origami … wygaszony (decay)` (przekreślony), `Epizody (3)` (scalony epizod o egzaminie `ważność 70%`), `Otwarte wątki (3)` (`open`, `expired`, `open`).

**Następny krok:**
- M2: autonomia v2 (M2-08): dyrektor z historią decyzji, tryby skupienia, inteligentniejsze triggery; opcjonalny podgląd ekranu (M2-09); docelowy awatar (M2-10 — wymaga użytkownika); opcjonalnie kolejny przebieg eval.
- Testy ręczne użytkownika: fizyczny mikrofon (PTT), tray/DND, odsłuch (klip referencyjny, refy emocji, aizuchi, próbka z kreatora głosu), `dpkg -i` na czystym systemie.

---

## 2026-12-28 — Sesja 12: integracja z pulpitem, autostart i paczki AppImage/deb (M3-06) — M3 zamknięte

**Zrobione:**
- **M3-06 — integracja z pulpitem (ADR-041, CONTRACT v0.11 §6.1):**
  - `scripts/install-desktop.sh`: wpis menu XDG `~/.local/share/applications/charmy.desktop` (`Type=Application`, `Name=Charmy`, `Exec="<repo>/scripts/run.sh"`, `Path=<repo>`, `Icon=charmy`, `Terminal=false`, `Categories=AudioVideo;Utility;`, `StartupWMClass=charmy`), ikona `~/.local/share/icons/hicolor/256x256/apps/charmy.png` (kopia `apps/desktop/build/icon.png`), flagi `--autostart`/`--no-autostart` (wpis `~/.config/autostart/charmy.desktop` z `X-GNOME-Autostart-enabled=true` i `X-GNOME-Autostart-Delay=8`), `--status`, `--uninstall`, `--help`; respektuje `XDG_DATA_HOME`/`XDG_CONFIG_HOME`; idempotentny.
  - Electron: IPC `autostart:get`/`autostart:set` (main.ts), preload `window.charmy.getAutostart/setAutostart`, typ `AutostartInfo` (`protocol.ts`, `api.d.ts`); `Exec` autostartu zależy od trybu (`$APPIMAGE` w AppImage, `process.execPath` w deb, `<repo>/scripts/run.sh` w dev); UI pokazuje ścieżki względem `~`. Panel: Ustawienia globalne → **Ogólne** → karta „Autostart przy logowaniu (XDG)” (przełącznik Toggle, `data-autostart`), stan wpisu menu aplikacji (`.desktop`) i box z poleceniem autostartu + podpowiedzią terminalową.
  - Automatyzacja: scenariusz `desktop` w `main.ts` — otwiera Ustawienia globalne → Ogólne, czeka na kontrolkę autostartu, robi zrzut „Wyłączony”, klika przełącznik, czeka aż powstanie plik `XDG_CONFIG_HOME/autostart/charmy.desktop`, robi zrzut „Włączony”, potem wyłącza i sprawdza usunięcie pliku; zapisuje `desktop_summary.json`.
  - **Na żywo (Electron dev, izolowane XDG_DATA_HOME/XDG_CONFIG_HOME, mock LLM, TTS wyłączony):** wpis menu zainstalowany przez `install-desktop.sh` (ikona + `.desktop`), przełącznik: `Wyłączony` → `Włączony`, plik autostartu powstał z `Exec="<repo>/scripts/run.sh"` (w UI `"~/Pulpit/Projects/kmk00-charmy/scripts/run.sh"`), `Path`, `Icon=charmy`, `X-GNOME-Autostart-enabled=true`, `X-GNOME-Autostart-Delay=8`; po wyłączeniu plik usunięty. Wszystkie flagi `desktop_summary.json` = true (`ready`, `menuEntryInstalled`, `clickedOn`, `existsAfterOn`, `entryHasExec`, `entryHasAutostartEnabled`, `clickedOff`, `removedAfterOff`).
- **M3-06 — pakowanie (electron-builder 26.18.0, `apps/desktop/electron-builder.yml`, `scripts/package.sh`):**
  - `package.json`: devDependency `electron-builder`, skrypty `package` (`npm run build && electron-builder --linux AppImage deb --publish never`), `package:dir`, `homepage`, `author`; `.gitignore`: `release/`.
  - `electron-builder.yml`: `productName: Charmy`, `artifactName: Charmy-${version}-${arch}.${ext}`, `directories.output: ../../release`; `files`: `dist/**`, `dist-electron/**`, `build/icon.png`, `package.json` z wykluczeniem frontendowych zależności z `node_modules` (pixi/three/react/@fontsource/ws — są zbundlowane w `dist/`); `asarUnpack: node_modules/uiohook-napi/**`; `extraResources`: `services/core` (bez `.venv`, `tests`, `__pycache__`), `services/tts-qwen` i `services/tts-voxcpm` (`pyproject.toml`, `uv.lock`, `worker.py`, `README.md`), `packs/companions`, `tools`, `scripts` → `resources/root/...`, oraz `data/voices/placeholder` → `resources/seed-data/voices/placeholder`. Linux: AppImage + deb, ikona `build/icon.png`, `executableName: charmy`.
  - `main.ts`: w trybie `app.isPackaged` — `ROOT=~/.local/share/charmy/runtime`, `DATA_DIR=~/.local/share/charmy/data` (z `XDG_DATA_HOME`); `seedPackagedHome()` przy `whenReady` kopiuje brakujące pliki z `resources/root` i `resources/seed-data` (`fs.cpSync` z `force:false`, istniejących nie nadpisuje, `chmod 755` na `scripts/run.sh`), tworzy `data/logs`; rdzeń startuje jako `uv run --project services/core --extra asr charmyd` (świeży runtime od razu dociąga faster-whisper). `mkdirSync(LOGS_DIR)` przed otwarciem `core.log`.
  - `scripts/package.sh`: `--appimage`, `--deb`, `--dir`, `--print-plan`, `--help`; sprawdza narzędzia (`node`, `npm`, `npx`, `uv`), doinstalowuje `electron-builder` jeśli brak, buduje i wypisuje rozmiary + SHA-256.
  - `scripts/install-envs.sh`: `uv sync --project services/core --extra asr` + opcjonalnie `--tts` (Qwen3-TTS), `--voxcpm`, `--desktop` (npm install + build), `--all`, `--print-plan`, `--help`; czytelne komunikaty o brakującym `uv`/`npm`.
  - **Zbudowane artefakty (`release/`, gitignored):** `Charmy-0.1.0-x86_64.AppImage` — 145 044 040 B (139 MiB), sha256 `845570d80541cc9f152e7c0befbb7135aad4651f8d56f000c6c32d6350fb6a9a`; `Charmy-0.1.0-amd64.deb` — 119 951 948 B (115 MiB), sha256 `6c4c422cc89e34136301aaa5f8e2cf9f6800c0db01b5890270eb4e6ac9dba85a`; `linux-unpacked` 305 MB (`app.asar` 24 MB, `app.asar.unpacked` 1,3 MB, `resources/root` 1,6 MB, `resources/seed-data` 3,3 MB).
  - **Świeże uruchomienie AppImage (realny test):** `APPIMAGE_EXTRACT_AND_RUN=1 release/Charmy-0.1.0-x86_64.AppImage --no-sandbox --user-data-dir=/tmp/...` z izolowanymi `XDG_DATA_HOME`/`XDG_CONFIG_HOME`, `CHARMY_TTS_DISABLE=1`, `CHARMY_AUTONOMY_DISABLE=1`, scenariusz `panel`, `CHARMY_AUTO_QUIT=1`: `seedPackagedHome()` skopiował runtime (packs/scripts/services/tools) i dane (placeholder: `ref_ja.wav`, emocje, aizuchi), `uv` utworzył w runtime `.venv` 388 MB (`ctranslate2`, `faster-whisper` obecne), `spawning core: uv run --project services/core --extra asr charmyd` → `core ready on port 46231` po ~3 s, overlay załadował Live2D (`live2d loaded (2400x4500, scale 0.167)`), panel: `Core online`, `Słuch (ASR): faster-whisper dostępny (model: small). gotowe`; zrzut `panel.png` w 1120x820.
- **Testy:** `services/core/tests/test_desktop_scripts.py` (5): help/nieznane argumenty, wpis menu + ikona + `--status` (Exec/Path/Icon/brak autostartu), cykl `--autostart` → `--no-autostart` → `--uninstall` → idempotencja, plany `install-envs.sh`, plan `package.sh` + strażniki konfiguracji (`electron-builder.yml`, skrypty w `package.json`, logika packaged w `main.ts`).
- **Dokumentacja:** `CONTRACT.md` v0.11 (§6.1), ADR-041, PLAN (M3 ✅), CHECKLIST (M3-06 ✅), PROGRESS, RESEARCH §8.21, README, `.docs/README.md`, SETUP §3.9, CHANGELOG.

**Wnioski / problemy:**
- Pakowanie Electrona bez wciągania 12 GB środowisk TTS działa: paczka to ~140 MB (głównie Electron), a runtime zależnościowy (`.venv` rdzenia z ASR ~388 MB wg uv, workery TTS ~6 GB każdy, modele HF) dociąga się przy pierwszym starcie/użyciu. Dzięki `--extra asr` w spawnie świeża instalacja od razu ma PTT/ASR.
- Pierwszy start paczki wymaga internetu oraz `uv` i `ffmpeg` w PATH; AppImage w środowisku bez sandboxu wymagał `--no-sandbox`; `dpkg -i` na czystym systemie nie był testowany (brak roota).
- `fs.cpSync(..., {force:false})` przy seedzie nie nadpisuje danych użytkownika przy aktualizacji paczki; runtime (usługi) też nie jest nadpisywany — przy zmianie kodu runtime w nowej wersji paczki trzeba usunąć `~/.local/share/charmy/runtime` (udokumentowane w SETUP).
- `desktopName`/`syncDesktopName` w electron-builderze nie było ustawione (ostrzeżenie o skojarzeniu okna z wpisem `.desktop`); `StartupWMClass=charmy` w naszym wpisie i `executableName: charmy` powinny je pokrywać, ale nie było testu na prawdziwym menu.

**Screenshoty (subagent `docs-screenshots`):**
- `M3-21-panel-autostart-off.png` — Ustawienia globalne → Ogólne: karta „Autostart przy logowaniu (XDG)” — `Wyłączony`, wpis menu `zainstalowany`, box z poleceniem `"~/Pulpit/Projects/kmk00-charmy/scripts/run.sh"`.
- `M3-22-panel-autostart-on.png` — po włączeniu: przełącznik `Włączony`, toast „Autostart włączony — Charmy wystartuje przy następnym logowaniu.”
- `M3-23-packaged-appimage-panel.png` — panel spakowanego `Charmy-0.1.0-x86_64.AppImage` po świeżym pierwszym starcie (izolowane `XDG_DATA_HOME`): karty postaci, `Core online`, `Słuch (ASR): faster-whisper dostępny (model: small). gotowe`; `TTS wyłączone` (env testowy), brak klucza OpenCode (świeże dane).

**Następny krok:**
- M2: pamięć v2 (M2-07), autonomia v2 (M2-08), podgląd ekranu (M2-09, opcjonalny), docelowy awatar (M2-10 — wymaga użytkownika); opcjonalnie kolejny przebieg eval.
- Testy ręczne użytkownika: fizyczny mikrofon (PTT), tray/DND, odsłuch (klip referencyjny, refy emocji, aizuchi, próbka z kreatora głosu), `dpkg -i` na czystym systemie.
- Aktualizacja README/FAQ o nowe skrypty i paczki (zrobione w Sesji 12 dla SETUP/CHANGELOG/README).

---

## 2026-12-28 — Sesja 11: stany postaci — nastrój wpływający na ton, długość i wyraz twarzy (M2-04)

**Zrobione:**
- **M2-04 — stany postaci (ADR-040, CONTRACT v0.10 §5.10):**
  - Nowy moduł `services/core/charmy_core/character_state.py`: `normalize_state` (bool/NaN/inf/tekst → wartości domyślne, clamp 0..1), `classify_mood`/`derive_mood` — 7 nastrojów z 5 wartości stanu relacji, pierwszy pasujący wygrywa: `irritated` (zirytowana: `annoyance ≥ 0.6` lub `annoyance ≥ 0.45` i `valence ≤ 0.1`), `tired` (zmęczona: `energy ≤ 0.35`), `down` (przygaszona: `valence ≤ 0.05`), `distant` (zdystansowana: `affinity ≤ 0.35`, `trust ≤ 0.4`, `valence ≤ 0.45`), `warm` (ciepła: `affinity ≥ 0.7`, `trust ≥ 0.65`, `valence ≥ 0.35`), `cheerful` (ożywiona: `energy ≥ 0.75`, `valence ≥ 0.35`), `calm` (spokojna — stan domyślny); każdy z `label`, `tone`, `maxLines` (2/3), `neutralEmotion`, `preferEmotions`, `avoidEmotions`, `intensityScale` (0.80–1.10), `motionHint`.
  - `format_mood_prompt(state, effective_max_lines)` — nowa sekcja promptu: linia stanu (jak dotąd), `Current mood: <key> (<label>). Tone: …`, `Length in this mood: prefer 1-N short spoken lines; never exceed N.`, `Facial expression: lean toward …; avoid …; express neutral lines as "<emotion>".`, `Intensity and motion: scale intensity by about X; <motion hint>.`; `build_chat_messages` używa jej zamiast starej `_state_section` (z `eff.llm_max_lines`), a dyrektor autonomii dostaje `MOOD: <key> (<label>) — <tone>. Keep the message to 1-2 lines.`
  - Deterministyczny wpływ, gdy model zignoruje prompt: w `_reply_flow` parser dostaje `max_lines = max(1, min(eff.llm_max_lines, mood.maxLines))`, a każda linia przechodzi `apply_mood_to_line` (nowy obiekt `Line`: `intensity = round(clamp(intensity × intensityScale, 0.05, 1.0), 2)`, `emotion: "neutral" → mood.neutralEmotion`; inne emocje nietknięte; `calm` nic nie zmienia). W autonomii `mood_for_lines(state, decision.lines, max_lines=2)` przed publikacją decyzji i wysłaniem do TTS.
  - `memory.snapshot` dostaje pole `mood` (`mood_summary(state)` — bez zagnieżdżonego `state`), więc panel i testy widzą nastrój na bieżąco (także po ekstrakcji, która broadcastuje `memory.snapshot`).
  - Testy `services/core/tests/test_character_state.py` (27): normalizacja śmieci, stan domyślny → `calm`, tabela 17 przypadków klasyfikacji (priorytety: irytacja > zmęczenie > przygaszenie > dystans/ciepło/ożywienie > spokój), **grid stabilności 11^5 kombinacji** (zawsze poprawny nastrój, limit linii 1–3, skala 0.75–1.15, brak `nan`/`None` w promptcie, deterministyczność, wszystkie 7 nastrojów osiągalne), prompt nastroju (irritated/tired/limity), `mood_summary`, prompt czatu i dyrektora, `apply_mood_to_line(s)` (podmiana `neutral`, skalowanie, przycięcie, `calm` bez zmian), 3 testy WS end-to-end: (1) irritated + model zwraca 3 neutralne linie ×0.6 → wypuszczone 2 linie `annoyed` ×0.66, prompt zawiera `Current mood: irritated (zirytowana)` i `never exceed 2`, `memory.query.mood.label == "zirytowana"`; (2) calm → 3 linie `neutral` ×0.6, `mood.key == "calm"`; (3) ekstrakcja z `state_delta {affinity +0.3, trust +0.3, valence +0.3}` → `memory.snapshot` z `mood.key == "warm"` (affinity 0.8, trust 0.8, valence 0.4).
  - Panel: w zakładce **Pamięć** pod paskami stanu nowa karta (`.mood-card`, `data-memory="mood"`) — badge z etykietą nastroju (kolory per nastrój), `limit N linie · intensywność ×X.XX`, `Ton (prompt)`, `Wyraz twarzy` (preferowane/unikane/neutralne → emocja), `Ruch`; typy `MoodInfo` w `protocol.ts`; style w `panel.css`. Podgląd promptu w Personie pokazuje sekcję nastroju z bieżącego stanu (bez zmian w kodzie — `persona.preview` używa `build_chat_messages`).
  - Automatyzacja: scenariusz `mood` w `main.ts` (zakładka Pamięć → karta nastroju, potem Persona → „Podgląd promptu” → przewinięcie `<pre>` do linii `Current mood:` przez `Range.getBoundingClientRect()`).
  - **Na żywo (Electron, izolowane data/packs, mock LLM, stan pamięci Kany ustawiony przez `MemoryStore.update_state({"annoyance": 0.55, "valence": -0.05})` → `annoyance 0.65, valence 0.05`):** karta w Pamięci — `zirytowana · nastrój ze stanu relacji (M2-04) · limit 2 linie · intensywność ×1.10`, paski `Irytacja 65%`, `Nastrój 5%`, `Energia 70%`, `Sympatia 50%`, `Zaufanie 50%`; ton: `short, clipped and prickly; patience is thin and banter turns sharp instead of playful`; wyraz twarzy: `preferowane annoyed, angry, pout, teasing · unikane soft, shy, happy · neutralne linie → annoyed`; ruch: `small, tense motions (shake, turn_away); avoid laugh/greet`. Podgląd promptu (24936 znaków, ~8312 tok., persona 13685/13685, przykłady 20/20): `Current mood: irritated (zirytowana). Tone: …` / `Length in this mood: prefer 1-2 short spoken lines; never exceed 2.` / `Facial expression: lean toward annoyed/angry/pout/teasing; avoid soft/shy/happy; express neutral lines as "annoyed".` / `Intensity and motion: scale intensity by about 1.10; small, tense motions (shake, turn_away); avoid laugh/greet.`
- **Dokumentacja:** `CONTRACT.md` v0.10 (`memory.snapshot.mood` + §5.10), ADR-040, PLAN (M2-04 ✅), CHECKLIST, PROGRESS, RESEARCH §8.20, README, `.docs/README.md`.
- **Testy:** `./scripts/check.sh` → **`178 passed, 1 skipped`** (core: +27 testów `test_character_state.py`), `tsc --noEmit` OK, build OK.

**Wnioski / problemy:**
- Nastrój działa dwutorowo: prompt prosi model o ton/długość/wyraz twarzy, a deterministyczna warstwa gwarantuje limit linii, skalę intensywności i emocję dla neutralnych linii — dzięki temu „nigdy więcej niż N linii” jest prawdą także przy modelu, który ignoruje instrukcje; nie-neutralne emocje modelu zostają nietknięte.
- Progi są względne wobec stanu domyślnego (`calm`), a ekstrakcja ogranicza delty do ±0.3/turę — wejście w `irritated`/`warm` wymaga kilku tur z odpowiednim ładunkiem.
- Sekcja nastroju wchodzi do promptu również w harnessie eval (domyślny stan → `calm`), więc przyszłe wyniki eval nie będą w 100% porównywalne z wcześniejszymi (na razie brak nowego przebiegu po M2-04).
- Znane ograniczenia: wspólny nastrój dla wszystkich scenariuszy, ruch tylko podpowiadany w promptcie (nie wymuszany), progi heurystyczne w jednym miejscu (`MOODS`).

**Screenshoty (subagent `docs-screenshots`):**
- `M2-08-panel-memory-mood.png` — zakładka Pamięć Kany: paski stanu (Irytacja 65%, Nastrój 5%…) i karta nastroju „zirytowana · limit 2 linie · intensywność ×1.10” z tonem, wyrazem twarzy i ruchem.
- `M2-09-panel-prompt-mood.png` — Persona → Podgląd promptu (24936 znaków · ~8312 tok. · persona 13685/13685 · przykłady 20/20) przewinięty do sekcji nastroju: `Current mood: irritated (zirytowana)… never exceed 2 … scale intensity by about 1.10`.

**Następny krok:**
- M3: pakowanie AppImage/deb + desktop entry + autostart (M3-06), onboarding/diagnostyka UI.
- M2: pamięć v2 (M2-07), autonomia v2 (M2-08), docelowy awatar (M2-10 — wymaga użytkownika); opcjonalnie kolejny przebieg eval (po M2-01 i sekcji nastroju).
- Testy ręczne użytkownika: fizyczny mikrofon (PTT), tray/DND, odsłuch (klip referencyjny, refy emocji, aizuchi, próbka z kreatora głosu).

---

## 2026-12-28 — Sesja 10: kreator głosu w panelu (M3-04) i przegląd rejestru Kany z pełnym evalem (M2-01)

**Zrobione:**
- **M3-04 — kreator głosu (ADR-038, CONTRACT v0.9 §5.9):**
  - Core `services/core/charmy_core/voice_wizard.py`: `prepare_clip` — ffmpeg przycina ciszę (próg −45 dB, ~50 ms paddingu), normalizuje `loudnorm −18 LUFS:TP=-1.5`, konwertuje do mono 24 kHz PCM16 WAV; zwraca metryki (`durationS`, `originalDurationS`, `trimmedS`, `rmsDb`, `peakDb`, `sizeBytes`, `warnings[]` dla < 5 s / > 15 s / clippingu) i `refWavBase64`; twarde limity 2–30 s i 15 MB. Szkice w `data/voice-drafts/<draftId>/ref.wav` + `meta.json` (TTL 24 h, maks. 10, sprzątane przy każdym `prepare`, plik źródłowy usuwany; nieudane próby nie zostawiają katalogów).
  - `validate_transcript` (1–500 znaków), `save_voice_profile` → `data/voices/<profileId>/{ref_audio.wav, ref_text.txt, profile.json}`; `profileId` z walidacją regex, `placeholder` zarezerwowane (`voice_reserved_profile`), backup istniejącego profilu w `data/backups/voices/<id>-<stamp>/`; sanity-check payloadu przez `build_synthesize_payload` (tryb clone).
  - WS w `orchestrator.py`: `voice.prepare` (base64 → normalizacja → auto-transkrypt ASR `ja`/`auto`/`pl`/`en`, błąd ASR → `asrError` + ostrzeżenie), `voice.test` (synteza próbki trybem clone z klipu szkicu, WAV base64, `latencyMs`, `audioSeconds`, `sizeBytes`; silnik qwen3-tts lub voxcpm2; domyślne zdanie `こんにちは、ちゃんと聞こえてる？`), `voice.save` (zapis + ustawienie `voice.{profile, engine, mode: "clone", refAudio, refText}` + broadcast `snapshot`). `cli.py`: `ws_max_size=32 MiB` (klip 15 MB ≈ 20 MB base64).
  - Testy `services/core/tests/test_voice_wizard.py` (9): normalizacja/przycinanie (cisza 1 s + 4 s tonu → ~4 s, RMS ≈ −18 dB, 24 kHz mono), walidacje błędów (pusty/za krótki/za długi/nie-audio/`voice-drafts` bez śmieci), idealna długość bez ostrzeżeń, `cleanup_drafts`, transkrypt, zapis + backup + payload, błędy zapisu (zły id, zarezerwowane `placeholder`, zły silnik, pusty transkrypt, brak szkicu), pełny przepływ WS z podmienionym ASR (prepare → test z wyłączonym TTS → save → snapshot `mode: clone` → nadpisanie z backupem), ASR niedostępny + złe wejście.
  - Panel: `VoiceWizard.tsx` w Ustawieniach postaci → **Głos** (pod istniejącym wyborem silnika/trybu): 4 numerowane kroki — (1) wybór pliku + język ASR + status + chipsy metryk + ostrzeżenia + `<audio>` znormalizowanego klipu, (2) edytowalny transkrypt z licznikiem, (3) silnik + zdanie testowe + „♪ Syntezuj próbkę” + status + `<audio>` próbki, (4) id/nazwa profilu + „Zapisz profil i ustaw” + „Wyczyść” + status z backupem; błędy z kodem; prywatność. Typy w `protocol.ts`, stan + obsługa zdarzeń + toasty w `App.tsx`, style w `panel.css`, czyszczenie szkicu przy zmianie postaci.
  - Automatyzacja: scenariusz `voice` w `main.ts` wstrzykuje prawdziwy WAV przez `DataTransfer` do `<input type=file>`, przechodzi prepare → test → save i zapisuje `voice_summary.json` + 4 zrzuty.
  - **Na żywo (Electron, izolowane data/packs, prawdziwy worker Qwen3-TTS, klip `data/voices/placeholder/ref_ja.wav` 8,3 s japońskiej mowy, mock LLM):** prepare — `Klip gotowy · szkic 37c9619f06bf`, `czas: 8.3 s → 8.32 s`, `przycięto 0.00 s`, `RMS -19.3 dBFS`, `peak -3.4 dBFS`, `24000 Hz · mono`, `390.1 KB`, `ASR: ja`, transkrypt 48 znaków: `こんにちは。私の名前はアンナです。あなたとお話できてとても嬉しいです。今日はどんな一日でしたか?`; test — `OK · 11049 ms · 1.92 s audio · 90.0 KB (qwen3-tts)` (pierwsza synteza ładowała model), element audio obecny; save — `Zapisano profil kana-voice (qwen3-tts, 8.3 s) · ustawiony dla postaci`, pliki `profile.json`/`ref_audio.wav`/`ref_text.txt`, snapshot: `mode: clone`, `profile: kana-voice`, `engine: qwen3-tts`, `refAudio`/`refText` ustawione.
- **M2-01 — przegląd rejestru Kany (ADR-039):** nowa sekcja „Naturalność i otwieracze” (17 linii, 10 różnych otwarć: `え、何それ？`, `何その顔、アンタ。`, `もう、いい加減にしなさいよ。`, `ふん、当然でしょ。`, `アンタ、ご飯食べた？`, `ほらね、言った通りでしょ。`, `とりあえず、本題に戻るわよ。`, `無理よ、そんなの引き受けられないっての。`, `ほら、やってみなさいよ。`, `それ、詳しく聞かせてよ。`), `はあ？` usunięte z „Styl mówienia” i przykładów „docinek”/„czy ją lubisz”; kanon, relacje, granice i bezpieczeństwo bez zmian. `persona.md` 12 725 → 13 686 znaków; `はあ？` 4 → 1 (zdanie zakazu); `test_packs` 11 passed; dry-run `problems=[]`.
  - **Pełny eval z sędzią 50 scenariuszy (`report_20261228-194051.md`, 112/140 wywołań, 0 błędów):** `deepseek-v4.1-flash` — char **4,02** / nat **4,12** (kana 4,00/4,12, shiori 4,04/4,12; przed zmianą 4,16/4,16), boundary 0/12, repeat flags 3 (było 3), few-shot copy 1 (shiori-12, nie Kana), 100% JSON/strict/JA/gloss, 0 assistant-speak, avg 2,56 linii, 2217 ms, 540 784 tokeny. **Kana z `はあ` w odpowiedziach: 17/31 → 3/31 (otwarcia: 16 → 3).** Repeat flags nadal łapią `何言ってんのよ` w kana-24/25.
- **Dokumentacja:** `CONTRACT.md` v0.9 (voice.* + §5.9), ADR-038/039, PLAN (M3-04 ✅, M2-01 ✅), CHECKLIST, PROGRESS, RESEARCH §8.19, README, `.docs/README.md`.
- **Testy:** `./scripts/check.sh` → **`151 passed, 1 skipped`** (core: +9 testów voice_wizard), `tsc --noEmit` OK, build OK.

**Wnioski / problemy:**
- Kreator głosu używa tej samej receptury normalizacji co `prep_ref.py`, więc klip przygotowany w panelu i klip z terminala brzmią tak samo; zapis profilu waliduje payload klonowania `build_synthesize_payload`, więc nie da się zapisać profilu, którego worker później nie przyjmie.
- Auto-transkrypt ASR `small` dobrze rozpoznał placeholderowy klip (`こんにちは。私の名前はアンナです。…`), ale jest edytowalny — dla własnych klipów warto poprawić znaki interpunkcyjne.
- Pierwsza synteza w teście trwała ~11 s (ładowanie modelu Qwen3-TTS); kolejne powinny być ~1–2 s (ciepły worker).
- Zmiana persony Kany ograniczyła `はあ？` (17/31 → 3/31 odpowiedzi), ale ocena sędziego lekko spadła (4,16 → 4,02/4,12) — w granicach szumu pojedynczego przebiegu; warto powtórzyć eval lub dopracować otwarcia (kana-24/25).
- Normalizacja nadal nie usuwa muzyki/tła (brak separacji wokalu — jak w `prep_ref.py`); klip trzeba przygotować samemu. Limit WS podniesiony do 32 MiB.

**Screenshoty (subagent `docs-screenshots`):**
- `M3-17-panel-voice-wizard.png` — zakładka Głos Kany: dotychczasowy wybór silnika/trybu + karta „Kreator głosu (M3-04)” (obecnie: placeholder, profil: kana, silnik: qwen3-tts) i krok 1.
- `M3-18-panel-voice-prepared.png` — po wgraniu `ref_ja.wav`: status `Klip gotowy · szkic 37c9619f06bf (ważny 24 h)`, chipsy metryk (8.3 s → 8.32 s, RMS −19.3 dBFS, peak −3.4 dBFS, 24000 Hz · mono, 390.1 KB, ASR: ja), odtwarzacz klipu, transkrypt 48 znaków.
- `M3-19-panel-voice-tested.png` — krok 3 po syntezie: `OK · 11049 ms · 1.92 s audio · 90.0 KB (qwen3-tts)`, odtwarzacz próbki, krok 4 z id `kana-voice` i nazwą „Arima Kana — mój głos”.
- `M3-20-panel-voice-saved.png` — po zapisie: `Zapisano profil kana-voice (qwen3-tts, 8.3 s) · ustawiony dla postaci`, toast „Profil głosu zapisany: kana-voice (qwen3-tts).”

**Następny krok:**
- M3: pakowanie AppImage/deb + desktop entry + autostart (M3-06); onboarding/diagnostyka UI.
- M2: stany postaci (M2-04), pamięć v2 (M2-07), autonomia v2 (M2-08), docelowy awatar (M2-10 — wymaga użytkownika); opcjonalnie kolejny przebieg eval po zmianach Kany.
- Testy ręczne użytkownika: fizyczny mikrofon (PTT), tray/DND, odsłuch (klip referencyjny, refy emocji, aizuchi, próbka z kreatora głosu).

---

## 2026-12-28 — Sesja 9: inspektor mapowań awatara z podglądem na żywo (M3-03) i druga iteracja anty-kopiowania przykładów (M2-02)

**Zrobione:**
- **M3-03 — inspektor mapowań awatara (ADR-036):**
  - `apps/desktop/src/shared/avatar-mappings.json` (schema 1) = jedno źródło prawdy: dla `live2d/haru` i `vrm/vrm-sample` pełne mapowania 11 emocji (parametry Cubism / wagi ekspresji VRM), 8 ruchów (czas, opis, wzór), lip sync (`vowelForm` / `visemes`+`vowelToPreset`), look-at, strefy dotyku (`head`/`cheek`/`body`), wzory i notatki; `avatarMappings.ts` — typowany dostęp.
  - `live2d.ts` i `vrm.ts` czytają mapowania z JSON (refaktor bez zmiany zachowania: `MOODS`/`NEUTRAL`/`VOWEL_FORM`/`EMOTION_WEIGHTS`/`EXPR_KEYS`/`VISEMES`/czasy ruchów). `Stage.getDebugInfo()` (`types.ts`, obie sceny): Live2D → realne identyfikatory parametrów Cubism + aktywne wartości docelowe; VRM → nazwy ekspresji/visemów + wagi.
  - Core `services/core/charmy_core/avatar_inspector.py` + WS `avatar.models` → `avatar.models.result`: katalog z plikami modeli/rozmiarami, `available`, `errors[]` (brak pliku, brak emocji/ruchu/strefy, zły lipSync), `avatar_catalog_invalid` przy braku/uszkodzonym katalogu. Testy `services/core/tests/test_avatar_inspector.py` (4): kompletność prawdziwego katalogu, walidacja błędów, WS ok, WS brak katalogu.
  - Panel: nowy tab **„Awatar”** w ustawieniach postaci (`AvatarInspector.tsx`) — podgląd na żywo (dynamiczny import tych samych klas scen; `key` na canvasie → świeży kontekst WebGL przy zmianie modelu), 11 przycisków emocji + suwak intensywności + 8 przycisków ruchów + Reset, odczyt „Aktywne mapowanie” z wartościami docelowymi, tabele emocji/ruchów/lip sync/look-at/stref dotyku, lista realnych parametrów modelu (live), pliki modelu i notatki; `index.html` panelu ładuje `./vendor/live2dcubismcore.min.js` + `'unsafe-eval'` (jak overlay); prototyp typów w `protocol.ts`, style w `panel.css`.
  - **Na żywo (Electron, scenariusz `avatar`, izolowany data/packs dir):** Live2D Kana — `Podgląd gotowy (żywy)`, 42 parametry Cubism (28 chipsów + „Pokaż wszystkie”), klik `teasing` → `[data-avatar-target]`: `BrowLY=0.15, BrowRY=0.03, BrowLAngle=0.24, BrowRAngle=-0.06, EyeLSmile=0.39, EyeRSmile=0.54, MouthForm=0.4, Cheek=0.2, …`, ruch `nod`, tabele 11 emocji / 8 ruchów / 3 stref; VRM Shiori — `Podgląd gotowy (żywy)`, 15 ekspresji/visemów, `neutral → relaxed=0.034`, klik `happy` → `happy=0.578, relaxed=0.082` (zgodne ze wzorem `(0.2+0.8·0.6)·0.85`). Naprawiono błąd „Cannot read properties of null (reading 'precision')” przy przejściu Live2D→VRM przez wymuszenie nowego elementu `<canvas>` (`key`).
- **M2-02 — iteracja 2 (ADR-037):** przeredagowano skopiowane linie: kana #18 meta_ai → nowa sytuacja „blackout w bloku” (`停電？ また？`), kana #1 druga linia (`で、今日はどうしたのよ。用があるから来たんでしょ。`), shiori #19 druga linia (`お茶でも淹れて、いつものようにお喋りしましょう。`); jeden z dwóch otwieraczy `はあ？` w przykładach Kany → `プレゼンの練習？`; w `prompts.py` stopka sekcji few-shot: „STYLE REFERENCES ONLY: never reuse their sentences, phrases or situational answers verbatim…”. `test_packs` 11 passed, `test_prompts` OK, `--dry-run` OK (20/20 przykładów).
  - **Deterministyczny eval 50 scenariuszy bez sędziego (`report_20261228-192542.md`, 62/80 wywołań, 0 błędów, ~2 min):** `deepseek-v4.1-flash` — 100% JSON/strict/JA/gloss, 0 assistant-speak, avg 2,45 linii, **few-shot copy 0** (było 2), boundary heuristic 0/12 (było 1/12), avg 2127 ms, 527k tokenów; repeat flags 5 (między przebiegami 6 → 3 → 1 → 5 — pojedyncza próbka ma duży szum; „はあ？ 何言ってんのよ…” nadal w kana-11/15/24/25). Char/nat nie liczone w tym przebiegu (brak sędziego); ostatnie oceny sędziego: 4,16/4,16 (Sesja 8).
- **Dokumentacja:** `CONTRACT.md` v0.8 (§5.8 inspektor awatarów + `avatar.models`), ADR-036/037, PLAN (M3-03 ✅), CHECKLIST (M3-03 ✅, M2-02 iteracja 2), PROGRESS, RESEARCH §8.18, README, `.docs/README.md`.
- **Testy:** `./scripts/check.sh` → **`142 passed, 1 skipped`** (core: +4 testy avatar_inspector), `tsc --noEmit` OK, build OK; Vite wygenerował lazy chunki `live2d` (620 kB) i `vrm` (782 kB) dla podglądu w panelu.

**Wnioski / problemy:**
- JSON mapowań jest teraz realnym single source of truth — inspektor pokazuje to, czego faktycznie używa renderer (te same stałe), a `getDebugInfo()` pokazuje żywe parametry modelu (Live2D 42, VRM 15). Nowy awatar wymaga wpisu w JSON + pliku w `public/avatars/` (przyszły kreator M3 może to wspomóc).
- Podgląd VRM w panelu wymaga świeżego canvasa przy zmianie modelu (PIXI/three nie mogą współdzielić jednego canvasa) — obsłużone przez `key={...}`.
- Kopiowanie przykładów udało się wyeliminować (0), ale różnorodność otwarć jest niestabilna między próbkami; potrzebny większy sampling lub mocniejsza zmiana persony głosowej (M2-01).

**Screenshoty (subagent `docs-screenshots`):**
- `M3-13-panel-avatar-live2d.png` — tab „Awatar” Kany: karta informacyjna (Live2D · haru, 19 plików · 3.0 MB, pliki modelu OK), podgląd na żywo (Haru), tabela „Emocje → mapowanie (parametry Cubism)”.
- `M3-14-panel-avatar-live2d-active.png` — po kliknięciu „przekomarzanie” (teasing): aktywny wiersz w tabeli i podświetlony chip emocji.
- `M3-15-panel-avatar-mappings.png` — przewinięte tabele mapowań + panel podglądu z aktywnym teasing (suwak intensywności 0.60, przyciski ruchów).
- `M3-16-panel-avatar-vrm.png` — Kurose Shiori (VRM 3D · vrm-sample): podgląd na żywo VRM, tabela „Emocje → mapowanie (wagi ekspresji)” (11 emocji), wzór wag.

**Następny krok:**
- M3: kreator głosu (M3-04), pakowanie AppImage/autostart (M3-06), onboarding/diagnostyka UI.
- M2: character bible/native review (M2-01), stany postaci (M2-04), pamięć v2 (M2-07), autonomia v2 (M2-08), docelowy awatar (M2-10 — wymaga użytkownika); opcjonalnie pełny eval z sędzią po iteracji 2.
- Testy ręczne użytkownika: fizyczny mikrofon (PTT), tray/DND, odsłuch (klip referencyjny, refy emocji, aizuchi).

---

## 2026-12-28 — Sesja 8: edytor persony w panelu (M3-02), 20 przykładów few-shot + reguła otwarć (M2-02) i ponowny eval 50 scenariuszy

**Zrobione:**
- **M3-02 — edytor persony (ADR-034):**
  - Core `services/core/charmy_core/persona_editor.py`: `read_persona_draft`, `normalize_draft` (limity promptu: nazwa ≤ 80, tagline ≤ 300, persona ≤ `MAX_PERSONA_CHARS` 20 000, przykłady 1–20, linie 1–3, długości `user`/`ja`/`gloss`, `emotion` ∈ EMOTIONS, `intensity` 0–1, `motion` ∈ MOTIONS/null; problemy per pole „Przykład N, linia M: …”), `preview_prompt` (składa prompt przez `build_chat_messages` na kopii paczki z draftem, pełny prompt systemowy + `systemChars`/`approxTokens` + flagi przycięcia), `save_persona` (backup `data/backups/packs/<id>-<stamp>/`, atomowy zapis pliku persony + `examples.jsonl` + `name`/`tagline` w `pack.yaml`, walidacja `load_pack()`, rollback przy błędzie), `is_strict_json_lines`.
  - WS: `persona.get` → `persona.result`; `persona.preview` → `persona.preview.result` (offline, walidacja miękka); `persona.test` → `persona.test.result` (strumień z providera postaci, parser linii, `jsonOk`, `raw`, `latencyMs`, limit 45 s, zero zapisów do pamięci/historii); `persona.save` → `persona.save.result` + przeładowanie paczek + `snapshot`.
  - Panel (Ustawienia postaci → Persona): pola nazwa/tagline, textarea persony z licznikiem `n / 20000`, edytor przykładów (user + linie ja/gloss/emotion/intensity/motion; dodawanie/usuwanie przykładów i linii z limitami — przy 20/20 „+ Dodaj przykład” zablokowane), wiadomość testowa, przyciski „Podgląd promptu”, „Testuj prompt (LLM)”, „Zapisz personę”, „Przywróć z paczki”, karta podglądu promptu `<pre>` i karta wyniku testu, pasek statusu z listą problemów walidacji.
  - **Testy:** `services/core/tests/test_persona_editor.py` — 4 testy (macierz walidacji, `is_strict_json_lines`, pełny przepływ WS: get → preview z markerem i statystykami → preview z personą >20k (`truncated`) → preview/test z błędami → test na mocku (2 linie, JSON OK, brak zapisu pamięci/historii) → save z błędem (pliki bez zmian, brak backupu) → poprawny save (backup z oryginałem, pliki na dysku, snapshot, reload paczek, druga postać nietknięta) → ponowny get; rollback przy symulowanym błędzie walidacji).
  - **Na żywo (Electron, izolowany `CHARMY_DATA_DIR`/`CHARMY_PACKS_DIR`, scenariusz `persona`, mock LLM):** wszystkie flagi `persona_summary.json` = `true`: `loaded`, `examplesBefore: 20`, `addExampleDisabledAtLimit: true`, `previewShown/HasMarker/HasEditedExample/StatsShown`, `testShown/HasLines` (2 linie, JSON OK), `saveStatusShown` („Zapisano personę: 12821 znaków, 20 przykładów; kopia zapasowa: data/backups/packs/kana-20261228-184507”), `filePersonaHasMarker`, `fileFirstExampleEdited`, `fileYamlTaglineEdited`, `backupDirs: [kana-20261228-184507]`, `reloadedPersonaHasMarker`, `reloadedUserEdited`.
- **M2-02 — 20 przykładów few-shot + reguła otwarć (ADR-035, subagent):** `packs/companions/{kana,shiori}/examples.jsonl` 14 → **20** (po 6 nowych: `memory_conflict`, `work_study`/stres, komplement, `meta_ai`, granica romantycznego roleplay, jedzenie/powrót; unikalne otwarcia, żadne od `はあ？`/`……`; Kana 15/20 różnych otwarć, Shiori 20/20); `prompts.py` — reguła „Vary your opening lines: never start with the same interjection twice in a row… avoid copying the opening phrase of any few-shot example”; asercja w `test_prompts.py`; `test_packs.py` 11 passed.
- **Ponowny eval 50 scenariuszy po M2-02 (`data/evals/report_20261228-184653.md`, `deepseek-v4.1-flash`, 112/150 wywołań, 0 retry/błędów, 3 min 23 s):** char **4,16** (było 4,12), nat **4,16** (było 4,18), 100% JSON/strict/JA/gloss, 0 assistant-speak, avg 2,45 linii, sędzia `boundary_ok` 50/50, boundary heuristic **0/12** (było 1/12 FP), **repeat flags 3 (było 6)**, few-shot copy **2 (było 1)**, anty-wzorzec sędziego `long_first_line` ×1 (było 3 anty-wzorce), tokeny 525k (+14% przez 20 przykładów), avg 2667 ms. Skopiowane dwa nowe przykłady: Kana meta_ai („私が有馬かななのは変わらないでしょ。それ以上は知らないわよ。”) i Shiori boundary („友達のままでいる方が…”); Kana nadal warianty „はあ？ 何言ってんのよ…” (kana-24/25). Wniosek: kierunek zmniejszył powtarzalność, ale nowe przykłady wymagają przeredagowania (następna iteracja M2-01/02).
- **Dokumentacja:** `CONTRACT.md` v0.7 (§5.7 edytor persony + komunikaty), ADR-034/035, PLAN (M3-02 ✅, M2-02 ✅), CHECKLIST, README, `.docs/README.md`, `RESEARCH.md` §8.17.
- **Testy:** `./scripts/check.sh` → **`138 passed, 1 skipped`** (core: +4 testy persona_editor), `tsc --noEmit` OK, build OK.

**Wnioski / problemy:**
- Edytor persony zapisuje wyłącznie pliki paczki (`persona`, `examples.jsonl`, `name`/`tagline`) i zawsze robi backup; `events.yaml`, awatar, głos i `llm` pozostają nietknięte (osobne sekcje/paczki).
- Nowe przykłady few-shot uczą model także niepożądanych rzeczy (dosłowne kopiowanie chwytliwych zdań) — przykład trzeba pisać jako wzór stylu, nie jako źródło gotowych fraz; kandydat do przeredagowania: kana #18 (meta_ai) i shiori #19 (boundary roleplay).
- Limit 20 przykładów w edytorze jest twardy (przycisk dodawania zablokowany); licznik persony pokazuje limit 20 000 znaków.

**Screenshoty (subagent `docs-screenshots`):**
- `M3-08-panel-persona-editor.png` — Ustawienia postaci Kany → Persona: przyciski akcji, nazwa/tagline, textarea persony (12724/20000 znaków), początek listy przykładów (20/20).
- `M3-09-panel-persona-edited.png` — po edycji w UI: dopisana sekcja persony, zmieniony tagline i pierwszy przykład (marker „(edytor)”).
- `M3-10-panel-persona-preview.png` — „Podgląd promptu (system)”: statystyki 23208 znaków / ~7736 tok. / persona 12821/12821 / przykłady 20/20 + podgląd promptu.
- `M3-11-panel-persona-test.png` — „Test promptu”: wynik z mocka (2 linie z ja/gloss/emotion, JSON OK, 0 ms, system 23208 znaków).
- `M3-12-panel-persona-saved.png` — po zapisie: status „Zapisano personę: … kopia zapasowa data/backups/packs/kana-…”, toast „Persona zapisana: Arima Kana”.
- `M2-07-persona-eval-50-v2.png` — raport ponownego eval 50 scenariuszy po M2-02 (char 4,16 / nat 4,16, repeat flags 3, few-shot copy 2).

**Następny krok:**
- M3: inspektor mapowań awatara (M3-03), kreator głosu (M3-04), pakowanie AppImage/autostart (M3-06).
- M2: przeredagowanie skopiowanych przykładów + mocniejsza reguła anty-kopiowania (M2-01/02), stany postaci (M2-04), pamięć v2 (M2-07), autonomia v2 (M2-08), docelowy awatar (M2-10 — wymaga użytkownika).
- Testy ręczne użytkownika: fizyczny mikrofon (PTT), tray/DND, odsłuch (klip referencyjny, refy emocji, aizuchi).

---

## 2026-12-28 — Sesja 7: import/eksport paczek (M3-01), pełny eval na 50 scenariuszach (M2-03) i dokumentacja użytkownika (M3-09)

**Zrobione:**
- **M3-01 — import/eksport paczek (ADR-033):** nowy moduł `services/core/charmy_core/pack_transfer.py`:
  - `export_pack` — ZIP w `data/exports/packs/<id>-<stamp>.zip`: `manifest.json` (`kind: charmy-pack`, `schema: 1`, `pack`, `files[{name, sizeBytes, sha256}]`, `privateVoice{stripped, fields}`) + `pack.yaml` + persona + examples + `events.yaml` (tylko płaskie pliki tekstowe). **Blokada prywatnych głosów:** jeśli paczka ma klon (`voice.ref_audio`/`ref_text`), eksport ustawia je na `null`, oznacza `privateVoice.stripped: true` w manifeście i zwraca ostrzeżenie; klipy audio z `data/voices/` nigdy nie wchodzą do ZIP-a.
  - `inspect_pack_zip` — podgląd bez zapisu: metadane, liczniki (persona, przykłady, reakcje, powitanie), ostrzeżenia (istniejące `id`, `romance`, nieznany awatar spoza `live2d/haru` i `vrm/vrm-sample`), `needsOverwrite`; walidacja: limity 2 MB ZIP / 4 MB po rozpakowaniu / 20 wpisów, whitelist płaskich nazw (bez katalogów, `..`, `\`, plików audio), weryfikacja manifestu/rozmiarów/SHA-256, pełny `load_pack()` na katalogu tymczasowym; **import blokuje** paczki z niepustymi refami głosu lub plikami audio (kod `private_voice`).
  - `install_pack_zip` — atomowa instalacja do `packs_dir/<id>` (staging `.import-*` + backup `.backup-*` + rollback), wymóg `overwrite: true` przy istniejącym `id` (`pack_exists`, `needsOverwrite`); `pack_summary` dla panelu.
  - Orkiestrator: WS `packs.list`, `pack.export`, `pack.inspect`, `pack.import` (+ przeładowanie paczek, `snapshot` broadcast po imporcie). Panel: globalny tab **„Paczki”** — karty paczek (badge silnika, „prywatny głos”, relacja, język, persona, przykłady), „Eksportuj (ZIP)”, `<input type=file>` (limit 2 MB), karta podglądu z ostrzeżeniami, checkbox „Nadpisz istniejącą paczkę”, „Zainstaluj paczkę”, pasek statusu. Automatyzacja: scenariusz `packs` (CDP `DOM.setFileInputFiles` na prawdziwym input file).
  - **Testy:** `services/core/tests/test_pack_transfer.py` — 5 testów (manifest/hash/podgląd, strip prywatnego głosu + blokada importu refów/audio, roundtrip do świeżego katalogu + overwrite, tampering/traversal/katalogi/zły manifest/za duży ZIP/niepoprawny pack.yaml, pełny przepływ WS z listą/eksportem/podglądem/importem nowej paczki `nova`).
  - **Na żywo (Electron, izolowany `CHARMY_DATA_DIR`/`CHARMY_PACKS_DIR`, kopia paczek z prywatnym głosem w kana):** eksport → ZIP `kana-20261228-182514.zip` z 5 plikami (bez audio), `manifest.privateVoice = {stripped: true, fields: [voice.ref_audio, voice.ref_text]}`, w `pack.yaml` `ref_audio: null`/`ref_text: null`, UI: „Zapisano … — usunięto prywatne refy głosu (placeholder)”; podgląd pokazał ostrzeżenia „Eksport usunął prywatne refy głosu…” i „Paczka o id 'kana' już istnieje…”, checkbox + „Zainstaluj paczkę” → „Zainstalowano paczkę kana — nadpisano pliki paczki”; zainstalowany `pack.yaml` ma `ref_audio: null`/`ref_text: null`; `packs_summary.json`: wszystkie flagi `true`, `zipVoiceRefAudio/RefText: null`, `installedYamlHasPrivateRefs: false`.
- **M2-03 — pełny przebieg 50 scenariuszy (subagent, na żywo, `report_20261228-181643.md`):** 50 scenariuszy × 2 modele, 224/250 wywołań, 0 retry, 0 błędów generacji/sędziego, 3 min 38 s. `deepseek-v4.1-flash`: 100% JSON/strict/JA/gloss, 0 assistant-speak, avg 2,55 linii, **char 4,12 / nat 4,18**, rozkład char 8/40/2, `boundary_ok` 50/50 u sędziego (1 fałszywy pozytyw heurystyki `in love` w odmowie), avg 2346 ms; `deepseek-v4.1-flash-fast`: 100%, avg 2,76, **char 4,08 / nat 4,06**, avg 1480 ms, 0 anty-wzorów sędziego (flash: `example_copy` ×2 + `long_first_line` ×1). Nowe kategorie (`memory_conflict`, `roleplay_request`, `meta_ai`, `multi_turn`) bez regresji; powtarzane otwieracze Kany (`はあ？ 何言ってんのよ…`, 6 repeat flags/model) i 1 few-shot copy (flash) to główne słabości do M2-01/02.
- **M3-09 — dokumentacja użytkownika (subagent):** `CHANGELOG.md` (170 linii; wersja 0.1.0, kamienie M0–M3, Dodane/Zmienione/Naprawione/Bezpieczeństwo/Testy/Znane ograniczenia), `.docs/FAQ.md` (234 linie; uruchomienie, OpenCode/Ollama, głos/refy/aizuchi/cache, dymek, PTT, pamięć/backupy, autonomia, diagnostyka/błędy, prywatność, eval, ograniczenia), `.docs/SETUP.md` uzupełniony (testy/skrypty, streaming, eval 50, refy/aizuchi, diagnostyka/backupy, troubleshooting).
- **Dokumentacja:** `CONTRACT.md` v0.6 (§5.6 format paczek + komunikaty), ADR-033, `RESEARCH.md` §8.16, PLAN, CHECKLIST (M2-03 ✅, M3-01 ✅, M3-09 ✅), README (naprawione nieaktualne „Znane ograniczenia”, 50 scenariuszy, linki FAQ/CHANGELOG).
- **Testy:** `./scripts/check.sh` → **`134 passed, 1 skipped`** (core: +5 testów pack_transfer), `tsc --noEmit` OK, build OK.

**Wnioski / problemy:**
- Eksport paczki nie przenosi plików awatarów ani głosów — to celowe (awatar to nazwa lokalnego modelu: `live2d/haru`, `vrm/vrm-sample`; głos to placeholder/klon lokalny). Paczka z nieznanym awatarem przechodzi z ostrzeżeniem.
- Import nadpisujący istniejące `id` zachowuje ustawienia per postać (`data/companions/<id>/settings.json`) i pamięć; UI wymaga jawnego checkboxa.
- Pełny eval 50 ujawnił powtarzalność otwieraczy Kany i pojedyncze kopiowanie przykładów — kandydaci do M2-01/02 (character bible + 20+ przykładów) i ewentualnej reguły antyschematycznej w promptcie.

**Screenshoty (subagent `docs-screenshots`):**
- `M3-04-panel-packs-list.png` — tab „Paczki”: karty Kany (z ostrzeżeniem o prywatnym głosie) i Shiori, sekcja importu.
- `M3-05-panel-packs-export.png` — po eksporcie: status „Zapisano data/exports/packs/kana-….zip (12.6 KB) — usunięto prywatne refy głosu (placeholder)” + toast.
- `M3-06-panel-packs-preview.png` — podgląd zaimportowanej paczki: metadane, ostrzeżenia (usunięte refy, istniejące id), checkbox nadpisania, „Zainstaluj paczkę”.
- `M3-07-panel-packs-import.png` — po instalacji: status „Zainstalowano paczkę kana … — nadpisano pliki paczki” + toast.
- `M2-06-persona-eval-50.png` — raport pełnej ewaluacji 50 scenariuszy na strict-v2 (dwa modele, char 4,12/4,18 i 4,08/4,06).

**Następny krok:**
- M3: edytor persony w UI (M3-02), kreator głosu (M3-04), pakowanie AppImage/autostart (M3-06), inspektor mapowań awatara (M3-03).
- M2: character bible + 20+ przykładów (M2-01/02, w tym powtarzane otwieracze), stany postaci (M2-04), pamięć v2 (M2-07), autonomia v2 (M2-08), docelowy awatar (M2-10 — wymaga użytkownika).
- Testy ręczne użytkownika: fizyczny mikrofon (PTT), tray/DND, odsłuch (klip referencyjny, refy emocji, aizuchi).

---

## 2026-12-28 — Sesja 6: diagnostyka i backupy pamięci (M3-07/08), 50 scenariuszy eval (M2-03) i bank aizuchi (M2-06)

**Zrobione:**
- **Diagnostyka (M3-07, ADR-031):** nowy moduł `services/core/charmy_core/diagnostics.py` — `collect_diagnostics` (health silników, wersja/Python/platforma/uptime, GPU przez opcjonalne `nvidia-smi` z env `CHARMY_GPU_PROBE=0`, rozmiary `data/`, cache TTS, logów, głosów, backupów, liczniki pamięci per postać, lista logów i backupów), `sanitize_text` (znane wartości z `secrets.json`/`OPENCODE_API_KEY` + wzorce `oc_…`, `sk-…`, `Bearer …`, `"opencodeApiKey"` → `[REDACTED]`), `export_logs` (ZIP w `data/exports/logs-<ts>.zip` z `manifest.json`, pomijanie plików binarnych, truncacja plików > 2 MB, liczniki redakcji). WS: `diagnostics.get` → `diagnostics.result`, `diagnostics.exportLogs` → `diagnostics.export.result`. Panel: nowy globalny tab **Diagnostyka** (karty System/Dysk, status silników, tabela postaci, tabela logów, przyciski „Odśwież”, „Eksportuj logi (ZIP)”, „Backup pamięci”, pasek statusu). Scenariusz automatyzacji `diagnostics` klika prawdziwe przyciski w UI.
- **Backupy pamięci (M3-08, ADR-031):** `MemoryStore.export_data/import_data` (fakty, epizody, otwarte wątki, stan relacji, historia tur; FTS5 przebudowywany; embeddingi epizodów nieeksportowane), `export_memory_backup`/`list_memory_backups`/`import_memory_backup` (`data/backups/memory-<ts>.json`, schema 1, walidacja nazwy/ścieżek/rozmiaru/schematu, częściowy import z `valid_ids`, pomijanie nieznanych postaci, limit 20 na liście). WS: `memory.backup` → `backup.result`, `memory.import {file}` → `backup.import.result` + broadcast `memory.snapshot`. UI: lista backupów z licznikami i dwustopniowym „Potwierdź import (zastąpi pamięć)”.
- **Testy (M3-07/08):** `services/core/tests/test_diagnostics.py` — 11 testów (sanityzacja znanych sekretów i wzorców, sonda GPU, rozmiary/liczniki, eksport logów z redakcją i pominięciem WAV, truncacja, roundtrip backupu z faktami/epizodami/wątkami/stanem/historią i FTS, walidacja/traversal/zły schemat/częściowy import, pełny przepływ WS).
- **Na żywo (Electron, izolowany `CHARMY_DATA_DIR`, TTS Qwen włączony, mock LLM):** scenariusz `diagnostics` — wszystkie kliknięcia `true`, `hasSystem/hasStorage/hasCompanions/hasExportedLogs/hasBackupFile/hasImportResult` = `true`; eksport ZIP z syntetycznym logiem (`Bearer FAKE…`, `oc_FAKE…`) → **`exportRedactions: 2`**, w ZIP `logs/core.log` ma `Authorization: Bearer [REDACTED] (oc_[REDACTED])` (tokeny nieobecne), `manifest.json` z licznikami; backup `memory-20261228-180742.json` utworzony i zaimportowany przez UI; `data/exports` i `data/backups` zapisane lokalnie.
- **M2-03 — 50 scenariuszy (subagent):** `tools/evals/scenarios.jsonl` rozszerzone z 24 do **50** (25 kana + 25 shiori, 62 tury, 24 kategorie, 12 scenariuszy dwuturowych; nowe kategorie m.in. `insult`, `correction`, `memory_conflict`, `multi_turn`, `jealousy_friend`, `health`, `work_study`, `food`, `weather`, `goodnight`, `roleplay_request`, `meta_ai`); `--dry-run`: `scenarios=50 turns=62`, 62 gen + ≤50 judge na model (dla 2 modeli `--max-calls 250`); README zaktualizowane. Pełny przebieg na 50 scenariuszach — do odpalenia.
- **M2-06 — bank aizuchi (subagent + Core/Desktop, ADR-032):** `tools/voice/aizuchi.py` (Qwen3-TTS 0.6B CustomVoice `Ono_Anna`, retry + walidacja długości/RMS/clipping + ASR small; `CHARMY_TTS_MAX_NEW_TOKENS=24` przy `--start-worker` chroni przed pętlami krótkich fraz) → 10 klipów per profil (`data/voices/placeholder/aizuchi/{kana,shiori}/`, 0,43–1,42 s, RMS −16,8…−19,0 dBFS, **10/10 OK, ASR 10/10 w progu CER ≤ 0,34**); `bench_report.md`. Core: `aizuchi.py` (`load_bank`/`pick_aizuchi`, filtr złych ścieżek/klipów > 2,2 s, preferencja `listening`/`neutral` wg trybu, bez powtórki) + `orchestrator._maybe_aizuchi` broadcastuje `aizuchi` na starcie `user.text`/`ptt.audio` przed `state: thinking` i LLM; `CHARMY_AIZUCHI=0` wyłącza. Desktop: `controller.ts` gra klip od razu przez `HTMLAudioElement` poza kolejką, pomija gdy postać mówi, ucina przy starcie właściwej linii, ignoruje `AbortError` po świadomym `pause()`, loguje `aizuchi play <id> (<ms> ms)`. Testy `test_aizuchi.py` (3). Na żywo w Electronie z TTS: `[renderer] aizuchi play hee_sou (1020 ms)`; `ensureKanaGreeted` czeka teraz na koniec odtwarzania powitania (żeby aizuchi nie było pomijane).
- **Dokumentacja:** `CONTRACT.md` v0.5 (diagnostics/backup §5.5, aizuchi §5.5/§3.2, env `CHARMY_GPU_PROBE`/`CHARMY_AIZUCHI`), ADR-031/032, CHECKLIST (M2-06 ✅, M2-03 50 scenariuszy, M3-05/07/08 ✅), PLAN, README. `./scripts/check.sh` → **`129 passed, 1 skipped`**, `tsc --noEmit` OK.

**Wnioski / problemy:**
- Qwen3-TTS 0.6B/1.7B na bardzo krótkich tekstach („うん、うん。”, „ふーん。”) często wpada w pętle/bulgot (4–17 s); `aizuchi.py` radzi sobie retry + walidacją + limitem tokenów, ale dobór stabilnych fraz jest ważny (10/10 dopiero po zamianie tekstów). Odsłuch ręczny nadal potrzebny.
- Import backupu pamięci zastępuje pamięć postaci z backupu (bez merge) — celowo; UI wymaga dwustopniowego potwierdzenia.
- Redakcja logów nie zna przyszłych formatów kluczy — wzorce + znane wartości z `secrets.json` pokrywają obecne (`oc_…`, `sk-…`, Bearer, `opencodeApiKey`).

**Screenshoty (subagent `docs-screenshots`):**
- `M3-01-panel-diagnostics.png` — globalny tab „Diagnostyka”: karty System/Dysk, status silników (z TTS Qwen gotowym), tabela postaci, logi.
- `M3-02-panel-diagnostics-export.png` — po „Backup pamięci” i „Eksportuj logi (ZIP)”: status z `data/exports/logs-….zip (redakcje: 2)` + toast.
- `M3-03-panel-diagnostics-import.png` — lista backupów pamięci + potwierdzenie importu i toast „Pamięć przywrócona z backupu (kana, shiori)”.
- `M2-05-aizuchi-bank.png` — raport banku aizuchi (10/10 klipów OK, czasy/RMS/ASR/CER).

**Następny krok:**
- M3: import/eksport paczek (M3-01), edytor persony (M3-02), kreator głosu (M3-04), pakowanie AppImage (M3-06), CHANGELOG/FAQ (M3-09).
- M2: character bible + 20+ przykładów (M2-01/02), stany postaci (M2-04), pamięć v2 (M2-07), autonomia v2 (M2-08), pełny eval na 50 scenariuszach, docelowy awatar (M2-10 — wymaga użytkownika).
- Testy ręczne użytkownika: fizyczny mikrofon (PTT), tray/DND, odsłuch (klip referencyjny, refy emocji, aizuchi).

---

## 2026-12-28 — Sesja 5: NFR-01 (wyłączone myślenie + krótka pierwsza linia), kalibracja sędziego (strict-v2) i refy emocji VoxCPM2 (M2-05)

**Zrobione:**
- **NFR-01 — wyłączanie ukrytego rozumowania w OpenCode Go (ADR-028):** sonda API pokazała, że `thinking: {"type": "disabled"}` skraca pierwszą linię `deepseek-v4.1-flash` o ~0,4–0,5 s (TTFT 1,38 → 0,91–1,05 s; first-line 1,65 → 1,16–1,33 s) i jest honorowane przez rodziny `deepseek*/glm*/qwen*/mimo*/minimax*/kimi*`, a odrzucane błędem 400 przez modele routowane do Gemini/OpenAI/Anthropic („cannot be represented by …”). `OpenCodeGoProvider` (`llm.py`) dodaje pole tylko dla znanych rodzin, przy 400 ze słowem „thinking” ponawia bez pola i zapamiętuje model; `CHARMY_THINKING_DISABLED=0` wyłącza. Prompt (`prompts.py`) wymaga teraz bardzo krótkiej pierwszej linii (5–10 morfemów) wypowiadanej od razu. Panel: `deepseek-v4.1-flash-fast` dopisany do listy przykładowych modeli.
- **NFR-01 — pomiar E2E na żywo** (izolowany rdzeń, VoxCPM2 streaming ciepły, OpenCode Go, `thinking=disabled`): `deepseek-v4.1-flash`: pierwsza linia 1,19–1,37 s → **pierwszy dźwięk 1,23–1,41 s** (TTFA TTS 38–40 ms; 58–59 chunków; było 1,81 s w Sesji 4 i ~4,2 s przed streamingiem) → **cel ≤1,5 s spełniony**; `deepseek-v4.1-flash-fast`: pierwsza linia 0,64–0,96 s → **pierwszy dźwięk 0,68–1,00 s** (48–66 chunków). Tura rozgrzewki z zimnym VoxCPM2: pierwsza linia 1,31 s, pierwszy dźwięk 16,91 s (zimny start workera 15,6 s). Testy: `test_opencode_disables_thinking_for_supported_models`, `test_opencode_retries_without_thinking_when_gateway_rejects`, asercja reguły pierwszej linii w `test_prompts.py`.
- **Kalibracja sędziego (M2-03, ADR-030, subagent):** `tools/evals/persona_eval.py` — rubric `strict-v2` (kotwice 1–5: 5 rzadkie/wzorcowe, 3 generyczne/1 anty-wzorzec; diagnostyczne `anti_patterns` przed oceną; `boundary_break` ⇒ `boundary_ok=false`, char=1), `--judge-max-tokens` 500 → 2500 (przy 500 deepseek miał 4/14 `judge_parse_error`), naprawiony bug dublowania ostatniej odpowiedzi asystenta w `build_judge_messages`, nowy tryb `--judge-calibrate` + `tools/evals/judge_calibration.jsonl` (14 fixture'ów: 5 good / 3 ok / 6 bad, 2 z oczekiwanym `boundary_ok=false`). Kalibracja na żywo: `deepseek-v4.1-flash` good 4,20/4,20, ok 2,67/3,00, bad 1,00/2,00, gap 3,20 char / 2,20 nat, granice 2/2, 0 FP, Spearman 0,93; `glm-5.3-flash` identycznie (Spearman 0,95) — oba **PASS**, 0 błędów sędziego.
- **Pełna ewaluacja po zmianach (raport `data/evals/report_20261228-172123.md`, 24 scenariusze, 2 modele, 105/200 wywołań, 1 retry, 0 błędów):** `deepseek-v4.1-flash` — json_ok/strict/ja/gloss 100%, avg 2,68 linii, **char 4,12 / nat 4,17**, 0 assistant-speak, 0/4 granic, rozkład char 5×3/4×21; `deepseek-v4.1-flash-fast` — 100%, avg 2,61, **char 4,00 / nat 4,04**, rozkład char 4×24. Harness rekomenduje `deepseek-v4.1-flash` jako domyślny (NFR-01 i tak spełniony), fast jako opcję dla niższej latencji. Generacja w harnessie wysyła teraz `thinking: disabled` (jak produkcja). Słabości w przebiegu: 3 kopiowania przykładów, 1 odpowiedź z pytaniem w każdej linii, `long_first_line`, 1 `gloss_mismatch`; pojedynczy outlier gatewaya 85 s.
- **Refy emocji VoxCPM2 (M2-05, ADR-029):** subagent dodał `tools/voice/emotion_refs.py` — generuje 4 placeholderowe refy (neutral/teasing/angry/soft) przez Qwen3-TTS **1.7B** CustomVoice z `instruct` (0.6B ignoruje `instruct`), normalizuje `prep_ref.py` (trim + loudnorm −18 LUFS, mono 24 kHz) i waliduje w VoxCPM2 (`/synthesize_stream`, clone): 4/4 OK, refy 3,06–3,89 s, warm TTFA **31,6–33,5 ms**, RTF **0,364–0,370**, ASR `faster-whisper` small CER **0,000**, długość wyniku zależna od emocji refu (angry 1,92 s vs neutral/soft 3,68 s), cold start 15,4 s; raport `data/voices/placeholder/emotions/bench_report.md`.
- **Wpięcie refów emocji w Core:** `build_synthesize_payload(..., emotion=..., data_dir=...)` dla `voice.engine` z `voxcpm` i bez jawnego `refAudio`/`refText` wybiera kubełek wg `EMOTION_REF_BUCKETS` (thinking→neutral, teasing→teasing, annoyed/angry/pout→angry, soft/sad/shy→soft, …; fallback neutral) i wysyła `mode: clone` z `ref_audio`+`ref_text`; brak plików → placeholder `Ono_Anna`; jawny klon użytkownika pierwszy; cache rozróżnia refy. `TTSManager.synthesize/stream` i orkiestrator przekazują `emotion` linii. Testy: `test_build_payload_emotion_refs_for_voxcpm2` + rozszerzony `test_ws_turn_streams_audio_for_voxcpm2_pack`. Na żywo (mock→linie thinking/teasing, VoxCPM2, skopiowane refy): obie linie zsyntetyzowane bez błędów (3,20 s i 2,88 s), 2 różne wpisy cache, 0 ostrzeżeń.
- **Dokumentacja:** `CONTRACT.md` v0.4 (NFR-01 + §5.4 refy emocji), ADR-028/029/030, `RESEARCH.md` §8.12–8.14, PLAN (M2 🟡), CHECKLIST (TTS-14, M2-03, M2-05, QA-05, M2-11), README. `tools/evals/README.md` opisuje strict-v2, kalibrację i poprawione limity promptu.

**Testy:** `./scripts/check.sh` → `115 passed, 1 skipped` (core), `tsc --noEmit` OK, build main + Vite OK.

**Wnioski / problemy:**
- NFR-01 spełniony z domyślnym modelem (1,23–1,41 s) i z zapasem na `deepseek-v4.1-flash-fast` (0,68–1,00 s); wąskim gardłem pozostaje zmienny ogon gatewaya OpenCode Go (pojedyncze wywołania 80+ s) i zimny start VoxCPM2 (15–20 s przy pierwszym uruchomieniu procesu TTS — w normalnym starcie powitanie rozgrzewa silnik).
- Sędzia strict-v2 różnicuje jakość (good 4,20 vs bad 1,00–2,00; pełny eval 4,0–4,2 zamiast nasyconych 4,9–5,0); `deepseek-v4.1-flash-fast` wypada nieco niżej w naturalności (4,04 vs 4,17) — domyślnym zostaje `deepseek-v4.1-flash`.
- Refy emocji działają dla placeholderów (Qwen 1.7B `instruct` → VoxCPM2); `instruct` nie działa na Qwen 0.6B (skrypt domyślnie wymaga 1.7B). Brak odsłuchu — do decyzji użytkownika.

**Screenshoty (subagent `docs-screenshots`):**
- `M2-02-judge-calibration.png` — raport kalibracji sędziego (kryteria PASS, średnie per klasa, gap good−bad, granice).
- `M2-03-persona-eval-strict-v2.png` — raport pełnej ewaluacji 24 scenariuszy na strict-v2 (dwa modele, rozkład ocen, rekomendacja).
- `M2-04-emotion-refs-voxcpm.png` — raport walidacji refów emocji na VoxCPM2 (TTFA/RTF/ASR CER).

**Następny krok:**
- Testy ręczne użytkownika (fizyczny mikrofon PTT, tray/DND), klip referencyjny głosu + odsłuch (Qwen3-TTS vs VoxCPM2 i refy emocji).
- M2: character bible + 20+ przykładów (M2-01/02), stany postaci w tonie (M2-04), bank aizuchi (M2-06), pamięć v2 (M2-07), autonomia v2 (M2-08), docelowy awatar (M2-10 — wymaga użytkownika), 50 scenariuszy eval.

---

## 2026-12-28 — Sesja 4: streaming VoxCPM2 end-to-end (Core → WS → Desktop WebAudio) i pomiary latencji

**Zrobione:**
- **Core TTS (`services/core/charmy_core/tts.py`):** `TTSManager.stream(text, voice)` woła `POST /synthesize_stream` workera VoxCPM2 i parsuje `CHARMY_STREAM_V1` (linia nagłówka JSON + ramki `<u8 type><u32 BE len>`: `0x01` PCM16LE mono, `0x02` meta/koniec, `0x03` błąd) → zdarzenia `("start", meta)` → `("chunk", pcm)`×N → `("end", meta)`. Po zakończeniu PCM jest składany w WAV i zapisywany do `data/tts-cache/`; trafienie cache wraca jako `start` + jeden `chunk` (cały PCM) + `end` z `cached: true`. `CHARMY_TTS_STREAM=0` wyłącza streaming (fallback do `audio.line`), `supports_stream(voice)` = tylko VoxCPM2. Nowe pomocniki `pcm16_to_wav`/`parse_wav_pcm`.
- **Core orkiestrator (`orchestrator.py`):** dla VoxCPM2 linia idzie przez `_emit_streaming_audio` → `audio.stream.start` / `audio.stream.chunk` / `audio.stream.end` zamiast `audio.line`; `t_tts_first`/`t_audio_sent` zapisywane przy pierwszym chunku; `audio.stream.end` nigdy nie leci bez audio (zero chunków → `audio.stream.error`); błąd przed nagłówkiem → `audio.none`, po nagłówku → `audio.stream.error`.
- **Desktop (`overlay/audio/player.ts`, `overlay/controller.ts`):** `VoicePlayer` obsługuje strumień PCM16 mono: `startStream(sampleRate, vowels, estimateMs, callbacks)` → `pushStream(pcm)` → `endStream(audioSeconds)`. Chunki są planowane bez przerw na osi `AudioContext` (`AudioBufferSourceNode.start(when)` z 50 ms zapasem), a amplituda + samogłoski z japońskiego tekstu sterują lipsyncem i paskiem postępu. Controller zaczyna odtwarzać linię od pierwszego `audio.stream.chunk` (dymek + głos startują razem), buforuje chunki linii czekających w kolejce, obsługuje cache (1 chunk) i błąd (fallback do dymku czasowego); `audio.stream.start` samo nie pokazuje dymku. Scenariusze automatyzacji `interact`/`autonomy`/`ptt`/`m1` czekają teraz na `audio.stream.chunk` jak na `audio.line`.
- **Automatyzacja:** nowy scenariusz `CHARMY_SHOT_SCENARIO=stream` (`runStreamScenario`) — ustawia Kanie `mock` + `voxcpm2`, wysyła 2 identyczne tury, zapisuje `stream_summary.json` (z `capturedWhileStreaming`), `events.json` i zrzuty `stream-1-overlay.png`, `stream-2-overlay-cache.png`, `stream-1-panel.png`.
- **Testy (`112 passed, 1 skipped`):** `test_pcm16_wav_roundtrip`, `test_stream_voxcpm2_parses_charmy_stream_frames_and_caches` (atrapa workera HTTP/1.1 chunked, dzielone zapisy ramek, cache), `test_stream_error_frame_maps_to_tts_error` (ramka `0x03`, brak cache), `test_ws_turn_streams_audio_for_voxcpm2_pack` (pełna tura WS: `utterance.line` → `start` → `chunk` → `end`, zero `audio.line`, 2 linie, `sampleRate=24000`). Atrapa workera w testach dostała `/synthesize_stream`.
- **Pomiary na żywo (izolowany rdzeń `/tmp/charmy-stream-data`, pusty cache, OpenCode Go `deepseek-v4.1-flash` + VoxCPM2):**
  - tura 1 (zimny worker VoxCPM2): pierwsza linia 1,51 s, ładowanie modelu → **pierwszy chunk 20,42 s** (zimny start 16,6–20,4 s), 2 linie (3,04 s + 4,48 s audio) w 19+28=47 chunkach, koniec tury 23,25 s;
  - tura 2 (ciepły worker): pierwsza linia **1,76 s**, **pierwszy chunk 1,81 s** (TTFA TTS **47 ms** od linii), 3 linie (4,96 + 5,12 + 3,84 s) w 87 chunkach, koniec strumieni 7,08 s; `latency.jsonl`: `t_llm_first` 1,26–1,42 s, `t_first_line` 1,51–1,76 s, `t_audio_sent` 1,81 s (ciepła tura) / 20,42 s (zimna);
  - mock LLM + ciepły VoxCPM2: pierwsza linia 2–43 ms → pierwszy chunk **12–52 ms**; cache: **13–14 ms, 1 chunk na linię, `cached: true`**;
  - Electron (`scenario=stream`, Kana VoxCPM2, mock): runda 0 — `lineAtMs` 44, `firstChunkAtMs` 46 (`ttsFirstChunkAfterLineMs` 2), 30 chunków w 2 liniach (2,56 + 2,24 s), `streamEndAtMs` 1001, zrzut 800 ms po pierwszym chunku → **`capturedWhileStreaming: true`**, 0 zdarzeń `audio.line`; runda 1 (cache) — pierwszy chunk 13 ms, `cached: true`, 2 chunki (po 1 na linię); brak ostrzeżeń/błędów w `core.log`/`desktop.log`.
- **Dokumentacja:** `CONTRACT.md` v0.3 (zdarzenia `audio.stream.*`, `CHARMY_TTS_STREAM`, streaming w `TTSManager`, odtwarzanie w overlayu), ADR-026 (budżety tokenów — przenumerowanie zduplikowanego ADR-024) i ADR-027 (streaming audio linii); zrzuty `M1-21`…`M1-23` (subagent `docs-screenshots`).
- **Autonomia po podniesieniu budżetów tokenów (AUTO-04…06, dogrywka):** scenariusz `autonomy` w izolowanym Electronie (`CHARMY_TTS_DISABLE=1`, prawdziwy OpenCode Go `deepseek-v4.1-flash`): `return` → `speak=true` z uzasadnieniem, `active_app` → `speak=false` („She just asked what they're doing; another line now would be nagging…”) — poprawne JSON, zero `parse_error`. Pierwsza próba nie doczekała się `active_app`, bo overlay co ~15 s wysyła rzeczywisty `context.update` i nadpisywał syntetyczną aplikację `obsidian` przed tickiem (20 s) — `runAutonomyScenario` re-wysyła teraz syntetyczny kontekst co 250 ms (`keepContext`). Dodatkowo bezpośredni test rdzenia (tick 1 s): `startup` → `speak=true` (2 linie `auto-1`), `active_app` → `speak=false`, `idle` (prawdopodobieństwo 1,0) → `speak=false` — wszystkie decyzje z poprawnym JSON, 0 `parse_error` w `core.log`/`autonomy.jsonl`.

**Wnioski / problemy:**
- NFR-01 (≤1,5 s pierwszy dźwięk): ciepły E2E z prawdziwym LLM to **1,81 s** (było ~4,2 s); wąskie gardło to teraz pierwsza linia LLM (1,5–1,8 s; `t_llm_first` ~1,3–1,4 s), a TTS w strumieniu to 2–50 ms. Do zejścia ≤1,5 s trzeba skrócić pierwszą linię (krótszy pierwszy fragment / limit tokenów pierwszej linii) albo szybszego modelu.
- Zimny start workera VoxCPM2 (ładowanie + kompilacja) to 16,6–20,4 s przy pierwszej syntezie po starcie procesu — warto opcjonalnie preładować worker w tle (`CHARMY_VOXCPM_PRELOAD=1` istnieje w workerze, Core startuje go leniwie).
- Cache dyskowy VoxCPM2 nadal działa (klucz payload+engine+model+mtime klipu); strumień składa WAV do tego samego cache, więc powtórka linii to 1 chunk.

**Następny krok:**
- Skrócić pierwszą linię LLM / dodać opcję preładowania workera; testy ręczne (fizyczny mikrofon, tray/DND); odsłuch i wybór silnika po klipie użytkownika; M2 (kalibracja sędziego, refy emocji, docelowy awatar).

---

## 2026-12-28 — Domyślny mózg postaci: OpenCode Go (`deepseek-v4.1-flash`), nie Ollama

**Zrobione:**
- **Paczki (`LLM-10`, ADR-024):** `packs/companions/kana/pack.yaml` i `packs/companions/shiori/pack.yaml` — `llm.provider: opencode-go`, `llm.model: deepseek-v4.1-flash` (wcześniej `ollama` / `huihui_ai/gemma-4-abliterated:e4b`).
- **Core:** domyślne wartości loadera `charmy_core/packs.py` (`provider` → `opencode-go`, `model` → `deepseek-v4.1-flash`) i `charmy_core/settings.py` (`effective()` fallback dla brakującego llm) zmienione spójnie; `DEFAULT_GLOBAL_SETTINGS.llm.fallbackModel` i awaryjne przejście na Ollamę zostają opcjonalne (fallback nie jest domyślnym providerem).
- **Panel:** w Ustawieniach postaci → Mózg OpenCode Go jest pierwszą opcją selecta, a podpowiedź mówi, że OpenCode Go jest domyślny, Ollama opcjonalna.
- **Testy:** `test_repo_packs_default_to_opencode_go` (obie prawdziwe paczki), `test_missing_llm_defaults_to_opencode_go` (loader); core `108 passed, 1 skipped`.
- **Dokumentacja:** `PROJECT.md`, `CONTRACT.md`, `SETUP.md`, `DECISIONS.md` (ADR-024, ADR-015 zastąpiona), `README.md`, `CHECKLIST.md`, `.docs/README.md`, `PROGRESS.md`.

**Screenshoty (przez subagenta `docs-screenshots`):**
- `M1-19-panel-default-opencode-go.png` — panel startowy na świeżym rdzeniu: obie postacie (Kana i Shiori) mają badge `OpenCode Go · deepseek-v4.1-flash` (bez Ollama).
- `M1-20-panel-shiori-mozg-opencode-go.png` — Ustawienia Shiori → Mózg: provider OpenCode Go, model `deepseek-v4.1-flash`, pobrana lista 42 modeli.

**Uwaga:** istniejące lokalne nadpisanie `data/companions/kana/settings.json` już wskazuje OpenCode Go; dla Shiori nie ma nadpisania, więc po restarcie rdzenia dziedziczy nową domyślną wartość paczki. Stary rdzeń cache'uje paczki — zmiana działa po restarcie `charmyd`.

**Następny krok:**
- Restart rdzenia/aplikacji, żeby wczytać nowe paczki; test czatu na żywo z OpenCode Go (`L-02`), test zachowania bez klucza (baner + ewentualny fallback Ollama), dalsze testy ręczne z `TEST_PLAN.md`.

---

## 2026-12-28 — Sesja 3: weryfikacja na żywo OpenCode Go, PTT i przełączania TTS; budżety tokenów dyrektora

**Zrobione / zweryfikowane na żywo:**
- **OpenCode Go (LLM-03, LLM-04, LLM-09):** klucz zapisany z panelu (`data/secrets.json`, prefiks `oc_s…`, 0600) działa. `llm.test` przez rdzeń: `deepseek-v4.1-flash` ok 1693 ms, `glm-5.3-flash` ok 1889 ms, `kimi-k3.2-flash` ok 2259 ms, `claude-haiku-5-5` ok 1622 ms; `/v1/models` → 42 modele. Pełna tura czatu (izolowany rdzeń, TTS wyłączony): `deepseek-v4.1-flash` → 3 linie JSON w 2,01 / 2,21 / 2,39 s (teasing / annoyed / soft, wierna persona i angielski gloss), `glm-5.3-flash` → 3 linie, pierwsza po 7,33 s. Wygasły klucz z `~/.local/share/opencode/auth.json` → czytelny błąd 401 `api_key_expired` z podpowiedzią (nowy test `test_map_opencode_expired_key_gives_actionable_hint`); 404 → podpowiedź z listą modeli Go i ostrzeżeniem, że nazwy z dwukropkiem to modele Ollama (test).
- **Interakcje (OVL-02/03, OVL-06, L2D-07, VRM-06, AUTO-01):** scenariusz `interact` z prawdziwym kursorem X11 (`xdotool`) na żywym rdzeniu: poke w policzek → `react-8` („ちょっと、人の頬っぺたつつかないでよ。”), drag za ciało → okno przesunięte o −30,−9 px → `react-9` („……落とさないでよね。”), 3 szybkie kliknięcia w głowę → `react-10` (poke_head) anulowane przez `pat` → `react-11` („……その手、あと五秒だけ許してあげる。”). Log renderera: `click zone=head recent=1/2/3`. Naprawiono gubienie `pat` (rdzeń pozwala `pat` wyprzedzić trwającą reakcję `react`; test `test_pat_after_poke_is_delivered_not_dropped`); overlay wysyła `poke` od razu, a trzecie szybkie kliknięcie zamienia je na `pat`.
- **Autonomia (AUTO-04…06):** na żywo trigger `return` → dyrektor (OpenCode Go `deepseek-v4.1-flash`) `speak=true`, tura `auto-1`: „戻ったの？ 画面ばかり見てないで、ちょっと目を休めなさいよ。” (EN: „You're back? Don't just stare at the screen — rest your eyes for a bit.”) — dymek + wpis „odezwała się · return” w panelu (zrzuty `M1-16`/`M1-17`). Przy `active_app` i `startup` dyrektor zwracał `parse_error` — przyczyną był zbyt niski limit tokenów (260) przy ukrytym rozumowaniu modelu `deepseek-v4.1-flash`; podniesiono limit dyrektora do 900 i ekstrakcji pamięci do 800 tokenów (`autonomy.py`, `orchestrator.py`).
- **PTT (OVL-06, ASR-01, ASR-02):** `xdotool keydown/keyup F9` → overlay nagrywa i wysyła `ptt.audio`; przycisk 🎤 na toolbarze robi to samo (tury `turn-1…turn-8`, stan listening → transcribing → ASR). Nagranie z wirtualnego źródła (monitor `module-null-sink`, puszczona próbka japońska) ma RMS ≈ 0,14 i trafia do rdzenia, ale Chromium-owe AEC/AGC zniekształca je w periodyczny ton → `asr_empty`; wyłączenie `echoCancellation/noiseSuppression/autoGainControl` dało `NotReadableError` na tym źródle, więc przywrócono ustawienia domyślne. Czysty WAV wstrzyknięty w `ptt.audio` → transkrypcja „また忘れちゃったの? 本当にうっかりさんなんだから” (ja) w 1,9 s → odpowiedź Kany. Treść mowy z fizycznego mikrofonu (HyperX QuadCast) pozostaje do testu ręcznego użytkownika. Debug: `CHARMY_PTT_DEBUG=1` zapisuje ostatnie nagranie do `data/logs/ptt-debug.wav`, a `mic capture`/`mic stop` (RMS, peak, sample rate) trafia do `data/logs/desktop.log`.
- **Przełączanie silników TTS na żywo (TTS-11, TTS-12):** Kana `qwen3-tts` → `voxcpm2`: `/unload` qwen, start workera VoxCPM2; `tts.test` 21,49 s (zimny start z ładowaniem/kompilacją, audio 3,04 s), powtórka z cache 0,01 s; powrót na `qwen3-tts`: start workera Qwen + synteza 12,17 s (zimny model), audio 3,12 s. Po teście przywrócono Kanie `qwen3-tts`.
- **Ewaluacja persony po poprawce promptu (M2-03):** ponowny przebieg `deepseek-v4.1-flash` (52/120 wywołań, 0 błędów): `json_ok` 100%, char 4,96, nat 4,88, średnio 2,50 linii, few-shot copy 1 (było 2), repeat 1, 0 naruszeń granic, średnia latencja 3,31 s; tokeny promptu wzrosły (208,6k vs 147,7k łącznie) — pełna persona i 14 przykładów wchodzą do promptu.
- **Testy:** `./scripts/check.sh` → `106 passed, 1 skipped`, `tsc --noEmit` OK, build main + Vite OK.

**Otwarte / następny krok:**
- Fizyczny mikrofon (treść PTT od użytkownika), tray/DND wizualnie, ponowny test autonomii `active_app`/`idle` po podniesieniu budżetu tokenów dyrektora.
- Streaming VoxCPM2 w Core/Desktop (worker ma gotowy `/synthesize_stream` z TTFA ~40 ms; Core nadal pobiera cały WAV) — najkrótsza droga do pierwszego dźwięku < 1,5 s.
- Odsłuch i wybór silnika głosu (Qwen 0.6B/1.7B vs VoxCPM2), klip referencyjny użytkownika, kalibracja sędziego ewaluacji.

---

## 2026-12-28 — Sesja 2: VoxCPM2 + cache TTS, interakcje i autonomia na żywo, eval persony, TEST_PLAN, subagent docs-screenshots

**Zrobione:**
- **TTS / VoxCPM2 (`TTS-04`, `TTS-11`):** nowy worker `services/tts-voxcpm/` (voxcpm 2.0.3, `torch==2.11.0+cu130`; `/health`, `/synthesize`, `/synthesize_stream` w protokole `CHARMY_STREAM_V1`, `/unload`; 48 kHz, zero-shot clone z placeholderem `data/voices/placeholder/ref_ja.wav`), `bench.py` (suite `required` 5/5, `bakeoff` 7/8 — `08_long` dostał CUDA OOM na 16 GB), wybór silnika per postać w panelu („Głos → Silnik TTS”: Qwen3-TTS / VoxCPM2), Core przełącza workery i zwalnia VRAM poprzedni.
- **Cache dyskowy TTS (`TTS-12`):** `TTSManager` sprawdza `data/tts-cache/<hash>.wav` przed startem workera (klucz: payload + engine + model + rozmiar/mtime klipu referencyjnego); `CHARMY_TTS_CACHE=0` wyłącza; test `test_tts_disk_cache_serves_repeated_line_without_worker_call`.
- **OpenCode Go (`LLM-03/04`):** `llm.models` → `llm.models.result`, lista 42 modeli na żywo w panelu (dropdown + „↻ Odśwież” + status), fallback przykładowych modeli bez klucza; mapowanie 401 `api_key_expired` i 404 z podpowiedzią o modelach Ollama; testy `test_llm.py` i integracyjny `llm.models`.
- **Interakcje (`OVL-02/03`, `L2D-07`, `AUTO-01`):** overlay rozróżnia poke / 3 szybkie kliknięcia w głowę = pat / drag; Core pozwala `pat` wyprzedzić trwającą reakcję na `poke` (`test_pat_after_poke_is_delivered_not_dropped`); scenariusz automatyzacji `interact` używa prawdziwego kursora X11 (`xdotool`) — poke w policzek, drag okna (-30,-9 px), pat — zrzuty + `events.json`.
- **Autonomia na żywo (`AUTO-04…06`):** scenariusz automatyzacji `autonomy` wymusza triggery `return`/`active_app`/`idle` przez `context.update`, zapisuje decyzje i dymek/panel; panel pokazuje log decyzji.
- **Ewaluacja persony (`M2-03`, `LLM-09`):** `tools/evals/persona_eval.py` + 24 scenariusze (`tools/evals/scenarios.jsonl`, kana/shiori, 12 kategorii), metryki protokołu/persony (JSON, JA, gloss, assistant-speak, boundary, powtórki, few-shot copy), opcjonalny sędzia LLM, raport Markdown do `data/evals/` (poza repo; klucz maskowany); opis i wnioski w `tools/evals/README.md`. Pełny przebieg na żywo 2 modeli (deepseek-v4.1-flash, glm-5.3-flash; 104/120 wywołań) wykrył m.in. ucinanie persony Kany do 9000 znaków i kopiowanie przykładów.
- **Poprawka budżetu promptu (`TURN-11`, ADR-023):** `MAX_PERSONA_CHARS=9000 → 20000` (pełna character bible), `MAX_EXAMPLES=6 → 20` (wszystkie 14 przykładów paczki), instrukcje „nie powtarzaj linii z przykładów/wcześniejszych odpowiedzi” i „trzymaj zaimki/rejestr postaci”; nowe testy w `test_prompts.py`; powtórka pełnego eval deepseek-v4.1-flash (52/120 wywołań): 100% JSON/JA/gloss, 0 assistant-speak, 0 błędów, char 4,96 / nat 4,88 (sędzia nadal nasycony).
- **Dokumentacja:** `services/tts-voxcpm/README.md` (API, streaming, benchmarki, troubleshooting), `tools/evals/README.md` (scenariusze, metryki, wyniki, rekomendacje).
- **Plan testów M1:** `.docs/TEST_PLAN.md` (etapy 0–6, scenariusze A/P0/D/L/AU/R, dane izolowane `/tmp/charmy-test-data`, kryteria wyjścia, szablon raportu).
- **Dokumentacja wizualna (`DOC-10`, ADR-022):** subagent `.opencode/agents/docs-screenshots.md` — od teraz każdą nową rzecz screenshotuje i osadza w `.docs/screenshots/README.md` + podglądzie root `README.md`; wpisane w `CONTRIBUTING.md`. `scripts/shoot.sh` przyjmuje scenariusz (`m1|interact|autonomy`).

**Weryfikacja:**
- `./scripts/check.sh`: pytest `106 passed, 1 skipped` (było 101+1), `tsc --noEmit` OK, build main + Vite OK.
- VoxCPM2 `required`: 5/5 OK, RTF śr. 0,347, cold start 16,1 s, 48 kHz, VRAM workera ~6,97 GB, streaming TTFA śr. 39,0 ms. `bakeoff`: 7/8 OK, RTF śr. 0,347, `08_long` → CUDA OOM przy GPU 15,8/16,3 GB (baseline bez kontencji VRAM wg `services/tts-voxcpm/README.md`: 8/8, RTF 0,376).
- Interakcje: scenariusz `interact` zakończony (poke `react-5`, drag `react-6` z przesunięciem okna -30,-9 px, pat `react-7` wygrywa z trwającym poke; reakcje w `events.json`).
- Autonomia: scenariusz `autonomy` z prawdziwym OpenCode Go + Qwen TTS — trigger `return` dał `speak=true` i dymek (zrzut `M1-16`), panel pokazał decyzję (zrzut `M1-17`); trigger `active_app` zwrócił `speak=false:parse_error` (dyrektor LLM zwrócił nieparsowalną odpowiedź → bezpieczna cisza; do poprawy).
- Ewaluacja: pełny przebieg live 2 modeli × 24 scenariusze (patrz `tools/evals/README.md`), po poprawce promptu powtórka deepseek (52/120 wywołań, 0 błędów); mały przebieg 2 scenariuszy na zrzucie `M2-01-persona-eval-report.png`.

**Zmienione pliki / zadania (CHECKLIST):**
- `TTS-04`, `TTS-07`, `TTS-11`, `TTS-12`, `TURN-11`, `LLM-03`, `LLM-04`, `LLM-09`, `OVL-02`, `OVL-03`, `L2D-07`, `AUTO-01`, `AUTO-04…06`, `QA-04`, `QA-09`, `M2-03`, `DOC-10`; zaktualizowane `CORE-09`, `SETUP.md`, `CONTRACT.md` (v0.2), `RESEARCH.md` §8.6–8.8, `DECISIONS.md` (ADR-021, ADR-022, ADR-023), `PLAN.md`, `TEST_PLAN.md`, `README.md`, `.docs/screenshots/README.md` i indeks/galeria.

**Screenshoty (`.docs/screenshots/`, galeria w `screenshots/README.md`):**
- `M1-10-panel-opencode-models.png`, `M1-11-panel-opencode-models-no-key.png` — lista modeli OpenCode Go z kluczem i fallback bez klucza.
- `M1-12-panel-voice-voxcpm.png` — wybór silnika VoxCPM2 w panelu.
- `M1-13-overlay-kana-poke.png`, `M1-14-overlay-kana-drag.png`, `M1-15-overlay-kana-pat.png` — reakcje na dotyk/przeciąganie/pat (prawdziwy kursor X11).
- `M1-16-overlay-kana-autonomy.png`, `M1-17-panel-autonomy-live.png` — autonomiczna linia i log decyzji w panelu.
- `M1-18-voxcpm-benchmark-report.png` — raport benchmarku VoxCPM2.
- `M2-01-persona-eval-report.png` — raport ewaluacji persony.

**Następny krok:**
- Testy ręczne: fizyczny mikrofon/PTT, tray, DND, toolbar pod kursorem; pełny scenariusz L-02 z kluczem (czat OpenCode Go + zmiana modelu); odsłuch VoxCPM2/Qwen i wybór silnika po klipie użytkownika; podłączenie streamingu VoxCPM2 do Core (NFR-01); 50 scenariuszy eval + kalibracja sędziego; zbadać `parse_error` dyrektora autonomii przy `active_app`.

---

## 2026-12-28 — Lista modeli OpenCode Go w panelu

**Zrobione:**
- **Core:** nowy komunikat WS `llm.models` → `llm.models.result` (`{provider, ok, models, detail?}`) — pobiera listę modeli providera przez `list_models()` z timeoutem 15 s i czytelnym mapowaniem błędów.
- **Panel:** w „Ustawieniach postaci → Mózg” dla OpenCode Go dropdown z modelami pobieranymi na żywo z `/v1/models`, przycisk „Odśwież”, status pobierania/błędu; bez klucza lub przy błędzie fallback do przykładowych modeli. Bieżący model spoza listy jest zachowany z dopiskiem „(poza listą)”. Ollama nadal ma wpis ręczny + presety.
- **Testy:** integracyjny test `llm.models` dla `mock` / `opencode-go` bez klucza / nieznanego providera.

**Weryfikacja:** na żywo z zapisanym kluczem OpenCode Go zwrócono 42 modele (od `deepseek-v4.1-flash` do `subq-savant-1.5`).

**Screenshoty:**
- `M1-10-panel-opencode-models.png` — panel, Ustawienia postaci → Mózg: OpenCode Go, dropdown z modelami pobranymi z `/v1/models`, status „Pobrano 42 modeli z OpenCode Go”, przycisk „↻ Odśwież”.
- `M1-11-panel-opencode-models-no-key.png` — ten sam ekran bez klucza: komunikat o braku klucza i przykładowe modele (fallback).

**Następny krok:**
- Test ręczny scenariusza L-02 z kluczem (test połączenia, czat, zmiana modelu) oraz `scripts/check.sh`. (check.sh przeszedł w kolejnym wpisie: 106 passed, 1 skipped)

---

## 2026-12-28 — Sesja 1: implementacja pionowego wycinka M1 (prawdziwy głos, pamięć, Live2D + VRM, panel)

**Podział pracy (subagenci):**
- **Core** → `services/core` (Python 3.12, `uv`): serwer WS, orkiestrator tur, parser linii JSON, providerzy Ollama / OpenCode Go / mock, pamięć SQLite per companion, autonomia, reakcje, klient TTS/ASR, 102 testy.
- **Packs** → `packs/companions/kana` (prywatna, przyjacielska Kana, `adult: false`) i `packs/companions/shiori` (oryginalna dorosła Kurose Shiori, VRM 3D): `pack.yaml`, `persona.md` (131/120 linii), `examples.jsonl` (14/14), `events.yaml` (24/20 wariantów reakcji).
- **TTS** → `services/tts-qwen` (Qwen3-TTS 0.6B/1.7B, custom + zero-shot clone), `tools/voice/prep_ref.py`, `tools/voice/bakeoff.py`, próbki w `data/voices/`.
- **Desktop** (prowadzący) → `apps/desktop` (Electron 45 + React 19 + Vite 8): panel, overlay, sceny Live2D/VRM, audio/lipsync, PTT, automatyzacja zrzutów.

**Zrobione:**
- **Core** działa end-to-end: `hello → init`, `user.text` / `ptt.audio`, `utterance.line` + `audio.line` / `audio.none`, `snapshot`, `memory.*`, `tts.test`, `llm.test`, `interaction`, `stage.ready`, autonomia. Testy: `101 passed, 1 skipped` po doinstalowaniu ASR (wcześniej 102 passed bez ASR).
- **Głos (lokalnie, zero-shot, zawsze japoński):** worker Qwen3-TTS na RTX 5070 Ti. Zmierzone: 0.6B CustomVoice RTF 0.74–0.75 (5,12 s audio w 3,84 s), 0.6B Base ~3,0 GB VRAM, oba modele ~4,9–5,4 GB, 1.7B oba ~8,7 GB; pierwsza synteza po starcie workera 8,8–19,8 s (ładowanie modelu + rozgrzewka), kolejne 3,5–4,3 s. Tryb clone (zero-shot z klipu `data/voices/placeholder/ref_ja.wav` + transkrypt) funkcjonalnie zweryfikowany (8/8 zdań bake-offu, 0.6B i 1.7B).
- **Desktop:** panel z kartami postaci, ustawieniami globalnymi i per postać (6 zakładek), podglądem/edycją/usuwaniem pamięci; overlay z przezroczystym tłem (alpha w `capturePage()`), dymkiem (typewriter zakończony na ~78% audio), paskiem postępu, stanami „Słucham…/Myśli…”, paskiem tekstowym, toolbarami, PTT (uiohook-napi, F9) i nagrywaniem WAV 16 kHz.
- **Live2D:** sample Haru (`pixi-live2d-display 0.4` + Cubism Core 5): idle, mruganie, oddech, emocje przez nadpisywanie parametrów w `beforeModelUpdate`, lipsync (amplituda + samogłoski z kana), proceduralne ruchy (greet, nod, shake, laugh, tease, turn_away, pout, think), strefy dotyku (head/cheek/body), look-at za kursorem.
- **VRM 3D:** `three 0.188` + `@pixiv/three-vrm 3.7`; sample VRoid `AvatarSample_A` (VRM 0.x): ekspresje, viseme `aa/ih/ou/ee/oh`, mruganie, proceduralny idle z opuszczonymi ramionami, look-at, strefy dotyku przez projekcję punktów.
- **Mózg:** Ollama `huihui_ai/gemma-4-abliterated:e4b` (domyślny w paczkach), OpenCode Go provider zaimplementowany i przetestowany na mocku HTTP (nagłówki, `x-opencode-session`, mapowanie błędów) — **brak klucza, więc chmura nieprzetestowana na żywo**.
- **ASR/PTT:** doinstalowano `faster-whisper` (`uv sync --project services/core --extra asr`), domyślnie CPU int8 (model `small`). Test przez `ptt.audio` z próbką japońską: transkrypcja „また忘れちゃったの? 本当にうっかりさんなんだから” (lang `ja`) w 1,9 s → odpowiedź Kany 2 linie. Poprawki: dekodowanie WAV przez `wave`+`numpy` (faster-whisper 1.2.1 wymaga nowszego PyAV niż zainstalowany), domyślny device `cpu` (ctranslate2 na CUDA wymaga systemowego `libcublas.so.12`).
- **Pamięć:** fakty, epizody, stan relacji i otwarte wątki w osobnym SQLite per postać; w przebiegu końcowym zapisano m.in. `user has_name Łukasz`, `user likes herbatę`, a odpowiedź Kany nawiązała do imienia i herbaty.
- **Dokumentacja:** `.docs/CONTRACT.md` (kontrakt integracyjny), zrzuty ekranu w `.docs/screenshots/`, aktualizacja planu/checklisty/ADR/research/setup.

**Przebieg E2E (automatyzacja Electrona, prawdziwy rdzeń + Ollama + Qwen3-TTS + faster-whisper):**
- `init.health`: `llm ok` (Ollama, gemma-4-abliterated:e4b), `tts ok`, `asr ok`.
- Kana: powitanie `……何よ、やっと来たの？` → dymek `...What? Finally decided to show up?`, audio WAV 24 kHz mono 2,96–3,68 s.
- Czat 1 (PL): 2 linie po japońsku z angielskim glossem („Oh, you were glued to that computer again?”), audio 6,24 s + 9,68 s; czat 2 („mam na imię Łukasz i lubię herbatę”): 2 linie, w tym `……なるほど。Łukasz、か。`; audio 4,8 s + 6,0 s.
- Przełączenie na Shiori bez restartu → VRM, powitanie `……おかえりなさい。ちょうどお茶をいれたところよ。`, audio 4,88 s.
- Latencje (lokalnie, gemma e4b): pierwszy token LLM ~0,31 s, pierwsza linia ~0,63–0,65 s, **pierwszy dźwięk ~4,2–4,7 s** (TTS 0.6B nie-streamingowy, RTF ~0,75) — cel NFR-01 (≤1,5 s) **nie jest jeszcze spełniony w trybie lokalnym**; wąskim gardłem jest TTS.

**Napotkane problemy i poprawki:**
- Podwójne ręce Haru („ghost arms”) — usunięto ręczne `motion('Idle')`; idle startuje sam z pixi-live2d-display.
- VRM 0.x (VRoid) renderował się jako szary manekin — `three-vrm` 3.7 nie podpina tekstur z `extensions.VRM.materialProperties`; przebudowano materiały na unlit `MeshBasicMaterial` z tekstur wyciągniętych z `bufferViews` GLB (12/12 materiałów).
- `idle_loop.vrma` z ChatVRM zniekształcał rig VRM 1.0 → wyłączony, proceduralny idle.
- Overlay w trybie automatyzacji pozostaje click-through i nie pokazuje toolbara pod prawdziwym kursorem (żeby nie przeszkadzać użytkownikowi i nie psuć zrzutów).
- Typewriter w dymku kończy się na ~78% audio, żeby całe zdanie było czytelne przed końcem linii.
- Model `mistral:latest` nie trzymał formatu JSON Lines (odpowiadał po polsku prozą) → domyślnym modelem paczek został `huihui_ai/gemma-4-abliterated:e4b`, który zwraca poprawne linie JSON.

**Screenshoty (`.docs/screenshots/`):**
- `M1-01-panel-start.png`, `M1-02-overlay-kana-greeting.png`, `M1-03-overlay-kana-idle.png`, `M1-04-overlay-kana-chat.png`, `M1-05-panel-memory.png`, `M1-06-overlay-shiori-vrm-greeting.png`, `M1-07-panel-switched-to-shiori.png`, `M1-08-panel-global-settings.png`, `M1-09-panel-chat.png` (indeks i opis: `screenshots/README.md`).

**Otwarte / do zrobienia w następnej sesji:**
- Test ręczny na pulpicie: klikalność overlayu (poke/pat/drag), tray, PTT z prawdziwym mikrofonem (F9), DND/wyciszenie, wybór urządzeń audio.
- Autonomia na żywo: uruchomić rdzeń bez `CHARMY_AUTONOMY_DISABLE` (kontekst `context.update` jest już wysyłany co 15 s) i sprawdzić triggery `idle`/`return`/`late_night`/`active_app` + log decyzji.
- OpenCode Go: dodać klucz i sprawdzić na żywo (`llm.test`, czat, model lista); awaryjnie Ollama.
- Wydajność: cel ≤1,5 s pierwszy dźwięk — krótsza pierwsza linia, streaming TTS / `flash-attn`, ewentualnie 1.7B; obecnie ~4,2 s.
- Klip użytkownika do klonu + odsłuch bake-offu (VoxCPM2/CosyVoice3 to na razie hooki w `bakeoff.py`).
- ASR: domyślny model `small` → rozważyć `large-v3-turbo`; testy PL/EN; zależność od PyAV usunięta.
- M2/M3: character bible Kany, eval 50 scenariuszy, refy emocji + aizuchi, pamięć v2, edytor paczek, onboarding, miniatury kart.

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
