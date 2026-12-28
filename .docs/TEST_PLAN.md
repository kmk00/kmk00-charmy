# Plan testów M1 — Charmy

| Pole | Wartość |
|---|---|
| Wersja | 1.0 · 2026-12-28 |
| Stan kodu | po Sesji 2 (M0 ✅, M1.1 ✅, M1.2 🟡, M1.3 🟡) |
| Cel | Potwierdzić na żywo, że pionowy wycinek M1 działa na prawdziwym pulpicie, domknąć testy ręczne i oddzielić regresje od znanych braków M2/M3 |
| Zakres | Panel, overlay, Live2D/VRM, czat tekstowy, PTT/ASR z mikrofonem, TTS, Ollama/OpenCode Go, pamięć, reakcje, autonomia, prywatność, wydajność |
| Poza zakresem | M2 (naturalność, eval 50 scenariuszy, aizuchi, pamięć v2, autonomia v2, docelowy awatar), M3 (paczki, instalator, edytor), Wayland, Windows/macOS, pełny bake-off z klipem użytkownika |
| Wynik | do wypełnienia w trakcie testów (sekcja „Raport i domknięcie”) |

Numeracja testów: `A-` automatyzacja, `P0-` bramka funkcjonalna, `D-` okna i interakcje, `L-` LLM/głos/pamięć, `AU-` autonomia, `R-` odporność/prywatność/wydajność. Priorytety: **P0** = blokuje bramkę M1, **P1** = ważne dla jakości M1, **P2** = uzupełniające / zależne od warunków.

Statusy wyników: `PASS`, `FAIL`, `BLOCKED` (tylko przyczyna zewnętrzna, np. brak klucza), `SKIP` (brak warunków, np. drugi monitor). Każdy `FAIL` dostaje wpis `BUG-M1-NN` z severity i dowodem. Testy manualne wykonujemy na **kopii danych testowych** (`/tmp/charmy-test-data`), nie na produkcyjnym `data/`.

---

## 1. Kolejność, czas i zasady

| Etap | Co | Szacowany czas | Dlaczego na tym miejscu |
|---|---|---|---|
| 0 | Przygotowanie + automatyczna baza (`A-01`, `A-02`) | 15–20 min | Szybko odsiewa regresje w core i buildzie |
| 1 | P0: główna ścieżka użytkownika (S1–S6, S10) | 60–90 min | Bramka „czy to w ogóle działa” |
| 2 | Okna, kliknięcia, przeciąganie, tray (`D-*`) | 45–60 min | Wymaga fizycznej myszy i pulpitu X11 |
| 3 | LLM, głos, pamięć (`L-*`) | 45–60 min | Część zależna od klucza OpenCode i klipu |
| 4 | Autonomia + soak (`AU-*`) | 45–75 min | W tym 30–60 min obserwacji bez ingerencji |
| 5 | Odporność, prywatność, wydajność (`R-*`) | 30–45 min | Na końcu, po zapoznaniu się z zachowaniem aplikacji |
| 6 | Raport, decyzja o domknięciu M1, aktualizacja docs | 15 min | Rytuał końca sesji |

Łącznie ok. **4–5,5 h**; można rozbić na dwie sesje (etapy 0–2 i 3–6). Soak można puścić w tle podczas przerwy.

Zasady:

- Nie „naprawiaj” wyniku: jeśli coś działa inaczej niż w oczekiwanym wyniku, zapisz `FAIL` i faktyczne zachowanie.
- Testy automatyczne z `A-01` nie zastępują manualnych — w repo nie ma obecnie testów `vitest`/Playwright dla desktopu.
- Testy zależne od warunków zewnętrznych oznaczaj `BLOCKED`/`SKIP` z konkretnym powodem, nie `PASS`.
- Po każdym teście przywracaj zmienione ustawienia (język dymka, model, hotkey, autonomia), żeby nie zanieczyścić kolejnych przypadków.

### 1.1. Przygotowanie środowiska i danych

Wymagane: Cinnamon/X11, działająca Ollama z modelem `huihui_ai/gemma-4-abliterated:e4b`, GPU dla TTS, fizyczny mikrofon, `uv`, Node 22, `xdotool`, `xprop`. Opcjonalnie: klucz OpenCode Go, drugi monitor, klip referencyjny użytkownika.

```bash
# z katalogu repo; najpierw zamknij Charmy (tray → Zakończ Charmy)
pgrep -af 'charmyd|worker.py|electron' || true

# kopia produkcyjnych danych na wszelki wypadek (nic w nich nie zmieniamy)
cp -a data "/tmp/charmy-data-backup-$(date +%F-%H%M)"

# czysty, izolowany katalog danych do testów manualnych
rm -rf /tmp/charmy-test-data && mkdir -p /tmp/charmy-test-data

# uruchomienie aplikacji na danych testowych
CHARMY_DATA_DIR=/tmp/charmy-test-data ./scripts/run.sh
```

- Wszystkie polecenia uruchamiaj z katalogu repo, chyba że zaznaczono inaczej.
- `CHARMY_DATA_DIR` powoduje, że panel, rdzeń, pamięć, ustawienia, logi, `runtime.json` i `secrets.json` trafiają do `/tmp/charmy-test-data`; paczki i awatary nadal są czytane z repo.
- Do testu klonu użyj placeholdera `data/voices/placeholder/ref_ja.wav` i treści z `data/voices/placeholder/ref_ja.txt` (prawdziwy klip użytkownika to `TTS-02`, poza zakresem).
- Do porównania z bazą: `uv run --project services/core pytest -q` ma obecnie raportować `106 passed, 1 skipped` (skip dotyczy testu „ASR unavailable”, gdy `faster-whisper` jest zainstalowany). Jeśli liczby się różnią, zanotuj to w wyniku.

### 1.2. Znane ograniczenia — nie traktuj automatycznie jako regresji

- Pierwszy dźwięk lokalnie to ~4,2–4,7 s (TTS 0.6B nie-streamingowy); NFR-01 ≤1,5 s nie jest spełniony. To nadal **otwarta brama wydajnościowa** — test `R-07` ma zmierzyć i zapisać liczby, nie ukryć problem.
- Pierwsza synteza po starcie workera trwa ~9–20 s (ładowanie modelu + rozgrzewka); to nie jest docelowa latencja odpowiedzi.
- Brak klucza OpenCode Go → `L-02` jest `BLOCKED`; brak klipu użytkownika → klon testujemy tylko na placeholderze.
- Muzyka (MPRIS/`playerctl`) nie jest podłączona (`AUTO-03` część); nie ma wyboru urządzeń audio w UI (`UI-03`); brak automatycznego restartu core po crashu (`CORE-10`).
- `late_night` (00:30–05:00) i `open_loop` (wymaga zaległego wątku) są trudne do wywołania na żywo w dzień — jeśli warunek nie zachodzi, oznacz `BLOCKED`/`SKIP` i powołaj testy jednostkowe; nie zmieniaj zegara systemowego.
- Sample awatarów (Haru, VRoid) i płaski, unlit render VRM 0.x są znanym stanem M1, nie błędem.
- Etykieta „Wyciszone aplikacje” w ustawieniach autonomii wygląda na sprzeczną z kontraktem (`apps` = lista aplikacji dla triggera `active_app`). Sprawdź to w `AU-04`; jeśli zachowanie zaprzecza opisowi UI, zgłoś defekt, a nie `PASS`.

---

## 2. Etap 0 — automatyczna baza i smoke

| ID | P | Kroki | Oczekiwany wynik | Mapowanie | Wynik |
|---|---|---|---|---|---|
| A-01 | P0 | `./scripts/check.sh` | pytest bez błędów (bazowo 106 passed, 1 skipped), `tsc --noEmit` OK, build main + Vite OK; zapisz faktyczne liczby i commit `git rev-parse --short HEAD` | CORE-08/09, QA-01/02 | ☐ |
| A-02 | P0 | Uruchom automatyzację E2E na czystych danych testowych (komendy niżej) | Powstaje 9 zrzutów + `events.json`; w `events.json`: `init.health` ma `llm/tts/asr: ok`, jest powitanie Kany (`utterance.line` + `audio.line`), tury czatu z liniami i audio, powitanie Shiori po przełączeniu, **0 zdarzeń `error`**; brak crasha; zapisz czas przebiegu | QA-03/04, TURN-*, L2D/VRM | ☐ |

Automatyzacja E2E `m1` na izolowanych danych (dwa terminale):

```bash
# terminal 1 — rdzeń na danych testowych
rm -rf /tmp/charmy-e2e-data /tmp/charmy-shots-test && mkdir -p /tmp/charmy-e2e-data
CHARMY_DATA_DIR=/tmp/charmy-e2e-data CHARMY_AUTONOMY_DISABLE=1 \
  uv run --project services/core charmyd

# terminal 2 — po pojawieniu się /tmp/charmy-e2e-data/runtime.json
cd apps/desktop
CHARMY_DATA_DIR=/tmp/charmy-e2e-data CHARMY_NO_SPAWN=1 \
CHARMY_SHOT_DIR=/tmp/charmy-shots-test CHARMY_SHOT_SCENARIO=m1 CHARMY_AUTO_QUIT=1 \
  timeout 430 npx electron .
```

- Po zakończeniu zatrzymaj rdzeń z terminala 1 (`Ctrl+C`) i odczytaj `events.json` (np. `jq` lub `python -c`); scenariusz nie ma wbudowanych asercji, więc ocena jest manualna.
- Automatyzacja zapisuje sesję do `/tmp/charmy-e2e-data/companions/<id>/memory.db`; to katalog testowy, nie produkcyjny.
- Jeśli używasz `scripts/shoot.sh`, pamiętaj, że korzysta z normalnego `data/` i zostawia rdzeń działający — nie łącz go z `CHARMY_DATA_DIR`.

---

## 3. Etap 1 — P0: główna ścieżka użytkownika (bramka M1)

Uruchom aplikację na `/tmp/charmy-test-data` (sekcja 1.1). Domyślnie aktywna powinna być Kana (Live2D), dymek EN.

| ID | P | Kroki | Oczekiwany wynik | Mapowanie | Wynik |
|---|---|---|---|---|---|
| P0-01 | P0 | Uruchom aplikację; sprawdź panel startowy i sekcję „Silniki”; wejdź w Ustawienia globalne (5 zakładek) i Ustawienia obu postaci (6 zakładek) | Panel otwiera się bez „Core offline”; 2 karty: Arima Kana (Live2D) i Kurose Shiori (VRM 3D), badge'y i tagline widoczne; silniki LLM/TTS/ASR = „gotowe”; wszystkie zakładki się otwierają i mają sensowne wartości; brak błędów w konsoli/`desktop.log` | UI-01…05, S1 | ☐ |
| P0-02 | P0 | Aktywuj Kanę (lub odczekaj na start); obserwuj overlay: powitanie, dymek, pasek postępu, zniknięcie, idle | Przezroczyste tło (widać pulpit), okno always-on-top, brak ramki/taska; powitanie po japońsku głosem + dymek EN; typewriter kończy tekst przed końcem audio, pasek postępu rośnie; po zakończeniu dymek znika po ~1,6 s; potem idle (oddech, mruganie), brak „ghost arms”; po ponownym `stage.ready`/aktywacji powitanie nie dubluje się | S2, OVL-01/05/07, L2D-03/09 | ☐ |
| P0-03 | P0 | Wyślij z paska tekstowego overlayu 3 wiadomości: PL „Cześć Kana, miałem dzisiaj długi dzień. Powiedz coś od siebie.”, EN „Good evening Kana. What should I do to relax tonight?”, JA „今日はちょっと疲れたよ。励まして。” | Każda tura: stan „Myśli…”, odpowiedź 1–3 linie, dymek w języku z ustawień (domyślnie EN), **głos zawsze po japońsku**, usta się ruszają (lipsync), widoczna emocja i ruch postaci, brak polsko/angielsko/chińskojęzycznego audio; po turze powrót do idle; pierwsza tura może trwać dłużej (ładowanie TTS) | S4, TURN-03…07, L2D-04…06 | ☐ |
| P0-04 | P0 | PTT fizycznym mikrofonem: przytrzymaj **F9**, powiedz 2–4 s po polsku, puść; powtórz po angielsku i japońsku (dowolne krótkie zdania, np. „Cześć Kana, jak się masz?” / „Hello Kana, how are you?” / 「こんにちは、カナ」). Sprawdź też przycisk 🎤 na toolbarze overlayu i bardzo krótkie nagranie bez mowy | Po wciśnięciu od razu „Słucham…”, po puszczeniu „Zapisuję…” → „Myśli…” → odpowiedź po japońsku głosem + dymek; nagranie zatrzymuje się po puszczeniu; treść odpowiedzi pasuje do wypowiedzi w każdym języku; brak zawieszonego „Słucham…”/„Myśli…”; cisza/za krótkie nagranie daje czytelny komunikat („Nie rozpoznano mowy…”) i powrót do idle, bez crasha; działa też przycisk 🎤 | S3, ASR-01…05, OVL-06/07 | ☐ |
| P0-05 | P0 | Powiedz Kanie: „Mam na imię Łukasz i lubię herbatę.”; odczekaj na koniec tury + ~10 s na ekstrakcję; otwórz Ustawienia postaci → Pamięć; sprawdź fakty i „Kopiuj JSON”. Zamknij całą aplikację z tray („Zakończ Charmy”), uruchom ponownie na tym samym `/tmp/charmy-test-data` i zapytaj: „Jak mam na imię i co lubię pić?” | W panelu pojawiają się fakty o imieniu i herbacie (umiejętność ekstrakcji oceniana osobno — jeśli brak jednego, odczekaj/ponów próbę i zanotuj); po pełnym restarcie fakty nadal są w panelu, a odpowiedź Kany nawiązuje do „Łukasz” i herbaty; plik `/tmp/charmy-test-data/companions/kana/memory.db` istnieje; brak utraty danych | S5, MEM-01…12, QA-06 | ☐ |
| P0-06 | P0 | Przełącz na Shiori z karty (lub przycisku „Uruchom”); sprawdź powitanie, wygląd VRM i zakładkę Pamięć; zapytaj „Jak mam na imię?”. Wróć do Kany i zapytaj o imię/herbatę. Powtórz szybkie przełączenie Kana → Shiori → Kana w trakcie mówienia | Shiori ładuje się jako VRM 3D (model z teksturami, nie czarny/szary placeholdery), wita po japońsku + dymek; jej Pamięć nie zawiera faktów Kany i nie zna imienia/herbaty; Kana po powrocie nadal pamięta; brak restartu aplikacji, brak starego audio/dymku po przełączeniu, żadnych wyjątków w logach | S6, UI-05, PACK-*, VRM-07, QA-06 | ☐ |
| P0-07 | P0 | Na Shiori (VRM) obserwuj idle, mruganie, ruch oczu za kursorem, usta w trakcie odpowiedzi; wywołaj 2–3 emocje (np. „Pokaż, że jesteś zła.”, „Opowiedz coś zabawnego.”, „Zaskocz mnie.”) i ruch postaci | Model nie jest w T-pose, tekstury są widoczne (płaski unlit jest znany); mruga i oddycha/kołysze się; oczy podążają za kursorem; viseme/lipsync działa; ekspresje i ruchy proceduralne są widoczne i nie psują riga; powrót do neutralnej po turze | S2/S6, VRM-01…05 | ☐ |
| P0-08 | P0 | Na czystych danych ustaw globalnie dymek na Polski (Ustawienia globalne → Ogólne), wyślij turę; potem ustaw Kanie w Ustawieniach postaci → Dymek język 日本語 i wyślij turę; sprawdź Shiori; wróć do ustawień EN/PL i zrestartuj aplikację | Globalny PL daje polski dymek (głos nadal japoński); nadpisanie per postać (Kana = JA) pokazuje w dymku japoński tekst tylko Kanie, Shiori zostaje przy PL; ustawienia przeżywają restart; brak ponownej syntezy przy zmianie samego dymka | S10, TURN-03/06, UI-04, UI-06 | ☐ |

**Bramka etapu 1:** wszystkie `P0-*` mają `PASS` (lub świadomie zaakceptowany `BLOCKED` tylko tam, gdzie brak zewnętrznego warunku). Jeśli którykolwiek P0 failuje, nie przechodź do domykania M1 — zapisz defekt i napraw przed kontynuacją etapów 4–5.

---

## 4. Etap 2 — okna, kliknięcia, tray (desktop)

| ID | P | Kroki | Oczekiwany wynik | Mapowanie | Wynik |
|---|---|---|---|---|---|
| D-01 | P0 | Połóż overlay nad oknem z polem tekstowym (np. edytorem). Klikaj w przezroczyste obszary overlayu (obok sylwetki i dymku) i pisz na klawiaturze; najedź na dolną część overlayu (toolbar); kliknij głowę, policzek i tułów Kany, a potem Shiori (po przełączeniu); wykonaj 3 bardzo szybkie kliknięcia w głowę (głaskanie, odstępy < ~0,4 s); powtórz ten sam klik w cooldownie; spróbuj kliknąć awatar w trakcie odpowiedzi | Kliknięcia w przezroczyste obszary przechodzą do okna pod spodem i nie kradną fokusu; toolbar pojawia się po najechaniu i jego przyciski są klikalne; kliknięcia w strefy dają reakcję słowną (JP) + emocję/ruch, strefy są poprawnie rozpoznane dla obu awatarów; 3 bardzo szybkie kliknięcia w głowę dają reakcję `pat` (bez wcześniejszego `poke`); powtórka w cooldownie nie powtarza lawiny odpowiedzi (co najwyżej dozwolona ekspresja); kliknięcie w trakcie tury użytkownika jest ignorowane i nie przerywa odpowiedzi; look-at działa, gdy kursor jest nad overlayem | S7, OVL-02/08, L2D-07, VRM-06, AUTO-01/02 | ☐ |
| D-02 | P0 | Przeciągnij awatar za tułów o >10 px w inne miejsce (nie klikaj bez ruchu); upuść; sprawdź `overlay-position.json` (w `/tmp/charmy-test-data`); zrestartuj aplikację; przeciągnij pod krawędź ekranu (i na drugi monitor, jeśli jest) | Najpierw pojawia się reakcja `drag_start`, okno płynnie się przesuwa, po upuszczeniu `drag_end`; pozycja trafia do pliku i po restarcie jest odtwarzana; okno nie daje się zgubić poza ekranem (clamp); zwykły klik bez ruchu nie przesuwa okna; przy jednym monitorze sub-check „drugi monitor” = `SKIP` | OVL-03/09, AUTO-01 | ☐ |
| D-03 | P0 | Sprawdź ikonę i menu tray na Cinnamon: „Otwórz panel”, „Pokaż / ukryj companionkę”, „DND na 30 minut”, „Zakończ Charmy”; zamknij panel przyciskiem X; kliknij ikonę tray; aktywuj DND z tray i sprawdź panel; zakończ aplikację z tray | Ikona tray jest widoczna; pozycje menu działają; „Pokaż/ukryj” chowa i pokazuje overlay bez utraty stanu; X na panelu tylko chowa panel (aplikacja żyje w tray); DND z tray ustawia termin ~30 min widoczny w panelu; „Zakończ Charmy” zamyka Electron, rdzeń i worker TTS — brak osieroconych procesów, `runtime.json` znika, porty zwolnione | OVL-04, AUTO-08, CORE-10 | ☐ |
| D-04 | P1 | Hover → toolbar: 💬 otwiera pasek tekstu (fokus w polu), Enter wysyła, Escape zamyka, pusty tekst nie wysyła; ⚙ otwiera panel; 🎤 działa jak PTT. W trakcie mówienia postaci wyślij nowy tekst (2–3 razy pod rząd) | Pasek nie przechwytuje fokusu na stałe, po Escape overlay wraca do trybu nie-fokusowego; przyciski działają; nowa wiadomość natychmiast ucina stare audio i dymek (barge-in), stara tura nie dokańcza się w tle, kończy się tylko najnowsza odpowiedź, stan wraca do idle | OVL-07, TURN-04/05/07 | ☐ |

---

## 5. Etap 3 — LLM, głos, pamięć

| ID | P | Kroki | Oczekiwany wynik | Mapowanie | Wynik |
|---|---|---|---|---|---|
| L-01 | P0 | Kana → Ustawienia postaci → Mózg: „Testuj połączenie” dla Ollama + domyślny model; zmień model na `mistral:latest`, wyślij turę; wróć na `huihui_ai/gemma-4-abliterated:e4b`; wpisz nieistniejący model i wyślij turę; przywróć poprawny | Test łącza zwraca OK + sensowną latencję; zmiana modelu działa od następnej tury bez restartu (sprawdź `provider`/`model` w nowym wpisie `latency.jsonl`); `mistral` nie wywala aplikacji (może odpowiedzieć prozą — znany słabszy format); zły model daje czytelny błąd w panelu/overlayu i powrót do idle, a po przywróceniu modelu kolejna tura działa | S9, LLM-02/05/09 | ☐ |
| L-02 | P0/P1 | **Wymaga klucza OpenCode Go.** Zapisz klucz w Ustawieniach globalnych → Mózg i API; sprawdź status i `data/secrets.json` (uprawnienia 0600); w Mózgu postaci wybierz OpenCode Go, wpisz model, „Testuj połączenie”; wyślij turę; zmień model w trakcie sesji; wpisz błędny klucz i sprawdź zachowanie z fallbackiem włączonym i wyłączonym; wróć na Ollamę | Klucz jest maskowany w UI, nie pojawia się w logach; test łącza i czat streamingowy działają; zmiana modelu działa od następnej tury bez restartu; błędny klucz daje czytelny komunikat 401 (bez crasha), z fallbackiem powstaje odpowiedź z Ollamy, bez fallbacku — błąd + idle; powrót na Ollamę działa. Bez klucza: `BLOCKED` (brak klucza), wykonaj `L-03` | S9, LLM-01/03/04/06, QA-07 | ☐ |
| L-03 | P0 | Bez klucza OpenCode: w Mózgu postaci wybierz OpenCode Go; sprawdź ostrzeżenie i baner; wyślij turę z fallbackiem włączonym, potem wyłącz fallback i wyślij ponownie | W zakładce i panelu widać podpowiedź „Dodaj klucz…”/„Brak klucza”; aplikacja nie crashuje; z fallbackiem odpowiedź pochodzi z Ollamy (i jest o tym komunikat), bez fallbacku jest czytelny błąd i idle; po powrocie na Ollamę czat działa | S11, LLM-04/06, UI-08 | ☐ |
| L-04 | P1 | Kana → Głos: „Testuj głos” dla placeholdera; przełącz tryb na „Klon zero-shot z klipu”, podaj `refAudio: data/voices/placeholder/ref_ja.wav` i treść z `data/voices/placeholder/ref_ja.txt`; „Testuj głos” i wyślij turę; przywróć placeholder; powtórz „Testuj głos” dla Shiori. Odsłuchaj próbki pod kątem jakości | Placeholder syntezuje japoński głos bez błędu; klon zero-shot zwraca audio i da się go odsłuchać (funkcjonalnie; podobieństwo do prawdziwej seiyuu oceniasz osobno); brak crasha i zawieszenia; test Shiori też działa; ewentualne zniekształcenia/ucięcia/niepoprawny język zapisz jako osobne uwagi | TTS-09/10, Głos, S3/S4 | ☐ |
| L-05 | P1 | Ustaw ASR: `auto`, potem wymuś `pl`, `en`, `ja`; dla każdego wykonaj PTT z krótkim zdaniem w danym języku (i jedno w „złym” języku przy wymuszeniu); sprawdź reakcję na mowę cichą/szybką/z szumem | Auto rozpoznaje PL/EN/JA na tyle dobrze, by odpowiedź pasowała do treści; wymuszenie języka zawęża dekodowanie (nie crashuje); błędy rozpoznania kończą się czytelnym komunikatem i idle; zapisz jakość i ewentualne częste pomyłki modelu `small` | ASR-04/07, S3 | ☐ |
| L-06 | P0/P1 | Kana → Pamięć: edytuj wartość faktu i zapisz; „Odśwież”; usuń jeden fakt; sprawdź „Kopiuj JSON”; zresetuj relację/nastrój (2-krok); wyczyść całą pamięć (2-krok, także sprawdź, że pierwszy klik bez potwierdzenia nic nie usuwa); przełącz Shiori i sprawdź, że jej pamięć została nietknięta; zrestartuj aplikację | Edycja i usuwanie natychmiast widać w panelu i utrzymują się po restarcie; usunięty fakt nie wraca w promptach; „Kopiuj JSON” daje poprawny JSON; reset relacji przywraca wartości domyślne; „Wyczyść całą pamięć” czyści tylko wybraną postać po potwierdzeniu; anulowanie po 3,5 s nie usuwa niczego; pamięć drugiej postaci bez zmian | MEM-10/11, QA-06 | ☐ |
| L-07 | P1/P2 | Powiedz Kanie „Mam na imię X.”, a potem „Właściwie mam na imię Y.”; sprawdź fakty w panelu. Przeprowadź dłuższą wymianę (6–8 tur) i sprawdź epizody. Powiedz „Muszę jutro oddać książkę do biblioteki.” i sprawdź otwarte wątki; usuń wątek z UI | Stary fakt ma oznaczenie „nieaktualny” (`valid_to`), nowy jest bieżący i używany w odpowiedzi; po dłuższej rozmowie pojawia się co najmniej jeden sensowny epizod; jeśli ekstraktor utworzy otwarty wątek, widać go w sekcji „Otwarte wątki” i da się usunąć. Brak wątku/epizodu przy słabej ekstrakcji odnotuj jako ograniczenie jakości, nie ukrywaj | MEM-05/07, M1.2 | ☐ |

---

## 6. Etap 4 — autonomia na żywo i soak

Autonomia jest domyślnie **włączona** w normalnym uruchomieniu (nie ustawiaj `CHARMY_AUTONOMY_DISABLE=1`). Do testów triggerów użyj skróconych progów **tylko w `/tmp/charmy-test-data/settings.json`**, bo panel nie wystawia `idleThresholdS`/`returnThresholdS`/`idleProbability`. Po każdej zmianie pliku zrestartuj aplikację. Wygodnie uruchomić z `CHARMY_AUTONOMY_TICK_S=5`:

```bash
CHARMY_DATA_DIR=/tmp/charmy-test-data CHARMY_AUTONOMY_TICK_S=5 ./scripts/run.sh
```

| ID | P | Kroki | Oczekiwany wynik | Mapowanie | Wynik |
|---|---|---|---|---|---|
| AU-01 | P0 | Normalne uruchomienie z włączoną autonomią: aktywuj Kanę i poczekaj na powitanie; obserwuj panel (sekcja Autonomia) i `/tmp/charmy-test-data/logs/autonomy.jsonl` przez kilka ticków | Powitanie występuje raz (nie ma dodatkowego „startup” tuż po nim); panel pokazuje status „czuwa” (albo DND/wyciszenie, jeśli ustawione); każda decyzja autonomii (także „milczy”) pojawia się w panelu i w `autonomy.jsonl`; brak błędów w logu | AUTO-04/06, CONTRACT §3.2 | ☐ |
| AU-02 | P1 | Sprawdź filtry: (a) master OFF → wywołaj kontekst/trigger, wyślij potem zwykłą wiadomość; (b) master ON, mute ON; (c) DND 15 min (panel) i 30 min (tray), potem „Wyłącz”; (d) `hourlyBudget=0` lub `dailyBudget=0`; (e) poziom autonomii postaci `off`. Po każdym przywróć ustawienie | Przy master OFF brak autonomicznych odzywek, ale zwykłe tury działają; przy mute brak autonomicznej mowy; DND ma widoczny wskaźnik i blokuje odzywki do wyłączenia; zerowy budżet blokuje odzywki; poziom `off` = cisza poza powitaniami; żaden filtr nie zawiesza tury użytkownika ani nie crashuje aplikacji | AUTO-04/07/08, UI-03 | ☐ |
| AU-03 | P1 | **Idle:** w `/tmp/charmy-test-data/settings.json` ustaw `autonomy.idleThresholdS=60`, `idleProbability=1.0`, `returnThresholdS=999999`, zrestartuj; nie ruszaj myszą/klawiaturą >70 s i poczekaj 2–3 ticki. **Return:** zmień `returnThresholdS=90`, `idleProbability=0.0`, `idleThresholdS=999999`, zrestartuj; zostaw komputer bezczynnie >95 s, potem porusz myszą i poczekaj ~20–30 s | Idle: w panelu i `autonomy.jsonl` pojawia się decyzja z triggerem `idle` (jedna, bez powtarzania w cooldownie 1500 s); jeśli dyrektor mówi, jest głos + dymek. Return: po powrocie pojawia się decyzja `return` (jedna, cooldown 2700 s); brak lawiny po kolejnych tickach; wszystko działa też, gdy dyrektor odpowie „milczę” | AUTO-03…06, S8 | ☐ |
| AU-04 | P1 | Uruchom docelową aplikację (np. przeglądarkę) i odczytaj jej klasę: `xprop -id "$(xdotool getactivewindow)" WM_CLASS`. W Ustawieniach postaci → Autonomia wpisz tę klasę w pole aplikacji, włącz trigger `active_app`; najpierw przełącz fokus na inną aplikację, potem na docelową; poczekaj 20–30 s. Sprawdź `autonomy.jsonl` i panel; czy etykieta „Wyciszone aplikacje” zgadza się z zachowaniem? | Decyzja `active_app` pojawia się dla wybranej aplikacji (cooldown 15 min na aplikację), a tytuł okna nie trafia do logów. **Sprawdź rozbieżność opisu:** jeśli pole działa jako lista dozwolonych aplikacji (tak jak w kontrakcie), a UI opisuje je jako „wyciszone”, zapisz defekt UI/kontraktu. Muzyka/MPRIS: niepodłączone — pomiń jako znany brak | S8, AUTO-03…06 | ☐ |
| AU-05 | P2 | `late_night`: uruchom test między 00:30 a 05:00 (raz na noc) i sprawdź decyzję `late_night`. `open_loop`: włącz trigger, upewnij się, że istnieje zaległy otwarty wątek (lub pomiń, jeśli ekstrakcja go nie tworzy), sprawdź decyzję | W oknie 00:30–05:00 pojawia się najwyżej jedna decyzja `late_night` na noc; przy zaległym wątku pojawia się decyzja `open_loop` (raz dziennie). Poza oknem/czasem: `BLOCKED`/`SKIP` z powodem, pokryte testami `test_autonomy.py` | AUTO-06, S8 | ☐ |
| AU-06 | P1 | **Soak 30–60 min:** wróć do normalnych ustawień (domyślne progi/budżety, autonomia włączona), pracuj przy komputerze lub zostaw bezczynnie; rób okazjonalne tury użytkownika. Po czasie sprawdź panel, `autonomy.jsonl`, `latency.jsonl`, użycie VRAM/RAM i stabilność | Brak lawiny: liczba autonomicznych odzywek ≤ `hourlyBudget` (domyślnie 3/h) i ≤ `dailyBudget`; cooldowny respektowane; brak odzywek w trakcie tury użytkownika; decyzje „milczę” też są logowane; aplikacja nie zamarza, nie rośnie w nieskończoność, brak OOM/crashy; tury użytkownika nadal działają | AUTO-04…09, QA-05 | ☐ |

---

## 7. Etap 5 — odporność, prywatność, wydajność

| ID | P | Kroki | Oczekiwany wynik | Mapowanie | Wynik |
|---|---|---|---|---|---|
| R-01 | P1 | Zatrzymaj usługę Ollama (lub podmień model na nieosiągalny), wyślij wiadomość tekstem; uruchom Ollamę ponownie i wyślij kolejną wiadomość bez restartu aplikacji | Błąd LLM daje czytelny komunikat w dymku/toast + powrót do idle (bez wiecznego „Myśli…”), aplikacja nie crashuje; po powrocie Ollamy kolejna tura działa bez restartu | LLM błędy, TURN-09, QA-07 | ☐ |
| R-02 | P1 | (a) Uruchom aplikację z `CHARMY_DATA_DIR=/tmp/charmy-test-data CHARMY_TTS_DISABLE=1 ./scripts/run.sh` i wyślij wiadomość. (b) W normalnym uruchomieniu zabij proces `worker.py` w trakcie syntezy (np. `pkill -f 'services/tts-qwen.*worker.py'`) i wyślij kolejną turę | (a) Dymek/odpowiedź tekstowa pojawia się bez audio (`audio.none`), brak crasha, stan wraca do idle; (b) bieżąca linia kończy się bezpiecznie, kolejna tura ponownie uruchamia worker i odtwarza audio (lub zgłoś brak automatycznego recovery jako defekt z logiem) | TURN-09, TTS-09, QA-07 | ☐ |
| R-03 | P1 | Wyłącz/odłącz mikrofon lub odmów uprawnienia; spróbuj PTT (F9) i przycisku 🎤; nagraj 1–2 s ciszy; przywróć mikrofon i powtórz PTT | Brak mikrofonu/uprawnień: czytelny komunikat w overlayu, powrót do idle, brak zawieszonego „Słucham…”; cisza daje „Nie rozpoznano mowy…” i idle; po przywróceniu mikrofonu PTT działa bez restartu | ASR-02/05, QA-07 | ☐ |
| R-04 | P1 | Zabij proces rdzenia w trakcie działania aplikacji (`kill <pid z runtime.json>`); obserwuj overlay i panel; uruchom aplikację drugi raz (`npx electron .` z katalogu `apps/desktop`) | Overlay pokazuje „rdzeń offline”/panel „Core offline”, UI nie wisi i nie crashuje w pętli; automatyczny restart rdzenia nie jest zaimplementowany (`CORE-10`) — odnotuj to jako znane ograniczenie, a nie nowy fail; po ręcznym restarcie aplikacji pamięć i ustawienia wracają. Druga instancja nie tworzy drugiego overlayu/rdzenia — fokusuje istniejący panel | CORE-10, OVL, QA-07 | ☐ |
| R-05 | P1 | Barge-in: w trakcie długiej odpowiedzi wyślij nowy tekst, potem wykonaj PTT podczas mówienia; na koniec wyślij szybko 3 wiadomości pod rząd | Stare audio jest natychmiast ucinane, stary dymek znika, nie ma nakładających się głosów ani „duchów” starych tur; wygrywa ostatnie wejście, stan końcowy to idle; brak błędów w logach i zawieszonego UI | TURN-04/05, S3/S4 | ☐ |
| R-06 | P0 | Audyt prywatności (komendy niżej): repo, uprawnienia plików runtime, logi, nasłuch sieciowy, brak tytułów okien w logach | `git ls-files` bez sekretów/WAV/DB/runtime; `secrets.json` i `runtime.json` mają tryb `600`; w logach nie ma klucza API, nagrań ani pełnych tytułów okien; rdzeń i TTS słuchają tylko na `127.0.0.1` (bez `0.0.0.0`/`::`); w trybie Ollama nie ma ruchu do chmury; `data/` jest ignorowane | QA-08, MEM-12, NFR prywatności | ☐ |
| R-07 | P1 | Wydajność: rozgrzej TTS (pierwsza tura po starcie), potem wykonaj **10 tur tekstem** (krótkie, zróżnicowane) i **5 tur PTT** (2–4 s wypowiedzi). Odczytaj `latency.jsonl`, rozdziel tekst/PTT po oknach czasowych, policz p50/p95 dla `t_llm_first`, `t_first_line`, `t_tts_first`, `t_audio_sent`, `t_end`; obserwuj `nvidia-smi` (VRAM) | Zapisane liczby (min/mediana/p95) i werdykt względem NFR-01: tekst → pierwszy dźwięk p50 ≤1,5 s, p95 ≤3 s; PTT (od puszczenia) → pierwszy dźwięk p50 ≤3 s, p95 ≤5 s. **Oczekiwane teraz:** lokalny 0.6B daje ~4,2–4,7 s pierwszego dźwięku (znany FAIL NFR); nie blokuj nim testów funkcjonalnych, ale zostaw otwartą bramę wydajnościową i zapisz pomiar | QA-05, NFR-01, S4 | ☐ |

Komendy do `R-06` (ścieżki logów zależą od `CHARMY_DATA_DIR`; jeśli używasz testowego katalogu, podmień `data` na `/tmp/charmy-test-data`):

```bash
git status --short
git ls-files | grep -iE 'secret|\.wav$|memory\.db|runtime\.json|\.env' || true   # powinno być pusto
stat -c '%a %n' data/secrets.json data/runtime.json 2>/dev/null || true        # 600, jeśli istnieją
ss -ltnp | grep -E 'charmyd|python|uv|electron|node' || true                   # tylko 127.0.0.1
grep -RInE 'sk-|Bearer |api[_-]?key' data/logs /tmp/charmy-test-data/logs 2>/dev/null || true
```

- Test `R-07` wykonuj na czystym `/tmp/charmy-test-data/logs/latency.jsonl` lub filtruj wpisy po czasie rozpoczęcia pomiaru — w logu nie ma pola rozróżniającego tekst od PTT (`kind` to `user` dla obu), więc rozdzielaj próby po znacznikach czasu.
- Nie wliczaj pierwszej syntezy po starcie workera (~9–20 s) do p50/p95 „ciepłych” tur; odnotuj ją osobno.

---

## 8. Raport i domknięcie

### 8.1. Szablon wyniku

```markdown
## Sesja testów M1 — RRRR-MM-DD
- Commit: <short sha>
- Środowisko: CachyOS/Cinnamon X11, RTX 5070 Ti, Ollama <model>, TTS 0.6B/1.7B, klucz OpenCode: tak/nie, mikrofon: tak/nie
- Dane: /tmp/charmy-test-data (izolowane), backup data: /tmp/charmy-data-backup-...
- Wynik: P0 x/y PASS, P1 a/b PASS, BLOCKED: ..., SKIP: ...
- Defekty: BUG-M1-01 (Major, OPEN) — ...
- Wydajność: tekst p50/p95 = ... ms; PTT p50/p95 = ... ms; NFR-01: PASS/FAIL/OTWARTE
- Decyzja: M1 funkcjonalnie domknięte TAK/NIE; warunki domknięcia: ...
```

### 8.2. Kryteria wyjścia (Definition of Done testów)

1. `A-01` i `A-02` przechodzą; zapisane są liczby testów, commit i czas E2E.
2. Wszystkie testy **P0** mają `PASS` albo świadomie zaakceptowany `BLOCKED` (wyłącznie przyczyna zewnętrzna, np. brak klucza; nie dotyczy to ścieżek takich jak PTT, pamięć, przełączanie VRM — te muszą przejść).
3. Żaden otwarty defekt **Blocker** ani **Major** nie pozostaje bez decyzji (naprawa przed domknięciem albo jawne zaakceptowanie z wpływem na M1).
4. P1 są `PASS`, `BLOCKED`/`SKIP` z powodem albo mają wpisany dług/test follow-up; P2 mogą być odłożone.
5. `R-06` (prywatność) = `PASS`; `R-07` ma komplet liczb i werdykt względem NFR-01, nawet jeśli werdykt to `FAIL` (wydajność lokalna to osobna otwarta brama).
6. Oryginalne `data/` nie zostało zmienione przez testy (albo zostało przywrócone z backupu), a `/tmp/charmy-test-data` można bezpiecznie usunąć.

### 8.3. Co zaktualizować po testach

- Odhacz w `CHECKLIST.md` **tylko** pozycje potwierdzone przez test, m.in. `OVL-02/03/04/06/08`, `L2D-07`, `VRM-06`, `AUTO-01/03/04/05/06/08`, `ASR-01/02/07`, `QA-03/04/05/06/07/10`; `LLM-03` tylko przy wykonanym `L-02`; `UI-03`, `CORE-10`, `AUTO-03` zostają `[~]` zgodnie z tym, co nadal brakuje.
- Dopisz wpis w `PROGRESS.md` (data, commit, wyniki P0/P1, defekty, pomiary, następny krok) i ewentualnie nowe wpisy w `DECISIONS.md` (np. decyzja o zaakceptowaniu NFR-01 jako długu).
- Jeśli defekt dotyczy UI, dodaj zrzut ekranu i opis do `.docs/screenshots/`; jeśli test wykryje trwałą rozbieżność kontraktu (np. `apps` w autonomii), zaktualizuj `CONTRACT.md`/UI razem z decyzją.
- Szablon defektu:

```markdown
### BUG-M1-NN — krótki tytuł
- Severity: Blocker / Major / Minor
- Test ID: P0-0X / AU-0X / ...
- Commit / środowisko: ...
- Kroki: 1. ... 2. ...
- Oczekiwane: ...
- Rzeczywiste: ...
- Dowody: log, `events.json`, zrzut ekranu, wpis w `latency.jsonl`
- Status: OPEN / FIXED / RETEST
```
