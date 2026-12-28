# Kontrakt integracyjny (Core ↔ Desktop ↔ TTS worker ↔ Paczki)

Wersja 0.14 · 2026-12-28 · źródło prawdy dla równoległej implementacji modułów. Zmiany 0.2: `llm.models`/`llm.models.result`, drugi worker TTS (VoxCPM2) + cache dyskowy, `pat` wyprzedzający reakcję na `poke`. Zmiany 0.3: strumieniowe audio linii dla VoxCPM2 (`audio.stream.start` / `audio.stream.chunk` / `audio.stream.end` / `audio.stream.error`) zamiast `audio.line`; `CHARMY_TTS_STREAM=0` wyłącza streaming. Zmiany 0.4: NFR-01 — wyłączanie ukrytego rozumowania w OpenCode Go + reguła krótkiej pierwszej linii; M2-05 — refy emocji VoxCPM2 wybierane po `emotion` linii. Zmiany 0.5: M3-07/M3-08 — `diagnostics.get`, `diagnostics.exportLogs`, `memory.backup`, `memory.import` + wyniki `diagnostics.result`, `diagnostics.export.result`, `backup.result`, `backup.import.result`; M2-06 — zdarzenie `aizuchi` (natychmiastowy backchannel z banku klipów); `CHARMY_GPU_PROBE=0`, `CHARMY_AIZUCHI=0`. Zmiany 0.6: M3-01 — `packs.list`, `pack.export`, `pack.inspect`, `pack.import` + wyniki; format ZIP paczki companiona (§5.6) z blokadą prywatnych głosów. Zmiany 0.7: M3-02 — `persona.get`, `persona.preview`, `persona.test`, `persona.save` + wyniki; format i walidacja edytora persony (§5.7). Zmiany 0.8: M3-03 — `avatar.models` → `avatar.models.result` (katalog mapowań awatarów z `avatar-mappings.json` + pliki modeli, §5.8). Zmiany 0.9: M3-04 — `voice.prepare`, `voice.test`, `voice.save` + wyniki; kreator głosu (normalizacja klipu, auto-transkrypt, test syntezy, profil głosu, §5.9); limit wiadomości WS 32 MiB. Zmiany 0.10: M2-04 — stany postaci: nastrój wyprowadzany ze stanu relacji (`mood` w `memory.snapshot`), sekcja nastroju w promptcie (ton, długość, wyraz twarzy, intensywność) i deterministyczny wpływ na odpowiedź (§5.10). Zmiany 0.11: M3-06 — integracja z pulpitem (XDG `.desktop`, ikona, autostart) + IPC Electrona `autostart:get`/`autostart:set`; pakowanie AppImage/deb (electron-builder) z runtime w `resources/root` i katalogiem użytkownika `~/.local/share/charmy` (§6.1). Zmiany 0.12: M2-07 — pamięć v2: wagi/wygaszanie, sprzeczności z historią, konsolidacja nocna (`memory.consolidate` → `memory.consolidated.result`, broadcast `memory.consolidated`), otwarte wątki w autonomii; nowe pola `memory.snapshot` i migracja SQLite `user_version` 1 → 2 (§5.11). Zmiany 0.13: M2-08 — autonomia v2: dyrektor z historią decyzji (`autonomy.snapshot.history`), tryby skupienia (`autonomy.focusMode`), minimalny odstęp odzywek (`autonomy.minGapS`), trigger `idle` 7 min po ostatniej wiadomości (§5.12). Zmiany 0.14: M3-10/M3-11 — `pack.create` → `pack.create.result` (kreator nowej postaci) + przebudowa UI panelu (styl Wuthering Waves: Terminal, Panel administracyjny, karty rezonatorów, kreator postaci). Jeśli kod musi odejść od kontraktu — zmieniamy ten plik i informujemy w `PROGRESS.md`.

## 1. Katalogi i własność

| Katalog | Zawartość | Właściciel |
|---|---|---|
| `services/core/` | Rdzeń Python: WS, orkiestrator, LLM, pamięć, paczki, autonomia, klient TTS/ASR, testy | moduł Core |
| `services/tts-qwen/` | Worker TTS (Qwen3-TTS), własne env `uv` | moduł TTS |
| `services/tts-voxcpm/` | Worker TTS (VoxCPM2) + `bench.py`, własne env `uv` | moduł TTS |
| `tools/voice/` | Skrypty bake-offu, prep_ref | moduł TTS |
| `tools/evals/` | Harness ewaluacji persony (M2-03) | moduł QA |
| `packs/companions/<id>/` | `pack.yaml`, `persona.md`, `examples.jsonl`, `events.yaml` | moduł Packs |
| `apps/desktop/` | Electron + React (panel, overlay, sceny, audio) | Desktop |
| `data/` | lokalne dane (runtime, DB, logi, głosy, modele); **poza git** | runtime |
| `.docs/` | dokumentacja, plan, checklista, screenshoty | prowadzący |

## 2. Pliki runtime

- `data/runtime.json` — Core zapisuje po starcie: `{"port": <int>, "token": "<hex>", "pid": <int>}` (0600). Usuwa przy czystym zamknięciu.
- `data/settings.json` — ustawienia globalne.
- `data/secrets.json` — `{"opencodeApiKey": "..."}` (0600, nigdy do logów).
- `data/companions/<id>/settings.json` — nadpisania per postać.
- `data/companions/<id>/memory.db` — pamięć (SQLite).
- `data/logs/` — `core.log`, `latency.jsonl`, `autonomy.jsonl`.
- `data/voices/<voice-profile>/` — klipy referencyjne (opcjonalne, poza repo).
- `data/tts-cache/` — cache dyskowy wygenerowanych linii TTS (WAV, poza repo).

Env Core: `CHARMY_DATA_DIR` (domyślnie `<repo>/data`), `CHARMY_REPO_ROOT` (domyślnie katalog 2 poziomy nad `services/core`), `CHARMY_TTS_DISABLE=1` (wyłącza workery TTS), `CHARMY_AUTONOMY_DISABLE=1` (wyłącza pętlę autonomii; do testów), `CHARMY_TTS_CACHE=0` (wyłącza cache dyskowy TTS), `CHARMY_TTS_STREAM=0` (wyłącza strumieniowanie audio VoxCPM2 — Core wraca do `audio.line` z pełnym WAV), `CHARMY_THINKING_DISABLED=0` (wyłącza `thinking: {"type": "disabled"}` w wywołaniach OpenCode Go), `CHARMY_GPU_PROBE=0` (wyłącza sondę `nvidia-smi` w diagnostyce), `CHARMY_AIZUCHI=0` (wyłącza natychmiastowe aizuchi).

## 3. WebSocket Core

- Core: HTTP `127.0.0.1:<port>` (losowy port), `GET /health` → `{"ok": true, "name": "charmy-core", "version": "0.1.0"}`; WS `ws://127.0.0.1:<port>/ws`.
- Koperta: `{"type": "<str>", "payload": { ... }}` (bez `id`).
- Handshake: klient wysyła `hello` `{"token": "<z runtime.json>"}`. Zły token → zamknięcie kodu 4401. Po poprawnym `hello` Core wysyła `init`. Wielu klientów (panel + overlay) dozwolonych; broadcast do wszystkich.
- Klient może wysyłać `ping` → Core odpowiada `pong` `{}`.

### 3.1. Komunikaty klient → Core

| type | payload | opis |
|---|---|---|
| `hello` | `{token}` | autoryzacja |
| `user.text` | `{text, companionId?}` | wiadomość tekstowa (companionId opcjonalny = aktywna postać) |
| `ptt.audio` | `{audioBase64, mime: "audio/wav", companionId?}` | nagranie PTT (WAV PCM16 mono 16 kHz); Core transkrybuje i kontynuuje jak `user.text` |
| `companion.activate` | `{companionId}` | przełączenie aktywnej postaci (stan, pamięć, LLM — bez restartu) |
| `settings.update` | `{scope: "global"\|"companion", companionId?, patch}` | częściowy patch; Core scala i broadcastuje `snapshot` |
| `apikey.set` | `{provider: "opencode", key}` | zapis klucza do `data/secrets.json` |
| `interaction` | `{companionId?, kind, zone?}` | `kind`: `poke`\|`pat`\|`drag_start`\|`drag_end`; `zone`: `head`\|`cheek`\|`body` |
| `stage.ready` | `{companionId, renderer, model}` | overlay załadował scenę; Core może wysłać powitanie |
| `llm.test` | `{provider, model, apiKey?}` | test połączenia (bez zapisu klucza) |
| `llm.models` | `{provider?}` | lista modeli providera (OpenCode Go: `/v1/models`) |
| `tts.test` | `{companionId?, text?}` | test syntezy głosu aktywnej/podanej postaci |
| `memory.query` | `{companionId?}` | prosi o `memory.snapshot` |
| `memory.delete` | `{companionId?, kind, id}` | `kind`: `fact`\|`episode`\|`loop`; usuwa wpis |
| `memory.edit` | `{companionId?, kind, id, patch}` | edycja pól wpisu (np. `value`, `summary`, `text`) |
| `memory.reset` | `{companionId?, scope: "state"\|"all"}` | reset stanu relacji albo czyszczenie całej pamięci |
| `memory.consolidate` | `{companionId?}` | ręczna konsolidacja pamięci postaci (wygaszanie wag, sprzątanie, scalanie epizodów/wątków, wygaszanie zaległych wątków) → broadcast `memory.snapshot` + `memory.consolidated.result` |
| `diagnostics.get` | `{}` | diagnostyka + lista backupów → `diagnostics.result` |
| `diagnostics.exportLogs` | `{}` | pakuje logi z `data/logs` do ZIP w `data/exports` z redakcją sekretów → `diagnostics.export.result` |
| `memory.backup` | `{}` | backup pamięci wszystkich postaci do `data/backups/memory-*.json` → `backup.result` |
| `memory.import` | `{file}` | import backupu z `data/backups` (nazwa pliku, bez ścieżek); zastępuje pamięć postaci z backupu → `backup.import.result` + broadcast `memory.snapshot` |
| `packs.list` | `{}` | lista paczek companionów (podsumowania do panelu) → `packs.list.result` |
| `pack.export` | `{companionId?}` | eksport paczki do ZIP w `data/exports/packs/` (bez prywatnych głosów) → `pack.export.result` |
| `pack.inspect` | `{fileName?, dataBase64}` | walidacja i podgląd paczki ZIP bez zapisu → `pack.inspect.result` |
| `pack.import` | `{fileName?, dataBase64, overwrite?}` | instalacja paczki w `packs_dir/<id>` (wymaga `overwrite: true` gdy id istnieje) → `pack.import.result` + broadcast `snapshot` |
| `pack.create` | `{id, name, tagline?, adult?, relationship?, avatar?, voice?, llm?, bubble?, autonomy?, persona?, personaText?, greeting?, examples?, overwrite?}` | kreator postaci — generuje nową paczkę `packs_dir/<id>/` (pack.yaml, persona.md, examples.jsonl, events.yaml), waliduje `load_pack()` i zapisuje atomowo → `pack.create.result` + broadcast `snapshot` |
| `persona.get` | `{companionId?}` | odczyt persony/przykładów/limitów z paczki → `persona.result` |
| `persona.preview` | `{companionId?, name?, tagline?, personaText, examples, testText?}` | buduje prompt systemowy z draftu (offline) + statystyki → `persona.preview.result` |
| `persona.test` | `{companionId?, name?, tagline?, personaText, examples, testText?}` | wysyła testową wiadomość przez skonfigurowany mózg postaci z draftem (nic nie zapisuje) → `persona.test.result` |
| `persona.save` | `{companionId?, name, tagline, personaText, examples}` | waliduje i zapisuje personę/przykłady/nazwę/tagline do paczki (backup + rollback) → `persona.save.result` + broadcast `snapshot` |
| `avatar.models` | `{}` | katalog mapowań awatarów Live2D/VRM + pliki modeli → `avatar.models.result` |
| `voice.prepare` | `{audioBase64, fileName?, companionId?, language?: "auto"\|"ja"\|"pl"\|"en"}` | normalizuje klip referencyjny (cisza −45 dB, loudnorm −18 LUFS, 24 kHz mono PCM16), tworzy szkic `data/voice-drafts/<draftId>/` (TTL 24 h) i próbuje auto-transkryptu ASR → `voice.prepare.result` |
| `voice.test` | `{companionId?, draftId, transcript?, engine?: "qwen3-tts"\|"voxcpm2", text?}` | syntetyzuje próbkę trybem klonowania z klipu szkicu (bez zapisu w historii/pamięci; domyślne zdanie testowe `こんにちは、ちゃんと聞こえてる？`) → `voice.test.result` |
| `voice.save` | `{companionId?, draftId, profileId, name?, engine, transcript}` | zapisuje profil głosu do `data/voices/<profileId>/` (backup przy nadpisaniu), ustawia tryb `clone` z tym profilem i silnikiem dla postaci, broadcast `snapshot` → `voice.save.result` |
| `context.update` | `{idleSeconds, activeApp?, activeTitle?, music?}` | kontekst z Electrona (co ~15 s); używany przez autonomię |
| `autonomy.dnd` | `{minutes}` | DND na N minut (0 = wyłącz) |
| `autonomy.mute` | `{muted}` | wyciszenie mowy autonomicznej |
| `playback` | `{companionId, lineId, event}` | informacyjnie (start/end) |

### 3.2. Komunikaty Core → klient

| type | payload | opis |
|---|---|---|
| `init` | `{version, snapshot, health}` | odpowiedź na `hello` |
| `snapshot` | `{activeCompanionId, companions, settings, autonomy}` | pełny stan po każdej zmianie |
| `state` | `{companionId, state}` | `idle`\|`listening`\|`transcribing`\|`thinking`\|`speaking` |
| `transcript` | `{companionId, turnId, text, lang}` | wynik ASR (tylko po `ptt.audio`) |
| `utterance.line` | `{turnId, companionId, lineId, index, ja, gloss, emotion, intensity, motion}` | linia odpowiedzi; `lineId` unikalny w obrębie turnu (np. `<turnId>-0`) |
| `audio.line` | `{turnId, companionId, lineId, format: "wav", dataBase64}` | WAV (PCM16) dla linii; zawsze po `utterance.line`; używane dla Qwen3-TTS albo gdy streaming jest wyłączony |
| `audio.stream.start` | `{turnId, companionId, lineId, format: "pcm16", sampleRate, channels, engine}` | początek strumienia audio linii (VoxCPM2); po `utterance.line`, zamiast `audio.line` |
| `audio.stream.chunk` | `{turnId, lineId, seq, dataBase64}` | kolejny fragment PCM16 LE mono (base64); pierwszy chunk jest sygnałem startu odtwarzania i pokazania dymku w desktopie |
| `audio.stream.end` | `{turnId, companionId, lineId, audioSeconds, chunks, cached}` | koniec strumienia linii; `cached: true` = odtworzenie z cache dyskowego (jeden chunk z całym PCM) |
| `audio.stream.error` | `{turnId, companionId, lineId, reason}` | błąd strumienia (brak chunków audio lub błąd workera); desktop przechodzi na sam dymek (fallback) |
| `audio.none` | `{turnId, companionId, lineId, reason}` | gdy TTS nie jest dostępny (desktop pokazuje sam dymek) |
| `utterance.end` | `{turnId, companionId}` | koniec turnu (wszystkie linie wysłane) |
| `expression` | `{companionId, emotion, intensity, motion?}` | reakcja bez mowy (np. `pat` bez linii) |
| `error` | `{code, message, hint?, turnId?}` | błąd; desktop pokazuje toast |
| `toast` | `{level: "info"\|"warn"\|"error", message}` | komunikat informacyjny |
| `llm.test.result` | `{ok, detail, latencyMs?}` | odpowiedź na `llm.test` |
| `llm.models.result` | `{provider, ok, models, detail?}` | odpowiedź na `llm.models`; `models` to lista identyfikatorów |
| `tts.test.result` | `{ok, detail, latencyMs?}` | odpowiedź na `tts.test`; desktop gra audio, jeśli przyszło jako `utterance.line`/`audio.line` z turnId `tts-test-*` |
| `memory.snapshot` | `{companionId, facts, episodes, loops, state, mood, consolidation, contradictions}` | odpowiedź na `memory.query` i po zmianach pamięci; `mood` = `{key, label, tone, maxLines, neutralEmotion, preferEmotions[], avoidEmotions[], intensityScale, motionHint}` (M2-04, §5.10); `facts[i]` ma dodatkowo `weight`, `effectiveWeight`, `access_count`, `last_accessed`, `superseded_by`, `closed_reason`; `episodes[i]` — `weight`, `effectiveWeight`, `access_count`, `last_accessed`; `loops[i]` — `last_mentioned_at`, `mention_count`; `consolidation` = `{lastConsolidation, lastDecayAt, consolidationCount, lastReport}`; `contradictions` = lista `{subject, predicate, active, previous[], count}` (M2-07, §5.11) |
| `autonomy.decision` | `{companionId, trigger, speak, reason, at}` | log decyzji autonomii |
| `diagnostics.result` | `{ok, at, app, health, storage, gpu, companions, logs, backups}` | odpowiedź na `diagnostics.get` (patrz §5.5) |
| `diagnostics.export.result` | `{ok, kind: "logs", file, name, sizeBytes, files, skipped, redactions, truncated, createdAt}` lub `{ok:false, kind:"logs", detail}` | wynik eksportu logów |
| `backup.result` | `{ok, kind: "backup", file, name, sizeBytes, exportedAt, companions}` lub `{ok:false, kind:"backup", detail}` | wynik `memory.backup`; `companions[cid] = {facts, episodes, loops, turns}` |
| `backup.import.result` | `{ok, kind: "import", file, name, imported, skipped}` lub `{ok:false, kind:"import", file?, detail}` | wynik `memory.import`; `imported[cid] = {facts, episodes, loops, turns, state}` |
| `packs.list.result` | `{ok, packs, exportsDir: "exports/packs"}` | odpowiedź na `packs.list`; `packs[i] = {id, name, tagline, adult, relationship, avatar, voice: {profile, engine, mode, placeholderVoice, privateVoice}, llm, bubbleLanguage, personaChars, examplesCount, files}` |
| `pack.export.result` | `{ok, kind: "pack_export", companionId, name, file: "exports/packs/…zip", sizeBytes, files, privateVoiceStripped, privateVoiceFields, warnings, exportedAt}` lub `{ok:false, companionId, detail, code?}` | wynik eksportu paczki |
| `pack.inspect.result` | `{ok, kind: "pack_inspect", source, id, name, tagline, adult, relationship, avatar, voice, llm, bubble, autonomy, hasGreeting, personaChars, examplesCount, reactionsCount, files, privateVoiceStripped, existing, warnings, needsOverwrite}` lub `{ok:false, detail, code?, problems?}` | podgląd paczki przed importem |
| `pack.import.result` | `{ok, kind: "pack_import", id, name, overwritten, files, privateVoiceStripped, warnings}` lub `{ok:false, detail, code?, needsOverwrite?, problems?}` | wynik importu; kody błędów m.in. `pack_exists`, `pack_invalid`, `private_voice`, `pack_too_large` |
| `pack.create.result` | `{ok, kind: "pack_create", id, name, tagline, overwritten, files, warnings, personaChars, examplesCount, avatar, voice, llm}` lub `{ok:false, kind:"pack_create", detail, code?, needsOverwrite?, problems?}` | wynik kreatora postaci; kody błędów m.in. `pack_exists`, `pack_invalid` |
| `persona.result` | `{ok, kind: "persona", companionId, name, tagline, personaText, examples, limits}` lub `{ok:false, detail, code?}` | odpowiedź na `persona.get`; `limits = {maxPersonaChars, maxExamples, maxLines, maxNameChars, maxTaglineChars, emotions, motions}` |
| `persona.preview.result` | `{ok, kind: "persona_preview", companionId, systemPrompt, systemChars, approxTokens, personaChars, personaIncludedChars, personaTruncated, examplesCount, examplesIncluded, examplesTruncated, testText, limits}` lub `{ok:false, detail, problems?}` | podgląd promptu z draftu (walidacja miękka: pozwala na > 20 000 znaków persony i raportuje `personaTruncated`) |
| `persona.test.result` | `{ok, kind: "persona_test", companionId, provider, model, userText, lines, jsonOk, raw, latencyMs, systemChars}` lub `{ok:false, detail, code?, problems?}` | wynik testu promptu (limit 45 s; nic nie trafia do pamięci/historii) |
| `persona.save.result` | `{ok, kind: "persona_save", companionId, name, tagline, personaChars, examplesCount, personaFile, examplesFile, backup, savedAt}` lub `{ok:false, detail, code?, problems?}` | wynik zapisu persony do paczki |
| `avatar.models.result` | `{ok, kind: "avatar.models", source, models, errors}` lub `{ok:false, kind:"avatar.models", detail, code}` | odpowiedź na `avatar.models`; `models[i]` = wpis z `avatar-mappings.json` + `{key, available, files: [{name, path, sizeBytes}], filesBytes, emotionsCount, motionsCount}`; `errors` = lista braków (np. brak pliku modelu, brak emocji/ruchu/strefy) |
| `voice.prepare.result` | `{ok:true, kind:"voice_prepare", draftId, sourceName, durationS, originalDurationS, trimmedS, sampleRate:24000, channels:1, rmsDb, peakDb, sizeBytes, warnings[], refWavBase64, transcript, transcriptLang, asrError}` lub `{ok:false, kind:"voice_prepare", detail, code, hint?}` | odpowiedź na `voice.prepare`; `refWavBase64` = znormalizowany WAV (podgląd/odsłuch); `transcript` z ASR (może być pusty, wtedy `asrError` + ostrzeżenie w `warnings[]`); `code` błędu: `voice_empty`, `voice_invalid`, `voice_too_large`, `voice_too_short`, `voice_too_long`, `decode_failed`, `decode_timeout`, `ffmpeg_missing` |
| `voice.test.result` | `{ok:true, kind:"voice_test", companionId, draftId, engine, text, latencyMs, sampleRate, audioSeconds, sizeBytes, wavBase64}` lub `{ok:false, kind:"voice_test", detail, hint?, code?}` | pojedyncza synteza WAV próbki głosu (bez strumienia); `code` np. `draft_not_found`, `voice_transcript_empty`, `voice_invalid_engine`, `tts_disabled`, `tts_timeout` |
| `voice.save.result` | `{ok:true, kind:"voice_save", companionId, profile, applied, warnings[]}` lub `{ok:false, kind:"voice_save", companionId?, detail, code?}` | `profile` = wpis `profile.json` + `refAudio`, `refAudioPath`, `refText`, `backup`, `files`; `applied` = czy ustawienia postaci zaktualizowane; `code`: `draft_invalid`, `draft_not_found`, `voice_invalid_profile`, `voice_reserved_profile`, `voice_invalid_engine`, `voice_transcript_empty`, `voice_transcript_too_long`, `unknown_companion`, `no_companion` |
| `memory.consolidated.result` | `{ok:true, kind:"memory.consolidated", companionId, source:"manual", report, at}` | odpowiedź na `memory.consolidate`; `report` = `{at, elapsedDays, decayed:{facts,episodes}, pruned:{facts,episodes,purgedFacts,cappedEpisodes}, mergedEpisodes, dedupedLoops, expiredLoops, remaining:{factsActive,factsTotal,episodes,loopsOpen}}` |
| `memory.consolidated` | `{companionId, source:"nightly", report, at}` | broadcast po nocnej konsolidacji (raz na dobę po `consolidation_hour`); towarzyszy mu broadcast `memory.snapshot` |
| `aizuchi` | `{companionId, turnId, id, category, text, durationMs, mime: "audio/wav", dataBase64}` | natychmiastowy krótki backchannel z banku (M2-06), wysyłany na początku tury `user.text`/`ptt.audio` przed stanem `thinking` i odpowiedzią; desktop gra go poza kolejką i ucina, gdy rusza właściwa linia; brak banku = brak zdarzenia |
| `pong` | `{}` | odpowiedź na `ping` |

Uwagi:
- Dla jednej linii Core wysyła **albo** `audio.line` (Qwen3-TTS lub `CHARMY_TTS_STREAM=0`), **albo** sekwencję `audio.stream.start` → `audio.stream.chunk`×N → (`audio.stream.end` | `audio.stream.error`). `audio.stream.end` nigdy nie jest wysyłane bez co najmniej jednego chunka — wtedy leci `audio.stream.error`.
- Desktop zaczyna odtwarzać linię strumieniową od pierwszego `audio.stream.chunk` (dymek + lipsync + pasek postępu rosną w trakcie napływu chunków); chunki są planowane bez przerw na osi WebAudio (`AudioBufferSourceNode.start(when)`), a `audio.stream.end` zamyka strumień. `audio.stream.start` samo w sobie nie pokazuje dymku.
- Turny autonomii, powitania i reakcji używają tego samego formatu `utterance.line` / `audio.line` / (`audio.stream.*`) / `audio.none` / `utterance.end` (z `turnId` np. `greet-1`, `auto-3`, `react-5`). Desktop obsługuje je jednolicie.
- `state` dotyczy aktywnej postaci (desktop ignoruje stany innych companionów).
- Powitanie: po `stage.ready` dla aktywnej postaci (raz na aktywację) Core wysyła `greeting` z `pack.yaml` jako turn `greet-<n>` (jeśli autonomia nie jest wyłączona).

### 3.3. Kształt obiektów

**Companion** (w `snapshot.companions[]`):

```json
{
  "id": "kana",
  "name": "Arima Kana",
  "tagline": "Cięty język, duma aktorska i tsundere z miękkim środkiem.",
  "adult": false,
  "relationship": {"mode": "friend", "canon": "arima-kana"},
  "avatar": {"type": "live2d", "model": "haru", "scale": 1.0},
  "voice": {"profile": "kana", "engine": "qwen3-tts", "mode": "placeholder", "placeholderVoice": "ono_anna", "refAudio": null, "refText": null},
  "llm": {"provider": "ollama", "model": "mistral:latest"},
  "bubble": {"language": "en"},
  "autonomy": {"level": "gentle", "triggers": ["startup", "return", "idle", "late_night"]},
  "active": true
}
```

`voice.engine`: `qwen3-tts` (domyślny) albo `voxcpm2`.

**Settings** (`snapshot.settings`):

```json
{
  "bubbleLanguage": "en",
  "pttHotkey": "F9",
  "asrLanguage": "auto",
  "llm": {"fallbackEnabled": true},
  "opencode": {"hasKey": false, "baseUrl": "https://opencode.ai/inference/go", "apiKeyMasked": ""},
  "autonomy": {"master": true, "dndMinutes": 15},
  "privacy": {"screenCapture": false}
}
```

**Autonomy** (`snapshot.autonomy`): `{"dndUntil": null, "muted": false}`.

**Health** (`init.health`): `{"llm": {"ok": bool, "provider": "...", "model": "...", "detail": "..."}, "tts": {"ok": bool, "detail": "..."}, "asr": {"ok": bool, "detail": "..."}}`.

**Memory snapshot**: `{"companionId": "kana", "facts": [{"id": 1, "subject": "user", "predicate": "name", "value": "Łukasz", "importance": 0.9, "valid_to": null, "created_at": "..."}], "episodes": [{"id": 1, "ts": "...", "summary": "...", "valence": 0.3, "importance": 0.6}], "loops": [{"id": 1, "text": "...", "due_at": null, "status": "open"}], "state": {"affinity": 0.5, "trust": 0.5, "annoyance": 0.1, "energy": 0.7, "valence": 0.1}}`.

### 3.4. Limity i zachowanie

- `user.text` / `ptt.audio` w trakcie trwającej tury: anuluj bieżącą turę (nowy `turnId`) i zacznij nową.
- `interaction`: podczas aktywnej tury użytkownika nowe interakcje są ignorowane, z wyjątkiem `pat` (3 szybkie kliknięcia w głowę/policzek w 1,6 s), które może wyprzedzić trwającą reakcję `react-*` na pierwszego `poke` — anuluje ją i odtwarza własną reakcję.
- Błąd LLM: `error` + `state: idle` + `utterance.end` (jeśli turn był rozpoczęty).
- Brak TTS: każda linia dostaje `audio.none` z `reason` (np. `"tts_unavailable"`, `"tts_error"`), turn kończy się normalnie.
- Odpowiedź LLM zawsze przechodzi przez parser linii (`ja`, `gloss`, `emotion`, `intensity`, `motion`); fallback tekstowy gdy model nie zwróci JSON.
- Prompt zawiera: zasady formatu i języków (odpowiedź po japońsku, gloss w języku `bubble.language`), personę (≤ 20 000 znaków), przykłady (≤ 20), stan, wybrane wspomnienia, historię (ostatnie ≤ 12 tur), kontekst czasu. Reguła NFR-01: pierwsza linia ma być bardzo krótką, energiczną reakcją (ok. 5–10 morfemów) wypowiadaną od razu, zanim przyjdą kolejne linie.
- OpenCode Go (NFR-01): dla rodzin modeli `deepseek*`, `glm*`, `qwen*`, `mimo*`, `minimax*`, `kimi*` Core wysyła w body `thinking: {"type": "disabled"}` (wyłącza ukryte rozumowanie → szybszy pierwszy token); inne rodziny (claude/gemini/gpt/grok) go nie dostają, bo gateway zwraca 400. Jeśli gateway odrzuci pole błędem 400 ze słowem `thinking`, provider ponawia żądanie bez pola i zapamiętuje model. `CHARMY_THINKING_DISABLED=0` wyłącza mechanizm.
- Pamięć: SQLite per companion; ekstrakcja faktów po turze przez LLM (przy błędzie po prostu pomiń); embeddingi opcjonalne (gdy `fastembed` niedostępny — działa FTS5).
- Autonomia: pętla co ~20 s (env `CHARMY_AUTONOMY_TICK_S`), domyślna cisza; triggery z cooldownami; budżety z ustawień; NIE odzywa się w trakcie tury użytkownika; log do `data/logs/autonomy.jsonl`.

## 4. Pack companiona

`packs/companions/<id>/pack.yaml` — pola wymagane:

```yaml
schema: 1
id: kana
name: "Arima Kana"
tagline: "…"
adult: false
relationship:
  mode: friend            # friend | mentor | romance
  canon: arima-kana       # arima-kana | original
  boundaries: [no-romance, no-sexual-content]
persona:
  file: persona.md
  examples: examples.jsonl
avatar:
  type: live2d            # live2d | vrm
  model: haru             # live2d: haru ; vrm: vrm-sample
  scale: 1.0
voice:
  profile: kana
  engine: qwen3-tts
  placeholder_voice: ono_anna
  ref_audio: null         # ścieżka względem repo lub null
  ref_text: null
llm:
  provider: opencode-go  # domyślnie opencode-go | ollama (opcjonalnie)
  model: deepseek-v4.1-flash
bubble:
  language: en            # en | pl | ja
autonomy:
  level: gentle           # off | gentle | active
  triggers: [startup, return, idle, late_night, active_app]
  apps: []                # klasy okien dla active_app
greeting:
  ja: "……何よ、やっと来たの？"
  gloss: "...What? Finally decided to show up?"
  emotion: teasing
  intensity: 0.5
  motion: greet
```

`examples.jsonl` — każda linia: `{"user": "<wypowiedź użytkownika>", "lines": [{"ja": "...", "gloss": "...", "emotion": "teasing", "intensity": 0.6, "motion": "turn_away"}]}` (10–14 przykładów, w tym 2–3 z wejściem po angielsku i 1–2 po japońsku; `gloss` po angielsku — kontekst polski/angielski; bez treści seksualnych).

`events.yaml`:

```yaml
reactions:
  poke_head:
    cooldown_s: 20
    variants:
      - {ja: "痛っ……何すんのよ！", gloss: "Ow... What do you think you're doing?!", emotion: angry, intensity: 0.8, motion: shake}
  poke_cheek: {cooldown_s: 15, variants: [...]}
  poke_body:  {cooldown_s: 15, variants: [...]}
  pat:        {cooldown_s: 25, variants: [...]}
  drag_start: {cooldown_s: 30, variants: [...]}
  drag_end:   {cooldown_s: 20, variants: [...]}
```

Cooldowny i warianty (min. 3 na klucz) są wymagane dla wszystkich sześciu kluczy.

## 5. TTS workery (Qwen3-TTS, VoxCPM2)

Wybór silnika: pole `voice.engine` w ustawieniach postaci (`qwen3-tts` — domyślne, albo `voxcpm2`). Core trzyma jeden aktywny proces workera: przy zmianie silnika wyładowuje poprzedni model i zatrzymuje proces (zwolnienie VRAM), a nowy worker startuje leniwie przy pierwszej syntezie. `init.health.tts` raportuje oba dostępne workery (`Workery TTS gotowe: qwen3-tts, voxcpm2 …`).

### 5.1. Qwen3-TTS (`services/tts-qwen/`)

- Katalog `services/tts-qwen/` (własne env `uv`, Python 3.12); uruchomienie:
  `uv run --project services/tts-qwen python worker.py --host 127.0.0.1 --port <port>` (cwd = katalog repo).
- `GET /health` → `{"ok": true, "engine": "qwen3-tts", "loaded": bool, "models": {...}}`.
- `POST /synthesize` JSON:
  `{"text": "...", "language": "Japanese", "mode": "custom"|"clone", "speaker": "Ono_Anna", "instruct": null, "ref_audio": "/abs/path.wav", "ref_text": "..."}`
  → `200`, `Content-Type: audio/wav` (PCM16 mono, 24 kHz), nagłówek `X-Synth-Ms`.
  `custom` = Qwen3-TTS CustomVoice (wbudowany głos, np. `Ono_Anna`); `clone` = Qwen3-TTS Base z `ref_audio` + `ref_text` (ścieżka lokalna lub URL; Core podaje ścieżkę).
- Błędy: `4xx/5xx` z JSON `{"detail": "..."}`; ładowanie modeli lazy (pierwszy request może trwać dłużej); opcjonalnie `POST /unload`.
- Worker wybiera model 0.6B (szybkość) albo 1.7B (jakość) przez env `CHARMY_TTS_MODEL`; domyślnie 0.6B.
- Klipy referencyjne i wygenerowane próbki lądują w `data/voices/` (poza repo).

### 5.2. VoxCPM2 (`services/tts-voxcpm/`)

- Katalog `services/tts-voxcpm/` (własne env `uv`, Python 3.12, `voxcpm==2.0.3`, `torch==2.11.0+cu130`); uruchomienie:
  `uv run --project services/tts-voxcpm python services/tts-voxcpm/worker.py --host 127.0.0.1 --port <port>` (cwd = katalog repo).
- `GET /health` → `{"ok": true, "engine": "voxcpm2", "loaded": bool, "models": {...}}`.
- `POST /synthesize` — to samo body co Qwen (`language`, `mode`, `speaker` ignorowany, `instruct` opcjonalny prefiks stylu w nawiasie, `ref_audio`, `ref_text`); model nie ma wbudowanych mówców, więc `placeholder` używa domyślnego `data/voices/placeholder/ref_ja.wav` + transkryptu. Odpowiedź: `audio/wav` PCM16 mono **48 kHz** + nagłówki `X-Synth-Ms`, `X-Gen-Ms`, `X-Clone-Prompt-Ms`, `X-Total-Ms`, `X-Sample-Rate`, `X-Engine: voxcpm2`, `X-Audio-Seconds`.
- `POST /synthesize_stream` — `Transfer-Encoding: chunked`, `Content-Type: application/octet-stream`, nagłówki `X-Charmy-Stream: v1`, `X-Stream-Protocol: charmy-stream-v1`; ciało to protokół `CHARMY_STREAM_V1`: pierwsza linia `CHARMY_STREAM_V1 {json header}\n`, potem ramki `<u8 type><u32 BE length><payload>` (`0x01` PCM16LE mono, `0x02` JSON meta/koniec, `0x03` JSON błąd). Benchmark `bench.py` mierzy TTFA na tym endpoincie.
- `POST /unload` — zwalnia model i cache promptów referencyjnych (VRAM).
- Env: `CHARMY_VOXCPM_MODEL` (domyślnie `openbmb/VoxCPM2`), `CHARMY_VOXCPM_DEVICE`, `CHARMY_VOXCPM_OPTIMIZE`, `CHARMY_VOXCPM_TIMESTEPS` (10), `CHARMY_VOXCPM_CFG_VALUE` (2.0), `CHARMY_VOXCPM_PRELOAD`, `CHARMY_VOXCPM_PLACEHOLDER_AUDIO/TEXT` itd. (pełna lista w docstringu workera).
- `bench.py`: `--suite required|bakeoff`, zapisuje WAV-y, `timings.json` i `report.md` (poza repo, w `data/`).

### 5.3. Cache dyskowy TTS (Core)

- `TTSManager` przed startem workera sprawdza `data/tts-cache/<hash>.wav` (klucz: payload syntezy + `engine` + `CHARMY_TTS_MODEL` + rozmiar/mtime klipu referencyjnego). Trafienie zwraca WAV natychmiast (powitania, reakcje, powtarzane linie).
- **Streaming (VoxCPM2):** `TTSManager.stream(text, voice)` woła `POST /synthesize_stream` workera VoxCPM2, parsuje `CHARMY_STREAM_V1` (nagłówek + ramki) i zwraca zdarzenia `("start", meta)` → `("chunk", pcm16)`×N → `("end", meta)`; po zakończeniu składa PCM w WAV i zapisuje do tego samego cache. Trafienie cache jest zwracane jako `start` + jeden `chunk` (cały PCM) + `end` z `cached: true`, więc klient ma jedną ścieżkę odtwarzania. `CHARMY_TTS_STREAM=0` wyłącza streaming (Core używa wtedy `synthesize()` + `audio.line`).
- `CHARMY_TTS_CACHE=0` wyłącza cache; cache można bezpiecznie wyczyścić (`rm -rf data/tts-cache`).
- Wyniki syntez nadal zapisują się do `data/voices/` (próbki) i `data/tts-cache/` — oba poza repo.

### 5.4. Refy emocji VoxCPM2 (M2-05)

- Po wygenerowaniu placeholderowych refów przez `tools/voice/emotion_refs.py` w `data/voices/placeholder/emotions/` leżą pary `<bucket>.wav` + `<bucket>.txt` (`neutral`, `teasing`, `angry`, `soft`; transkrypt w `.txt`).
- Dla `voice.engine` zawierającego `voxcpm` i bez jawnego klipu użytkownika (`refAudio`/`refText`) Core wybiera ref po `emotion` linii (`build_synthesize_payload(..., emotion=..., data_dir=...)`): `neutral` → `neutral`; `happy`/`teasing`/`surprised` → `teasing` (z fallbackiem do `neutral`); `annoyed`/`angry`/`pout` → `angry`; `soft`/`sad`/`shy` → `soft`; `thinking` → `neutral`. Kubełki i kolejność fallbacków: `EMOTION_REF_BUCKETS` w `services/core/charmy_core/tts.py`.
- Wybrany ref trafia do body workera jako `mode: "clone"`, `ref_audio`, `ref_text`; brak plików = dotychczasowy placeholder (`custom` + `speaker`). Jawny `refAudio` + `refText` (klon z głosu użytkownika) ma zawsze pierwszeństwo.
- Cache dyskowy rozróżnia refy (payload + mtime `ref_audio`), a worker VoxCPM2 trzyma do 4 promptów referencyjnych w pamięci — zmiana emocji nie wymaga `/unload`.

### 5.5. Diagnostyka i backupy (M3-07/M3-08)

- **`diagnostics.result`**: `app = {version, python, platform, uptimeSeconds}`, `health = init.health`, `storage = {dataBytes, ttsCacheBytes, logsBytes, voicesBytes, backupsBytes, exportsBytes}`, `gpu = {available, name?, usedMb?, totalMb?}` (sonda `nvidia-smi`, graceful gdy brak), `companions = [{id, name, facts, activeFacts, episodes, openLoops, dbBytes}]`, `logs = [{name, sizeBytes, modified}]`, `backups = [{file, name, sizeBytes, created, valid, exportedAt?, companions: {cid: {facts, episodes, loops, turns}}, error?}]`.
- **Eksport logów** (`data/exports/logs-<stamp>.zip`): pliki tekstowe z `data/logs` (`logs/<name>`), `manifest.json` (kind `charmy-logs-export`, schema 1, lista plików z liczbą redakcji, `skipped`, `redactions`). Redakcja: znane wartości z `data/secrets.json`/`OPENCODE_API_KEY` → `[REDACTED]`, wzorce `oc_…` → `oc_[REDACTED]`, `sk-…` → `sk-[REDACTED]`, `Bearer <token>` → `Bearer [REDACTED]`, `"opencodeApiKey": "…"` → `"[REDACTED]"`. Pliki > 2 MB: ucinane starsze bajty z markerem. Pliki binarne (np. `ptt-debug.wav`) pomijane i raportowane w `skipped`. `secrets.json` nigdy nie trafia do paczki.
- **Bank aizuchi** (`data/voices/placeholder/aizuchi/<voice_profile>/manifest.json` + `<id>.wav`): `clips = [{id, category, text, file, duration_s}]`; Core (`aizuchi.py`) ładuje tylko istniejące pliki WAV o czasie 0,1–2,2 s (dłuższe/nienazwane poprawnie są pomijane), preferuje kategorię `listening` → `neutral` → … zależnie od trybu (`text`/`ptt`) i nie powtarza tego samego klipu pod rząd. `CHARMY_AIZUCHI=0` wyłącza.
- **Backup pamięci** (`data/backups/memory-<stamp>.json`): `{schema: 1, kind: "charmy-memory-backup", appVersion, exportedAt, companions: {<cid>: {schema: 1, companionId, exportedAt, state, facts[], episodes[], loops[], turns[]}}}`. Import: nazwa pliku musi być basename w `data/backups` (`memory-*.json`, ≤ 20 MB), wersja `schema: 1`, postacie nieznane w tym rdzeniu trafiają do `skipped`; import zastępuje pamięć postaci z backupu (fakty, epizody, wątki, stan, historia tur; FTS5 przebudowywany; embeddingi epizodów nie są eksportowane — odbudują się przy kolejnych ekstrakcjach). Limit listy: 20 najnowszych backupów.

### 5.6. Paczki companionów: eksport/import ZIP (M3-01)

- **Format ZIP** (`data/exports/packs/<id>-<stamp>.zip`): pliki w katalogu głównym ZIP: `manifest.json`, `pack.yaml`, plik persony i przykładów wskazany w `persona.file`/`persona.examples` (płaskie nazwy plików) oraz `events.yaml`. Katalogi, ścieżki (`..`, `/`), pliki spoza manifestu i pliki audio są odrzucane.
- **`manifest.json`**: `{kind: "charmy-pack", schema: 1, appVersion, exportedAt, pack: {id, name, tagline}, files: [{name, sizeBytes, sha256}], privateVoice: {stripped, fields}, note}`. Import weryfikuje `kind`/`schema`, obecność wszystkich plików, rozmiary i SHA-256.
- **Blokada prywatnych głosów:** eksport paczki z klonem głosu (`voice.ref_audio`/`ref_text`) usuwa te pola z eksportowanego `pack.yaml` (→ `null`), oznacza `privateVoice.stripped: true` + `fields` w manifeście i zwraca ostrzeżenie; klipy głosu z `data/voices/` nigdy nie są dołączane. Import paczki z niepustymi `voice.ref_audio`/`ref_text` lub jakimkolwiek plikiem audio w ZIP jest odrzucany kodem `private_voice`.
- **Walidacja treści:** paczka jest walidowana przez `load_pack()` na katalogu tymczasowym (pełna walidacja jak przy starcie rdzenia: schema, id, relationship, persona, examples, avatar, voice, llm, bubble, autonomy, greeting, events). Dodatkowe ostrzeżenia (nie blokują importu): istniejące `id`, relacja `romance`, nieznany lokalny model awatara (dostępne: `live2d/haru`, `vrm/vrm-sample`).
- **Instalacja:** limit ZIP 2 MB / 4 MB po rozpakowaniu / 20 wpisów; zapis atomowy do `packs_dir/<id>` (staging + backup + rollback); import istniejącego `id` wymaga `overwrite: true` (inaczej `pack_exists`, `needsOverwrite: true`); po imporcie Core przeładowuje paczki, broadcastuje `snapshot` i emituje `pack.import.result`. Ustawienia per postać (`data/companions/<id>/settings.json`) i pamięć nie są częścią paczki i zostają zachowane przy nadpisaniu.

### 5.7. Edytor persony (M3-02)

- **Draft** (`persona.preview`/`persona.test`/`persona.save`): `{companionId, name, tagline, personaText, examples: [{user, lines: [{ja, gloss, emotion, intensity, motion}]}]}`. Limity: `name` ≤ 80, `tagline` ≤ 300, `personaText` ≤ `MAX_PERSONA_CHARS` (20 000) znaków, przykłady 1–`MAX_EXAMPLES` (20), linie 1–3, `user` ≤ 500, `ja` ≤ 300, `gloss` ≤ 400, `emotion` ∈ `EMOTIONS`, `intensity` 0–1, `motion` ∈ `MOTIONS` lub `null`. Walidacja zwraca listę problemów per pole („Przykład N, linia M: …”).
- **Podgląd promptu** (`persona.preview`): składa prompt przez `build_chat_messages` na kopii paczki z draftem (bez zapisu), zwraca pełny prompt systemowy + `systemChars`/`approxTokens` (≈ znaki/3) + flagi przycięcia persony/przykładów. Walidacja miękka — pozwala sprawdzić draft z personą > 20 000 znaków (`personaTruncated: true`).
- **Test promptu** (`persona.test`): strumieniuje odpowiedź ze skonfigurowanego providera postaci (`OpenCode Go`/`Ollama`/`mock`) z draftem i wiadomością testową (≤ 500 znaków, domyślnie `Hej, co tam? Opowiedz mi coś krótko.`), parsuje linie tym samym parserem co czat, zwraca `lines`, `jsonOk` (strict JSON Lines), `raw` (≤ 4000 znaków), `latencyMs`, `systemChars`; limit 45 s. Nie zapisuje niczego w pamięci, historii ani cache.
- **Zapis** (`persona.save`): walidacja ostra (jak wyżej), kopia zapasowa plików paczki do `data/backups/packs/<id>-<stamp>/`, atomowy zapis: `persona.file` (personaText + `\n`), `persona.examples` (JSON Lines `{user, lines}`), `pack.yaml` (`name`, `tagline`, reszta bez zmian), następnie `load_pack()` — przy błędzie rollback oryginalnych plików. Po sukcesie Core przeładowuje paczki, broadcastuje `snapshot` i wysyła `persona.save.result` z licznikami i ścieżką backupu. Ustawienia per postać, pamięć i `events.yaml` nie są zmieniane.

### 5.8. Inspektor mapowań awatarów (M3-03)

- **Jedno źródło prawdy:** `apps/desktop/src/shared/avatar-mappings.json` (`schema: 1`, `models: {"<kind>/<model>": {...}}`). Renderer (`live2d.ts`, `vrm.ts`) importuje z niego mapowania emocji (`params` dla Cubism lub `weights` dla ekspresji VRM), `expressionKeys`, `vowelForm`/`visemes`/`vowelToPreset`, czasy trwania ruchów i opisy; panelowy inspektor (`AvatarInspector.tsx`) i Core (`avatar_inspector.py` → `avatar.models.result`) czytają ten sam plik. Zmiana mapowania w JSON zmienia zarówno render, jak i inspektora.
- **Wpis modelu:** `kind`, `model`, `label`, `asset` (ścieżka względem repo), `notes[]`, `emotionFormula`, `neutral` (Live2D), `expressionKeys` (VRM), `emotions: {<emotion>: {description, params|weights}}` (komplet 11 emocji), `motions: {<name>: {durationS, description, mapping}}` (komplet 8 ruchów), `lipSync {description, params[], vowelForm|visemes+vowelToPreset}`, `lookAt {description, params}`, `hitZones {head, cheek, body: {rule, description}}`.
- **Core** (`avatar.models`) dokłada `files[]` (pliki katalogu modelu z `public/avatars/...` + rozmiary), `available`, `filesBytes`, liczniki i `errors[]` przy brakach (brak pliku modelu, brak emocji/ruchu/strefy, zły `lipSync`, zły klucz). Brak/uszkodzony katalog → `avatar.models.result {ok:false, code:"avatar_catalog_invalid"}`.
- **`Stage.getDebugInfo()`** (implementowane przez `Live2DStage` i `VrmStage`): `{kind, model, loaded, parameters[], activeEmotion, activeIntensity, activeTargets, motion, notes}` — Live2D zwraca identyfikatory parametrów Cubism (`coreModel._parameterIds`) i aktualne wartości docelowe `moodTarget(emotion, intensity)` przefiltrowane do istniejących parametrów; VRM zwraca nazwy ekspresji/visemów z `expressionManager` i wagi `exprTarget`.
- **Panel (Ustawienia postaci → Awatar):** podgląd na żywo na `<canvas>` (dynamicznie importowana ta sama klasa sceny co overlay; nowy canvas przy zmianie awatara), przyciski emocji (11) + suwak intensywności + przyciski ruchów (8) + Reset, odczyt aktywnego mapowania (wartości docelowe), tabele: emocje → parametry/wagi, ruchy, lip sync, look-at, strefy dotyku, lista parametrów modelu (live) oraz pliki modelu i notatki. Panel `index.html` ładuje `./vendor/live2dcubismcore.min.js` i pozwala na `'unsafe-eval'` (jak overlay) dla podglądu Live2D.

### 5.9. Kreator głosu (M3-04)

- **Przepływ:** `voice.prepare` (plik audio base64 ≤ 15 MB) → `voice.test` (odsłuch próbki) → `voice.save` (profil + ustawienie postaci). Kreator jest w panelu w zakładce Ustawienia postaci → **Głos** (`VoiceWizard.tsx`).
- **Normalizacja** (`voice_wizard.prepare_clip`, ta sama receptura co `tools/voice/prep_ref.py`): ffmpeg przycina ciszę na początku/końcu (próg −45 dB, ~50 ms paddingu), `loudnorm I=-18 LUFS:TP=-1.5:LRA=11`, konwersja do mono 24 kHz PCM16 WAV. Zwracane metryki: `durationS`, `originalDurationS`, `trimmedS`, `rmsDb`, `peakDb`, `sizeBytes`, `warnings[]` (krótki < 5 s / długi > 15 s / możliwy clipping). Twarde limity: klip po normalizacji 2–30 s; plik ≤ 15 MB; brak ffmpeg → `ffmpeg_missing`.
- **Szkice:** `data/voice-drafts/<draftId>/ref.wav` + `meta.json`; `draftId` = 12 znaków hex; TTL 24 h, maks. 10 szkiców (starsze/nadmiarowe sprzątane przy każdym `voice.prepare`). Nieudane przetwarzanie usuwa katalog szkicu. Plik źródłowy nie jest przechowywany.
- **Auto-transkrypt:** po normalizacji Core wywołuje `ASRService.transcribe(ref.wav, language)` (domyślnie `ja`; `auto`/`pl`/`en` dozwolone). Wynik w `transcript` + `transcriptLang`; brak ASR → `asrError` i ostrzeżenie „wpisz transkrypt ręcznie”. Transkrypt jest edytowalny w panelu i wymagany do zapisu (1–500 znaków, `validate_transcript`).
- **Test syntezy:** `voice.test` buduje głos `{mode: "clone", refAudio: <ścieżka szkicu>, refText: transcript, engine}` i woła `TTSManager.synthesize` (Qwen3-TTS lub VoxCPM2); wynik to WAV base64 + `latencyMs`, `sampleRate`, `audioSeconds`, `sizeBytes`. Nic nie trafia do pamięci, historii ani cache jako tura rozmowy.
- **Profil:** `data/voices/<profileId>/ref_audio.wav`, `ref_text.txt`, `profile.json` (`schema: 1`, `id`, `name`, `engine`, `language: "ja"`, `durationS`, `sampleRate`, `rmsDb`, `transcript`, `sourceName`, `createdAt`, `appVersion`). `profileId` ∈ `^[a-z0-9][a-z0-9_-]{1,31}$`; `placeholder` jest zarezerwowane (`voice_reserved_profile`) — chroni wbudowane refy. Nadpisanie istniejącego profilu tworzy kopię w `data/backups/voices/<profileId>-<stamp>/` i zwraca ostrzeżenie. `voice.save` dodatkowo waliduje profil przez `build_synthesize_payload` (tryb clone) i ustawia postaci `voice.{profile, engine, mode: "clone", refAudio, refText}` (broadcast `snapshot`).
- **Limit WS:** `charmy_core/cli.py` ustawia `ws_max_size=32 MiB`, żeby klip 15 MB (≈ 20 MB base64) zmieścił się w jednej wiadomości.

### 5.10. Stany postaci i nastrój (M2-04)

- **Stan relacji** (tabela `state` w pamięci per postać, 5 wartości 0..1): `affinity` (dom. 0.5), `trust` (0.5), `annoyance` (0.1), `energy` (0.7), `valence` (0.1). Aktualizowany przez ekstrakcję pamięci po turze (`state_delta`, delty ograniczone do ±0.3 na turę) i resetowany `memory.reset {scope:"state"}`.
- **Nastrój** (`charmy_core/character_state.py`, funkcja `derive_mood`): pierwszy pasujący z listy — `irritated` (zirytowana: `annoyance ≥ 0.6` lub `annoyance ≥ 0.45` i `valence ≤ 0.1`), `tired` (zmęczona: `energy ≤ 0.35`), `down` (przygaszona: `valence ≤ 0.05`), `distant` (zdystansowana: `affinity ≤ 0.35`, `trust ≤ 0.4`, `valence ≤ 0.45`), `warm` (ciepła: `affinity ≥ 0.7`, `trust ≥ 0.65`, `valence ≥ 0.35`), `cheerful` (ożywiona: `energy ≥ 0.75`, `valence ≥ 0.35`), `calm` (spokojna — stan domyślny). Każdy nastrój ma `label` (PL), `tone` (EN, do promptu), `maxLines` (2 lub 3), `neutralEmotion` (emocja dla neutralnych linii lub `null`), `preferEmotions`, `avoidEmotions`, `intensityScale` (0.80–1.10), `motionHint`.
- **Prompt** (`build_chat_messages`): sekcja „Current inner state … / Current mood: <key> (<label>). Tone: … / Length in this mood: prefer 1-N short spoken lines; never exceed N. / Facial expression: … / Intensity and motion: …”. Dyrektor autonomii dostaje dodatkowo `MOOD: <key> (<label>) — <tone>. Keep the message to 1-2 lines.`
- **Deterministyczny wpływ na odpowiedź** (gdy model zignoruje prompt): parser w `_reply_flow` ma `max_lines = min(eff.llm_max_lines, mood.maxLines)`; każda linia przechodzi `apply_mood_to_line` — `intensity = clamp(intensity × intensityScale, 0.05..1.0)` i `emotion: "neutral" → mood.neutralEmotion` (jeśli ustawione). W autonomii `mood_for_lines(state, lines, max_lines=2)`.
- **Panel:** `memory.snapshot.mood` zasila kartę „nastrój ze stanu relacji” w zakładce Pamięć (badge z etykietą, limit linii, skala intensywności, ton promptu, wyraz twarzy, podpowiedź ruchu); `persona.preview` pokazuje sekcję nastroju w podglądzie promptu (bo używa `build_chat_messages` z bieżącym stanem pamięci).
- **Stabilność:** `normalize_state` przyjmuje tylko skończone liczby (bool/NaN/inf/tekst → wartości domyślne) i przycina do 0..1; `derive_mood`/`format_mood_prompt`/`apply_mood_to_lines` są czyste i deterministyczne (grid 11^5 kombinacji w testach). 27 testów w `test_character_state.py` (klasyfikacja, grid stabilności, prompt czatu i dyrektora, line caps i skalowanie, 3 testy WS end-to-end z mock LLM).

### 5.11. Pamięć v2 (M2-07)

- **Schemat:** SQLite `PRAGMA user_version = 2`; nowe kolumny: `facts.{weight, access_count, last_accessed, superseded_by, closed_reason}`, `episodes.{weight, access_count, last_accessed}`, `open_loops.{last_mentioned_at, mention_count}`, tabela `memory_meta (key, value)`. Migracja z v1 (`_migrate`) dokłada brakujące kolumny (`ALTER TABLE`) i przebudowuje indeksy FTS5 (`rebuild`). Stare backupy (schema 1) importują się dalej — nowe pola są opcjonalne; eksport zawiera je wszystkie.
- **Wagi i wygaszanie:** `weight` (start 1.0, maks. 1.5); retrieval wzmacnia dopasowane fakty/epizody (+0.05 wagi, `access_count += 1`, `last_accessed`); stały blok profilu użytkownika nie jest wzmacniany, jeśli nie był dopasowaniem. Waga efektywna = `weight × (0.35 + 0.65 × 0.5^(dni_od_ostatniego_dotknięcia / half_life))`; half-life 45 dni (fakty) / 21 dni (epizody). `score` faktów = `0.42·sim + 0.23·(eff/1.5) + 0.15·importance + 0.10·confidence + 0.10·recency`; epizodów = `0.46·sim + 0.24·(eff/1.5) + 0.18·importance + 0.12·recency`.
- **Konsolidacja (`consolidate(now)`):** (1) wygaszanie wag od ostatniej konsolidacji (`last_decay_at`), z pominięciem zmian < 0.0005; (2) wygaszone słabe wpisy: fakt (waga < 0.2, `importance < 0.5`, `access_count == 0`) → zamknięty `valid_to` + `closed_reason='decayed'`, epizod (waga < 0.2, `importance < 0.4`) → usunięty; wpisy `importance ≥ 0.7` są przypięte; (3) czyszczenie faktów zamkniętych > 180 dni; (4) scalanie podobnych epizodów (Dice na tokenach ≥ 0.75 — starszy wchłania nowszy: max importance, ładunek nowszego, max waga, suma odsłon); limit 300 epizodów (najsłabsze usuwane); (5) scalanie podobnych otwartych wątków (Dice ≥ 0.7; wcześniejszy termin zostaje, liczniki wspomnień sumowane); (6) wygaszanie zaległych otwartych wątków (po terminie > 21 dni → `status='expired'`); (7) wpis `memory_meta` (`last_consolidation`, `last_decay_at`, `consolidation_count`, `last_report`) i log `data/logs/consolidation.jsonl`.
- **Sprzeczności:** `add_fact` dla innej wartości tego samego `subject`+`predicate` zamyka aktywne fakty (`closed_reason='contradicted'`, `superseded_by=<nowy id>`) i zwraca `supersedes[]`; powrót do starej wartości to nowy wpis w łańcuchu. `fact_history(subject, predicate)` i `contradiction_history()` (oraz `memory.snapshot.contradictions`) udostępniają historię.
- **Harmonogram nocny:** pętla w Core (`_consolidation_loop`) co `CHARMY_CONSOLIDATION_TICK_S` (dom. 900 s) wywołuje `run_due_consolidation()`; po lokalnej godzinie `CHARMY_CONSOLIDATION_HOUR` (dom. 3) konsoliduje każdą postać raz na dobę lokalną (wg `lastConsolidation`) → broadcast `memory.consolidated` + `memory.snapshot`. `CHARMY_CONSOLIDATION_DISABLE=1` wyłącza pętlę (ręczne `memory.consolidate` działa dalej).
- **Otwarte wątki w autonomii:** trigger `open_loop` (raz dziennie) korzysta z `get_due_loops(today, now, lookahead_days=2, mention_cooldown_hours=20)` — wątki zaległe i z terminem do 2 dni, pomijając wspomniane w ostatnich 20 h; każdy wpis ma `daysUntilDue`. Dyrektor dostaje w promptcie linię `FOLLOW-UP:` (naturalne nawiązanie, bez tonu przypominajki). Po wypowiedzeniu (`speak=true`) wątki są oznaczane `mark_loops_mentioned` (`last_mentioned_at`, `mention_count += 1`); milczenie dyrektora nie ustawia cooldownu.
- **Testy:** `test_memory_v2.py` (11: matematyka wag, migracja v1→v2, wygaszanie/pruning/idempotencja, wzmacnianie i ranking, łańcuch sprzeczności i powrót, scalanie epizodów/wątków + wygaszanie, `get_due_loops` + cooldown, trafność 12 zapytań o fakty i 5 o epizody, ręczne WS `memory.consolidate`, pętla nocna, brama godziny + wszystkie postacie) i 2 testy autonomii (`test_autonomy.py`).

### 5.12. Autonomia v2 (M2-08)

- **Ustawienia globalne `autonomy`:** `focusMode` ∈ `off`/`work`/`study`/`relax` (dom. `off`) i `minGapS` 0..86400 (dom. 900) — walidowane w `settings.update`, widoczne w `snapshot.settings.autonomy`.
- **Dyrektor z historią decyzji:** `AutonomyManager` wczytuje przy starcie ostatnie 12 wpisów z `data/logs/autonomy.jsonl` (uszkodzone linie pomijane) i dopisuje każdą nową decyzję; `autonomy.snapshot()` zwraca `focusMode` oraz `history` (ostatnie 8, najnowsze pierwsze: `{at, companionId, trigger, speak, reason}`). Prompt dyrektora dostaje sekcję `RECENT AUTONOMY DECISIONS (oldest -> newest; never repeat yourself …)` z wiekiem decyzji w minutach, triggerem, `SPOKE`/`silent` i powodem (lub `none yet`).
- **Tryby skupienia:** `work` — dozwolone tylko `open_loop` i `return`; `study` — `open_loop`, `return`, `late_night`; `relax` — wszystkie triggery + `idleProbability` zwiększone o 0,15 (do maks. 1.0). Dla `work`/`study`/`relax` prompt dyrektora zawiera linię `FOCUS: Focus mode <WORK|STUDY|RELAX> — …` z instrukcją tonu/długości.
- **Inteligentniejsze triggery:** `minGapS` — po każdej autonomicznej wypowiedzi kolejna (dowolny trigger) nie nastąpi wcześniej niż po `minGapS`; trigger `idle` jest pomijany, jeśli użytkownik pisał w ciągu ostatnich 420 s (`turns.role='user'`, `MemoryStore.last_user_turn_at()`); w trybie `relax` szansa `idle` rośnie o 0,15.
- **Panel:** Ustawienia globalne → Autonomia: przyciski „Tryb skupienia” (`off`/`work`/`study`/`relax`, `data-autonomy-focus`, `aria-pressed`), pole „Minimalny odstęp między odzywkami (s)”, „Próg bezczynności (s)”; karta Autonomia w panelu głównym: badge `tryb: praca|nauka|relaks` (`data-autonomy="focus-badge"`) i lista do 6 decyzji (`data-autonomy="history"`, z godziną) seedowana z `init.snapshot.autonomy.history`.
- **Testy:** 5 w `test_autonomy.py` (historia ładowana z pliku i w prompcie, filtry triggerów + `FOCUS:` dla work/study, `idle` po świeżej rozmowie + bonus relax, `minGapS`, walidacja ustawień).

### 5.13. Kreator nowej postaci (`pack.create`, M3-10) i przebudowa UI (M3-11)

- **`pack.create` (klient → Core):** `{id, name, tagline?, adult?, relationship? {mode, canon, boundaries?}, avatar? {type, model?}, voice? {engine, placeholder_voice?, profile?}, llm? {provider, model?}, bubble? {language}, autonomy? {level, triggers?}, persona? {archetype, personality?, speechStyle?, background?}, personaText?, greeting? {ja, gloss, emotion, intensity, motion}, examples?, overwrite?}`.
- **Generator (`services/core/charmy_core/pack_creator.py`):** waliduje id (`^[a-z0-9][a-z0-9_-]*$`, ≤ 48), imię (≤ 80), tagline (≤ 300), relację (romans tylko `adult=true` + `canon=original`), awatar (`live2d/haru` lub `vrm/vrm-sample`), silnik głosu (`qwen3-tts`/`voxcpm2`), provider (`opencode-go`/`ollama`), język dymka (`en`/`pl`/`ja`), archetyp (`spokojna`/`energiczna`/`tsundere`/`mentorka`/`tajemnicza`/`zartobliwa`), powitanie (emocja ∈ `EMOTIONS`, ruch ∈ `MOTIONS`); generuje `persona.md` (auto z archetypu + tła albo własna ≤ 20 000 znaków), `examples.jsonl` (4 startowe przykłady lub własne), `events.yaml` (6 reakcji × 3 warianty), `pack.yaml` (z `greeting`, domyślnie OpenCode Go `deepseek-v4.1-flash` + `qwen3-tts`); waliduje `load_pack()`, zapis atomowy (staging + backup + rollback), kolizja id → `pack_exists` z `needsOverwrite: true` (wymaga `overwrite: true`). Zwraca `{ok, kind: "pack_create", id, name, tagline, overwritten, files, warnings, personaChars, examplesCount, avatar, voice, llm}`; błąd → `{ok:false, kind:"pack_create", detail, code, problems?, needsOverwrite?}`. Po sukcesie Core przeładowuje paczki, broadcastuje `snapshot` i wysyła `pack.create.result`.
- **UI (M3-11, Wuthering Waves inspired):** panel ma motyw „Resonance Terminal” (obsydian + akwamaryn + złoto, ścięte narożniki, orbity/pole gwiazd, typografia uppercase HUD): topbar z nawigacją `Terminal / Postacie / Diagnostyka / Ustawienia` + `Panel admina`; hero „Obudź nowy rezonans” z metrykami (aktywny rezonans, liczba rezonatorów, mózg, głos/słuch); karty „Resonatorów” (pionowy portret, ranga ★, badge Live2D/VRM, statystyki MÓZG/GŁOS, akcje) + kafel `Nowa postać`; panel administracyjny (`ModalShell`, tytuł „Panel administracyjny”, 7 zakładek z numerami 01–07: Ogólne, Mózg i API, Autonomia, Silniki, Prywatność, Diagnostyka, Paczki) z przyciskiem `+ Nowa postać` w zakładce Paczki; kreator `CharacterCreatorModal` (`data-creator-*`: `name`, `id`, `tagline`, `adult`, `mode`, `canon`, `avatar`, `archetype`, `background`, `personality`, `speechStyle`, `persona`, `voice`, `placeholder-voice`, `llm-provider`, `llm-model`, `bubble`, `greeting-*`, `activate`, `overwrite`, `submit`, `cancel`, `status`, `preview`) z podglądem karty na żywo, walidacją romansu, potwierdzeniem nadpisania id i opcją automatycznej aktywacji nowej postaci.
- **Testy:** `services/core/tests/test_pack_creator.py` (4: generator + `load_pack`, archetypy/powitanie, walidacja/nadpisanie/własna persona, przepływ WS `pack.create` z broadcastem `snapshot` i `pack_exists`/`overwrite`).

## 6. Desktop (Electron)

- `apps/desktop`: Electron + TypeScript + React + Vite. Dwa okna: panel (`index.html`, ~1040×720) i overlay (`overlay.html`, przezroczysty, always-on-top, click-through poza sylwetką/dymkiem).
- Overlay renderuje awatar wg `companion.avatar.type`:
  - `live2d` + `model: "haru"` → `public/avatars/live2d/haru/haru_greeter_t03.model3.json` (`pixi-live2d-display` + Cubism Core),
  - `vrm` + `model: "vrm-sample"` → `public/avatars/vrm/sample.vrm` (`three.js` + `@pixiv/three-vrm`).
- Emocje: `neutral, happy, teasing, soft, annoyed, angry, sad, surprised, shy, thinking, pout`. Ruchy: `greet, nod, shake, laugh, tease, turn_away, pout, think` (nieznane ignorowane).
- Overlay odpowiada za: dymek (`gloss` lub `ja` w trybie `ja`), typewriter zsynchronizowany z audio, wskaźnik stanu, pasek tekstowy, PTT (nagrywanie WAV 16 kHz mono), audio (WebAudio: pełny WAV `audio.line` lub strumień PCM16 `audio.stream.*` planowany bez przerw), lipsync, strefy dotyku (wysyła `interaction`), pozycję okna (przeciąganie).
- Panel: karty postaci, ustawienia globalne i per postać, pamięć, log decyzji autonomii (jeśli przyszły), onboarding (uproszczony).
- Electron main: spawnuje Core (jeśli nie działa), czyta `data/runtime.json`, udostępnia preload (`window.charmy.getRuntime()`, `window.charmy.openExternal()`), tray, skrót PTT (globalny), synchronizuje `context.update` co ~15 s (idle z `powerMonitor`, aktywna aplikacja przez `xdotool`).

### 6.1. Integracja z pulpitem i pakowanie (M3-06)

- **Skrypt `scripts/install-desktop.sh`** (XDG, bez roota): wpis `~/.local/share/applications/charmy.desktop` (`Type=Application`, `Name=Charmy`, `Exec="<repo>/scripts/run.sh"`, `Path=<repo>`, `Icon=charmy`, `Terminal=false`, `Categories=AudioVideo;Utility;`, `StartupWMClass=charmy`), ikona `~/.local/share/icons/hicolor/256x256/apps/charmy.png` (kopia `apps/desktop/build/icon.png`), flagi `--autostart`/`--no-autostart` (wpis `~/.config/autostart/charmy.desktop` z `X-GNOME-Autostart-enabled=true` i `X-GNOME-Autostart-Delay=8`), `--status`, `--uninstall`. Respektuje `XDG_DATA_HOME`/`XDG_CONFIG_HOME`.
- **IPC Electrona (preload `window.charmy`):** `getAutostart(): Promise<AutostartInfo>` (kanał `autostart:get`) i `setAutostart(enabled: boolean): Promise<AutostartInfo>` (`autostart:set`). `AutostartInfo = {ok?, enabled, path, exec, menuEntry, menuPath, detail?}` — ścieżki w UI są względne wobec `~`. Polecenie autostartu (`exec`): `$APPIMAGE` w spakowanym AppImage, `process.execPath` w deb, `<repo>/scripts/run.sh` w trybie dev. Panel: Ustawienia globalne → Ogólne → „Autostart przy logowaniu (XDG)” + stan wpisu menu aplikacji.
- **Paczki (electron-builder, `apps/desktop/electron-builder.yml`, `scripts/package.sh [--appimage|--deb|--dir|--print-plan]`):** wyniki w `release/` (`Charmy-<ver>-x86_64.AppImage`, `Charmy-<ver>-amd64.deb`). W paczce: `dist/`, `dist-electron/`, `build/icon.png`, `package.json`, `uiohook-napi` (unpacked), `resources/root/{services/core, services/tts-qwen, services/tts-voxcpm, packs/companions, tools, scripts}` (bez `.venv`), `resources/seed-data/voices/placeholder`.
- **Pierwsze uruchomienie paczki (`app.isPackaged`):** `ROOT=~/.local/share/charmy/runtime`, `DATA_DIR=~/.local/share/charmy/data`; `seedPackagedHome()` kopiuje runtime z `resources/root` i seed z `resources/seed-data` (istniejących plików nie nadpisuje), rdzeń startuje jako `uv run --project services/core --extra asr charmyd` (środowisko `.venv` tworzy `uv` w katalogu runtime — pierwszy start wymaga internetu; workery TTS dociągają zależności przy pierwszej syntezie).
- **`scripts/install-envs.sh`:** `uv sync --project services/core --extra asr` + opcjonalnie `--tts`, `--voxcpm`, `--desktop` (npm install + build), `--print-plan`.

