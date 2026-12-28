# Charmy Core (`services/core`)

Rdzeń Charmy w Pythonie 3.12 (`uv`): serwer WebSocket (FastAPI) dla panelu i overlayu,
orkiestrator tur, providerzy LLM (Ollama, OpenCode Go, mock), pamięć SQLite per companion,
ładowanie paczek, reakcje na interakcje, autonomia oraz klient TTS/ASR.

## Uruchomienie

Z katalogu głównego repozytorium:

```bash
uv sync --project services/core
uv run --project services/core charmyd
```

`charmyd` nasłuchuje na `127.0.0.1` (port losowy lub `CHARMY_CORE_PORT`), zapisuje
`data/runtime.json` (`{"port", "token", "pid"}`, tryb `0600`) i usuwa go przy czystym zamknięciu.
Endpointy: `GET /health` → `{"ok": true, "name": "charmy-core", "version": "0.1.0"}`,
`WS /ws` (handshake `hello` z tokenem → `init`; zły token zamyka połączenie kodem `4401`).
Protokół komunikatów: `.docs/CONTRACT.md` §3.

## Testy

```bash
uv run --project services/core pytest
```

Testy używają tymczasowych katalogów danych/paczek oraz providera `mock` — nie wymagają
Ollamy, klucza OpenCode ani workera TTS (worker TTS jest testowany na atrapie w `/tmp`).

## Zmienne środowiskowe

| Zmienna | Domyślnie | Znaczenie |
|---|---|---|
| `CHARMY_DATA_DIR` | `<repo>/data` | katalog danych runtime (settings, secrets, pamięć, logi) |
| `CHARMY_REPO_ROOT` | katalog 2 poziomy nad `services/core` | katalog repo (ścieżki względne paczek, TTS) |
| `CHARMY_PACKS_DIR` | `<repo>/packs/companions` | katalog paczek companionów |
| `CHARMY_CORE_PORT` | `0` (losowy) | port serwera na `127.0.0.1` |
| `CHARMY_TTS_DISABLE` | `0` | `1` wyłącza worker TTS (`audio.none` z `tts_unavailable`) |
| `CHARMY_AUTONOMY_DISABLE` | `0` | `1` wyłącza pętlę autonomii |
| `CHARMY_AUTONOMY_TICK_S` | `20` | interwał pętli autonomii (s) |
| `CHARMY_AUTONOMY_STARTUP_DELAY_S` | `4` | opóźnienie triggera `startup` (s) |
| `CHARMY_OLLAMA_BASE_URL` | `http://127.0.0.1:11434` | bazowy URL Ollama (OpenAI-compatible `/v1`) |
| `CHARMY_TTS_START_TIMEOUT_S` / `CHARMY_TTS_TIMEOUT_S` | `150` / `180` | limity startu i syntezy workera TTS (s) |
| `CHARMY_ASR_MODEL` | `small` | model `faster-whisper` (gdy pakiet zainstalowany) |
| `CHARMY_MOCK_AUTONOMY_SPEAK` | `0` | `1` = mockowy dyrektor autonomii mówi (do testów ręcznych) |

Opcjonalne zależności (`faster-whisper` dla ASR, `fastembed` dla embeddingów pamięci) nie są
wymagane — rdzeń degraduje się łagodnie (ASR zwraca `error` z `asr_unavailable`, pamięć działa na FTS5).

## Struktura

- `charmy_core/server.py` + `cli.py` — FastAPI, WS, handshake, `charmyd`
- `charmy_core/orchestrator.py` — stan, tury (tekst/PTT/greeting/reakcje/autonomia/test TTS), obsługa komunikatów WS
- `charmy_core/packs.py` — ładowanie i walidacja `packs/companions/<id>/` (`pack.yaml`, `persona.md`, `examples.jsonl`, `events.yaml`)
- `charmy_core/settings.py` — scalanie ustawień (defaults → pack → `data/settings.json` → `data/companions/<id>/settings.json`), whitelisty patchy, sekrety `0600`
- `charmy_core/prompts.py` + `parser.py` — budowa promptów (persona, few-shot, stan, pamięć, historia ≤12 tur, czas) i odporny parser JSON Lines
- `charmy_core/llm.py` — `ollama`, `opencode-go`, `mock` za wspólnym interfejsem (streaming SSE, `llm.test`, mapowanie błędów)
- `charmy_core/memory.py` — SQLite (WAL) per companion: `sessions`, `turns`, `facts`, `episodes`, `open_loops`, `state` + FTS5; dedupe/sprzeczności faktów, retrieval, ekstrakcja z LLM
- `charmy_core/autonomy.py` — pętla, triggery (`startup`, `return`, `idle`, `late_night`, `active_app`, `open_loop`), cooldowny, budżety, DND/mute, dyrektor LLM, log `autonomy.jsonl`
- `charmy_core/tts.py` — leniwy spawn `uv run --project services/tts-qwen python worker.py ...`, `/health`, `/synthesize`, `/unload`
- `charmy_core/asr.py` — opcjonalny `faster-whisper`
- `charmy_core/hub.py` — kolejki per klient i broadcast

## Notatki projektowe

- **Tury:** nowe `user.text`/`ptt.audio` anuluje bieżącą turę (nowy `turnId`); autonomiczne
  i reakcyjne tury nie przerywają tury użytkownika (są pomijane/odkładane).
- **Kolejność zdarzeń tury:** `state: thinking` → (`state: speaking` → `utterance.line` → `audio.line`/`audio.none`)×N → `utterance.end` → `state: idle`.
  `error` przy błędzie LLM poprzedza `utterance.end`; błąd TTS nie przerywa tury.
- **Fallback LLM:** gdy `opencode-go` zawiedzie przed pierwszym chunkiem, a `llm.fallbackEnabled` jest włączone,
  następuje jedna ponowna próba przez `ollama` z `llm.fallbackModel` (domyślnie `mistral:latest`) + `toast: warn`.
- **Pamięć:** sprzeczny fakt z tym samym `subject`+`predicate` zamyka stary wpis (`valid_to`) i dodaje nowy;
  identyczny fakt tylko podbija `confidence`. Retrieval miesza FTS5/LIKE, świeżość, ważność i pewność; embeddingi
  (`fastembed`) są opcjonalne. Ekstrakcja działa w tle po turze z timeoutem i cichym niepowodzeniem.
- **Interakcje:** warianty z `events.yaml` bez natychmiastowych powtórek, cooldown per klucz; `pat` w cooldownie
  wysyła tylko `expression`. Tura reakcji ma `turnId` `react-<n>`.
- **Powitanie:** pierwsze `stage.ready` po aktywacji wysyła `greeting` jako `greet-<n>` i wyłącza trigger `startup`.
- **Autonomia:** domyślna cisza; dyrektor LLM zwraca `{"speak": false, "reason": ...}` albo `{"speak": true, "lines": [...]}`.
  Budżety godzinowy/dzienny w `settings.autonomy` (domyślnie 3/h, 12/dzień). Każda decyzja → `autonomy.decision` + `data/logs/autonomy.jsonl`.
- **Logi:** `data/logs/core.log` (stderr tylko WARNING+), `latency.jsonl` (ms względem startu tury: `t_llm_first`,
  `t_first_line`, `t_tts_first`, `t_audio_sent`, `t_end`), `autonomy.jsonl`. Sekrety nigdy nie trafiają do logów ani snapshotu.
- **TTS:** worker startuje leniwie przy pierwszej syntezie (`uv run --project services/tts-qwen python services/tts-qwen/worker.py --host 127.0.0.1 --port <port>`,
  cwd = repo root; ścieżka skryptu jest względem repo, bo `uv run --project` nie zmienia cwd); przy zmianie postaci z innym profilem/głosem wołane jest `/unload`.
  `tts.test` zwraca `tts.test.result`, a przy sukcesie emituje dodatkowo normalną linię z `turnId` `tts-test-<n>`.
- **Ollama:** żądania zawierają `options.num_predict`, `max_tokens` oraz `reasoning_effort: "none"` – modele „myślące”
  (np. `gemma-4-abliterated`) nie zużywają wtedy całego limitu tokenów na reasoning i zwracają treść w `content`.
- **Opcjonalne zależności:** `uv sync --project services/core --extra asr` (faster-whisper) lub `--extra embeddings` (fastembed).
  Gdy `fastembed` jest zainstalowany, model embeddingów ładuje się leniwie przy pierwszym epizodzie (pierwsze użycie może pobrać model).
