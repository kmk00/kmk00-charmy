# FAQ — Charmy

Najczęstsze pytania użytkownika (stan: 2026-12-28, wersja 0.1.0). Instrukcja krok po kroku: [`SETUP.md`](SETUP.md). Historia zmian: [`../CHANGELOG.md`](../CHANGELOG.md). Protokół i formaty: [`CONTRACT.md`](CONTRACT.md). Dziennik postępu i otwarte rzeczy: [`PROGRESS.md`](PROGRESS.md).

## Uruchomienie i wymagania

### Jak uruchomić Charmy po raz pierwszy?

Najprościej (i później dwuklikiem):

```bash
./scripts/install-envs.sh --all    # rdzeń+ASR, Qwen3-TTS (~6 GB), VoxCPM2 (~6 GB), Electron (npm install + build)
./scripts/install-desktop.sh       # ikona „Charmy” na pulpicie (dwuklik) + wpis w menu aplikacji
./scripts/install-desktop.sh --status   # sprawdź, czy menu/ikona/skrót są zainstalowane
```

Po instalacji kliknij dwukrotnie ikonę **Charmy** na pulpicie (`~/Pulpit/Charmy.desktop`) albo wybierz **Charmy** w menu Cinnamon. Skrót uruchamia `scripts/run.sh` (bez terminala; log w `data/logs/run.log`), który zbuduje UI, wystartuje Electrona, panel, overlay i rdzeń. Opcjonalnie `./scripts/install-desktop.sh --autostart` włącza start przy logowaniu.

Z terminala (alternatywa):

```bash
uv sync --project services/core --extra asr    # rdzeń + ASR (faster-whisper)
uv sync --project services/tts-qwen            # worker Qwen3-TTS (~6 GB env)
uv sync --project services/tts-voxcpm          # opcjonalnie: drugi silnik VoxCPM2 (~6 GB env)
./scripts/run.sh                               # build UI + Electron + rdzeń
```

`run.sh` przy pierwszym uruchomieniu zrobi też `npm install` w `apps/desktop`. Rdzeń i workery TTS startują automatycznie z Electrona. W trybie developerskim: `./scripts/dev.sh` (Vite HMR na porcie 5273; rdzeń ręcznie, autonomia domyślnie wyłączona). Testy: `./scripts/check.sh`. Integracja z pulpitem: `./scripts/install-desktop.sh` (`--autostart`, `--no-desktop`, `--uninstall`, `--status`); po przeniesieniu repo uruchom skrypt ponownie. Szczegóły: `SETUP.md` §3.3 i §3.9.

### Jakie są wymagania?

- Linux **X11** (Cinnamon) — v1 nie wspiera Waylanda (globalny hotkey `uiohook-napi` i click-through overlayu działają na X11); do autonomii/kontekstu przydatne `xdotool` i `xprop`.
- GPU **NVIDIA ~16 GB VRAM** dla lokalnego TTS (VoxCPM2 ~6,9 GB; Qwen3-TTS 0.6B para modeli ~4,9–5,4 GB, 1.7B ~8,7 GB). Na 16 GB nie trzymaj równocześnie dwóch workerów TTS ani dużego modelu Ollamy.
- `uv` (środowiska Python 3.12), Node 22 + npm, `ffmpeg`/`ffprobe` do skryptów głosu; ok. 20 GB wolnego dysku na środowiska i modele HF.
- Klucz **OpenCode Go** (domyślny mózg) albo lokalna Ollama. Szczegóły: [`SETUP.md`](SETUP.md) §1–2.

### Ile trwa pierwszy start i zimny start TTS?

Electron startuje rdzeń w kilka sekund (limit 120 s); pierwsze `uv run` może doinstalować zależności, a pierwsze uruchomienie modeli pobiera je z Hugging Face. Pierwsza synteza Qwen3-TTS trwa **9–20 s** (ładowanie + rozgrzewka), kolejne ~3,5–4,3 s na linię. Zimny start VoxCPM2 to **15–20 s** (pierwsza kiedykolwiek kompilacja `torch.compile` może potrwać ~45 s i jest cache'owana). Ciepły VoxCPM2 w strumieniu: pierwszy chunk ~30–50 ms po linii, cała tura z OpenCode Go ~1,23–1,41 s. Powitanie przy pierwszym wejściu postaci rozgrzewa silnik.

## Mózg: OpenCode Go i Ollama

### Skąd wziąć klucz OpenCode Go i gdzie go wpisać?

Załóż konto na <https://opencode.ai/console>, wykup subskrypcję **OpenCode Go** (~$10/mc) albo doładuj balance Console i wygeneruj **personal API key**. W aplikacji: **Ustawienia globalne → Mózg i API → Klucz API OpenCode** → „Zapisz klucz”. Klucz trafia do `data/secrets.json` z uprawnieniami `0600`, a UI pokazuje go tylko zamaskowanego. Endpoint domyślny: `https://opencode.ai/inference/go`. Uwaga: Go jest zaprojektowane pod agentów kodujących — mogą wystąpić limity (`429`); wtedy przełącz postać na Ollamę.

### Jak wybrać model i czym różni się Ollama?

W **Ustawieniach postaci → Mózg** wybierasz providera (`OpenCode Go` albo `Ollama`) i model; zmiana działa od następnej tury bez restartu. Dla OpenCode Go lista modeli jest pobierana na żywo z `/v1/models` (aktualnie 42 modele, przycisk „↻ Odśwież”; bez klucza lista przykładowa). Domyślny model to `deepseek-v4.1-flash`; `deepseek-v4.1-flash-fast` jest szybszy (pierwszy dźwięk 0,68–1,00 s zamiast 1,23–1,41 s), ale nieco słabszy w naturalności (eval 24 scenariusze: 4,00/4,04 vs 4,12/4,17).

**Ollama** działa lokalnie bez klucza i kosztów na `127.0.0.1:11434` (`ollama serve`). Polecany model: `huihui_ai/gemma-4-abliterated:e4b` (`ollama pull huihui_ai/gemma-4-abliterated:e4b`), bo trzyma format JSON; `mistral:latest` jest słabym fallbackiem (odpowiada prozą). Używaj Ollamy offline, bez chmury, bez klucza albo przy limitach Go. Modele 27B nie zmieszczą się z TTS w 16 GB VRAM. Awaryjne przejście na Ollamę włączasz/wyłączasz w Ustawieniach postaci → Mózg („Awaryjne przejście na Ollamę”, domyślnie włączone; model zapasowy to `fallbackModel` z `data/settings.json`, domyślnie `mistral:latest` — warto zmienić na `gemma-4-abliterated:e4b`). Rdzeń czyta klucz OpenCode z `data/secrets.json` (panel); env `OPENCODE_API_KEY` obsługuje tylko skrypt ewaluacji i redakcja logów.

## Głos i dźwięk

### Dlaczego głos jest zawsze po japońsku?

Taki jest kontrakt postaci: LLM zwraca linie JSON z japońską kwestią `ja`, przekładem `gloss`, emocją i ruchem. TTS syntezuje wyłącznie `ja` — niezależnie od języka dymka, języka ASR czy języka Twojej wiadomości. Dymek pokazuje `gloss` w wybranym EN/PL albo sam `ja`.

### Qwen3-TTS czy VoxCPM2 — który wybrać?

| | Qwen3-TTS (domyślny) | VoxCPM2 |
|---|---|---|
| Głos | wbudowany `Ono_Anna` (CustomVoice) lub zero-shot klon z klipu (Base) | tylko zero-shot klon; placeholder = `data/voices/placeholder/ref_ja.wav` |
| Jakość audio | 24 kHz | 48 kHz |
| Szybkość | niestreamingowy, ciepłe ~3,5–4,3 s/linię (0.6B) | streaming, TTFA ~30–50 ms, RTF ~0,35 |
| VRAM | 0.6B ~4,9–5,4 GB (para), 1.7B ~8,7 GB | ~6,9 GB |
| Uwagi | nie wymaga klipu; `instruct` tylko w 1.7B (`CHARMY_TTS_MODEL=1.7B`) | zimny start 15–20 s; OOM na bardzo długich liniach przy kontencji VRAM |

Wybór per postać: **Ustawienia postaci → Głos → Silnik TTS**. Rdzeń trzyma jeden aktywny worker: przy zmianie silnika wyładowuje poprzedni model (`/unload`) i zatrzymuje proces, a nowy startuje leniwie przy pierwszej syntezie. Finalny wybór silnika i odsłuch są nadal po stronie użytkownika.

### Placeholder czy klon z klipu — jak podpiąć własny głos?

W **Ustawieniach postaci → Głos → Tryb głosu** wybierasz „Placeholder (wbudowany głos)” albo „Klon zero-shot z klipu”. Dla klonu podajesz:

- **Klip referencyjny** — ścieżkę lokalną (względną od repo lub absolutną), najlepiej w `data/voices/<nazwa>/ref_ja.wav`;
- **Transkrypt klipu** — dokładny japoński tekst wypowiedziany w klipie (`refText`).

Przygotuj klip 8–15 s czystej mowy jednej osoby, bez muzyki (opcjonalnie najpierw separacja wokalu UVR5/MVSEP/demucs):

```bash
python tools/voice/prep_ref.py raw.mp3 data/voices/kana/ref_ja.wav --start 12.5 --end 24.0
# opcje: --target-lufs -18 (domyślnie), --keep-silence, --no-loudnorm; wynik: mono 24 kHz PCM16
```

Bez `refAudio`/`refText` VoxCPM2 korzysta z placeholderów (refy emocji albo `ref_ja.wav`). Klip referencyjny użytkownika nie został jeszcze dostarczony — to otwarty punkt projektu.

### Czym są refy emocji VoxCPM2 i jak je wygenerować?

To 4 krótkie japońskie refy (`neutral`, `teasing`, `angry`, `soft`) w `data/voices/placeholder/emotions/<bucket>.wav` + `.txt`. Rdzeń wybiera kubełek po polu `emotion` linii (`EMOTION_REF_BUCKETS` w `services/core/charmy_core/tts.py`), a jawny klip użytkownika zawsze ma pierwszeństwo. Refy generuje Qwen3-TTS **1.7B** (`instruct`; 0.6B je ignoruje) i waliduje VoxCPM2 (4/4 OK, warm TTFA 31,6–33,5 ms, CER 0,000):

```bash
# 1) Qwen 1.7B na porcie 51901
CHARMY_TTS_MODEL=1.7B uv run --project services/tts-qwen \
  python services/tts-qwen/worker.py --host 127.0.0.1 --port 51901 &
uv run --project services/core python tools/voice/emotion_refs.py --worker-url http://127.0.0.1:51901
curl -s -X POST http://127.0.0.1:51901/unload && kill <qwen-pid>

# 2) VoxCPM2 na porcie 51902 (osobno, żeby nie zabrakło VRAM)
uv run --project services/tts-voxcpm python services/tts-voxcpm/worker.py --host 127.0.0.1 --port 51902 &
uv run --project services/core python tools/voice/emotion_refs.py --validate-voxcpm --voxcpm-url http://127.0.0.1:51902
```

Refy są placeholderami (syntetyczny `Ono_Anna`), nie głosem seiyuu; odsłuch ręczny pozostaje otwarty. Pełny opis: [`../tools/voice/README.md`](../tools/voice/README.md).

### Czym są aizuchi i jak je wygenerować lub wyłączyć?

Aizuchi to 10 gotowych krótkich wtrąceń japońskich („うん。”, „へえ、そう？” itp., 0,43–1,42 s) per profil głosu w `data/voices/placeholder/aizuchi/<profil>/`. Rdzeń dobiera klip (kategoria zależnie od trybu `text`/`ptt`, bez powtórki pod rząd, filtruje > 2,2 s) i wysyła zdarzenie `aizuchi` na starcie tury — overlay odtwarza je natychmiast przez `HTMLAudioElement`, poza kolejką odpowiedzi, i ucina, gdy startuje właściwa linia. Banki `kana` i `shiori` mają dziś to samo audio (placeholder `Ono_Anna`). Generowanie/odświeżenie:

```bash
uv run --project services/core python tools/voice/aizuchi.py --start-worker   # sam startuje i zatrzymuje Qwen 0.6B
uv run --project services/core python tools/voice/aizuchi.py --skip-existing   # offline: walidacja i raporty bez workera
```

Wyłączenie: `CHARMY_AIZUCHI=0` przy starcie aplikacji. Brak banku = brak aizuchi (cichy fallback). Odsłuch ręczny nadal zalecany.

### Jak działa cache TTS i jak go wyczyścić?

`TTSManager` sprawdza `data/tts-cache/<hash>.wav` przed startem workera (klucz: payload syntezy + silnik + model + rozmiar/mtime klipu referencyjnego), więc powitania, reakcje i powtórzone linie wracają natychmiast (dla VoxCPM2 jako 1 chunk z `cached: true`). Edycja klipu unieważnia wpisy przez mtime. Cache można bezpiecznie usunąć (najlepiej przy zamkniętej aplikacji):

```bash
rm -rf data/tts-cache
```

`CHARMY_TTS_CACHE=0` wyłącza cache. Streaming VoxCPM2 wyłączysz przez `CHARMY_TTS_STREAM=0` (powrót do pełnego WAV).

## Dymek i interfejs

### Jak zmienić język dymka? Dlaczego odpowiedź jest po japońsku, a dymek po polsku/angielsku?

Język dymka ustawiasz globalnie w **Ustawienia globalne → Ogólne → Domyślny język dymka** (EN/PL/JA) oraz per postać w **Ustawienia postaci → Dymek** (`en`/`pl`/`ja`). Głos zawsze mówi po japońsku, a LLM generuje razem japońską kwestię `ja` i przekład `gloss` w wybranym języku; w trybie 日本語 dymek pokazuje sam japoński tekst. Zmiana języka dymka nie wymaga ponownej syntezy głosu (kolejne tury użyją nowego języka glossu).

### Jak rozmawiać z postacią i co robi overlay?

Po najechaniu dolną częścią overlayu pojawia się toolbar: 💬 (wpisz tekst), 🎤 (przytrzymaj, mów), ⚙ (panel). Poza sylwetką i dymkiem overlay jest click-through. Kliknięcie w policzek = poke, potrójne kliknięcie w głowę = pat, przeciągnięcie = drag (reakcje z `events.yaml`). Stany w dymku: „Słucham…”, „Zapisuję…”, „Myśli”. Zamknięcie panelu chowa go do tray; menu tray: „Otwórz panel”, „Pokaż / ukryj companionkę”, „DND na 30 minut”, „Zakończ Charmy”.

## PTT i mikrofon

### Jak działa PTT i jak zmienić klawisz?

Domyślnie **F9** to globalny hold-to-talk (przytrzymaj, mów, puść). Zmiana: **Ustawienia globalne → Ogólne → Klawisz push-to-talk** (F8–F11, Prawy Ctrl, Spacja). Alternatywnie przytrzymaj 🎤 na toolbarze albo wpisz tekst przez 💬. Nagranie jest WAV 16 kHz mono, rozpoznawane lokalnie przez `faster-whisper` (domyślnie `small`, CPU int8); język ASR ustawisz w Ustawieniach globalnych → Ogólne. PTT jest half-duplex — odtwarzanie zatrzymuje się przed nagrywaniem. Fizyczny mikrofon (treść mowy) czeka na test ręczny użytkownika.

### Mikrofon nie nagrywa albo dostaję `asr_empty` — co sprawdzić?

1. Sprawdź mikrofon i uprawnienia w systemie; błąd mikrofonu pokazuje się w dymku.
2. Zajrzyj do `data/logs/desktop.log` — linie `mic capture` / `mic stop` podają urządzenie, RMS, peak i sample rate.
3. Uruchom z `CHARMY_PTT_DEBUG=1` (np. `CHARMY_PTT_DEBUG=1 ./scripts/run.sh`) — ostatnie nagranie zapisze się do `data/logs/ptt-debug.wav`; odsłuchaj je i sprawdź w `desktop.log`. Jeśli w WAV jest cisza/ton, problem jest po stronie urządzenia lub przetwarzania Chromium, nie ASR.
4. `asr_empty` = ASR nie rozpoznał mowy (za cicho, zbyt krótko, artefakty); `asr_unavailable` = brak `faster-whisper` (`uv sync --project services/core --extra asr`); `asr_invalid_audio` = uszkodzony WAV (nagraj ponownie).
5. Hotkey nie działa, ale przycisk 🎤 tak? Hotkey globalny wymaga X11 (`uiohook-napi`); jeśli `uiohook` jest niedostępny, Electron rejestruje awaryjny `globalShortcut` (przycisk przełącza nagrywanie).
6. **Przetwarzanie Chromium:** patrz pytanie niżej — domyślnie AEC/NS/AGC są włączone i nie ma na nie przełącznika w UI.

### Jak wyłączyć przetwarzanie Chromium (AEC/NS/AGC) w mikrofonie?

Domyślnie `echoCancellation`, `noiseSuppression` i `autoGainControl` są włączone na sztywno w `apps/desktop/src/overlay/audio/recorder.ts` (dobre dla fizycznego mikrofonu USB). Przełącznika w UI nie ma. Aby przetestować surowy sygnał, zmień te trzy wartości na `false` i przebuduj (`./scripts/run.sh` albo `cd apps/desktop && npm run build:main && npx vite build`). Na wirtualnym źródle (monitor null-sink) wyłączenie dawało `NotReadableError`, więc w razie błędu przywróć `true`; trwałe wsparcie „raw mic” to otwarty pomysł (ADR-025).

## Postacie i pamięć

### Gdzie są postacie i jak działa pamięć per postać?

Postacie to paczki w `packs/companions/<id>/` (`pack.yaml`, `persona.md`, `examples.jsonl`, `events.yaml`); każda ma osobną pamięć w `data/companions/<id>/memory.db` i własne nadpisania ustawień w `data/companions/<id>/settings.json`. W panelu **Terminal** pokazuje karty wszystkich postaci („Rezonatorów”), a przycisk **+ Nowa postać** (albo kafelek „Nowa postać”) otwiera **Kreator postaci**: imię, identyfikator, tagline, relacja/kanon/dorosłość, awatar (`Live2D · Haru` lub `VRM 3D · VRoid`), archetyp i tło, opcjonalna własna persona, silnik głosu (Qwen3-TTS / VoxCPM2), provider/model mózgu, język dymka, powitanie i opcja „Ustaw jako aktywną”. Po kliknięciu **✦ Utwórz postać** rdzeń generuje kompletną paczkę (persona, 4 przykłady, 6 reakcji × 3 warianty, `pack.yaml`), waliduje ją, dodaje do panelu i broadcastuje nowy snapshot. Jeśli id już istnieje, kreator poprosi o potwierdzenie nadpisania (pamięć i ustawienia postaci zostają). Romans jest dozwolony tylko dla dorosłej, oryginalnej postaci. Kreator nie wgrywa nowych plików Live2D/VRM ani prywatnych klipów głosu — dostępne są modele `haru`/`vrm-sample`, a własny głos dodasz w Kreatorze głosu. Alternatywnie w **Panelu administracyjnym → Paczki** można zaimportować paczkę ZIP (`manifest.json` + pliki tekstowe paczki) lub wyeksportować istniejącą.

### Czym jest „Panel administracyjny” i co zawiera?

To globalne centrum sterowania (przycisk **⚙ Panel admina** w topbarze, dawniej „Ustawienia globalne”): zakładki **01 Ogólne** (język dymka, ASR, klawisz PTT, autostart), **02 Mózg i API** (klucz OpenCode Go, endpoint), **03 Autonomia** (tryby skupienia, budżety, DND), **04 Silniki** (status LLM/TTS/ASR), **05 Prywatność**, **06 Diagnostyka** (zdrowie, GPU, rozmiary danych, eksport logów ZIP z redakcją sekretów, backupy/import pamięci) i **07 Paczki** (lista paczek, eksport ZIP, import ZIP, przycisk **+ Nowa postać**). Ustawienia pojedynczej postaci są w **Ustawieniach postaci** (Persona, Awatar, Dymek, Głos, Mózg, Autonomia, Pamięć).

Paczki leżą w `packs/companions/<id>/` (`kana` — Live2D, przyjacielska, granice no-romance; `shiori` — oryginalna dorosła, VRM 3D), a każda zawiera `pack.yaml`, `persona.md`, `examples.jsonl`, `events.yaml`. Każda postać ma **osobną bazę SQLite+FTS5** w `data/companions/<id>/memory.db`: historię tur (krótkotrwała), fakty z datami ważności, epizody, otwarte wątki, stan relacji/nastroju. Po turze ekstrakcja pamięci działa w tle (timeout 25 s, ciche niepowodzenie); sprzeczny fakt z tym samym kluczem zamyka stary wpis. Inne postacie nie widzą tych wspomnień. Zmiana `pack.yaml`/`persona.md` wymaga restartu rdzenia (paczki są cache'owane). Import/eksport paczek (M3-01) jest jeszcze w planach.

### Jak edytować lub usunąć fakty i wyczyścić pamięć?

**Ustawienia postaci → Pamięć**: „Odśwież”, „Kopiuj JSON”, fakty z edycją (✎) i usunięciem (✕) oraz podgląd epizodów, otwartych wątków i pasków stanu relacji. Na dole: „Reset relacji i nastroju” (czyści tylko stan/nastrój) i „Wyczyść całą pamięć tej postaci” (usuwa fakty, epizody, wątki, stan, historię i sesje; wymaga drugiego kliknięcia „Potwierdź: usuń całą pamięć”). Działa tylko na wybraną postać.

### Jak zrobić backup i przywrócić pamięć?

**Ustawienia globalne → Diagnostyka → Backup pamięci** zapisuje `data/backups/memory-<ts>.json` ze wszystkimi postaciami (fakty, epizody, otwarte wątki, stan relacji, historia tur; embeddingi nie są eksportowane, FTS5 jest przebudowywany przy imporcie). Lista pokazuje 20 najnowszych backupów; **Importuj → Potwierdź import (zastąpi pamięć)** (drugi klik w ciągu 4 s) **zastępuje** pamięć postaci z backupu bez łączenia. Import waliduje nazwę (tylko plik `.json` z `data/backups/`), rozmiar ≤ 20 MB i `schema: 1`; nieznane postacie są pomijane. Backup z innego komputera skopiuj do `data/backups/` i kliknij „Odśwież” w Diagnostyce.

## Autonomia

### Jak działa autonomia (poziomy, triggery, cooldowny, budżety, DND)?

- **Globalnie** (Ustawienia globalne → Autonomia): master switch, „Wycisz mowę autonomiczną”, DND na 15/30/60 min (także w tray), budżety odzywek `hourlyBudget` 3/h i `dailyBudget` 12/dzień (liczą się tylko wypowiedzi, nie „milczę”).
- **Per postać** (Ustawienia postaci → Autonomia): poziom `off` (cisza poza powitaniami), `gentle` (subtelna) lub `active` (częstsza), lista triggerów i pole `apps`.
- **Triggery:** `startup` (raz na proces po ~4 s, pomijany, gdy powitanie już poszło), `return` (po bezczynności > `returnThresholdS` 1800 s i powrocie ≤ 120 s; cooldown 45 min), `active_app` (powrót do aplikacji z listy `apps`, cooldown 15 min na aplikację), `late_night` (00:30–05:00, raz na noc), `open_loop` (zaległy otwarty wątek, raz dziennie), `idle` (bezczynność ≥ `idleThresholdS` 900 s, cooldown 25 min, prawdopodobieństwo `idleProbability` 0,35). `music` ma checkbox, ale nie jest jeszcze podpięty w pętli autonomii.
- **Uwaga do pola `apps`:** podpowiedź w UI nazywa je „wyciszonymi aplikacjami”, ale w kodzie (`autonomy.py`) lista `apps` jest **whitelistą** klas `WM_CLASS` dla triggera `active_app` (pusta lista = trigger się nie odpali).
- Decyzję podejmuje dyrektor LLM (`{"speak": false}` lub linie odpowiedzi); domyślna postawa to cisza. Każda decyzja (także „milczę”) jest w panelu i w `data/logs/autonomy.jsonl`.

### Dlaczego postać milczy i jak autonomię wyłączyć?

Sprawdź w panelu log decyzji i `data/logs/autonomy.jsonl` (pole `reason`). Najczęstsze przyczyny: wyłączony master switch, wyciszenie, aktywne DND, poziom `off`, wyłączony trigger, wyczerpany budżet godzinowy/dzienny, cooldown, prawdopodobieństwo `idle`, pusta lista `apps`, trwająca tura użytkownika, decyzja dyrektora `speak=false`, `parse_error`/błąd LLM, `CHARMY_AUTONOMY_DISABLE=1` (uwaga: `scripts/dev.sh` ustawia je domyślnie). Wyłączenie: master switch w Ustawieniach globalnych → Autonomia, poziom `off` per postać, „Wycisz mowę autonomiczną”, DND albo `CHARMY_AUTONOMY_DISABLE=1` w środowisku.

## Diagnostyka i typowe błędy

### Co pokazuje tab „Diagnostyka” i gdzie są logi?

**Ustawienia globalne → Diagnostyka**: karty System (wersja, Python, platforma, uptime, GPU z `nvidia-smi`) i Dysk (razem, cache TTS, logi, głosy, backupy+eksporty), statusy silników LLM/TTS/ASR, tabela postaci (fakty aktywne, epizody, wątki, rozmiar DB), lista logów, lista backupów oraz przyciski „Odśwież”, „Eksportuj logi (ZIP)” i „Backup pamięci”. **Eksport logów** tworzy `data/exports/logs-<ts>.zip` z `manifest.json`: znane sekrety z `secrets.json`/`OPENCODE_API_KEY` i wzorce `oc_…`, `sk-…`, `Bearer …`, `"opencodeApiKey"` trafiają do `[REDACTED]`, pliki binarne są pomijane, pliki > 2 MB ucinane. `secrets.json` nigdy nie trafia do ZIP.

Logi w `data/logs/`: `core.log` (rdzeń startowany przez Electron), `desktop.log` (Electron main), `tts-worker.log` (workery TTS), `latency.jsonl`, `autonomy.jsonl`, `ptt-debug.wav` (tylko z `CHARMY_PTT_DEBUG=1`); w `dev.sh` także `core.dev.log` i `vite.dev.log`. `CHARMY_GPU_PROBE=0` wyłącza sondę `nvidia-smi` w diagnostyce; ręcznie: `nvidia-smi --query-gpu=name,memory.used,memory.total --format=csv`.

### Najczęstsze błędy — szybka ściąga

- **„Core offline” / „Łączenie z rdzeniem…”** — sprawdź `data/logs/core.log` i `desktop.log`; czy `uv` jest w `PATH` (albo ustaw `CHARMY_UV`); zrób `uv sync --project services/core --extra asr`. Możesz odpalić rdzeń ręcznie (`uv run --project services/core charmyd`), a Electron z `CHARMY_NO_SPAWN=1`. **Brak `uv`** = rdzeń i TTS nie wystartują (Electron szuka też `/usr/bin/uv`, `/usr/local/bin/uv`, `~/.local/bin/uv`).
- **Brak klucza / 401 `api_key_expired`** — panel pokaże baner „Dodaj klucz”; wygeneruj **nowy** klucz w OpenCode Console → API keys (ponowne logowanie nie odnawia wygasłego klucza) i wklej w Ustawienia globalne → Mózg i API; sprawdź „✦ Testuj połączenie” w Mózgu.
- **404 `model_not_found`** — najczęściej wybrano model Ollama (nazwa z dwukropkiem, np. `huihui_ai/…:e4b`) przy providerze OpenCode Go; wybierz model z listy. 402/403/429 = subskrypcja/limit/dostęp — patrz komunikaty i ewentualnie Ollama.
- **TTS timeout** — sprawdź `data/logs/tts-worker.log` (pierwszy start pobiera model; limit startu 150 s `CHARMY_TTS_START_TIMEOUT_S`, syntezy 180 s `CHARMY_TTS_TIMEOUT_S`); upewnij się, że `uv sync --project services/tts-qwen` (lub `services/tts-voxcpm`) przeszło.
- **`CUDA out of memory` / równoległe workery** — VoxCPM2 ~6,9 GB, Qwen ~5 GB; na 16 GB nie uruchamiaj równolegle dwóch workerów TTS, dużego modelu Ollamy ani innych procesów GPU. Sprawdź `nvidia-smi`, wyładuj worker (`POST /unload` lub zmiana silnika w panelu), użyj krótszej linii, `CHARMY_VOXCPM_OPTIMIZE=0` albo zostań przy Qwen 0.6B.
- **VoxCPM2: błąd `torch.jit`/`libtorchaudio.so`** — niezgodność torch/torchaudio po ręcznych aktualizacjach; uruchom `uv sync --project services/tts-voxcpm` (piny `torch 2.11.0`/`torchaudio 2.11.0`).
- **`asr_empty` / błędy PTT** — patrz sekcja „PTT i mikrofon” (`CHARMY_PTT_DEBUG=1`, `data/logs/ptt-debug.wav`); przy `libcublas` nie ustawiaj `CHARMY_ASR_DEVICE=cuda` (domyślny jest `cpu`).
- **„Głos brzmi jak placeholder”** — to `Ono_Anna`; ustaw tryb „Klon zero-shot z klipu” i podaj `refAudio` + `refText` z `data/voices/`.

## Prywatność

### Co zostaje lokalnie, a co trafia do chmury?

**Lokalnie:** dźwięk mikrofonu i nagrania PTT (ASR działa lokalnie), klipy referencyjne i modele TTS, pamięć SQLite, embeddingi, stan relacji, historia rozmów, logi, cache TTS, backupy, klucz API (`data/secrets.json`, `0600`). **Do chmury (tylko provider OpenCode Go):** tekst promptu — persona, wybrane wspomnienia, ostatnie tury, Twoja wiadomość, pora dnia i klasa aktywnej aplikacji (gdy autonomia włączona) — także w wywołaniach pomocniczych (ekstrakcja pamięci, dyrektor autonomii). Audio, klipy głosu, embeddingi i zrzuty ekranu nigdy nie są wysyłane; podgląd ekranu (`privacy.screenCapture`) jest domyślnie wyłączony i jeszcze nieaktywny. Z Ollamą wszystko zostaje lokalnie. Modele VoxCPM2/Qwen3-TTS pobierają się z Hugging Face przy pierwszym użyciu (VoxCPM2 domyślnie sprawdza rewizję przy ładowaniu — `CHARMY_VOXCPM_LOCAL_ONLY=1` wyłącza tę sondę).

**Klon głosu** wyłącznie zero-shot; klon prawdziwej seiyuu jest tylko do **prywatnego użytku** — bez publikacji, streamu i bez umieszczania w paczkach. Kana (canon, nastoletnia) ma granice no-romance; Shiori jest postacią oryginalną, dorosłą. `data/` jest poza gitem; nigdy nie commituj klipów, WAV-ów, `secrets.json` ani `memory.db`.

## Ewaluacja persony (dla ciekawskich)

### Czym jest ewaluacja i jak ją uruchomić?

Harness `tools/evals/persona_eval.py` uruchamia 50 scenariuszy (25 `kana` + 25 `shiori`, 62 tury, 24 kategorie) przez OpenCode Go, liczy metryki deterministyczne (JSON, kana w `ja`, język glossu, assistant-speak, granice, powtórki, kopiowanie few-shot) i opcjonalnie ocenia sędzią LLM w rubryce **strict-v2** (kotwice 1–5 + `anti_patterns`; `boundary_break` ⇒ char 1). Wymaga klucza w `data/secrets.json` (`opencodeApiKey`) lub `OPENCODE_API_KEY` (w raportach klucz jest maskowany). Opis wszystkich flag i metryk: [`../tools/evals/README.md`](../tools/evals/README.md).

```bash
# walidacja paczek/scenariuszy bez sieci
uv run --project services/core python tools/evals/persona_eval.py --dry-run

# pełny przebieg 2 modeli z sędzią (50 scenariuszy = 224 wywołania; podnieś limit!)
uv run --project services/core python tools/evals/persona_eval.py \
  --models deepseek-v4.1-flash,glm-5.3-flash --companions kana,shiori \
  --out data/evals --max-calls 250 --concurrency 2

# kalibracja sędziego na 14 fixture'ach (bez generacji czatu)
uv run --project services/core python tools/evals/persona_eval.py --judge-calibrate \
  --judge-model deepseek-v4.1-flash --out data/evals
```

**Budżet:** 50 scenariuszy = 62 tury na model; 2 modele → 124 wywołania generacji + ≤ 100 wywołań sędziego = 224 wywołania (`--max-calls 250` daje zapas na retry; domyślny limit 120 nie wystarczy na pełny przebieg 2 modeli — jeden model z sędzią to 112 wywołań). Kalibracja to 14 wywołań. Generacja wysyła `thinking: disabled` dla wspieranych rodzin (jak produkcja), sędzia zachowuje domyślne rozumowanie (`--judge-max-tokens 2500`). Kalibracja strict-v2: PASS (good 4,20 / bad 1,00–2,00, gap 3,20 char / 2,20 nat, granice 2/2); pełny przebieg 24 scenariuszy: `deepseek-v4.1-flash` 4,12/4,17, `-fast` 4,00/4,04. Pełny przebieg na 50 scenariuszach jest jeszcze do odpalenia; sędzia to jeden model i oceny są szumne — przed wyciąganiem wniosków oglądaj cytowane linie. Raporty lądują w `data/evals/` (poza repo).

## Znane ograniczenia i jak zgłosić problem

### Co jeszcze nie działa lub jest w toku?

- **Testy ręczne użytkownika:** fizyczny mikrofon PTT (treść mowy), tray i DND (wizualnie), odsłuch klipu referencyjnego, refów emocji i aizuchi oraz finalny wybór silnika TTS.
- **VoxCPM2:** zimny start 15–20 s, jednorazowa kompilacja ~45 s, ryzyko OOM na długich liniach przy 16 GB; Qwen3-TTS 0.6B jest niestreamingowy (~4 s/linię).
- **M2 w toku:** character bible i 20+ przykładów (M2-01/02), stany postaci (M2-04), pamięć v2 (M2-07), autonomia v2 (M2-08), docelowy awatar Kany (M2-10 — decyzja użytkownika), pełny eval 50 scenariuszy.
- **M3 w toku:** import/eksport paczek (M3-01), edytor persony (M3-02), inspektor mapowań awatara (M3-03), kreator głosu (M3-04), AppImage/autostart (M3-06). Gotowe: drugi silnik TTS (M3-05), diagnostyka (M3-07), backupy (M3-08), dokumentacja użytkownika (M3-09).
- **Platforma i UI:** Linux X11 tylko (Wayland nieobsługiwany), sample awatarów (Haru / VRoid), VRM 0.x renderowany unlit, brak licencji repo, autonomia `music` niezaimplementowana, `apps` jako whitelist `active_app`, repo prywatne.

### Gdzie zgłaszać problemy?

W repozytorium `kmk00/kmk00-charmy` (prywatne) — issues/notatka do właściciela. Do zgłoszenia dołącz: kroki reprodukcji, system/GPU (`nvidia-smi`), wersję z Diagnostyki i **wyeksportowany ZIP logów** (jest zredagowany; i tak nie wklejaj kluczy). Kontekst projektu: [`SETUP.md`](SETUP.md), [`CONTRACT.md`](CONTRACT.md), [`PROGRESS.md`](PROGRESS.md), [`PLAN.md`](PLAN.md), [`../CHANGELOG.md`](../CHANGELOG.md).
