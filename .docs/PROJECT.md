# Charmy — pełny opis projektu

| Pole | Wartość |
|---|---|
| Wersja dokumentu | 1.1 (dopiski po Sesji 1: §6.4, §9.1) |
| Data | 2026-12-28 |
| Status | M1 w toku: M1.1 ✅, M1.2 🟡, M1.3 🟡 (szczegóły: [`PLAN.md`](PLAN.md), [`PROGRESS.md`](PROGRESS.md)) |
| Powiązane dokumenty | [`PLAN.md`](PLAN.md), [`CHECKLIST.md`](CHECKLIST.md), [`RESEARCH.md`](RESEARCH.md), [`DECISIONS.md`](DECISIONS.md), [`CONTRACT.md`](CONTRACT.md) |

---

## 1. Czym jest Charmy

Charmy to **prywatny, lokalny desktop companion**: postać anime (Live2D lub VRM 3D) siedząca na pulpicie, która:

- rozmawia z użytkownikiem **głosem po japońsku** (TTS, głos klonowany zero-shot z jednego klipu referencyjnego),
- pokazuje to, co mówi, **w dymku nad głową w języku wybranym w opcjach** (domyślnie angielskim; do wyboru EN/PL/JA),
- ma **własną osobowość** (pierwsza paczka: postać inspirowana Arimą Kaną z *Oshi no Ko*, prywatnie) i jest naturalna w rozmowie,
- ma **pamięć krótkotrwałą i długotrwałą** oraz stan relacji, osobne dla każdej postaci,
- **reaguje** na kliknięcia, przeciąganie, głaskanie, bezczynność i kontekst komputera (aktywna aplikacja, pora dnia, muzyka), sama zagaduje z cooldownami,
- obsługuje **listę postaci** do wyboru w panelu startowym, każdą z własnym awatarem, personą, głosem, pamięcią i profilem LLM.

Projekt jest rozwijany w repozytorium `kmk00-charmy` (początkowo prywatnym) i prowadzony przez dokumentację w `.docs/`.

### 1.1. Zasady przewodnie

1. **Prywatność.** Audio, klipy głosu, embeddingi i pamięć zostają na dysku użytkownika. Do chmury (OpenCode) trafia wyłącznie tekst promptu w trybie API.
2. **Zero fine-tuningu głosu.** Tylko modele zero-shot; głos definiowany przez klip referencyjny (opcjonalnie kilka klipów na emocje).
3. **Postać to dane, nie kod.** Persona, awatar, głos, autonomia i przykłady to paczka (`packs/companions/<id>/`) plus lokalne nadpisania w `data/`.
4. **Cisza jest naturalna.** Autonomia domyślnie oszczędna: dyrektor podejmuje decyzję „milcz albo powiedz”, cooldowny i DND są domyślne.
5. **Pamięć osobna per companion.** Zero przecieków między postaciami.
6. **Granice kanonu.** Kana w canonie jest nastolatką: paczka Kany jest przyjaźnie/mentorska. Romans wyłącznie w dorosłych, oryginalnych paczkach.
7. **Brak publicznego streamu w zakresie v1.** Klon prawdziwej seiyuu nie opuszcza komputera i nigdy nie jest publicznie odtwarzany ani dystrybuowany.

### 1.2. Poza zakresem (non-goals)

- Publiczny stream (Twitch/YouTube), czat widzów, OBS — świadomie odłożone.
- Fine-tuning i trening modeli głosu.
- Wsparcie Waylanda dla overlayu i autonomii w v1 (X11/Cinnamon to środowisko docelowe).
- Wersje mobilne, macOS, Windows w v1.
- Wymiana pamięci między postaciami.

---

## 2. Użytkownik i scenariusze

**Użytkownik:** jedna osoba, Linux (CachyOS), Cinnamon na X11, RTX 5070 Ti 16 GB, 30 GB RAM, Ollama zainstalowana. Początkujący w Electron/ML — kod pisze agent, użytkownik podejmuje decyzje, dostarcza klucz i klip głosu oraz testuje odsłuchowo.

| ID | Scenariusz | Oczekiwany efekt |
|---|---|---|
| S1 | Start programu | Otwiera się panel z kartami postaci, ustawieniami globalnymi i per postać |
| S2 | Wybór Kany | Panel chowa się do tray; na pulpicie pojawia się awatar z powitaniem (JP głos + dymek w wybranym języku) |
| S3 | Rozmowa głosem | PTT: przytrzymanie hotkeya, wypowiedź po polsku, puszczenie → transkrypcja → odpowiedź japońskim głosem, dymek po angielsku, ruch ust i emocja na twarzy |
| S4 | Rozmowa tekstem | Wpisanie wiadomości w pasku overlay/panelu → ta sama ścieżka odpowiedzi |
| S5 | Pamięć | „Mam na imię…, lubię…” → restart programu → pytanie → postać pamięta |
| S6 | Przełączenie postaci | Inna karta → inny awatar, osobowość, głos, LLM i pamięć; poprzednia pamięć nie wycieka |
| S7 | Reakcja na dotyk | Klik w głowę/policzek, przeciągnięcie, głaskanie → reakcja słowna + animacja, z cooldownem |
| S8 | Autonomia | Praca przy komputerze: komentarz o późnej porze, powrót po przerwie, reakcja na wybraną grę/muzykę; bez lawiny odzywek |
| S9 | Zmiana mózgu | W ustawieniach postaci: OpenCode Go ↔ Ollama i wybór modelu; zmiana działa od następnej tury bez restartu |
| S10 | Dymek w innym języku | Zmiana języka dymka na PL → kolejne odpowiedzi mają polski dymek, głos nadal japoński |
| S11 | Brak klucza API | Program działa na Ollama; panel podpowiada, jak dodać klucz OpenCode Go |

---

## 3. Wymagania

### 3.1. Funkcjonalne

| ID | Wymaganie | Etap | Szczegóły w CHECKLIST |
|---|---|---|---|
| FR-01 | Panel startowy z kartami postaci, ustawieniami globalnymi i per postać | M1.1 | `UI-01`…`UI-06` |
| FR-02 | Przełączanie postaci bez restartu, z osobnym awatarem, personą, głosem, pamięcią i LLM | M1.1/M1.3 | `PACK-01`…`PACK-08`, `UI-05` |
| FR-03 | Awatar Live2D: idle, blink, oddech, lipsync, emocje, ruchy, strefy dotyku | M1.1 | `L2D-01`…`L2D-09` |
| FR-04 | Awatar VRM 3D: idle, lipsync, ekspresje, ruchy, lookAt, strefy dotyku | M1.3 | `VRM-01`…`VRM-07` |
| FR-05 | Overlay: przezroczysty, always-on-top, click-through poza sylwetką, przeciąganie, dymek nad głową | M0/M1.1 | `OVL-01`…`OVL-10` |
| FR-06 | Rozmowa tekstem | M1.1 | `TURN-01`…`TURN-10` |
| FR-07 | Push-to-talk + lokalny ASR (PL/EN/JA, auto lub wymuszony język) | M1.2 | `ASR-01`…`ASR-07` |
| FR-08 | Odpowiedź: japoński głos (zero-shot z klipu) + dymek w języku EN/PL/JA z opcji | M1.1 | `TTS-01`…`TTS-11`, `TURN-03`, `TURN-06` |
| FR-09 | Mózg: OpenCode Go i Ollama, wybór modelu per postać, zmiana bez restartu, test połączenia, czytelne błędy | M1.1/M1.3 | `LLM-01`…`LLM-09` |
| FR-10 | Pamięć per companion: krótko-/długotrwała, fakty, epizody, stan relacji, otwarte wątki; podgląd/edycja/usuwanie | M1.2 | `MEM-01`…`MEM-12` |
| FR-11 | Reakcje na interakcje: poke, drag, pat, idle | M1.3 | `AUTO-01`, `AUTO-02` |
| FR-12 | Autonomia lokalna: aktywna aplikacja, czas, muzyka, bezczynność, powrót; cooldowny, DND, mute, budżet; podgląd ekranu tylko opt-in | M1.3 (ekran: M2) | `AUTO-03`…`AUTO-10` |
| FR-13 | Ustawienia globalne | M1.1 | `UI-03` |
| FR-14 | Ustawienia postaci | M1.1/M1.2/M1.3 | `UI-04` |
| FR-15 | Onboarding i obsługa błędów (brak klucza, brak Ollama, błąd TTS/LLM/mikrofonu) | M1.1/M1.2 | `UI-07`, `UI-08`, `TURN-09`, `ASR-05` |

### 3.2. Niefunkcjonalne

| ID | Wymaganie | Miara / sposób weryfikacji |
|---|---|---|
| NFR-01 | Latencja | Tekst → pierwszy dźwięk: p50 ≤ ~1,5 s (tryb API, krótka odpowiedź); koniec PTT → pierwszy dźwięk: p50 ≤ ~3 s. Mierzone w `data/logs/latency.jsonl` (`QA-05`) |
| NFR-02 | Lokalność danych | Audio, klipy głosu, pamięć, embeddingi nigdy nie opuszczają maszyny; do API tylko tekst; WS tylko `127.0.0.1` z tokenem |
| NFR-03 | Stabilność | Brak crashy przy zmianie postaci, restarcie, błędzie sieci, braku mikrofonu; graceful degradation (komunikat zamiast wyjątku) |
| NFR-04 | Modularność | Wymienne adaptery: `LLMProvider`, `TTSEngine`, `ASRWorker`, `Stage`. Dodanie nowego modelu/providera nie zmienia orkiestratora |
| NFR-05 | Sprzęt | Działa na RTX 5070 Ti 16 GB / 30 GB RAM; tryb API nie obciąża VRAM LLM-em; tryb lokalny ma strategię VRAM (§9.4) |
| NFR-06 | Bezpieczeństwo | Sekrety w `data/secrets.json` (0600) poza repo; brak logowania kluczy; walidacja wejść z UI |
| NFR-07 | Testowalność | Testy jednostkowe rdzenia, test integracyjny tury z mockami, spisana checklista E2E M1, logi z `turn_id` |
| NFR-08 | Utrzymywalność | Dokumentacja aktualizowana z kodem; decyzje w `DECISIONS.md`; ID zadań w commitach |

---

## 4. Architektura

### 4.1. Widok ogólny

```
┌─────────────────────────────────────────────┐
│ apps/desktop — Electron + TS + React        │
│  • Panel: postacie, ustawienia globalne     │
│    i per postać, onboarding, pamięć         │
│  • Overlay: awatar (Live2D/VRM) + dymek     │
│  • Tray, hotkey PTT, odtwarzanie audio      │
│    (WebAudio + analiza amplitudy)           │
└───────────────────┬─────────────────────────┘
                    │ WebSocket 127.0.0.1 + token
                    │ (JSON events; audio jako PCM/WAV)
┌───────────────────┴─────────────────────────┐
│ services/core — Python 3.12 (uv)            │
│  • Orchestrator (maszyna stanów tury)       │
│  • LLM: OpenCode Go / Ollama (streaming)    │
│  • Persona: pack loader + prompt builder    │
│  • Memory: SQLite per companion + FTS5      │
│    + lokalne embeddingi (fastembed, CPU)    │
│  • Autonomy: eventy X11/MPRIS → dyrektor    │
│  • Context: aktywna aplikacja, idle, czas   │
│  • ASR worker: faster-whisper (osobne env)  │
└───┬───────────────────────────────┬─────────┘
    │ HTTP 127.0.0.1                │ spawn/monitoring
┌───┴────────────────────┐   ┌──────┴────────────────────────────┐
│ services/tts-<engine>  │   │ Ollama (usługa zewnętrzna,        │
│ wybrany silnik zero-   │   │ /v1 OpenAI-compatible)            │
│ shot, ładowany lazy,   │   └───────────────────────────────────┘
│ zwalniany przy zmianie │   ┌───────────────────────────────────┐
│ postaci/silnika        │   │ OpenCode Inference API (chmura)   │
└────────────────────────┘   └───────────────────────────────────┘
```

### 4.2. Procesy i cykl życia

| Proces | Uruchamiany przez | Uwagi |
|---|---|---|
| Electron (main + renderery) | użytkownik (skrót/autostart) | Panel i overlay to osobne okna tego samego procesu |
| Core (FastAPI + WS) | Electron jako child process | Port losowy na `127.0.0.1`, token w `data/runtime.json` (0600); w dev można uruchomić ręcznie (`uv run charmyd`) |
| Worker TTS (wybrany silnik) | Core, lazy przy pierwszej syntezie | Osobne env `uv` per silnik; `GET /health`, `POST /synthesize`; idle-unload po X min lub przy zmianie głosu/postaci |
| Worker ASR | Core, lazy przy pierwszym PTT | `faster-whisper large-v3-turbo`, int8; GPU albo CPU wg profilu |
| Ollama | system (już zainstalowana) | `http://127.0.0.1:11434` |
| OpenCode Go | usługa w chmurze | `https://opencode.ai/inference/go/...` + klucz |

Zamknięcie: Electron wysyła `shutdown` → Core zamyka workery i DB → proces kończy się w ≤ 5 s. Crash Core: Electron pokazuje błąd w panelu i restartuje z backoffem (max 3 próby).

### 4.3. Protokół WebSocket (v1)

Wiadomości JSON `{ "type": "...", "id": "...", "payload": {...} }`. Klient (Electron) → Core:

| `type` | Payload | Opis |
|---|---|---|
| `hello` | `{token, clientVersion}` | Autoryzacja połączenia |
| `user.text` | `{companionId, text}` | Wiadomość tekstowa |
| `ptt.start` / `ptt.stop` | `{companionId}` | Start/stop nagrywania |
| `companion.activate` | `{companionId}` | Przełączenie aktywnej postaci |
| `settings.update` | `{scope: "global"\|"companion", companionId?, patch}` | Zmiana ustawień |
| `interaction` | `{companionId, kind: "poke"\|"pat"\|"drag_start"\|"drag_end", zone?}` | Zdarzenia z overlayu |
| `stage.ready` | `{companionId, renderer, model}` | Scena gotowa |
| `playback` | `{companionId, lineId, event: "start"\|"end"}` | Synchronizacja dymka z odtwarzaniem |
| `tts.test` | `{companionId, text?}` | Test głosu z panelu |
| `llm.test` | `{profile, model}` | Test połączenia z providerem |
| `memory.query` / `memory.delete` / `memory.edit` | `{companionId, ...}` | Zarządzanie pamięcią z panelu |

Core → Electron:

| `type` | Payload | Opis |
|---|---|---|
| `state` | `{companionId, state: "idle"\|"listening"\|"transcribing"\|"thinking"\|"speaking"}` | Stan dla overlayu/UI |
| `utterance.start` | `{turnId, companionId, lines: [{lineId, ja, gloss, emotion, intensity, motion}]}` | Nagłówek odpowiedzi (linie mogą dochodzić strumieniowo jako `utterance.line`) |
| `utterance.line` | `{turnId, lineId, ja, gloss, emotion, intensity, motion}` | Pojedyncza linia gotowa do TTS/dymka |
| `audio.line` | `{turnId, lineId, format: "pcm16", sampleRate, dataBase64}` | Audio linii (lub chunk) |
| `utterance.end` | `{turnId}` | Koniec odpowiedzi |
| `expression` / `motion` | `{companionId, name, intensity?, durationMs?}` | Polecenia dla sceny (poza odpowiedzią, np. reakcje, autonomia) |
| `memory.updated` | `{companionId}` | Odświeżenie widoku pamięci w panelu |
| `error` | `{code, message, userHint?, turnId?}` | Błąd z czytelnym opisem |

Kolejność zdarzeń jest testowana w `QA-02`. Audio jest przesyłane jako PCM16 (mono, 24 kHz lub natywna dla silnika) i odtwarzane w rendererze.

### 4.4. Cykl tury (happy path)

```
Wejście (tekst lub PTT→ASR)
  → [1] Core: zbuduj prompt (silnik + persona + przykłady + stan + pamięć + kontekst + historia)
  → [2] LLM stream → parser linii JSON: linia 1 gotowa
  → [3] równolegle:
        a) linia 1 → TTS worker → audio → overlay: odtwarzanie + lipsync + emocja/ruch + dymek (gloss)
        b) LLM generuje linię 2; TTS syntezuje linię 2, gdy linia 1 się odtwarza (prefetch)
  → [4] po zakończeniu odtwarzania: utterance.end, stan → idle, dymek znika po ~1,5 s
  → [5] asynchronicznie: zapis tury → ekstrakcja pamięci (pomocniczy LLM) → update stanu relacji
```

Zasady:
- **Linia = jednostka strumieniowania.** Krótkie odpowiedzi (1–3 linie) dają niską latencję bez skomplikowanego chunkowania audio w środku zdania.
- **Anulowanie:** nowe wejście w stanie `thinking`/`speaking` przerywa bieżącą turę (stop audio, wyczyszczenie kolejki, nowy `turnId`). Dla PTT przerwanie następuje po puszczeniu hotkeya.
- **Błędy:** błąd LLM → `error` + powrót do `idle`; błąd TTS pojedynczej linii → dymek nadal się pokazuje, ale bez audio (z logiem); brak sieci → fallback do drugiego profilu, jeśli skonfigurowany (`LLM-06`).

---

## 5. Format odpowiedzi LLM („protokół linii”)

Model dostaje instrukcję zwracania **wyłącznie** linii JSON (JSON Lines), po jednej na wypowiedź, bez markdown i komentarzy:

```json
{"ja":"はあ？別にアンタのことなんて心配してないし。","gloss":"Huh? It's not like I was worried about you.","emotion":"teasing","intensity":0.7,"motion":"turn_away"}
{"ja":"……風邪、引いてない？","gloss":"...You haven't caught a cold, have you?","emotion":"soft","intensity":0.4,"motion":"look_away"}
```

| Pole | Typ | Opis |
|---|---|---|
| `ja` | string | Kwestia po japońsku, naturalna, **TTS-friendly** (bez nietypowych zapisów, emoji, gwiazdek, didaskaliów) |
| `gloss` | string | To, co pokazuje dymek, w języku z opcji (`en`/`pl`; przy `ja` dymek pokazuje `ja`) |
| `emotion` | enum | `neutral`, `happy`, `teasing`, `soft`, `annoyed`, `angry`, `sad`, `surprised`, `shy`, `thinking`, `pout` |
| `intensity` | 0.0–1.0 | Siła emocji (wpływa na wyrażenie, ruch i wybór klipu referencyjnego głosu) |
| `motion` | string? | Opcjonalny ruch z mapowania awatara (np. `turn_away`, `nod`, `laugh`, `greet`); nieznany = ignorowany |

Zasady:
- **Język wejścia:** PL/EN/JA (auto-detekcja ASR albo tekst). Odpowiedź zawsze po japońsku. `gloss` w języku dymka z ustawień (globalne lub per postać).
- **Długość:** zwykle 1–2 linie, maksymalnie 3; każda linia krótka (docelowo ≤ ~20 mor). Bez monologów, bez list, bez pytań w każdej linii.
- **Bez didaskaliów** w `ja` (żadnych „*uśmiecha się*”). Emocja i ruch są w osobnych polach.
- **Niezawodność:** preferujemy natywne tryby JSON/structured output, jeśli provider je wspiera; parser strumieniowy przyjmuje linie JSON, ignoruje płotki markdown, naprawia typowe usterki (przecinki, cudzysłowy), a przy całkowitej porażce traktuje tekst jako pojedynczą linię (heurystyka: `ja` = tekst zmieszany z kana/kanji, `gloss` = tekst, `emotion` = `neutral`). Maks. 2 próby ponowienia.
- **Pamięć i stan** nie są częścią wypowiedzi — aktualizuje je osobny krok po turze (§7).

---

## 6. Companion pack

### 6.1. Struktura

```
packs/companions/<id>/          # część repo, paczka może być współdzielona (bez prywatnych głosów)
  pack.yaml                     # metadane, relacja, bindingi
  persona.md                    # character bible: tożsamość, wartości, styl mówienia, granice
  examples.jsonl                # przykłady dobrych/złych odpowiedzi (few-shot + antyprzykłady)
  avatar.yaml                   # mapping emocji/ruchów/stref dotyku dla modelu
  events.yaml                   # kwestie i animacje reakcji (poke, drag, pat, idle)
  thumbnail.png                 # opcjonalna miniatura karty (fallback: generowana)

data/                           # lokalne, poza repo
  settings.json                 # ustawienia globalne
  secrets.json                  # klucze API (0600)
  runtime.json                  # port + token core (0600)
  companions/<id>/
    settings.json               # nadpisania ustawień postaci (język dymka, LLM, głos, autonomia)
    overlay.json                # pozycja/skala overlayu
    memory.db                   # pamięć (osobna baza)
    state.json                  # stan relacji/nastroju (lub w memory.db)
  voices/<voice-id>/
    profile.yaml                # silnik, klipy referencyjne, transkrypty, mapowanie emocji → ref
    refs/*.wav
  avatars/<id>/...              # pobrane modele (sample Live2D/VRM, później własne)
  models/                       # cache modeli TTS/ASR/embeddingów
  logs/
```

### 6.2. Przykład `pack.yaml`

```yaml
schema: 1
id: kana
name: "Arima Kana"
tagline: "Cięty język, duma aktorskiej roboty i troska ukryta pod kolczastą skorupą."
adult: false                      # czy postać jest dorosła (warunek trybu romance)
relationship:
  mode: friend                    # friend | mentor | romance
  canon: arima-kana               # arima-kana | original
  boundaries: [no-romance, no-sexual-content]
persona:
  file: persona.md
  examples: examples.jsonl
avatar:
  type: live2d                    # live2d | vrm
  model: haru                     # live2d: haru ; vrm: vrm-sample
  scale: 1.0
voice:
  profile: kana
  engine: qwen3-tts
  placeholder_voice: ono_anna     # wbudowany głos japoński Qwen3-TTS CustomVoice
  ref_audio: null                 # ścieżka do klipu (klon zero-shot) lub null
  ref_text: null
llm:
  provider: opencode-go          # ollama | opencode-go (domyślnie opencode-go; nadpisywalny w ustawieniach)
  model: deepseek-v4.1-flash     # domyślny model OpenCode Go; Ollama to opcjonalny fallback/opcja
bubble:
  language: en                    # en | pl | ja (globalny default + override)
autonomy:
  level: gentle                   # off | gentle | active
  triggers: [startup, return, idle, late_night, active_app]
  apps: []
greeting:
  ja: "……何よ、やっと来たの？"
  gloss: "...What? Finally decided to show up?"
  emotion: teasing
  intensity: 0.5
  motion: greet
```

Walidacja (`PACK-01`): unikalne ID, istniejące pliki, dozwolone wartości enum, `relationship.mode: romance` wymaga `adult: true` i `canon: original`, poprawny typ awatara i mapowanie. Błędy pokazywane w panelu z nazwą pola.

### 6.3. Scalanie ustawień

Priorytet (od najsłabszego): wartości domyślne w kodzie → `packs/companions/<id>/pack.yaml` → `data/settings.json` (globalne, np. domyślny język dymka) → `data/companions/<id>/settings.json` (per postać). Wynik jest cache'owany w Core i unieważniany przy `settings.update`.

### 6.4. Stan faktyczny formatu (Sesja 1, 2026-12-28)

Powyższy przykład odpowiada temu, co faktycznie czytają paczki `kana` i `shiori`. Różnice względem wcześniejszego planu (ADR-019):
- **Brak `avatar.yaml` i `profile.yaml`** — mapowania emocji→parametrów Live2D / ekspresji VRM oraz wybór głosu (placeholder vs klon) są w kodzie stage'a i w polach `voice` paczki. `avatar.model` przyjmuje wartości `haru` (Live2D) lub `vrm-sample` (VRM); pliki sample leżą w `apps/desktop/public/avatars/`.
- **Brak `thumbnail.png`** — karty postaci używają stylowego monogramu; obsługa miniatur odłożona (`PACK-06`).
- **`greeting`** zawiera pełną linię (ja, gloss, emotion, intensity, motion) i jest wysyłana jako turn `greet-<n>` po pierwszym `stage.ready` danej postaci.
- **`events.yaml`** zawiera reakcje dla kluczy `poke_head`, `poke_cheek`, `poke_body`, `pat`, `drag_start`, `drag_end` (min. 3 warianty, cooldowny); core losuje bez natychmiastowych powtórzeń.
- **`examples.jsonl`**: `{"user": "...", "lines": [{ja, gloss, emotion, intensity, motion?}]}` — 14 przykładów na postać.
- Zmiana języka dymka w panelu nadpisuje `bubble.language` w ustawieniach postaci; język globalny jest wartością domyślną. W E2E zweryfikowano odpowiedzi z glossem EN; tryby PL/JA są obsługiwane w prompcie i UI (testy core), brak osobnego przebiegu na żywo.

---

## 7. Persona i naturalność

### 7.1. Warstwy promptu (`LLM-08`)

1. **Silnik (stały):** format JSON Lines, polityka języków (rozumiesz PL/EN/JA, mówisz po japońsku, gloss w języku X), długość odpowiedzi, zakaz trybu asystenta, zasady granic.
2. **Persona:** `persona.md` — tożsamość, wartości, duma, lęki, styl mówienia (rejestr, zaimki, końcówki zdań, sposób zwracania się do użytkownika), co lubi/ czego nie znosi, relacja z użytkownikiem, granice.
3. **Przykłady:** `examples.jsonl` — 10–20 krótkich dialogów i antyprzykładów (OOC, asystent, terapeuta, karykatura, recytowanie pamięci).
4. **Stan:** nastrój, energia, sympatia/zaufanie, tryb relacji, bieżąca „aktywność” postaci (np. przygotowania do roli).
5. **Pamięć:** wybrane fakty, epizody, otwarte wątki (top-k z retrievalu).
6. **Kontekst:** czas, aktywna aplikacja (jeśli autonomia włączona), sesja.
7. **Historia:** ostatnie tury (skrót + verbatim w limicie budżetu).

Budżet tokenów pilnowany w kodzie (limit na sekcję, przycinanie historii i pamięci). Jeśli provider wspiera cache prefiksu, sekcje 1–3 są niezmienne i idą na początku.

### 7.2. Kana — kierunek charakteru (paczka prywatna, nie-romantyczna)

- Cięta, sarkastyczna, prowokująca; ukrywa troskę za złośliwością; nie znosi litości ani bycia lekceważoną.
- Duma aktorska i ogromna pracowitość; profesjonalizm, ambicja, rywalizacja; potrafi mówić o rzemiośle z pasją.
- Lęk przed byciem zapomnianą/odrzuconą; wrażliwość widoczna dopiero przy dłuższej rozmowie, nie na zawołanie.
- Mówi krótko, żywo, bezpośrednio; czasem protekcjonalnie, ale nie wulgarnie; nie jest „słodką tsundere” ani chodzącym memem.
- Nie jest asystentką: nie pyta „w czym mogę pomóc”, nie prawi morałów, nie zgadza się na wszystko, potrafi odmówić i mieć własne zdanie.
- W relacji przyjacielskiej/mentorskiej: trenuje użytkownika, krytykuje bez okrucieństwa, chwali rzadko i konkretnie.

Pełna character bible i przykłady powstają w M2 (`M2-01`, `M2-02`); w M1.1 jest działający szkic.

### 7.3. Zasady „naturalności” (w promptach i testach)

- Odpowiadaj krótko (1–3 linie); nie kończ każdej wypowiedzi pytaniem.
- Reaguj na konkret z wypowiedzi użytkownika, nie na szablon.
- Miej opinie i granice; odmawiaj, gdy postać by odmówiła.
- Nie recytuj pamięci: nawiązuj naturalnie, nie wypisuj faktów.
- Nie powtarzaj swoich typowych powiedzonek w kolejnych turach (lista ostatnio użytych fraz w stanie).
- Zmieniaj zaczęcia zdań; unikaj „As an AI”, „Jak mogę pomóc”, „Rozumiem, że…”.

### 7.4. Ewaluacja (M2)

- 50 scenariuszy (PL/EN/JA): przywitanie, small talk, docinek, krytyka, komplement, prośba o pomoc, wspomnienie z pamięci, powrót po przerwie, odmowa, temat aktorski, próba zmiany języka dymka.
- Metryki (skala 1–5 + licznik): zgodność z personą, asystent-speak (0/1), powtarzalność fraz, długość, trafność kontekstu, użycie pamięci bez recytowania, naturalność japońskiego (ocena native/QA językowe).
- Raport w `data/evals/<data>.md`; wyniki i wybrany model w `DECISIONS.md`.

---

## 8. Pamięć

### 8.1. Warstwy

| Warstwa | Co trzyma | Czas życia | Gdzie |
|---|---|---|---|
| Krótkotrwała | Ostatnie N tur + streszczenie bieżącej sesji + stan „o czym mówimy” | Sesja (i ostatnie tury po restarcie) | SQLite + prompt |
| Epizodyczna | Co się wydarzyło: streszczenie, data, ładunek emocjonalny, ważność, embedding | Długotrwale | SQLite |
| Semantyczna (fakty) | Co jest prawdą teraz: podmiot–relacja–wartość, daty ważności, pewność, źródło | Długotrwale, z nadpisywaniem | SQLite |
| Relacja i nastrój | affinity, trust, annoyance, energy, valence; ostatnio widziany czas | Długotrwale | SQLite (`state`) |
| Otwarte wątki | Rzeczy do podjęcia później („zapytaj o egzamin”) z terminem | Do zamknięcia | SQLite |
| Proceduralna (później) | Preferencje stylu rozmowy (np. „nie lubi, gdy mówię do niej po japońsku”) | Długotrwale | fakt `predicate=preference` |

### 8.2. Schemat SQLite (szkic, `MEM-02`)

```sql
CREATE TABLE sessions (
  id TEXT PRIMARY KEY, started_at TEXT NOT NULL, ended_at TEXT,
  summary TEXT, embedding BLOB
);
CREATE TABLE turns (
  id INTEGER PRIMARY KEY, session_id TEXT NOT NULL, ts TEXT NOT NULL,
  role TEXT NOT NULL,                 -- user | assistant
  user_text TEXT, lang TEXT,          -- wykryty język wejścia
  ja TEXT, gloss TEXT, emotion TEXT, motion TEXT,
  audio_ref TEXT                      -- opcjonalna ścieżka do cache audio (poza DB)
);
CREATE TABLE facts (
  id INTEGER PRIMARY KEY, subject TEXT NOT NULL, predicate TEXT NOT NULL,
  value TEXT NOT NULL, valid_from TEXT NOT NULL, valid_to TEXT,
  confidence REAL NOT NULL DEFAULT 0.8, importance REAL NOT NULL DEFAULT 0.5,
  source_turn INTEGER REFERENCES turns(id), created_at TEXT NOT NULL
);
CREATE TABLE episodes (
  id INTEGER PRIMARY KEY, ts TEXT NOT NULL, summary TEXT NOT NULL,
  valence REAL, importance REAL NOT NULL DEFAULT 0.5,
  embedding BLOB, source_turns TEXT
);
CREATE TABLE open_loops (
  id INTEGER PRIMARY KEY, created_at TEXT NOT NULL, due_at TEXT,
  text TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'open',  -- open | done | dropped
  source_turn INTEGER
);
CREATE TABLE state (key TEXT PRIMARY KEY, value TEXT NOT NULL, updated_at TEXT);
CREATE VIRTUAL TABLE facts_fts USING fts5(subject, predicate, value, content='facts', content_rowid='id');
CREATE VIRTUAL TABLE episodes_fts USING fts5(summary, content='episodes', content_rowid='id');
```

`data/companions/<id>/memory.db` — jedna baza na companion. Migracje schematu przez `PRAGMA user_version`.

### 8.3. Zapis (write path)

Po zakończeniu tury (asynchronicznie, poza ścieżką odpowiedzi):
1. Zapis `turns` (user + assistant, z `emotion`).
2. Pomocniczy LLM z krótkim kontekstem (ostatnia tura + stan) zwraca JSON:
   ```json
   {"facts":[{"subject":"user","predicate":"name","value":"Łukasz","importance":0.9}],
    "episodes":[{"summary":"Użytkownik zdał egzamin z animacji; był zmęczony.","valence":0.4,"importance":0.6}],
    "state_delta":{"affinity":0.02,"energy":-0.1},
    "open_loops":[{"text":"Zapytać, jak poszła rozmowa kwalifikacyjna","due_at":"2026-12-30"}]}
   ```
3. Walidacja (Pydantic), deduplikacja (identyczny fakt → tylko podbicie `confidence`; sprzeczny fakt → zamknięcie starego `valid_to` i nowy wpis), embedding epizodów (`fastembed`, CPU), zapis.
4. Zamknięcie wątków, gdy LLM oznaczy jako `done` lub po terminie + X dni.

### 8.4. Odczyt (retrieval)

- Zapytanie: ostatnia wypowiedź użytkownika + streszczenie sesji + „o czym mówimy”.
- Kandydaci: FTS5 (BM25) ∪ top-k cosine po embeddingach (numpy, bez zewnętrznej bazy) — fakty i epizody.
- Wynik: `score = 0.5*norm(similarity) + 0.2*recency + 0.2*importance + 0.1*confidence`; remisowane przez filtr duplikatów; limit tokenów (np. ≤ 800 tokenów).
- Otwarte wątki: dołączane, gdy są zaległe lub pasują do bieżącego tematu, oraz podpowiadane dyrektorowi autonomii.
- Zawsze dołączany jest krótki „profil użytkownika” (top fakty o `subject=user` o najwyższej ważności).

### 8.5. Konsolidacja

- Wywoływana: na koniec sesji (bezczynność > 10 min / zamknięcie aplikacji) i przy starcie.
- Streszczenie sesji → `sessions.summary` + embedding; scalanie duplikatów faktów; wygaszanie (importance *= 0.95 co tydzień dla nieużywanych); otwarte wątki → status.
- Dziennik konsolidacji w logach (bez treści wrażliwych w logach błędów).

### 8.6. Zasady użycia w promptach (`MEM-09`)

- Pamięć to wskazówki, nie skrypt: „Wiesz, że…, użyj tego tylko, jeśli pasuje do rozmowy. Nie wypisuj faktów.”
- Zakaz wymyślania wspomnień: jeśli czegoś nie ma w pamięci, nie udawaj, że pamiętasz.
- Informacje sprzeczne: ufaj nowszym (`valid_from`).
- Użytkownik może edytować i usuwać wpisy; usunięcie jest natychmiastowe i respektowane przy kolejnym retrievalu.

### 8.7. UI pamięci (`MEM-10`)

W ustawieniach postaci zakładka „Pamięć”: lista faktów (tabela: podmiot, relacja, wartość, ważność, źródło/data), epizody (karty z podsumowaniem i ładunkiem), otwarte wątki, stan relacji z suwakami read-only + „Reset relacji”; wyszukiwanie, edycja, usuwanie, „Eksportuj JSON”, „Wyczyść wszystko” (z potwierdzeniem). Ikona „co pamięta” w overlayu otwiera panel na tej zakładce.

### 8.8. Testy (`MEM-11`)

- „Mam na imię…, lubię…” → restart aplikacji → pytanie → poprawna odpowiedź.
- Dwie postacie: fakt zapisany u Kany nie występuje w promptach drugiej postaci (test automatyczny — mock LLM zapisuje prompt).
- Sprzeczność: „Lubię herbatę” → „Nie lubię herbaty” → retrieval zwraca nowszy fakt.
- Usunięcie faktu → znika z promptu.

---

## 9. Głos (TTS, zero-shot)

### 9.1. Zasady

- Zawsze japoński, niezależnie od języka wejścia i dymka.
- Klonowanie wyłącznie zero-shot z klipu referencyjnego (bez treningu).
- Domyślny wybór silnika **po bake-offie** (`TTS-07`/`TTS-08`); faworyt: **Qwen3-TTS-12Hz** (Apache 2.0, ~3 s klonu + transkrypt, japoński), rywale: **VoxCPM2** (styl + jakość, 48 kHz), **Fun-CosyVoice3-0.5B-2512** (lekki, streaming). Szczegóły i źródła w [`RESEARCH.md`](RESEARCH.md).
- **Stan tymczasowy (ADR-014):** zaimplementowany i domyślnie używany jest worker Qwen3-TTS 12Hz 0.6B (`CustomVoice` „Ono_Anna” dla placeholdera + `Base` dla klonu; 1.7B przez `CHARMY_TTS_MODEL=1.7B`). Pomiary: RTF ~0,75, pierwszy dźwięk w E2E ~4,2–4,7 s. VoxCPM2 i CosyVoice3 są na razie hookami w `bakeoff.py`.
- Profil głosu (`data/voices/<id>/profile.yaml`): silnik + klipy referencyjne z transkryptami + opcjonalne mapowanie emocji na klip (neutral/teasing/angry/soft). Wszystkie refy to zero-shot — nadal bez treningu.

### 9.2. Klip referencyjny

- Idealnie: 8–15 s czystej mowy jednej osoby, bez muzyki i chóru, ucięte na końcu zdania; transkrypt japoński (dokładny, bo poprawia podobieństwo).
- Źródło z anime: narzędzie `tools/voice/prep_ref.py` — separacja wokalu (UVR5/MVSEP) → normalizacja głośności → odszumienie; wybór możliwie czystego fragmentu (wywiad, radio, character message bywa lepszy niż krzyk w scenie).
- Do pierwszej sesji: placeholder — wbudowany żeński głos japoński Qwen3-TTS CustomVoice („Ono_Anna”) albo przykładowy klip z karty modelu.
- Wiele wariantów emocji (opcjonalnie): `teasing`, `angry`, `soft` — wybierane tagiem `emotion` z odpowiedzi LLM.

### 9.3. TTS worker

- Osobny proces/projekt `uv` na silnik (`services/tts-qwen`, `services/tts-voxcpm`, …), bo silniki mają różne wersje Pythona i zależności.
- API lokalne (tylko `127.0.0.1`): `GET /health`, `POST /synthesize {text, language:"ja", voiceId, refId?, style?}` → audio (WAV/PCM16) + nagłówki z czasami; opcjonalnie `POST /warmup`, `POST /unload`.
- Cache promptu klonu (embedding referencji) po stronie silnika, żeby nie przeliczać go co linię.
- Cykl życia: start lazy przy pierwszej syntezie; idle-unload po 10 min; przy zmianie postaci na inną, która używa innego silnika — unload poprzedniego (zwolnienie VRAM).
- Pierwsza linia ma priorytet: synteza linii 1 i 2 może być zlecona równolegle (jeśli silnik pozwala), ale audio linii 2 nie startuje przed końcem linii 1.

### 9.4. Budżet VRAM (RTX 5070 Ti 16 GB)

| Tryb | LLM | TTS | ASR | Renderer + reszta | Wniosek |
|---|---|---|---|---|---|
| API (OpenCode Go) | 0 GB (chmura) | Qwen3-TTS 1.7B ~6 GB lub VoxCPM2 ~8 GB | CPU (int8) lub ~1,5 GB GPU | ~1 GB | Komfortowo |
| Lokalny z małym modelem | `gemma-4-abliterated:e4b` ~7–9 GB lub 8–14B Q4 | Qwen3-TTS 0.6B ~3 GB | CPU | ~1 GB | Możliwe |
| Lokalny z 27B | `qwen3.8:27b` 17 GB → częściowy offload CPU | — | — | — | Nie łączyć z TTS na GPU; używać jako świadomy wybór (wolniejsze) lub rozładowywać TTS/LLM naprzemiennie |

Strategia: profile „local-fast” (e4b/8B + TTS 0.6B + ASR CPU) i „api” (dowolny model Go + TTS 1.7B + ASR CPU/GPU). Wybór modelu per postać; przy lokalnym 27B użytkownik dostaje ostrzeżenie w panelu.

### 9.5. Prywatność i prawo

- Klipy, profili głosu i wygenerowane próbki nie opuszczają dysku; katalog `data/voices/` jest w `.gitignore`; brak endpointu eksportu głosu w paczce.
- Klon prawdziwej seiyuu: tylko do użytku prywatnego; nie publikować, nie streamować, nie udostępniać.
- Licencje silników (Qwen3-TTS, VoxCPM2, CosyVoice3: Apache 2.0) są sprawdzone w `RESEARCH.md`; sam klon podlega prawom do głosu/wizerunku osoby.

---

## 10. Mózg (LLM)

### 10.1. Providerzy

| Profil | Endpoint | Uwierzytelnianie | Uwagi |
|---|---|---|---|
| `opencode-go` | `https://opencode.ai/inference/go/...` (ścieżki wg dokumentacji Go; OpenAI-compatible dla modeli z rodziny OpenAI) | `Authorization: Bearer <personal API key>` | **Domyślny profil i domyślny mózg postaci** (`deepseek-v4.1-flash`); wymagany nagłówek `x-opencode-session` (stabilny identyfikator rozmowy/postaci); własny User-Agent. Subskrypcja Go $10/mc; **Go jest zaprojektowane pod agentów kodujących** — monitoring/limity mogą być nieprzychylne dla companiona; fallback: Ollama lub Console pay-as-you-go |
| `ollama` | `http://127.0.0.1:11434/v1` (OpenAI-compatible) + `/api/tags` | brak | Opcjonalny tryb lokalny / awaryjny fallback (nie jest już domyślnym providerem paczek). Modele lokalne użytkownika: `qwen3.8:27b` (17 GB), `huihui_ai/gemma-4-abliterated:26b` (17 GB), `gemma-4-abliterated:e4b` (9,6 GB), `mistral` (4,4 GB) |
| (M3/opcjonalnie) `openai-compatible` | dowolny URL | klucz | OpenRouter, LM Studio, vLLM itp. |

- Klucz API wpisywany w panelu (globalne ustawienia → Konta/API), zapis w `data/secrets.json` (0600) lub keyring; nigdy w logach.
- Lista modeli: Go — z endpointu listy modeli; Ollama — `/api/tags`; wybór z listy lub wpis ręczny.
- Test połączenia (`llm.test`) pokazuje status, model i pierwszy token; błędy 401/402/403/429/5xx mapowane na czytelne komunikaty.

### 10.2. Wybór i przełączanie

- Domyślny provider/model w `pack.yaml` (`llm.provider`, `llm.model`): **`opencode-go` / `deepseek-v4.1-flash`** (ADR-024); nadpisywany w `data/companions/<id>/settings.json`. Ollama jest opcjonalnym providerem/fallbackiem.
- Zmiana w panelu obowiązuje od następnej tury — bez restartu (nowy klient/provider cache'owany per profil).
- Fallback opcjonalny: lista profili zapasowych; jeśli pierwszy zawiedzie przed pierwszym tokenem, próbujemy następnego i informujemy w dymku/panelu.
- Parametry per postać: temperatura (domyślnie ~0.9), maks. linii (3), maks. tokenów odpowiedzi, timeout.

### 10.3. Wywołania pomocnicze

- **Memory extractor** — po turze, tani model (ten sam provider, mniejszy model lub lokalny e4b), temperatura 0, limit ~400 tokenów, JSON.
- **Autonomy director** — przy zdarzeniu, limit ~150 tokenów, decyzja `{"speak": false}` albo linia w formacie odpowiedzi; domyślna cisza.
- Oba wywołania mają własny timeout i nie blokują ścieżki odpowiedzi.

---

## 11. Awatar (scena)

### 11.1. Interfejs `Stage` (TypeScript, `L2D-01`)

```ts
interface Stage {
  load(modelRef: ModelRef, mapping: AvatarMapping): Promise<void>;
  unload(): Promise<void>;
  setExpression(name: Emotion, intensity: number): void;
  playMotion(name: string, opts?: { loop?: boolean }): void;
  setMouth(vowels: VowelTrack | null): void;      // a/i/u/e/o + czasy, lub null
  setAmplitude(level: number): void;              // 0..1 z WebAudio (fallback dla lipsync)
  lookAt(target: { x: number; y: number } | null): void; // null = idle
  hitTest(x: number, y: number): HitZone | null;  // head | cheek | body | null
  setState(state: "idle" | "listening" | "thinking" | "speaking"): void;
  on(event: "hit", cb: (zone: HitZone) => void): void;
}
```

Backendy: `Live2DStage` (M1.1) i `VrmStage` (M1.3). Wybór na podstawie `pack.avatar.type`.

### 11.2. Emocje i ruchy

- Zbiór emocji (enum w §5) mapowany w `mapping.yaml` na wyrażenia/parametry (Live2D) lub blend shape'y (VRM). Domyślne mapowanie awaryjne: `neutral` dla nieznanych.
- Ruchy standardowe (jeśli model je ma): `greet`, `nod`, `shake`, `laugh`, `tease`, `turn_away`, `pout`, `think`. Nieznany ruch = ignorowany (log debug).
- Przejścia: cross-fade wyrażeń 150–300 ms; ruch odtwarzany od początku, po zakończeniu powrót do idle; `intensity` skaluje parametr (np. siłę uśmiechu/złości).

### 11.3. Live2D (`L2D-02`…`L2D-09`)

- `pixi-live2d-display` + Cubism Core (wersja zgodna z modelem; Cubism 4/5), renderer PIXI z przezroczystym tłem, `preserveDrawingBuffer: false`, DPI-aware.
- Start: sample Live2D (np. Hiyori/Mao z materiałów Live2D — licencja Free Material na użytek prywatny; sprawdzić warunki).
- Idle: oddech (sinus na parametry ciała), mruganie (losowe interwały 2–6 s, podwójne mrugnięcie czasem), delikatne kołysanie głowy.
- Lipsync: tryb `vowels` — tekst japoński → odczyt kana (np. `pykakasi`/`fugashi` w core lub w rendererze) → ciąg samogłosek; równomierne/ważone czasem mor; wymuszane przez parametry ust modelu; dodatkowo amplituda z `AnalyserNode` skaluje otwarcie. Tryb `amplitude` = tylko amplituda. Domyślnie `vowels`, przełącznik w ustawieniach.
- Strefy dotyku: hit-test po bounding boxach z `mapping.yaml` (prostokąty w układzie modelu) lub po alfa; strefy: `head`, `cheek`, `body`.

### 11.4. VRM (`VRM-01`…`VRM-07`)

- `three.js` + `@pixiv/three-vrm` (VRM 0.x i 1.0), renderer z `alpha: true`, kamera perspektywiczna, światło kierunkowe + ambient, cienie wyłączone (przezroczyste tło).
- Start: sample VRM (np. z VRoid) + docelowo własna postać z VRoid Studio.
- Idle: proceduralne kołysanie głowy/tułowia, oddech (skala klatki piersiowej), mruganie, spring bones; `lookAt` za kursorem (VRM lookAt target).
- Viseme: blend shape'y `aa`, `ih`, `ou`, `ee`, `oh`; ekspresje: `happy`, `angry`, `sad`, `relaxed`, `surprised` mapowane w `mapping.yaml`.
- Ruchy: klipy VRMA (np. darmowe biblioteki VRM Animation / wygenerowane proceduralnie) mapowane na `greet`, `nod`, `turn_away` itd.; brak klipu → animacja proceduralna (obrót głowy, skłon).
- Strefy dotyku: raycast na siatkę / bounding boxy (głowa, ciało).

### 11.5. Overlay i dymek

- Okno: `transparent: true`, `frame: false`, `alwaysOnTop: true` (poziom „floating”/screen-saver), `skipTaskbar: true`, `hasShadow: false`, `focusable: false`, `resizable: false`, `visibleOnAllWorkspaces: true`.
- Click-through: domyślnie okno ignoruje mysz (`setIgnoreMouseEvents(true, { forward: true })`); renderer śledzi ruch kursora i gdy jest nad sylwetką/dymkiem/aktywnym elementem, wysyła do main `setIgnoreMouseEvents(false)`, a po wyjściu wraca do `true`. Uwaga na „sticky” fokus i pełny ekran.
- Przeciąganie: przytrzymanie na sylwetce → okno podąża za kursorem (IPC do main); pozycja zapisywana per postać; klamrowanie do obszaru roboczego monitora.
- Dymek: element DOM w tym samym oknie (nad modelem): zaokrąglony, z ogonkiem, ciemny półprzezroczysty z jasnym tekstem (czytelny na dowolnym tle), max-width ~360 px, zawijanie, automatyczne pozycjonowanie nad głową (strefa modelu znana ze Stage), animacja pojawiania/zanikania, typewriter zsynchronizowany z audio; „thinking” = mały wskaźnik (trzy kropki) w dymku.
- Wielkość okna overlayu: obejmuje model + zapas na dymek u góry; przezroczyste obszary klikają „przez” siebie.

---

## 12. Autonomia

### 12.1. Źródła zdarzeń

| Zdarzenie | Źródło (X11/MPRIS) | Domyślnie | Cooldown |
|---|---|---|---|
| `startup` | start aplikacji / aktywacja postaci | on | raz na start |
| `return` | powrót po nieobecności (idle > 30 min) | on | 45 min |
| `idle` | brak wejścia użytkownika > 15 min | on | 20–40 min |
| `late_night` | godzina > 00:30 | on | raz na noc |
| `active_app` | zmiana aktywnej aplikacji (tytuł/klasa okna) na listę wybranych | on | 15 min per aplikacja |
| `music` | MPRIS (`playerctl`): zmiana utworu/artysty | off (do włączenia) | 10 min |
| `poke`/`pat`/`drag` | overlay (interakcje) | on | 30–90 s per strefa |
| `open_loop` | zaległy otwarty wątek z pamięci | on | 1 raz dziennie |
| `screen` (M2) | zrzut ekranu na żądanie → model wizyjny | **off** (opt-in) | 10 min |

- Zbieranie kontekstu: `xdotool getactivewindow getwindowname` / `xprop`, `xprintidle`/XScreenSaver, `playerctl metadata`, zegar. Brak dostępu → funkcja degraduje się (wyłączony trigger + ostrzeżenie w panelu).
- Tytuły okien nie są logowane w pełnej treści (prywatność) — tylko klasa aplikacji; lista dozwolonych aplikacji konfigurowalna per postać.

### 12.2. Silnik decyzji

```
tick (30–60 s) lub zdarzenie
  → filtr reguł: master on? DND? poziom? trigger włączony? cooldown? budżet dzienny? aplikacja wyciszona? użytkownik nie w trybie „nie przeszkadzaj”?
  → zbuduj kontekst: zdarzenie, czas, aktywna aplikacja (klasa), stan postaci, zaległe wątki, ostatnie wypowiedzi
  → dyrektor (LLM, krótki prompt): {"speak": false} albo linia odpowiedzi
  → jeśli speak: wyślij przez tę samą ścieżkę co odpowiedź (TTS + dymek + emocja)
  → log decyzji: timestamp, trigger, wynik (speak/silent + powód)
```

- **Domyślna cisza.** Dyrektor jest instruowany, by odzywać się tylko, gdy ma coś sensownego; losowy „przebudzony” trigger (idle) przechodzi przez próbę prawdopodobieństwa (np. 35%) zanim trafi do LLM.
- **Budżet:** maks. N odzywek autonomicznych na godzinę (np. 3) i na dzień (np. 12), konfigurowalne; nie liczą się odpowiedzi na wejście użytkownika.
- **DND:** z tray 15/30/60 min oraz automatyczne (opcjonalnie: pełny ekran wykryty / wybrana aplikacja).
- **Mute:** brak mowy i dźwięku, tylko reakcje wizualne.
- **Log decyzji** w `data/logs/autonomy.jsonl` (bez wrażliwych treści) + podgląd w panelu („ostatnie decyzje autonomii”).

### 12.3. Reakcje na interakcje (`events.yaml`)

- Poke w głowę/policzek: np. „痛っ…何すんのよ！” + złość/zaskoczenie + ruch.
- Przeciąganie: protest przy starcie, komentarz po upuszczeniu („どこ置いてんのよ”).
- Głaskanie (kilka zdarzeń `pat` w oknie 1,5 s): zadowolenie/zażenowanie, zależne od stanu (np. wysoka irytacja → „やめてってば”).
- Idle (bezczynność samej postaci): tylko animacje (rozglądanie, ziewanie, stukanie nogą), bez mowy.
- Reakcje mają warianty w `events.yaml` (min. 3 na strefę) i są wybierane losowo bez powtórki; opcjonalnie LLM generuje warianty z cache i cooldownem (M2).
- Reakcje nie wymagają LLM → natychmiastowe (< 100 ms), mogą omijać cooldowny autonomii.

---

## 13. UI

### 13.1. Panel startowy (`UI-01`…`UI-03`)

- Osobne normalne okno (~960×680, ciemny motyw), otwierane przy starcie; zamknięcie = ukrycie do tray.
- Nagłówek: logo/nazwa, status core (online/offline), wskaźnik aktywnej postaci, przycisk „Ustawienia globalne”.
- Siatka kart postaci: miniatura, imię, tagline, badge (język dymka, provider+model, silnik głosu), status „Aktywna”; akcje: „Uruchom” / „Ustawienia postaci” / folder paczki.
- Stopka: „Dodaj companionkę” (M3 — import paczki; w M1.1 „Otwórz folder paczek”), wersja.
- Globalne ustawienia (zakładki):
  1. **Konta i API:** klucz OpenCode Go (pole maskowane), przycisk „Testuj”, status; informacja o Ollama i jej adresie.
  2. **Język dymka:** domyślny EN/PL/JA.
  3. **Wejście:** hotkey PTT (przechwycenie klawisza), tryb ASR (auto/PL/EN/JA).
  4. **Audio:** mikrofon, wyjście, głośność, test.
  5. **Autonomia:** master on/off, DND, budżety, log decyzji (skrót).
  6. **Aplikacja:** autostart, start z panelem, tray, zachowanie przy zamykaniu.
  7. **Prywatność i dane:** ścieżki, rozmiar danych, eksport, czyszczenie, informacja co wychodzi do API.
  8. **Silniki:** status workerów (TTS/ASR), ścieżki modeli, health, zużycie VRAM (jeśli dostępne).

### 13.2. Ustawienia postaci (`UI-04`)

Zakładki: **Persona** (podgląd/edycja pól, opis relacji i granic; w M1 read-only + link do pliku, edytor w M3) · **Język dymka** (dziedzicz/EN/PL/JA) · **Głos** (silnik z listy, profil, klipy referencyjne: lista + transkrypt + odsłuch + „Testuj głos”) · **Mózg** (provider: OpenCode Go / Ollama, model z listy, temperatura, max linii, fallback, „Testuj”) · **Awatar** (typ, model, mapping, skala, pozycja, „Pokaż na pulpicie”) · **Autonomia** (poziom off/gentle/active, triggery z cooldownami, wybrane aplikacje, muzyka on/off) · **Pamięć** (§8.7).

### 13.3. Overlay

- Awatar + dymek; brak stałych przycisków na ekranie (żeby nie przeszkadzały). Po najechaniu kursorem na dolną krawędź sylwetki pojawia się delikatny pasek: 🎤 (PTT podpowiedź), 💬 (otwórz pasek tekstowy), ⚙ (panel), ⏸ (DND).
- Pasek tekstowy: małe półprzezroczyste pole nad dymkiem (otwierane hotkeyem lub kliknięciem 💬), wpisanie + Enter = `user.text`; Esc zamyka.
- Wskaźnik stanu w dymku: „słucham…” (kropki pulsujące), „myśli…” (trzy kropki), „mówi” (tekst).
- Bąbelek autonomii (pierwsze uruchomienie): „Kliknij mnie, przeciągnij, pogłaszcz. Przytrzymaj [hotkey], żeby mówić.”

### 13.4. Onboarding (`UI-07`)

Kreator przy pierwszym starcie (3 kroki, można pominąć):
1. Wybierz postać (karty; domyślnie Kana).
2. Mózg: „Dodaj klucz OpenCode Go” (domyślny provider; link do Console, pole klucza, test) albo „Użyj Ollama lokalnie (opcjonalnie)” — wybór modelu.
3. Głos: „Użyj placeholdera” albo „Wgraj klip referencyjny” (plik + transkrypt; walidacja długości; test syntezy).
4. Gotowe → „Uruchom companionkę”.

---

## 14. Dane, katalogi, konfiguracja

### 14.1. Docelowy układ repozytorium

```
.
├── .docs/                   # dokumentacja (ten katalog)
├── .gitignore
├── README.md
├── apps/
│   └── desktop/             # Electron + TS + React (panel, overlay, sceny, audio)
├── services/
│   ├── core/                # Python 3.12: orkiestrator, LLM, pamięć, persona, autonomia
│   ├── tts-<engine>/        # osobne env per silnik TTS (M0/M1)
│   └── asr/                 # faster-whisper worker (M1.2)
├── packs/
│   └── companions/
│       ├── kana/            # pack Kany (prywatny, bez głosu)
│       └── <druga>/         # druga paczka testowa
├── tools/                   # voice prep/bakeoff, diagnostyka, ewaluacje
├── scripts/                 # dev.sh, run.sh, instalacja envów
└── data/                    # LOKALNE, poza repo (patrz .gitignore)
```

### 14.2. Konfiguracja i sekrety

- `data/settings.json` — ustawienia globalne (JSON, wersjonowane `schema`, zapis atomowy: tmp + rename).
- `data/companions/<id>/settings.json` — nadpisania per postać.
- `data/secrets.json` — `{ "opencodeGoApiKey": "..." }`, uprawnienia `0600`; alternatywnie keyring systemowy (do decyzji w M1.1). Klucz nigdy nie trafia do logów ani odpowiedzi WS.
- `data/runtime.json` — `{ "port": 12345, "token": "..." }` tworzony przez Core przy starcie, usuwany przy zamknięciu.
- Wszystkie pliki konfiguracyjne mają `schemaVersion` i funkcję migracji.

---

## 15. Prywatność, bezpieczeństwo, kwestie prawne

| Temat | Zasada | Implementacja |
|---|---|---|
| Co wychodzi do chmury | Tylko tekst w trybie OpenCode: system prompt, wybrane wpisy pamięci, kontekst (czas, klasa aplikacji), historia, wpis użytkownika | Brak audio, brak embeddingów, brak zrzutów ekranu (chyba że włączone w M2 z ostrzeżeniem) |
| Klucze | Nigdy w repo/logach | `data/secrets.json` 0600, maskowanie w UI, brak w `error` |
| Lokalny WS | Tylko loopback, z tokenem | Losowy port + token w `runtime.json`; odrzucenie obcych Origin/bez tokenu |
| Klipy głosu | Poza repo, bez eksportu | `data/voices/` w `.gitignore`; paczki nie zawierają głosów |
| Pamięć | Osobne DB, możliwość usunięcia | `data/companions/<id>/memory.db`; UI usuwa natychmiast; „Wyczyść wszystko” |
| Klon seiyuu | Tylko prywatnie | Zakaz publikacji/streamu; brak funkcji udostępniania głosu |
| Kanon i treści | Kana = nastolatka w canonie → paczka bez romansu i seksualności | Walidacja paczki (`adult` + `canon`), granice w prompcie |
| Live2D | Cubism Core i sample modele mają własne licencje | Użytek prywatny; przed publikacją wersji/commercial sprawdzić licencje; własny model Kany w M2 |
| Fanowskie treści | Persona inspirowana postacią z anime | Użytek prywatny; repozytorium prywatne; brak redystrybucji cudzych materiałów |

---

## 16. Testy i kryteria akceptacji

### 16.1. Poziomy testów

1. **Jednostkowe (pytest / vitest):** parser linii, polityka języków, walidacja paczek, pamięć (zapis/dedupe/retrieval/sprzeczności), reguły autonomii, mapowanie ustawień.
2. **Integracyjne:** pełna tura przez WS z mockiem LLM/TTS/ASR; kolejność zdarzeń; anulowanie tury; błąd providera → fallback; restart Core → pamięć zostaje.
3. **E2E ręczne (checklista `QA-04`):** scenariusze S1–S11 na żywo, z prawdziwymi modelami.
4. **Odsłuchowe:** bake-off TTS (M0), testy głosu i ekspresji (M2).
5. **Ewaluacja persony (M2):** 50 scenariuszy, metryki §7.4.
6. **Wydajnościowe:** latencje p50/p95 (`QA-05`).

### 16.2. Definition of Done dla M1 („wszystko działa”)

| Wymaganie użytkownika (z rozmowy) | Weryfikacja w M1 |
|---|---|
| Tekst → głos → dymek → usta | S4 na żywo; pierwszy dźwięk i dymek w języku z opcji; lipsync widoczny |
| Pamięta po restarcie | S5: fakt z sesji 1 odzyskany po restarcie |
| Mówię głosem (PTT) | S3: PL/EN/JA, poprawna transkrypcja, odpowiedź japońskim głosem |
| Działa też na VRM | S2/S6 z paczką VRM; te same emocje/lipsync/ruchy |
| Zmiana modelu LLM w ustawieniach | S9: OpenCode Go ↔ Ollama i zmiana modelu bez restartu |
| Reakcje na dotyk i bezczynność | S7 + test bezczynności; cooldowny działają |
| Panel z postaciami, opcje globalne i per postać | S1, S6; wszystkie zakładki z §13 |
| Pamięć osobna per companion | S6: brak przecieków (test automatyczny + ręczny) |
| Autonomia lokalna | S8: start, powrót, późna noc, wybrana aplikacja/muzyka; brak lawiny odzywek |
| Prywatność | `QA-08`: repo bez sekretów/głosów; WS loopback |

---

## 17. Ryzyka i mitigacje

| ID | Ryzyko | Wpływ | Mitigacja |
|---|---|---|---|
| R1 | Jakość klonu z jednego klipu niższa od oczekiwań (szum, BGM, krzyk) | Wysoki dla „naturalności” głosu | Bake-off 3 silników na Twoim klipie; prep_ref (separacja/normalizacja); kilka refów na emocje; wybór najlepszego zestawu |
| R2 | Modele z OpenCode Go sztywne w rolpleju / limity Go pod companiona | Wysoki | Testy kilku modeli, ewaluacja persony; Ollama jako fallback; gotowość na Console pay-as-you-go |
| R3 | Lokalny 27B nie mieści się z TTS w 16 GB | Średni | Profile VRAM (§9.4), TTS 0.6B w trybie lokalnym, ASR CPU, rozładowywanie silników |
| R4 | Live2D/VRM różnią się parametrami między modelami | Średni | `mapping.yaml` per model + inspektor; sample na start; testy na dwóch backendach |
| R5 | Zakres „wszystko w M1” rozciąga się | Wysoki dla terminu | Cienki plaster z 3 bramkami; kolejność M1.1 → M1.2 → M1.3; M2/M3 osobno |
| R6 | X11 → Wayland | Średni | Świadoma decyzja: v1 tylko X11; izolacja kodu X11 w `context/` |
| R7 | Prawa do głosu/wizerunku i licencje modeli | Wysoki (prawny) | Prywatność, brak dystrybucji, prywatne repo; brak streamu z klonem; licencje w `RESEARCH.md` |
| R8 | Utrata danych (pamięć, ustawienia) | Średni | Backupy SQLite (kopia przy starcie), eksport JSON, trwałość w `data/` |
| R9 | Awaria API w trakcie odpowiedzi | Niski/średni | Timeouty, fallback, czytelny komunikat, powrót do idle |
| R10 | Brak doświadczenia użytkownika w uruchamianiu | Średni | Onboarding w UI, skrypty `scripts/`, README/SETUP krok po kroku, prowadzenie przez agenta |

---

## 18. Słownik

| Pojęcie | Znaczenie |
|---|---|
| Companion / postać | Jedna paczka: persona + awatar + głos + pamięć + ustawienia |
| Pack | Katalog `packs/companions/<id>/` z definicją postaci |
| Tura | Jedno wejście użytkownika i pełna odpowiedź (1–3 linie) |
| Linia | Pojedyncza wypowiedź w odpowiedzi: `ja` + `gloss` + emocja + ruch |
| Gloss | Tekst dymka w języku z opcji (EN/PL; w trybie JA dymek pokazuje `ja`) |
| Zero-shot | Klonowanie głosu bez trenowania, tylko z klipu referencyjnego |
| Klip referencyjny / ref | Krótkie nagranie głosu + transkrypt definiujące barwę w głosie docelowym |
| Dyrektor autonomii | Krótkie wywołanie LLM decydujące „milcz albo powiedz” |
| Orkiestrator | Serce Core: maszyna stanów tury, kolejki, anulowanie, błędy |
| Stage | Wspólny interfejs sceny dla Live2D i VRM |
| Worker | Osobny proces (TTS/ASR) uruchamiany przez Core |
| M0/M1/M2/M3 | Etapy projektu w [`PLAN.md`](PLAN.md) |
