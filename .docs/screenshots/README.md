# Screenshoty implementacji

Zrzuty ekranu z kolejnych kamieni milowych i widocznych zmian w UI. Każdy plik jest linkowany w tabeli poniżej oraz w [`../PROGRESS.md`](../PROGRESS.md).

## Konwencja nazw

`<ETAP>-<NN>-<krótki-opis>.png`, np.:

- `M1-01-panel-start.png`
- `M1-02-overlay-kana-greeting.png`
- `M1-04-overlay-kana-chat.png`

## Jak powstają

- **Panel i modale:** prawdziwe zrzuty okna Electron (`webContents.capturePage()`), bez obróbki poza zmianą nazwy pliku.
- **Overlay:** prawdziwy zrzut przezroczystego okna overlayu (`capturePage()`, PNG z kanałem alfa), a następnie złożony na jednolitym ciemnym tle (`magick bg overlay.png -composite`) tylko po to, żeby był widoczny na GitHubie — sama aplikacja renderuje awatar i dymek bez tła. Żadne piksele interfejsu nie są retuszowane.
- **Automatyzacja:** scenariusz `M1` w Electronie (`CHARMY_SHOT_DIR=... npx electron .`) łączy się z prawdziwym rdzeniem, wysyła wiadomości przez WebSocket i robi zrzuty w trakcie odtwarzania odpowiedzi. Ten sam przebieg zapisuje `events.json` (dowód E2E — patrz `PROGRESS.md`).

## Zasady

- Tylko własne zrzuty ekranu z działającej aplikacji (albo zrzuty raportów/narzędzi).
- **Zero sekretów i danych osobowych na zrzucie:** zasłoń klucze API, pełne ścieżki z nazwiskiem użytkownika, prywatne treści rozmów, jeśli nie chcesz ich publikować.
- Preferowany format PNG; kompresja bez widocznej utraty jakości.
- Zrzut opisuje, **co pokazuje** i **które zadanie z checklisty** potwierdza.

## Indeks

| Plik | Etap | Data | Co pokazuje | Powiązane zadania |
|---|---|---|---|---|
| [`M1-01-panel-start.png`](M1-01-panel-start.png) | M1.1 | 2026-12-28 | Panel startowy: karty Arima Kana (Live2D) i Kurose Shiori (VRM 3D), badge języków/LLM/głosu, sekcja Silniki (LLM/TTS/ASR wszystkie „gotowe”) i Autonomia | `UI-01`, `UI-02`, `PACK-03`, `PACK-04`, `UI-10` |
| [`M1-02-overlay-kana-greeting.png`](M1-02-overlay-kana-greeting.png) | M1.1 | 2026-12-28 | Overlay z Kana (sample Live2D Haru) i dymkiem powitalnym po angielsku w trakcie odtwarzania japońskiego głosu (Qwen3-TTS, Ono_Anna) | `OVL-01`, `L2D-02`…`L2D-06`, `TTS-09`, `TURN-06` |
| [`M1-03-overlay-kana-idle.png`](M1-03-overlay-kana-idle.png) | M1.1 | 2026-12-28 | Overlay w spoczynku (bez dymka) — przezroczyste tło złożone na ciemnym gradiencie tylko do prezentacji | `OVL-01`, `L2D-03` |
| [`M1-04-overlay-kana-chat.png`](M1-04-overlay-kana-chat.png) | M1.1 | 2026-12-28 | Odpowiedź Kany na wiadomość tekstową: pełny angielski dymek („Oh, you were glued to that computer again?”), pasek postępu linii, japoński głos odtwarzany równolegle | `TURN-03`…`TURN-07`, `L2D-04` |
| [`M1-05-panel-memory.png`](M1-05-panel-memory.png) | M1.2 | 2026-12-28 | Ustawienia postaci → Pamięć: stan relacji (sympatia/zaufanie/irytacja/energia/nastrój), fakty (imię Łukasz, herbata, zmęczenie), edycja/usuwanie, reset | `MEM-01`…`MEM-10`, `UI-04` |
| [`M1-06-overlay-shiori-vrm-greeting.png`](M1-06-overlay-shiori-vrm-greeting.png) | M1.3 | 2026-12-28 | Przełączenie na drugą postać (Kurose Shiori) — awatar VRM 3D (VRoid AvatarSample_A) z powitaniem po japońsku i angielskim dymkiem | `VRM-01`…`VRM-07`, `UI-05`, `PACK-04` |
| [`M1-07-panel-switched-to-shiori.png`](M1-07-panel-switched-to-shiori.png) | M1.3 | 2026-12-28 | Panel po przełączeniu: aktywna Shiori (VRM 3D), Kana nieaktywna; statusy i autonomiczne logi | `UI-05`, `PACK-02` |
| [`M1-08-panel-global-settings.png`](M1-08-panel-global-settings.png) | M1.1 | 2026-12-28 | Ustawienia globalne → Ogólne: język dymka, język ASR, klawisz PTT, opis działania | `UI-03`, `UI-10` |
| [`M1-09-panel-chat.png`](M1-09-panel-chat.png) | M1.1 | 2026-12-28 | Panel w trakcie rozmowy (stan „po chacie”) — układ kart i silników bez zmian | `UI-01` |

> Uwaga: zrzuty `M1-02`, `M1-03`, `M1-04`, `M1-06` to zrzuty overlayu z kanałem alfa złożone na ciemnym tle. Surowe pliki z automatyzacji (w tym `events.json` z pełnym zapisem zdarzeń WS) są generowane lokalnie do katalogu wskazanego przez `CHARMY_SHOT_DIR` i nie są commitowane (zawierają treści rozmów).
