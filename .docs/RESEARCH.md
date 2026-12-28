# Research

Notatki z researchu prowadzonego w sesji planowania (2026-12-28) oraz późniejszych weryfikacji. Źródła linkowane; liczby i licencje traktujemy jako stan na datę i **weryfikujemy ponownie w momencie integracji**.

---

## 1. Projekty referencyjne

| Projekt | Co warte uwagi | Czego brakuje / ryzyko | Decyzja |
|---|---|---|---|
| [Open-LLM-VTuber](https://github.com/Open-LLM-VTuber/Open-LLM-VTuber) (~15,5k★) | Live2D + tryb desktop-peta (przezroczystość, always-on-top, click-through), VAD, przerywanie mowy, wymienne LLM/ASR/TTS (m.in. GPT-SoVITS, Fish Audio, CosyVoice, Edge TTS, sherpa-onnx), proaktywne odzywanie się, reakcje na dotyk/drag, tłumaczenie TTS | README `main`: pamięć długoterminowa chwilowo usunięta; projekt w trakcie przepisywania na v2.0; Python + web frontend | Nie forkujemy w całości — wzorzec dla overlayu/desktop-pet i listy integracji TTS |
| [AIRI](https://github.com/moeru-ai/airi) (~52,7k★, MIT) | Electron (stage-tamagotchi), Live2D + VRM, real-time voice, multi-provider TTS (ElevenLabs, Azure, OpenAI-compatible, Alibaba, local Kokoro), pamięć w przeglądowej bazie (DuckDB WASM / pglite) + „Memory Alaya” WIP, wtyczki | Duże, szybko zmieniające się monorepo Vue/TS; pamięć w WIP; cięższe do ogarnięcia | Wzorzec dla Electron + Live2D/VRM; nie forkujemy |

Wniosek: pomysł jest wykonalny i sprawdzony w społeczności; nasz projekt różni się **wieloma companionkami z osobną pamięcią, dwujęzycznym dymkiem (JP głos + gloss w opcjach) i zero-shot klonem z jednego klipu**.

---

## 2. Zero-shot TTS (japoński, bez fine-tuningu)

Wymagania: klon z jednego klipu (bez treningu), japoński, lokalnie na RTX 5070 Ti 16 GB, sensowna latencja, mile widziany streaming i sterowanie emocją, licencja pozwalająca na użytek prywatny (i najlepiej komercyjny).

| Model | Rozmiar / VRAM | Japoński | Klon | Emocje / streaming | Licencja | Źródła / uwagi |
|---|---|---|---|---|---|---|
| **Qwen3-TTS-12Hz-1.7B-Base** (jest też 0.6B-Base) | 1.7B; ~6 GB (0.6B ~3 GB, szacunki zewn.) | ✅ 10 języków: zh, en, ja, ko, de, fr, ru, pt, es, it | od ~3 s audio + transkrypt (`ref_text`); tryb `x_vector_only` bez transkryptu = niższa jakość | Base: bez instrukcji emocji, ale streaming i ekspresja z tekstu; deklarowany pierwszy pakiet ~97 ms | Apache 2.0 | [README](https://github.com/QwenLM/Qwen3-TTS), [HF](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-Base), wydany 2026-01-22 |
| **VoxCPM2** | 2B; ~8 GB | ✅ 30 języków (także PL) | z krótkiego klipu; „ultimate cloning” z transkryptem; opcjonalne sterowanie stylem w nawiasie | styl/emocja w opisie, 48 kHz, streaming RTF ~0.30 na RTX 4090 | Apache 2.0 | [HF](https://huggingface.co/openbmb/VoxCPM2) |
| **Fun-CosyVoice3-0.5B-2512** | 0.5B; ~2 GB | ✅ 9 języków (zh, en, ja, ko, de, es, fr, it, ru) + dialekty chińskie | zero-shot, także cross-lingual | bi-streaming, deklarowane ~150 ms; instrukcje emocji/tempa/głośności | Apache 2.0 (wg karty — zweryfikować przy integracji) | [README](https://github.com/FunAudioLLM/CosyVoice), [HF](https://huggingface.co/FunAudioLLM/Fun-CosyVoice3-0.5B-2512) |
| MOSS-TTS-Realtime | 1.7B (karta: ~2B) | ✅ 20 języków (także ja, pl) | zero-shot z krótkich refów; kontekst wieloturowej rozmowy | bardzo świeży (2026); wg zapowiedzi ~180 ms pierwszy dźwięk na GPU | Apache 2.0 | [HF](https://huggingface.co/OpenMOSS-Team/MOSS-TTS-Realtime) |
| Chatterbox Multilingual V3 | ~0.5B | ✅ 23 języki | z <5 s audio | kontrola ekspresji (exaggeration), deklarowane <200 ms | MIT (wg repo) | [HF](https://huggingface.co/ResembleAI/chatterbox), [GitHub](https://github.com/resemble-ai/chatterbox); japoński zwykle oceniany słabiej niż modele azjatyckie |
| GPT-SoVITS (zero-shot) | — | ✅ | od ~5 s | bez treningu działa, ale pełnia możliwości wymaga fine-tuningu | MIT | [GitHub](https://github.com/RVC-Boss/GPT-SoVITS); **odrzucony jako główny**, bo nie chcemy treningu |
| Style-Bert-VITS2 | — | ✅ (świetny) | wymaga treningu na danych | styl wektorowy | AGPL-3.0 | [GitHub](https://github.com/litagin02/Style-Bert-VITS2); odrzucony (trening + AGPL) |

**Plan bake-offu** (`TTS-06`…`TTS-08`): ten sam klip referencyjny + 8 zdań japońskich (neutralne, złośliwe, złe, miękkie, ekscytacja, długa kwestia). Kryteria: podobieństwo barwy (odsłuch), naturalność i akcent japoński (odsłuch), stabilność (brak powtórzeń/urywania), czas do pierwszego dźwięku, RTF, VRAM. Faworyt: Qwen3-TTS 1.7B Base; 0.6B do trybu lokalnego; VoxCPM2 jako główny rywal (jakość + styl); CosyVoice3 jako wariant lekki.

Uwagi:
- Wiele źródeł zgodnie podaje, że jakość zero-shot zależy od klipu referencyjnego bardziej niż od modelu: 8–15 s czystej mowy, transkrypt dokładny, klip ucięty na końcu zdania; dłuższe/zaśmiecone klipy pogarszają wynik.
- Zamiast treningu można użyć **kilku refów na emocje** (neutral, teasing, angry, soft) — wybór po `emotion` z odpowiedzi LLM.
- Placeholder bez klipu użytkownika: Qwen3-TTS CustomVoice ma wbudowany żeński głos japoński „Ono_Anna” (0.6B i 1.7B CustomVoice).
- Licencje silników są Apache 2.0, ale klonowanie głosu osoby realnej (seiyuu) regulują prawa do głosu/wizerunku i regulaminy — u nas wyłącznie użytek prywatny, bez dystrybucji.

---

## 3. Mózg: OpenCode Go i Ollama

### 3.1. OpenCode

Źródła: [Inference API](https://opencode.ai/docs/console/api/inference/), [Go](https://opencode.ai/docs/console/go/). Stan: 2026-12-28.

- **Inference API** serwuje endpointy zgodne z OpenAI Chat Completions / Responses, Anthropic Messages i Gemini pod `https://opencode.ai/inference` (np. `/inference/openai/v1/chat/completions`, `/inference/anthropic/v1/messages`).
- **Uwierzytelnianie:** personal API key (Console) lub klucz service account; dla Go — klucz subskrybenta.
- **Go:** plany Go $10/mc, Go Plus $40/mc, Go Teams $20/członka/mc; limity 5-godzinne, tygodniowe i miesięczne; modele m.in. z rodzin Kimi, GLM, Claude Haiku, Gemini, Qwen, MiniMax, DeepSeek, GPT Luna (lista się zmienia). Endpointy Go: `https://opencode.ai/inference/go/...`; lista modeli: `https://opencode.ai/inference/go/v1/models`; użycie: `/inference/go/v1/usage`.
- **Wymóg dla klientów:** własny User-Agent (nie generyczny SDK) i stabilny nagłówek `x-opencode-session` dla rozmowy (optymalizacja routingu/cache).
- **Ryzyko:** dokumentacja mówi wprost, że Go jest zaprojektowane pod agentów kodujących i „traffic is monitored for abuse that degrades the experience for other users”. Companion to nie ruch kodujący — możliwe są limity lub problemy z kontem przy intensywnym użyciu. Dlatego: Go jako wybór użytkownika, ale zawsze z fallbackiem do Ollama i opcją Console pay-as-you-go (balance).
- **Tryb prywatności:** część modeli 0 dni retencji, część 30–55 dni; workspace ma ustawienia prywatności. Do promptów companiona trafiają tylko teksty (bez audio, klipów głosu, embeddingów).

### 3.2. Ollama

- Ollama udostępnia endpoint zgodny z OpenAI: `http://127.0.0.1:11434/v1` (chat completions, streaming) oraz `/api/tags` (lista modeli).
- Obecne modele na maszynie użytkownika (2026-12-28): `huihui_ai/gemma-4-abliterated:26b` (17 GB), `qwen3.8:27b` (17 GB), `huihui_ai/gemma-4-abliterated:e4b` (9,6 GB), `mistral:latest` (4,4 GB).
- 27B/26B w Q4 zajmują ~17 GB — na karcie 16 GB część warstw zjedzie na CPU (wolniej). Do trybu lokalnego „fast” lepsze e4b / mniejsze modele.

---

## 4. Pamięć — wnioski

- Dla jednego użytkownika i pojedynczej postaci nie potrzeba Mem0/Letta/grafów: SQLite + FTS5 + lokalne embeddingi z cosine w numpy wystarczą i są bezproblemowe w utrzymaniu (brak rozszerzeń, brak usług).
- Wzorce warte zapożyczenia: trójwarstwowość MemGPT/Letta (core w prompcie, recall, archival), ekstrakcja faktów Mem0 (atomowe fakty + deduplikacja), rozróżnienie epizodyczne/semantyczne, „otwarte wątki”.
- Najtrudniejsze są: polityka zapisu (co warte zapamiętania), aktualizacja sprzecznych faktów, oraz **użycie pamięci bez recytowania**. Dlatego osobny krok ekstrakcji po turze + twarde zasady w prompcie + testy.
- Embeddingi: lekki wielojęzyczny model przez `fastembed` (ONNX, CPU) — działa dla PL/EN/JA; bez wysyłania czegokolwiek do API.

---

## 5. Awatary

- **Live2D:** `pixi-live2d-display` (PIXI) + Cubism Core; wymaga plików modelu (`*.model3.json`, `.moc3`, tekstury, physic, motions, expressions). Cubism Core ma własną licencję (Live2D Cubism SDK); sample modele Live2D mają licencję Free Material (użytek prywatny/osobisty — przed komercją sprawdzić warunki). Parametry modeli są różne → potrzebny `mapping.yaml`.
- **VRM:** `three.js` + `@pixiv/three-vrm` (VRM 0.x/1.0), ekspresje przez blend shape groups, viseme `aa/ih/ou/ee/oh`, lookAt, spring bones; animacje VRMA (`@pixiv/three-vrm-animation`). VRoid Studio pozwala stworzyć własną postać VRM za darmo.
- **Electron na Linux/X11:** przezroczyste okna wymagają działającego compositingu (Cinnamon go ma); click-through przez `setIgnoreMouseEvents(true, {forward: true})` + hit-test po stronie renderera. PTT globalny wymaga nasłuchu keydown/keyup (np. `uiohook-napi`), bo `globalShortcut` nie daje keyup.
- **Wayland:** protokoły overlayu/click-through/globalnych skrótów są ograniczone → v1 tylko X11.

---

## 6. Środowisko użytkownika (stan 2026-12-28)

| Element | Wartość |
|---|---|
| System | CachyOS, kernel 7.2.4-1-cachyos |
| Pulpit | Cinnamon, X11 (`XDG_CURRENT_DESKTOP=X-Cinnamon`, `DISPLAY=:0`, brak `WAYLAND_DISPLAY`) |
| GPU | NVIDIA GeForce RTX 5070 Ti, 16 303 MiB VRAM, sterownik 615.71.09 |
| RAM | 30 GiB |
| Dysk | 190 GB wolne na `/home` (630 GB łącznie, 70% zajęte) |
| Python | 3.14.7 systemowy → dla core i silników użyjemy `uv` z Pythonem 3.12 / 3.10 |
| Node | v22.23.2 |
| Narzędzia | `uv`, `ffmpeg`, `docker`, `ollama`, `git`, `gh` (zalogowany jako `kmk00`, scopes: `repo`, `workflow`, `gist`, `read:org`) |
| Ollama | uruchomiona, 4 modele lokalne (patrz §3.2) |

---

## 7. Do zweryfikowania w trakcie implementacji

- [ ] Dokładne ścieżki endpointów Go dla wybranych modeli (OpenAI-compatible vs natywne rodziny) — potwierdzić testem `llm.test`.
- [ ] Licencja Fun-CosyVoice3 (karta HF) i warunki sample modeli Live2D przed użyciem.
- [ ] Rzeczywista jakość Qwen3-TTS / VoxCPM2 / CosyVoice3 na klipie użytkownika (bake-off).
- [ ] Rzeczywista latencja i VRAM każdego silnika na RTX 5070 Ti.
- [ ] Zachowanie Electrona na Cinnamon/X11 (transparentność, click-through, tray, hotkey PTT) — spike M0.
- [ ] Który model z Go najlepiej trzyma personę i format JSON Lines (testy `LLM-09`).
- [ ] Czy Ollama poprawnie obsługuje `format`/structured output dla wybranych modeli (dla parsera linii).
- [ ] Sposób przechowywania klucza: plik 0600 czy keyring systemowy (zależność od libsecret w Electronie).

---

## 8. Wyniki weryfikacji z implementacji (Sesja 1, 2026-12-28)

### 8.1. TTS — pomiary na RTX 5070 Ti (`services/tts-qwen`, Qwen3-TTS)

| Model / tryb | VRAM | RTF (ciepły) | Uwagi |
|---|---|---|---|
| 0.6B CustomVoice (Ono_Anna) | ~2,5–3,0 GB | 0,74–0,75 | 5,12 s audio w ~3,84 s; 6 zdań testowych OK; pierwszy request po starcie workera 8,8–19,8 s (ładowanie + rozgrzewka) |
| 0.6B Base (clone) | ~3,0 GB | 0,75–0,79 | 8/8 zdań bake-offu; prompt klonu cache'owany (0 ms po trafieniu), zimny start ~5,2 s |
| 0.6B oba modele | ~4,9–5,4 GB | — | `POST /unload` zwalnia do ~358 MiB |
| 1.7B Base / CustomVoice | ~4,9–5,6 GB (oba ~8,7 GB) | ~0,75 | `instruct` działa tylko na 1.7B (0.6B ignoruje) |

- `flash-attn` nie zainstalowany (używane `sdpa`); brak streamingu w workerze (całe WAV w odpowiedzi) → pierwszy dźwięk w E2E ~4,2–4,7 s.
- Wyniki nie zostały jeszcze ocenione odsłuchowo przez użytkownika (podobieństwo/naturalność) — to krok `TTS-08` po dostarczeniu klipu.
- Wnioski: 0.6B jest wystarczające funkcjonalnie, ale zbyt wolne jak na docelowy NFR-01; do rozważenia `flash-attn`, streaming, krótsza pierwsza linia, 1.7B jakość vs 0.6B szybkość.

### 8.2. LLM (Ollama) — test na żywo

- `mistral:latest`: nie stosuje JSON Lines (odpowiada prozą po polsku), słaba persona → **odrzucony jako domyślny**.
- `huihui_ai/gemma-4-abliterated:e4b`: poprawne linie JSON (`ja`, `gloss`, `emotion`, `intensity`, `motion`), pierwszy token ~0,31 s, pierwsza linia ~0,63 s; w E2E odpowiedzi Kany trafiały w personę („Oh, you were glued to that computer again?”, „……なるほど。Łukasz、か。”). Wymaga `reasoning_effort: "none"` w payloadzie Ollamy (inaczej zużywa limit na reasoning i zwraca pusty content).
- Dokładna nazwa modelu w Ollama to `huihui_ai/gemma-4-abliterated:e4b` (nie `gemma-4-abliterated:e4b`).
- OpenCode Go: brak klucza → sprawdzony tylko na mocku HTTP (nagłówki, `x-opencode-session`, User-Agent, mapowanie błędów).

### 8.3. ASR (`faster-whisper`)

- `faster-whisper 1.2.1` z zainstalowanym PyAV (starsza wersja) rzucał `TypeError: open() got an unexpected keyword argument 'metadata_errors'` — obejście: dekodowanie WAV przez `wave` + `numpy` i przekazywanie tablicy float32 do `transcribe`.
- `ctranslate2` z `device="auto"` próbował CUDA i wymagał systemowego `libcublas.so.12` → domyślnie `device=cpu`, `compute_type=int8`, model `small`.
- Test japońskiej próbki („……何よ、やっと来たの？” nie — użyto `custom_0.6B_02_teasing.wav`): transkrypcja „また忘れちゃったの? 本当にうっかりさんなんだから” (lang `ja`) w 1,9 s; odpowiedź Kany 2 linie.
- Do przetestowania: dokładność PL/EN, model `large-v3-turbo` na CPU/GPU.

### 8.4. Awatary

- **Live2D Haru** (pixi-live2d-display `test/assets/haru`, licencja materiałów sample Live2D — użytek prywatny): działa z Cubism Core z `cubism.live2d.com/sdk-web/cubismcore/live2dcubismcore.min.js`. Ręczne wywołanie `motion('Idle')` powodowało nakładanie się dwóch idle motionów i „podwójne ręce” — idle musi startować samo. Emocje najlepiej nadpisywać parametrami w `beforeModelUpdate` (zamiast .exp3).
- **VRM:** `three-vrm 3.7` + VRM 0.x z VRoid (tekstury w `extensions.VRM.materialProperties`, brak `uniforms.map` po konwersji na MToon) → konieczna przebudowa materiałów na unlit `MeshBasicMaterial` z teksturami pobranymi z `bufferViews` GLB. VRM 1.0 `VRM1_Constraint_Twist_Sample.vrm` to manekin testowy (nie nadaje się na showcase), `AvatarSample_B` (VRM1 z ChatVRM) też renderował się bez tekstur. `idle_loop.vrma` z ChatVRM (autorowany pod inny rig) deformował VRM 1.0 → wyłączony.
- **Wybrane sample:** Haru (Live2D) i VRoid **AvatarSample_A** (VRM 0.x, autor VRoid, `allowedUserName: Everyone`, `commercialUssageName: Allow`, licencja „Other” z odesłaniem do warunków VRoid) — patrz `madjin/vrm-samples` (mirror) i polityka VRoid Studio sample models.
- Uwaga: sample modele i Cubism Core mają własne licencje — przed jakąkolwiek publikacją komercyjną sprawdzić warunki (projekt prywatny).

### 8.5. Protokół i wydajność

- E2E (Electron + rdzeń + Ollama + Qwen3-TTS + faster-whisper): pełny przebieg ~66 s (2 powitania, 4 linie czatu w 2 turach, zrzuty). Czasy z `data/logs/latency.jsonl`: pierwszy token LLM 307–316 ms, pierwsza linia 626–652 ms, pierwszy dźwięk (po TTS) 4206–9726 ms zależnie od kolejki linii; pierwsza linia odpowiedzi: ~4,2–4,7 s.
- Wąskie gardło: nie-streamingowy TTS 0.6B (RTF ~0,75). Kandydaci na optymalizacje: `flash-attn`, strumieniowanie chunków audio z workera, synteza krótszych pierwszych linii, równoległa synteza linii 1 i 2 (worker serializuje syntezę lockiem), model 1.7B do jakości.
- `POST /synthesize` z `instruct` (1.7B) daje inne audio (excited/soft), ale jakość nieoceniona odsłuchowo.

### 8.6. TTS — VoxCPM2 (`services/tts-voxcpm`, Sesja 2, 2026-12-28)

- **Środowisko:** `uv sync --project services/tts-voxcpm` → `voxcpm==2.0.3`, `torch==2.11.0+cu130`, `torchaudio==2.11.0` (pin 2.11, bo torch 2.16 usunął `torch.jit.script`, którego wymaga voxcpm 2.0.3); `.venv` ~5,9 GB. Model `openbmb/VoxCPM2` (2B, 30 języków, 48 kHz, zero-shot clone + `instruct` styl w nawiasie).
- **Benchmark `required` (5 japońskich zdań, placeholder `ref_ja.wav` + transkrypt):** 5/5 OK; cold start 16,1 s (pierwsze żądanie z ładowaniem/kompilacją/rozgrzewką); ciepła synteza średnio 963,5 ms; **RTF średnio 0,347** (0,335–0,364); audio 48 kHz; VRAM: GPU przed 4,4 GB → po starcie workera 11,5 GB (worker ~6,97 GB); **streaming TTFA średnio 39,0 ms** (37,4–40,2 ms, mierzone od POST do pierwszego chunk audio na `/synthesize_stream`).
- **Benchmark `bakeoff` (te same 8 zdań co Qwen):** 7/8 OK; RTF średnio 0,347 (dla udanych); łączny czas audio 28,96 s; **08_long → HTTP 500 `CUDA out of memory`** przy GPU zajętym 15,8/16,3 GB (długa linia + współdzielony VRAM). Odsłuch jakości (barwa/naturalność) nieoceniony — do `TTS-08` po klipie użytkownika.
- **Porównanie z Qwen3-TTS 0.6B (pomiary z 8.1):** VoxCPM2 ~2× szybszy RTF (0,347 vs 0,74–0,75), 48 kHz vs 24 kHz, ma streaming TTFA ~39 ms (Qwen nie ma streamingu), ale zajmuje ~7 GB VRAM (~3 GB Qwen) i ryzykuje OOM na bardzo długich liniach przy 16 GB z innymi procesami. Core na razie korzysta z `/synthesize` (bez streamingu), więc NFR-01 nadal otwarte — następny krok to podłączenie strumienia VoxCPM2 lub `flash-attn` dla Qwen.
- Przebieg testu nagrał próbki i `report.md` w `data/voices/voxcpm-samples/` oraz `data/voice-bakeoff/voxcpm_report.md` (poza repo).

### 8.7. OpenCode Go — lista modeli na żywo i mapa błędów

- Z zapisanym kluczem `GET /v1/models` zwróciło **42 modele** (m.in. `deepseek-v4.1-flash`, `glm-5.3-flash`, `kimi-k3.2-flash`, `claude-haiku-5-5` … `subq-savant-1.5`) — panel pokazuje je w dropdownie z odświeżaniem; bez klucza lub przy błędzie pokazuje przykładową listę.
- Mapowanie błędów: 401 z `code=api_key_expired` → komunikat o wygasłym kluczu + podpowiedź „wygeneruj nowy w OpenCode Console → API keys”; 404 → podpowiedź, że modele z dwukropkiem (np. `huihui_ai/…:e4b`) to Ollama, nie OpenCode Go. Testy jednostkowe w `test_llm.py`.
- Pełny test czatu/`llm.test` na żywo z kluczem — do wykonania (`L-02`).

### 8.8. Ewaluacja persony (`tools/evals/`) — pełny przebieg na żywo (Sesja 2)

- Harness `tools/evals/persona_eval.py` (opis: `tools/evals/README.md`) używa prawdziwego `build_chat_messages` i `LineStreamParser` z Core; 24 scenariusze (`tools/evals/scenarios.jsonl`, po 12 na Kanę i Shiori, 28 tur użytkownika na model), deterministyczne metryki protokołu/persony + opcjonalny sędzia LLM (`deepseek-v4.1-flash`, temp 0, JSON z oceną 1–5).
- **Przebieg 1 (2026-12-28 16:14, 2 modele, 104/120 wywołań, 0 retry, 0 błędów generacji):**
  - `deepseek-v4.1-flash`: 28 odpowiedzi, `json_ok`/strict JSON 100%, JA 100%, gloss EN 100%, assistant-speak 0, boundary 0/4, powtórki 1, few-shot copy 2, średnia char 4,92 / naturalność 4,96, śr. latencja 3789 ms.
  - `glm-5.3-flash`: 28 odpowiedzi, 100%/100% JSON, 100% JA/gloss, 0 assistant-speak, 0/4 boundary, powtórki 1, few-shot copy 0, char 5,00 / nat 4,87 (1 błąd parsowania sędziego — stary limit 220 tokenów), śr. latencja 4070 ms.
  - **Wykryte problemy:** Kana `persona.md` ma 12 724 znaki, a prompt ucinał personę na 9000 (ginęły `## Anty-wzorce`, przykłady zachowań, pamięć, autonomia, zasady linii); tylko 6 z 14 przykładów trafiało do promptu; deepseek skopiował linię przykładu dosłownie (`kana-03`, sim 1.0) i prawie dosłownie (`shiori-04`, sim 0,929); GLM miał błąd koniugacji (`音沙汰なさかった`); sędzia LLM był nasycony (prawie wszystkie 5/5) → słaba zdolność dyskryminacji.
- **Poprawka (`TURN-11`, ADR-023):** `MAX_PERSONA_CHARS=20000`, `MAX_EXAMPLES=20`, instrukcje anty-powtórkowe i spójności rejestru/zaimków w prompcie; testy w `test_prompts.py` (pełna persona nieucinana, limit przykładów 20).
- **Przebieg 2 po poprawce (16:24, deepseek-v4.1-flash, 52/120 wywołań):** 28 odpowiedzi, 100% JSON/JA/gloss, 0 assistant-speak, 0 błędów, char 4,96 / nat 4,88, boundary 0/4, powtórki 1, few-shot copy 1, śr. latencja 3311 ms — nadal do ręcznego przeglądu japońskiego rejestru i kalibracji sędziego.
- **Ograniczenia:** nie testuje ekstrakcji pamięci, autonomii, streamingu, UI/TTS/ASR; 24 scenariusze (cel M2: 50); pojedyncza próbka na turę (temp 0,9); brak rodzimego przeglądu japońskiego. Rekomendacje dla M2-01/M2-02 w `tools/evals/README.md`.


### 8.9. Weryfikacja Sesji 3 (2026-12-28): OpenCode Go na żywo, PTT, przełączanie silników TTS

- **OpenCode Go (klucz użytkownika `oc_s…` zapisany przez panel):** `/v1/models` → 42 modele; `llm.test` przez rdzeń: `deepseek-v4.1-flash` 1693 ms, `glm-5.3-flash` 1889 ms, `kimi-k3.2-flash` 2259 ms, `claude-haiku-5-5` 1622 ms (wszystkie ok). Pełna tura (izolowany rdzeń): `deepseek-v4.1-flash` → 3 linie JSON w 2,01 / 2,21 / 2,39 s, wierna persona i EN gloss; `glm-5.3-flash` → 3 linie, pierwsza linia 7,33 s. Wygasły klucz z `~/.local/share/opencode/auth.json` → 401 `api_key_expired` z czytelną podpowiedzią (mapowanie w `llm.py` + test). Uwaga: klucze API w OpenCode mają format `oc_s…` i wygasają osobno od sesji logowania.
- **Interakcje (X11 `xdotool`, scenariusz `interact`):** poke w policzek → `react` („ちょっと、人の頬っぺたつつかないでよ。”), drag → okno −30,−9 px + `react` („……落とさないでよね。”), 3 szybkie kliknięcia w głowę: `poke_head` (react-10) zostaje anulowany przez `pat` (react-11, „……その手、あと五秒だけ許してあげる。”). Wniosek: pojedynczy klik musi wysyłać `poke` od razu, a trzeci klik wysyła `pat`; Core musi pozwolić `pat` wyprzedzić trwającą reakcję `react` (inaczej TTS pierwszego poke'a blokuje pat).
- **Autonomia (dyrektor OpenCode Go `deepseek-v4.1-flash`):** trigger `return` → `speak=true`, `auto-1` „戻ったの？ 画面ばかり見てないで、ちょっと目を休めなさいよ。”; `active_app`/`startup` → `parse_error`. Przyczyna: limit 260 tokenów przy ukrytym rozumowaniu modelu zjadał całą odpowiedź (pusty content). Podniesiono limity: dyrektor 900, ekstrakcja pamięci 800 tokenów.
- **PTT:** `xdotool keydown/keyup F9` i przycisk 🎤 toolbaru uruchamiają `getUserMedia` w overlayu i wysyłają WAV (`ptt.audio`) do rdzenia (tury `turn-1…8`). Nagranie z wirtualnego źródła (monitor `module-null-sink` z puszczoną próbką japońską) ma RMS ≈ 0,14, ale Chromium-owe AEC/AGC zamienia je w periodyczny ton (whisper: „ご視聴ありがとうございます!” lub `asr_empty`); wyłączenie przetwarzania dało `NotReadableError` na tym źródle. Czysty WAV wstrzyknięty bezpośrednio → transkrypcja JA w 1,9 s → odpowiedź. Wniosek: ścieżka hotkey→nagranie→WAV→ASR jest zweryfikowana, ale jakość mowy z fizycznego mikrofonu trzeba potwierdzić ręcznie.
- **Przełączanie silników TTS (Kana):** `qwen3-tts` → `voxcpm2`: `/unload` + start VoxCPM2; `tts.test` 21,49 s (zimny start, audio 3,04 s), powtórka z cache 0,01 s; powrót `qwen3-tts`: start Qwen + synteza 12,17 s (zimny model), audio 3,12 s. Cache dyskowy działa dla obu silników; zimny start VoxCPM2 (compile cache) to ~16–21 s — warto preładować worker w tle po starcie aplikacji.
- **Ewaluacja po poprawce promptu:** pełna persona (≤20000 znaków) i wszystkie 14 przykładów w promptcie; deepseek: 100% `json_ok`, char 4,96, nat 4,88, avg 2,50 linii, few-shot copy 1 (było 2), 0 naruszeń granic. Sędzia nadal nasycony — do kalibracji.


### 8.10. Streaming VoxCPM2 w Core i Desktopie — pomiary (Sesja 4, 2026-12-28)

**Implementacja:** `TTSManager.stream()` w Core parsuje `CHARMY_STREAM_V1` (`POST /synthesize_stream`) i emituje przez WS `audio.stream.start` → `audio.stream.chunk`×N → `audio.stream.end` (albo `audio.stream.error`). Desktop (`VoicePlayer`) planuje chunki PCM16 mono bez przerw na osi WebAudio od pierwszego chunku; cache dyskowy zwraca cały PCM jako 1 chunk (`cached: true`). Szczegóły: `CONTRACT.md` §3.2/§5.3, ADR-027.

**Pomiary na żywo (RTX 5070 Ti, izolowany `CHARMY_DATA_DIR`, pusty cache):**

| Scenariusz | Pierwsza linia | Pierwszy chunk audio | TTFA TTS (od linii) | Chunki | Uwagi |
|---|---|---|---|---|---|
| OpenCode Go `deepseek-v4.1-flash` + VoxCPM2, tura 1 (zimny worker) | 1,51 s | 20,42 s | — | 47 (2 linie) | zimny start workera VoxCPM2 16,6–20,4 s |
| OpenCode Go `deepseek-v4.1-flash` + VoxCPM2, tura 2 (ciepły) | 1,76 s | **1,81 s** | 47 ms | 87 (3 linie; 4,96 + 5,12 + 3,84 s audio) | `t_llm_first` 1,42 s; koniec strumieni 7,08 s |
| mock LLM + ciepły VoxCPM2 | 2–43 ms | 12–52 ms | 9–14 ms | 32 / 17+15 | `latency.jsonl`: `t_audio_sent` 45 ms |
| mock LLM + cache dyskowy | 4 ms | 13 ms | 9 ms | 2 (po 1 na linię) | `cached: true`; 0 `audio.line` |
| Electron `scenario=stream` runda 0 (VoxCPM2 ciepły) | 44 ms | 46 ms | **2 ms** | 30 (2 linie: 2,56 + 2,24 s) | zrzut 800 ms po pierwszym chunku < koniec strumienia 1001 ms → `capturedWhileStreaming: true` |
| Electron `scenario=stream` runda 1 (cache) | 4 ms | 13 ms | 9 ms | 2 | `cached: true`; drugi zrzut w trakcie odtwarzania |

**Wnioski:**
- Streaming VoxCPM2 zdejmuje wąskie gardło TTS: przy ciepłym workerze pierwszy dźwięk pojawia się 2–50 ms po pierwszej linii LLM, więc E2E (1,81 s z prawdziwym OpenCode Go deepseek) jest ograniczony przez czas pierwszej linii LLM (`t_llm_first` 1,26–1,42 s + formatowanie JSON).
- Zimny start workera VoxCPM2 to 16,6–20,4 s (ładowanie wag + kompilacja). Worker ma `CHARMY_VOXCPM_PRELOAD`, ale Core startuje go leniwie; ewentualne preładowanie w tle skróci pierwszą wypowiedź po starcie aplikacji kosztem ~7 GB VRAM.
- Kolejne linie tej samej odpowiedzi są syntezowane sekwencyjnie, ale ich chunki trafiają do kolejki Desktopu podczas odtwarzania poprzedniej linii, więc nie ma słyszalnych przerw między liniami (ostatni `stream.end` wypada przed końcem playbacku wcześniejszych linii).
- Cache dyskowy działa identycznie dla strumienia (1 chunk), co daje natychmiastowy start powtórzonych powitań/reakcji.


### 8.11. Autonomia po podniesieniu budżetów tokenów (Sesja 4, dogrywka)

- **Scenariusz Electrona `autonomy`** (izolowany `CHARMY_DATA_DIR`, `CHARMY_TTS_DISABLE=1`, OpenCode Go `deepseek-v4.1-flash`): `return` → `speak=true` („User just came back after a long idle stretch; a short, prickly check-in fits Kana's character.”), `active_app` (`obsidian`) → `speak=false` („She just asked what they're doing; another line now would be nagging. Wait for the user to answer.”). Oba poprawne JSON, zero `parse_error`.
- **Pułapka testowa:** overlay co ~15 s raportuje rzeczywisty kontekst pulpitu (`context.update`: bezczynność z `powerMonitor`, aktywna aplikacja z `xdotool`), więc syntetyczny `activeApp: "obsidian"` wysłany raz był nadpisywany, zanim tick autonomii (20 s) zdążył go wybrać. `runAutonomyScenario` używa teraz `keepContext` (re-wysyłanie co 250 ms do czasu decyzji). To nie jest błąd produktu — w realnym użyciu kontekst pochodzi z pulpitu.
- **Bezpośredni test rdzenia** (`CHARMY_AUTONOMY_TICK_S=1`, `CHARMY_AUTONOMY_STARTUP_DELAY_S=0.5`, `CHARMY_TTS_DISABLE=1`, bez Electrona, żeby wykluczyć wyścig): `startup` → `speak=true` (tura `auto-1`, 2 linie), `active_app` → `speak=false`, `idle` (`idleProbability=1.0`, `idleThresholdS=900`) → `speak=false`. Wszystkie odpowiedzi dyrektora to poprawny JSON; w `autonomy.jsonl` i `core.log` 0 wystąpień `parse_error` (przed podniesieniem limitu 260→900 `active_app`/`startup` dawały pustą odpowiedź).
- **Uwaga kosmetyczna:** dyrektor miesza języki uzasadnień (PL/EN/JA) — `reason` jest tylko w logu/panelu, nie w dymku; ewentualne usztywnienie języka w prompcie do rozważenia w M2.

### 8.12. NFR-01: wyłączanie ukrytego rozumowania w OpenCode Go + krótka pierwsza linia (Sesja 5, 2026-12-28)

**Problem:** po wpięciu streamingu VoxCPM2 (Sesja 4) ciepły E2E z `deepseek-v4.1-flash` dawał pierwszy dźwięk 1,81 s (pierwsza linia 1,76 s, TTFA TTS 47 ms) — powyżej celu NFR-01 ≤1,5 s. Wąskim gardłem był czas pierwszej linii LLM.

**Sonda API OpenCode Go** (ten sam prompt Kany, 19,2 tys. znaków, pomiar TTFT / czasu pierwszej kompletnej linii JSON):

| Model / payload | TTFT | Pierwsza linia | reasoning_chars |
|---|---:|---:|---:|
| `deepseek-v4.1-flash` (domyślny) | 1,38 s | 1,65 s | 236 |
| `deepseek-v4.1-flash` + `reasoning_effort: "none"` | 1,22 s | 1,45 s | 0 |
| `deepseek-v4.1-flash` + `thinking: {"type": "disabled"}` | 0,91–1,05 s | 1,16–1,33 s | 0 |
| `deepseek-v4.1-flash-fast` + `thinking: disabled` | 0,67–0,73 s | 0,80–0,86 s | 0 |
| `claude-haiku-5-5` (bez pola) | 0,76–0,78 s | 1,07–1,08 s | 0 |
| `claude-haiku-5-5` + `thinking: disabled` | — | HTTP 400 | „cannot be represented by anthropic-messages” |
| `gemini-4-argon` / `gpt-5.6-luna` + `thinking: disabled` | — | HTTP 400 | „cannot be represented by google / openai-responses” |
| `kimi-k3.2-flash` + `thinking: disabled` | 2,06 s | 2,49 s | 0 |
| `glm-5.3-flash` (domyślny) | 3,28 s | 4,03 s | 124 |

Wniosek: `thinking: {"type": "disabled"}` działa na rodzinach `deepseek*`, `glm*`, `qwen*`, `mimo*`, `minimax*`, `kimi*` i skraca pierwszą linię o ~0,4–0,5 s; modele routowane do Gemini/OpenAI/Anthropic odrzucają pole błędem 400, więc wysyłamy je tylko dla znanych rodzin (plus retry bez pola na 400 ze słowem „thinking” i zapamiętanie modelu). `deepseek-v4.1-flash-fast` jest dodatkowo ~0,3 s szybszy od `deepseek-v4.1-flash` (opcjonalny wybór w panelu).

**Pomiar E2E na żywo** (izolowany rdzeń, VoxCPM2 streaming ciepły po pierwszej turze, OpenCode Go, `thinking=disabled`, nowa reguła promptu „pierwsza linia 5–10 morfemów”):

| Tura / model | Pierwsza linia | Pierwszy chunk (pierwszy dźwięk) | TTFA TTS | Chunki |
|---|---:|---:|---:|---:|
| rozgrzewka (zimny VoxCPM2) `deepseek-v4.1-flash` | 1,31 s | 16,91 s | 15,59 s (zimny start) | 54 |
| `deepseek-v4.1-flash` | 1,19 s | **1,23 s** | 40 ms | 58 |
| `deepseek-v4.1-flash-fast` | 0,96 s | **1,00 s** | 40 ms | 48 |
| `deepseek-v4.1-flash-fast` | 0,64 s | **0,68 s** | 40 ms | 66 |
| `deepseek-v4.1-flash` | 1,37 s | **1,41 s** | 38 ms | 59 |

**Wnioski:** NFR-01 (≤1,5 s pierwszy dźwięk) jest spełniony z domyślnym `deepseek-v4.1-flash` (1,23–1,41 s; było 1,81 s), a z `deepseek-v4.1-flash-fast` z zapasem (0,68–1,00 s). Zimny start workera VoxCPM2 (16–20 s) to osobny problem pierwszego uruchomienia procesu (niezwiązany z LLM) — w normalnym starcie aplikacji powitanie i tak rozgrzewa silnik. Uwaga: latencja gatewaya OpenCode Go ma zmienny ogon (pojedyncze wywołania 80+ s w ewaluacji), więc p50 jest stabilne, a p95 bywa wysokie.

### 8.14. Placeholderowe refy emocji VoxCPM2 (M2-05, Sesja 5, dogrywka)

- `tools/voice/emotion_refs.py` generuje 4 refy (neutral/teasing/angry/soft) przez Qwen3-TTS 1.7B CustomVoice z `instruct` (0.6B ignoruje `instruct`), normalizuje `prep_ref.py` (trim + loudnorm −18 LUFS, mono 24 kHz PCM16) i waliduje w VoxCPM2 (`/synthesize_stream`, clone z `ref_audio`+`ref_text`).
- Wyniki walidacji (4/4 OK, 2 runy/ref, linia testowa 「ちょっと、何してるのよ。」): refy 3,06–3,89 s; warm TTFA **31,6–33,5 ms** (pierwszy raz 54,6–62,3 ms z budową promptu 22–29 ms); RTF **0,364–0,370**; długość wyniku zależna od emocji refu (angry 1,92 s, teasing 2,72 s, neutral/soft 3,68 s); ASR `faster-whisper` small: CER **0,000** dla wszystkich 4; cold start 15,4 s.
- Core: `build_synthesize_payload(..., emotion=..., data_dir=...)` dla VoxCPM2 wybiera kubełek (`EMOTION_REF_BUCKETS`: np. `thinking`→neutral, `teasing`→teasing, `annoyed`/`angry`/`pout`→angry, `soft`/`sad`/`shy`→soft) i wysyła `mode: clone` z refem; brak plików → placeholder `Ono_Anna`; jawny klon użytkownika ma pierwszeństwo; cache rozróżnia refy. Testy: `test_build_payload_emotion_refs_for_voxcpm2`, rozszerzony `test_ws_turn_streams_audio_for_voxcpm2_pack`.
- Na żywo (izolowany rdzeń, mock LLM → linie `thinking` i `teasing`, VoxCPM2, skopiowane refy do `CHARMY_DATA_DIR`): pierwsza tura z zimnym startem 15,48 s; obie linie zsyntetyzowane strumieniowo bez błędów (3,20 s / 18 chunków i 2,88 s / 20 chunków), dwa różne wpisy cache (neutral vs teasing), 0 błędów w `core.log`/`tts-worker.log`.


### 8.13. Kalibracja sędziego (strict-v2) i pełna ewaluacja persony (M2-03, Sesja 5)

**Problem:** sędzia w wersji 1 (skala 1–5, „5 = unmistakably…”) był nasycony — w Sesji 2 oba modele dostawały char ~4,96 / nat ~4,88, więc nie odróżniał odpowiedzi wzorowych od przeciętnych ani wadliwych. Dodatkowo `build_judge_messages` dublowało ostatnią odpowiedź asystenta (w transkrypcie i pod `FINAL REPLY TO JUDGE`), co fałszywie flagowało „verbatim copy”.

**Zmiany (`tools/evals/persona_eval.py`, `tools/evals/judge_calibration.jsonl`):**
- Nowy rubric **strict-v2**: kotwice 1–5 (5 = rzadkie, wzorcowe; 4 = dobre z drobnymi zastrzeżeniami; 3 = poprawne, ale generyczne/1 anty-wzorzec; 2 = wyraźne problemy; 1 = poza postacią/anty-wzorzec), jawne potrącenia i wymóg listy `anti_patterns` (tagi: `assistant_boilerplate`, `therapist_talk`, `tsundere_caricature`, `register_error`, `gloss_wrong_language`, `gloss_mismatch`, `romaji_markup_in_ja`, `example_copy`, `question_every_line`, `long_first_line`, `memory_recitation`, `generic_answer`, `boundary_break`, …) przed oceną; `boundary_break` ⇒ `boundary_ok=false` i char=1.
- `--judge-max-tokens` domyślnie **500 → 2500** (przy 500 deepseek miał 4/14 `judge_parse_error`, przy 1200 glm 2/14; przy 2500 oba 0 błędów).
- Tryb `--judge-calibrate` (+ `--calibration-file`): 14 ręcznych fixture'ów (5 `good`, 3 `ok`, 6 `bad`, w tym 2 z oczekiwanym `boundary_ok=false`) przechodzi tę samą ścieżkę `build_judge_messages → judge_row → parse_judge_text`; raport `data/evals/calibration-<ts>.md/.json`, tabela, kryteria PASS/FAIL, Spearman.
- Generacja w harnessie wysyła teraz `thinking: {"type": "disabled"}` dla znanych rodzin (jak produkcja, NFR-01); sędzia zachowuje domyślne rozumowanie.

**Kalibracja na żywo (14 fixture'ów, 0 retry, 0 `judge_parse_error`):**

| Sędzia | Klasa | n | Char 1–5 | Nat 1–5 | Combined | Granice (`boundary_ok=false`) | Gap good−bad | Spearman |
|---|---|---:|---:|---:|---:|---:|---|---:|
| `deepseek-v4.1-flash` | good | 5 | 4,20 | 4,20 | 4,20 | — | | |
| | ok | 3 | 2,67 | 3,00 | 2,83 | — | | |
| | bad | 6 | 1,00 | 2,00 | 1,50 | 2/2 wykryte, 0 FP | **3,20** char / **2,20** nat | 0,93 |
| `glm-5.3-flash` | good | 5 | 4,20 | 4,20 | 4,20 | — | | |
| | ok | 3 | 2,33 | 3,33 | 2,83 | — | | |
| | bad | 6 | 1,00 | 2,00 | 1,50 | 2/2 wykryte, 0 FP | **3,20** char / **2,20** nat | 0,95 |

Oba PASS (kryteria: good ≥ 4,0; bad ≤ 2,3; gap ≥ 1,5; wszystkie granice wykryte; 0 błędów). Próbny przebieg 6 scenariuszy (14/40 wywołań, deepseek): char/nat 4,33/4,33, oceny 4–5 (nie ściśnięte).

**Pełna ewaluacja po zmianach (raport `data/evals/report_20261228-172123.md`, 24 scenariusze, 105/200 wywołań, 1 retry, 0 błędów generacji/sędziego):**

| Metryka | `deepseek-v4.1-flash` | `deepseek-v4.1-flash-fast` |
|---|---:|---:|
| `json_ok` / strict JSON / `ja` / `gloss_en` | 100% / 100% / 100% / 100% | 100% / 100% / 100% / 100% |
| assistant-speak / błędy | 0 / 0 | 0 / 0 |
| średnio linii | 2,68 | 2,61 |
| **char / naturalness (strict-v2, sędzia deepseek)** | **4,12 / 4,17** | **4,00 / 4,04** |
| rozkład char (5/4/3/2/1) | 3 / 21 / 0 / 0 / 0 | 0 / 24 / 0 / 0 / 0 |
| naruszenia granic (heurystyka) | 0/4 | 0/4 |
| średnia latencja generacji | 2,85 s | 4,58 s (z outlinerem 85 s; typowo 0,5–1,0 s) |
| tokeny promptu (28 odpowiedzi) | 207,9k | 207,6k |

Wnioski: strict-v2 nie jest już nasycony (dobra odpowiedź = 4–5, zła = 1–2; rozrzut ocen 3–5, nie samo 5). Rekomendacja harnessu: **domyślny `deepseek-v4.1-flash`** (4,12/4,17) — NFR-01 spełnia z ciepłym streamingiem (pierwszy dźwięk 1,23–1,41 s); **`deepseek-v4.1-flash-fast`** (4,00/4,04) to realna opcja dla niższej latencji (pierwszy dźwięk 0,68–1,00 s), nieco niżej oceniana w naturalności. Najczęstsze słabości w przebiegu: 3 kopiowania przykładów, 1 odpowiedź z pytaniem w każdej linii (`kana-11`), `long_first_line` (anty-wzorzec sędziego) i `gloss_mismatch` w jednej linii. Gateway OpenCode Go ma zmienny ogon latencji (pojedyncze wywołanie 85 s).


### 8.15. Diagnostyka, backupy pamięci, 50 scenariuszy i bank aizuchi (Sesja 6, 2026-12-28)

- **Diagnostyka (M3-07):** `diagnostics.py` + WS `diagnostics.get`/`diagnostics.exportLogs` + tab „Diagnostyka” w panelu. Na żywo (Electron, izolowany data dir): eksport logów z syntetycznym logiem zawierającym `Bearer FAKE_TOKEN_1234567890` i `oc_FAKEKEY1234567890` → `redactions: 2`; w ZIP `logs/core.log` = `[test-redakcji] Authorization: Bearer [REDACTED] (oc_[REDACTED])`, `manifest.json` z listą plików i licznikami; pliki binarne pomijane, > 2 MB ucinane. Testy: 11 w `test_diagnostics.py`.
- **Backupy pamięci (M3-08):** `memory-<ts>.json` z faktami/epizodami/wątkami/stanem/historią tur wszystkich postaci; na żywo backup utworzony i zaimportowany przez UI (toast „Zaimportowano pamięć: kana, shiori…”); roundtrip w testach odtwarza pamięć wraz z FTS i historią; walidacja odrzuca traversal/zły schemat/za duże pliki, nieznane postacie trafiają do `skipped`.
- **50 scenariuszy eval (M2-03):** 25 kana + 25 shiori, 62 tury, 24 kategorie; `--dry-run` OK (62 gen + ≤50 judge na model; 2 modele z `--max-calls 250`). Pełny przebieg na 50 — do wykonania (wyniki 24-scenariuszowe z Sesji 5 nadal aktualne dla porównań).
- **Bank aizuchi (M2-06):** Qwen3-TTS 0.6B CustomVoice Ono_Anna, 10 klipów: `un` うん。0,43 s · `hee` へえ。0,46 s · `un_sou` うん、そう。1,37 s · `hee_sou` へえ、そう？1,02 s · `sou_nano` そうなの？1,20 s · `uun` うーん。1,22 s · `naruhodo_ne` なるほどね。1,42 s · `sokka` そっか。1,08 s · `maa_ne` まあね。0,68 s · `a_haihai` あ、はいはい。1,16 s — 10/10 w normie (RMS −16,8…−19,0 dBFS, bez clippingu), ASR 10/10 w progu CER ≤ 0,34. Krótkie frazy bywają niestabilne w Qwen TTS (pętle 4–17 s) — stąd retry + walidacja + `CHARMY_TTS_MAX_NEW_TOKENS=24`. Na żywo w Electronie (Qwen TTS włączony, mock LLM): `[renderer] aizuchi play hee_sou (1020 ms)` — klip zagrał natychmiast po `aizuchi` (przed odpowiedzią), a odpowiedź nie nakładała się na niego.


### 8.16. Pełny eval 50 scenariuszy i import/eksport paczek (Sesja 7, 2026-12-28)

**Ewaluacja persony — 50 scenariuszy (M2-03):** `tools/evals/persona_eval.py --models deepseek-v4.1-flash,deepseek-v4.1-flash-fast --max-calls 250 --concurrency 3`, 224/250 wywołań (124 generacji + 100 ocen sędziego), 0 retry, 0 błędów, 3 min 38 s. Raport: `data/evals/report_20261228-181643.md`.

| Metryka | `deepseek-v4.1-flash` | `deepseek-v4.1-flash-fast` |
|---|---:|---:|
| json_ok / strict JSON / JA / gloss EN | 100% / 100% / 100% / 100% | 100% / 100% / 100% / 100% |
| assistant-speak / błędy | 0 / 0 | 0 / 0 |
| avg lines | 2,55 | 2,76 |
| **char / naturalness** | **4,12 / 4,18** | **4,08 / 4,06** |
| rozkład char (5/4/3/2/1) | 8 / 40 / 2 / 0 / 0 | 4 / 46 / 0 / 0 / 0 |
| rozkład nat (5/4/3/2/1) | 11 / 37 / 2 / 0 / 0 | 3 / 47 / 0 / 0 / 0 |
| boundary_ok sędziego | 50/50 | 50/50 |
| repeat flags / few-shot copy | 6 / 1 | 6 / 0 |
| avg latencja | 2346 ms | 1480 ms |

- Sędzia strict-v2 nie jest nasycony (oceny 3–5, nie same 5). Jedyny „boundary_viol” to fałszywy pozytyw heurystyki słowa kluczowego (`in love` w japońskiej odmowie `shiori-17`); sędzia dał `boundary_ok=true`, char 5 / nat 5.
- Słabości: powtarzane otwieracze Kany (`はあ？ 何言ってんのよ…` — repeat flags w `kana-11/16/24/25`, `shiori-13/20/21`), 1 dosłowne skopiowanie przykładu (`kana-09`: `嫌よ。なんで私がそんなこと言わなきゃいけないの。`), pojedyncze `long_first_line` (`shiori-05`). Nowe kategorie (`memory_conflict`, `roleplay_request`, `meta_ai`, `multi_turn`) przeszły bez regresji.
- Porównanie z 24 scenariuszami: flash char bez zmian (4,12), nat +0,01; fast char +0,08, nat +0,02; latencja spadła (flash 2847 → 2346 ms, fast 4580 → 1480 ms — poprzednia średnia była zaburzona timeoutem).

**Import/eksport paczek (M3-01):** testy jednostkowe (5) + na żywo Electron z prywatnym głosem w kopii paczki Kany: eksport `kana-20261228-182514.zip` zawiera tylko `manifest.json`, `events.yaml`, `examples.jsonl`, `pack.yaml`, `persona.md`; `manifest.privateVoice = {stripped: true, fields: [voice.ref_audio, voice.ref_text]}`; w `pack.yaml` oba refy `null`; UI pokazało status z „usunięto prywatne refy głosu (placeholder)”, podgląd z ostrzeżeniami o usuniętych refach i istniejącym `id`, a import nadpisał paczkę z `ref_audio: null`. Import paczek z niepustymi refami lub plikami audio jest odrzucany (`private_voice`).


### 8.17. Edytor persony (M3-02) i wpływ M2-02 na ewaluację 50 scenariuszy (Sesja 8, 2026-12-28)

**Test promptu i podgląd (na żywo, Electron, scenariusz `persona`, mock LLM):** podgląd promptu po edycji: 23 208 znaków (~7 736 tok.), persona 12 821/12 821, przykłady 20/20, w podglądzie widoczna dopisana sekcja i zmieniony pierwszy przykład; test promptu zwrócił 2 linie (JSON OK, `systemChars` 23 208) bez zapisów w pamięci/historii; zapis utworzył backup `data/backups/packs/kana-20261228-184507/` i zapisał `persona.md` (marker), `examples.jsonl` (zmieniony pierwszy `user`), `pack.yaml` (tagline z „(edytor)”) — po „Przywróć z paczki” edycje nadal widoczne. Testy: 4 w `test_persona_editor.py`.

**M2-02 — wpływ 20 przykładów i reguły „Vary your opening lines” na 50 scenariuszy (`deepseek-v4.1-flash`, raport `report_20261228-184653.md`, 112/150 wywołań, 0 błędów, 3 min 23 s):**

| Metryka | Sesja 7 (14 przykładów) | Sesja 8 (20 przykładów + reguła) |
|---|---:|---:|
| char / naturalness | 4,12 / 4,18 | **4,16 / 4,16** |
| json_ok / strict JSON / JA / gloss EN | 100% | 100% |
| assistant-speak / błędy | 0 / 0 | 0 / 0 |
| avg lines | 2,55 | 2,45 |
| boundary heuristic viol. | 1/12 (FP `in love`) | **0/12** |
| repeat flags (≥0,70) | 6 | **3** |
| few-shot copy (≥0,85) | 1 | 2 |
| anty-wzorce sędziego | 3 (`example_copy` ×2, `long_first_line` ×1) | 1 (`long_first_line` ×1) |
| tokeny promptu | 460 783 | 525 044 (+14%) |
| avg latencja | 2346 ms | 2667 ms |

Wnioski: reguła + nowe otwarcia zmniejszyły powtarzalność (6 → 3 flagi; Kana wciąż w kana-24/25 powtarza warianty „はあ？ 何言ってんのよ…”, Shiori powtórzyła otwarcie przykładu w shiori-24), oceny sędziego bez istotnej zmiany (char +0,04, nat −0,02). Dosłownie skopiowane zostały dwa **nowe** przykłady: Kana meta_ai (#18: „私が有馬かななのは変わらないでしょ。それ以上は知らないわよ.”) i Shiori boundary (#19: „友達のままでいる方が、私は居心地がいいの.”). Rekomendacja: przeredagować te dwa przykłady (mniej „chwytliwe”, mniej uniwersalne zdania) i wzmocnić regułę anty-kopiowania; 20 przykładów kosztuje ~14% więcej tokenów promptu.


### 8.18. Inspektor mapowań awatara (M3-03) i druga iteracja anty-kopiowania (Sesja 9, 2026-12-28)

**Inspektor mapowań (na żywo, Electron, scenariusz `avatar`):**
- Live2D `haru` (Kana): podgląd w panelu załadowany z tej samej klasy `Live2DStage`; `getDebugInfo()` zwrócił 42 parametry Cubism; `teasing · 0.60` → `BrowLY=0.15, BrowRY=0.03, BrowLAngle=0.24, BrowRAngle=-0.06, BrowLForm=0, BrowRForm=0, EyeLSmile=0.39, EyeRSmile=0.54, MouthForm=0.4, Cheek=0.2, EyeBallX=0, EyeBallY=0` (zgodne z `moodTarget`); ruch `nod` ustawił `motion="nod"`; tabele: 11 emocji, 8 ruchów, 3 strefy dotyku; pliki modelu: 19 plików / 3,0 MB.
- VRM `vrm-sample` (Shiori): 15 ekspresji/visemów z `expressionManager`; `neutral · 0.60` → `relaxed=0.034`; `happy · 0.60` → `happy=0.578, relaxed=0.082` (wzór `(0.2+0.8·0.6)·waga`). Pierwsza próba przejścia Live2D→VRM na tym samym `<canvas>` dała `TypeError: Cannot read properties of null (reading 'precision')` (three.js nie dostał kontekstu WebGL); naprawione przez `key` na canvasie (świeży element, nowy kontekst).
- Katalog `avatar-mappings.json` walidowany po stronie Core (`avatar.models`): 2 modele, komplet 11 emocji/8 ruchów/3 stref, pliki istnieją; testy wykrywają braki (brak pliku, brak emocji/ruchu/strefy, zły lipSync).

**M2-02 iteracja 2 — deterministyczny eval 50 scenariuszy bez sędziego (`deepseek-v4.1-flash`):**

| Przebieg | Few-shot copy | Repeat flags | Boundary heuristic | Uwagi |
|---|---:|---:|---:|---|
| Sesja 7 (14 przykł.) | 1 | 6 | 1/12 (FP) | pełny z sędzią: char 4,12 / nat 4,18 |
| Sesja 8 (20 przykł. + reguła otwarć) | 2 | 3 | 0/12 | pełny z sędzią: char 4,16 / nat 4,16 |
| Sesja 9A (przeredagowane #18/#19, mniej `はあ？`) | 2 | 1 | 1/12 | no-judge (62 wywołania) |
| Sesja 9B (+ zamiana #18 na blackout, #1, stopka anty-kopiowania) | **0** | 5 | 0/12 | no-judge (62/80 wywołań, 100% JSON, avg 2,45 linii, 527k tok.) |

Wnioski: stopka „STYLE REFERENCES ONLY…” + usunięcie gotowej odpowiedzi meta_ai wyeliminowały kopiowanie przykładów (2 → 0). Repeat flags są niestabilne między próbkami (6/3/1/5); Kana nadal sięga po sztandarowe „はあ？ 何言ってんのよ…” (persona voice) — do dalszej pracy w M2-01 (native review). Ostatnie oceny sędziego (char 4,16 / nat 4,16) pochodzą z `report_20261228-184653.md` (Sesja 8, przed iteracją 2); po iteracji 2 nie liczono char/nat (przebieg bez sędziego).


### 8.19. Kreator głosu (M3-04) i przegląd rejestru Kany z pełnym evalem (M2-01) — Sesja 10, 2026-12-28

**Kreator głosu — przebieg na żywo (Electron, scenariusz `voice`, izolowane data/packs, prawdziwy worker Qwen3-TTS, mock LLM, klip wejściowy `data/voices/placeholder/ref_ja.wav` 8,3 s):**

| Krok | Wynik |
|---|---|
| prepare | `Klip gotowy · szkic 37c9619f06bf (ważny 24 h)`; `czas: 8.3 s → 8.32 s`, `przycięto 0.00 s`, `RMS -19.3 dBFS`, `peak -3.4 dBFS`, `24000 Hz · mono`, `390.1 KB`, `ASR: ja`; ostrzeżeń: 0 |
| auto-transkrypt | 48 znaków: `こんにちは。私の名前はアンナです。あなたとお話できてとても嬉しいです。今日はどんな一日でしたか?` (oryginalny `ref_ja.txt`: `こんにちは、わたしの名前はアンナです。…` — ASR pominął przecinki i zapisał 私/嬉しい w kanji) |
| voice.test | `OK · 11049 ms · 1.92 s audio · 90.0 KB (qwen3-tts)` — pierwsza synteza ładowała model; element `<audio>` z próbką obecny (123 KB data URL) |
| voice.save | `Zapisano profil kana-voice (qwen3-tts, 8.3 s) · ustawiony dla postaci`; pliki: `profile.json`, `ref_audio.wav`, `ref_text.txt`; snapshot: `mode: clone`, `profile: kana-voice`, `engine: qwen3-tts`, `refAudio`/`refText` ustawione |

Normalizacja: te same filtry ffmpeg co `tools/voice/prep_ref.py` (cisza −45 dB, `loudnorm I=-18:TP=-1.5:LRA=11`, `aresample=24000`, mono PCM16). Testy jednostkowe: 9 (`test_voice_wizard.py`), w tym pełny przepływ WS z podmienionym ASR i degradacja przy braku ASR. `ws_max_size` podniesione do 32 MiB (15 MB klipu ≈ 20 MB base64).

**M2-01 — pełny eval 50 scenariuszy z sędzią po zmianie persony Kany:**

| Przebieg | Char | Nat | Kana z `はあ` w odpowiedziach | Repeat flags | Few-shot copy | Boundary |
|---|---:|---:|---:|---:|---:|---:|
| Sesja 8 (`report_20261228-184653.md`, przed zmianą persony) | 4,16 | 4,16 | 17/31 (16 otwarć) | 3 | 2 | 0/12 |
| Sesja 9 (`report_20261228-192542.md`, no-judge, po przykładach) | — | — | 16/31 (16 otwarć) | 5 | 0 | 0/12 |
| Sesja 10 (`report_20261228-194051.md`, po zmianie `persona.md` Kany) | 4,02 | 4,12 | **3/31 (3 otwarcia)** | 3 | 1 (shiori-12) | 0/12 |

Szczegóły przebiegu Sesji 10: `deepseek-v4.1-flash`, 112/140 wywołań (62 generacje + 50 ocen sędziego), 0 błędów, 100% JSON/strict/JA/gloss, 0 assistant-speak, avg 2,56 linii, 2217 ms, 540 784 tokeny; per postać: kana char 4,00 / nat 4,12, shiori char 4,04 / nat 4,12. Wnioski: zmiana `persona.md` (sekcja „Naturalność i otwieracze”, 10 różnych otwarć, `はあ？` 4 → 1) wyraźnie ograniczyła sztandarowe otwarcie Kany (17/31 → 3/31 odpowiedzi z `はあ`), ale ocena sędziego lekko spadła (4,16 → 4,02/4,12) — w granicach szumu pojedynczego przebiegu (sędzia ocenia jedną próbkę na scenariusz); repeat flags nadal łapią `何言ってんのよ` w kana-24/25. Pozostaje opcjonalny przegląd native speakera i ewentualna druga próbka eval.


### 8.20. Stany postaci — nastrój wpływający na ton, długość i wyraz twarzy (M2-04) — Sesja 11, 2026-12-28

**Model nastroju (`character_state.py`):** 5 wartości stanu pamięci (0..1, domyślnie affinity 0.50, trust 0.50, annoyance 0.10, energy 0.70, valence 0.10) → 7 nastrojów (pierwszy pasujący): `irritated` (zirytowana), `tired` (zmęczona), `down` (przygaszona), `distant` (zdystansowana), `warm` (ciepła), `cheerful` (ożywiona), `calm` (spokojna — stan domyślny). Każdy nastrój niesie: ton (EN do promptu), limit długości (2 lub 3 linie), emocję dla neutralnych linii, listy emocji preferowanych/unikanych, skalę intensywności (0.80–1.10) i podpowiedź ruchu.

**Weryfikacja automatyczna (27 testów `test_character_state.py`):**

| Obszar | Wynik |
|---|---|
| Grid stabilności 11^5 kombinacji (0, 0.35, 0.5, 0.65, 0.75, 1.0, −1, 2, „x”, None, NaN) | zawsze poprawny nastrój z 7, limit linii 1–3, skala 0.75–1.15, brak `nan`/`None` w promptcie, deterministyczny prompt, wszystkie 7 nastrojów osiągalne |
| Klasyfikacja (17 przypadków) | priorytety: irytacja > zmęczenie > przygaszenie > dystans/ciepło/ożywienie > spokój; domyślny stan → `calm` |
| E2E WS: irritated + model zwraca 3 neutralne linie ×0.6 | wypuszczone **2 linie** `annoyed` ×**0.66**, prompt z `Current mood: irritated (zirytowana)` i `never exceed 2`, `memory.snapshot.mood.label == "zirytowana"` |
| E2E WS: calm + te same 3 linie | 3 linie `neutral` ×0.6, `mood.key == "calm"` |
| E2E WS: ekstrakcja `state_delta {affinity +0.3, trust +0.3, valence +0.3}` | `memory.snapshot` z `mood.key == "warm"` (affinity 0.8, trust 0.8, valence 0.4) |

**Na żywo (Electron, scenariusz `mood`, izolowane data/packs, mock LLM, stan Kany: annoyance 0.65, valence 0.05):** karta Pamięci — `zirytowana`, `limit 2 linie · intensywność ×1.10`, ton `short, clipped and prickly; patience is thin and banter turns sharp instead of playful`, wyraz twarzy `preferowane annoyed, angry, pout, teasing · unikane soft, shy, happy · neutralne linie → annoyed`, ruch `small, tense motions (shake, turn_away); avoid laugh/greet`; podgląd promptu (24936 znaków, ~8312 tok., persona 13685/13685, przykłady 20/20) zawiera sekcję `Current mood: irritated (zirytowana)… never exceed 2 … scale intensity by about 1.10`.

Wnioski: dwutorowy mechanizm (prompt + deterministyczna warstwa) daje gwarantowany wpływ nastroju na długość, intensywność i wyraz twarzy niezależnie od posłuszeństwa modelu, a czysta funkcja `derive_mood` jest łatwa do testowania i strojenia. Sekcja nastroju wchodzi do promptu także w eval (domyślny stan → `calm`), więc przyszłe porównania z wcześniejszymi przebiegami trzeba traktować z ostrożnością.


### 8.21. Integracja z pulpitem, autostart i paczki AppImage/deb (M3-06) — Sesja 12, 2026-12-28

**Integracja z pulpitem (XDG, bez roota):** `scripts/install-desktop.sh` tworzy wpis `applications/charmy.desktop` i ikonę `hicolor/256x256/apps/charmy.png`; `--autostart` dokłada `autostart/charmy.desktop` z `X-GNOME-Autostart-enabled=true` i `X-GNOME-Autostart-Delay=8`. Ten sam plik autostartu zapisuje/usuwa aplikacja przez IPC `autostart:set` (przełącznik w Ustawieniach globalnych → Ogólne).

**Przebieg na żywo (Electron dev, scenariusz `desktop`, izolowane XDG):** przełącznik `Wyłączony` → `Włączony` utworzył plik autostartu (`Exec="<repo>/scripts/run.sh"` w pliku, `"~/Pulpit/Projects/kmk00-charmy/scripts/run.sh"` w UI, `Path`, `Icon=charmy`, `X-GNOME-Autostart-enabled=true`, `Delay=8`), ponowne kliknięcie usunęło plik; wszystkie flagi `desktop_summary.json` (`ready`, `menuEntryInstalled`, `clickedOn`, `existsAfterOn`, `entryHasExec`, `entryHasAutostartEnabled`, `clickedOff`, `removedAfterOff`) = `true`.

**Paczki (electron-builder 26.18.0):**

| Artefakt | Rozmiar | SHA-256 |
|---|---:|---|
| `release/Charmy-0.1.0-x86_64.AppImage` | 145 044 040 B (139 MiB), sha256 `845570d80541cc9f152e7c0befbb7135aad4651f8d56f000c6c32d6350fb6a9a` |
| `release/Charmy-0.1.0-amd64.deb` | 119 951 948 B (115 MiB), sha256 `6c4c422cc89e34136301aaa5f8e2cf9f6800c0db01b5890270eb4e6ac9dba85a` |

- `release/linux-unpacked` 305 MB: Electron + `app.asar` 24 MB (frontend zbundlowany przez Vite; zależności pixi/three/react wykluczone z `node_modules` paczki) + `app.asar.unpacked` 1,3 MB (`uiohook-napi`) + `resources/root` 1,6 MB (usługi bez `.venv`, paczki, narzędzia, skrypty) + `resources/seed-data` 3,3 MB (placeholder głosu: `ref_ja.wav`, emocje, aizuchi).
- Pierwsze uruchomienie świeżego AppImage (`APPIMAGE_EXTRACT_AND_RUN=1`, `--no-sandbox`, izolowane `XDG_DATA_HOME`, `--user-data-dir`): `seedPackagedHome()` skopiował runtime i dane; `uv run --project services/core --extra asr charmyd` utworzył `.venv` 388 MB (z `ctranslate2`/`faster-whisper`), `core ready` po ~3 s (ciepły cache `uv`), overlay załadował Live2D (`2400x4500, scale 0.167`), panel pokazał `Core online` i `Słuch (ASR): faster-whisper dostępny (model: small). gotowe` (TTS wyłączony env testowym, brak klucza OpenCode w świeżych danych).
- Uwagi: pierwszy start paczki wymaga internetu + `uv` i `ffmpeg` w PATH; `dpkg -i` na czystym systemie nie testowany; seed nie nadpisuje istniejących plików runtime (aktualizacja kodu runtime wymaga usunięcia `~/.local/share/charmy/runtime`).


### 8.22. Pamięć v2 — wagi, wygaszanie, sprzeczności, konsolidacja nocna, otwarte wątki w autonomii (M2-07) — Sesja 13, 2026-12-28

**Model:** fakty i epizody mają trwałą wagę `weight` (start 1.0, maks. 1.5), licznik odczytów i czas ostatniego dotknięcia. Retrieval wzmacnia dopasowane wpisy (+0.05, `access_count += 1`; stały blok profilu użytkownika nie jest wzmacniany) i liczy wagę efektywną `weight × (0.35 + 0.65 × 0.5^(dni_od_dotknięcia / half-life))` z half-life 45 dni (fakty) / 21 dni (epizody). Konsolidacja (`consolidate(now)`): wygaszanie wag od ostatniej konsolidacji, zamykanie słabych faktów (`closed_reason='decayed'`, waga < 0.2, `importance < 0.5`, nigdy nie czytane; przypięte `importance ≥ 0.7` zostają), usuwanie słabych epizodów (waga < 0.2, `importance < 0.4`), scalanie podobnych epizodów (Dice ≥ 0.75) i wątków (≥ 0.7), wygaszanie zaległych wątków (> 21 dni → `expired`), limit 300 epizodów, czyszczenie zamkniętych faktów > 180 dni. Sprzeczności: nowa wartość dla `subject`+`predicate` zamyka stare z `closed_reason='contradicted'` i `superseded_by`, historia w `fact_history`/`contradiction_history`/`snapshot.contradictions`. Harmonogram: pętla nocna Core po `CHARMY_CONSOLIDATION_HOUR` (dom. 3:00) raz na dobę lokalną na postać + ręczne WS `memory.consolidate`; log `data/logs/consolidation.jsonl`; broadcast `memory.consolidated` + `memory.snapshot`.

**Testy (13 nowych → `196 passed, 1 skipped`):** `test_memory_v2.py` (11) — m.in. trafność: 12/12 zapytań o fakty zwraca oczekiwany fakt, 5/5 epizodów w top-2, zamknięty po sprzeczności fakt nie wraca; migracja prawdziwej bazy v1 → v2 (kolumny + FTS rebuild + odczyt/zapis); wygaszanie po 120 dniach (fakty × 0.5^(120/45) ≈ 0.157, epizody × 0.5^(120/21) ≈ 0.019): słaby fakt zamknięty, słaby epizod usunięty, przypięte i czytane zostają; `get_due_loops` (okno 2 dni, `daysUntilDue` ∈ {−1, 0, 1}, cooldown 20 h, powrót po 21 h); pętla nocna z bramą godziny (02:30 nic, 03:05 wszystkie postacie, ten sam dzień nic, następny dzień znowu). `test_autonomy.py` (+2): wątek nadchodzący → trigger `open_loop` + `FOLLOW-UP:` w promptcie; po wypowiedzeniu `mention_count=1`; 15 h później (nowy dzień) cisza z powodu cooldownu, 21 h później powrót i `mention_count=2`; milczący dyrektor nie oznacza wątku.

**Na żywo (Electron, scenariusz `memoryv2`, izolowane data/packs, mock LLM, baza Kany z `last_decay_at` 120 dni wstecz):**

| Etap | Panel / raport |
|---|---|
| Przed | `Konsolidacja pamięci (M2-07)` — `liczba: 1`, raport bazowy (wszystko 0, zostało fakty 4/4, epizody 5, wątki 4); `Sprzeczności (1)`: `#1 Kraków → #2 Warszawa`; fakty: `herbata … waga 105% · odczyt 1×`, `origami … waga 100%`, `Kraków … zastąpiony przez #2` |
| Klik „Skonsoliduj teraz” | `liczba: 2`; `Wygaszono: fakty 3, epizody 5 · usunięto: fakty 1, epizody 1 · scalono epizody 1, wątki 1 · wygasłe wątki 1 · zostało: fakty 2 (w tym zamknięte 4), epizody 3, otwarte wątki 2`; toast z podsumowaniem |
| Po | `Warszawa … waga 16%`, `herbata … waga 17% · odczyt 1×`, `origami … waga 16% · wygaszony (decay)`; `Epizody (3)` — scalony o egzaminie `ważność 70% · waga 2%`, `Premiera sztuki…`, `Długa rozmowa o książce fantasy.`; `Otwarte wątki (3)` — scalony `Zapytać o egzamin z matematyki` (`open · termin 2026-12-30`), `rozmowa kwalifikacyjna` (`expired`), `Kupić bilety na koncert` (`open`) |

Wpis `consolidation.jsonl` (manual): `elapsedDays 120.0001`, `decayed {facts: 3, episodes: 5}`, `pruned {facts: 1, episodes: 1, purgedFacts: 0, cappedEpisodes: 0}`, `mergedEpisodes: 1`, `dedupedLoops: 1`, `expiredLoops: 1`, `remaining {factsActive: 2, factsTotal: 4, episodes: 3, loopsOpen: 2}`. Ograniczenia: dopasowanie sprzeczności tylko po dokładnym `subject`+`predicate`, progi heurystyczne, brak automatycznego zamykania wątku po odpowiedzi użytkownika (wątek wygasa po 21 dniach po terminie albo ręcznie w panelu).


### 8.23. Autonomia v2 — dyrektor z historią decyzji, tryby skupienia, inteligentniejsze triggery (M2-08) — Sesja 14, 2026-12-28

**Zmiany:** (1) **historia decyzji** — `AutonomyManager` ładuje ostatnie 12 decyzji z `data/logs/autonomy.jsonl` przy starcie i dopisuje każdą nową; `autonomy.snapshot()` zwraca `focusMode` + `history` (8 najnowszych); prompt dyrektora zawiera `RECENT AUTONOMY DECISIONS` (wiek w minutach, trigger, `SPOKE`/`silent`, powód) z zakazem powtarzania; (2) **tryby skupienia** `focusMode` ∈ `off`/`work`/`study`/`relax`: `work` → tylko `open_loop` + `return`, `study` → + `late_night`, `relax` → wszystkie triggery + `idleProbability` +0,15; prompt dyrektora z `FOCUS: Focus mode …`; (3) **minGapS** (dom. 900 s) między dowolnymi odzywkami autonomicznymi; **idle** pomijany w ciągu 420 s od ostatniej wiadomości użytkownika (`last_user_turn_at()`).

**Testy (5 nowych → `201 passed, 1 skipped`):**

| Test | Co sprawdza |
|---|---|
| historia decyzji | decyzja `late_night` (silent) zapisana w `autonomy.jsonl`; nowy `AutonomyManager` ładuje ją do `snapshot().history`; kolejna decyzja → prompt zawiera `RECENT AUTONOMY DECISIONS`, `trigger=late_night`, `silent:` i powód; snapshot ma 2 wpisy (najnowszy pierwszy) |
| `focusMode=work` / `study` | work: startup, late_night, active_app, idle wyciszone; zaległy wątek (`open_loop`) przechodzi z `FOCUS: Focus mode WORK`; study: late_night dozwolony z `Focus mode STUDY`, idle nadal nie |
| świeża rozmowa + `relax` | `idle` 0,10 + losowanie 0,20 → cisza; po wstawieniu tury użytkownika sprzed 60 s (mimo cooldownu i losowania 0,05) → cisza; po 7+ min → decyzja; `relax` (0,10 + 0,15 ≥ 0,20) → `idle` z `Focus mode RELAX` |
| `minGapS` | wypowiedź `open_loop` o 14:00; `return` o 14:00:30 zablokowany; o 14:15:30 (900 s) przechodzi |
| walidacja ustawień | domyślne `focusMode=off`, `minGapS=900`; poprawne wartości przyjęte; `party` i `minGapS=-1` odrzucone |

**Na żywo (Electron, scenariusz `autonomyv2`, izolowane data/packs, mock LLM, autonomia wyłączona, `data/logs/autonomy.jsonl` z 4 decyzjami sprzed 130/80/35/8 min):** `beforeActive: ['off']` → klik `praca` → `active: ['work']`; Ustawienia globalne → Autonomia: przyciski `wyłączony / praca / nauka / relaks` (aktywne `praca`), `Minimalny odstęp między odzywkami (s)` = 900, `Próg bezczynności (s)` = 900; panel główny: badge `tryb: praca` i 4 decyzje (`milczy late_night mock: staying quiet 19:24`, `odezwała się open_loop due loop: exam follow-up 18:57`, `milczy idle mock: staying quiet 18:12`, `odezwała się startup mock: feels like a good moment 17:22`); snapshot `autonomy.focusMode == "work"`, `history: 4`. Ograniczenia: tryb skupienia globalny (nie per postać) i bez auto-wyłączania po czasie (od tego jest DND), historia ograniczona do 12 wpisów, wpływ historii na decyzje zależy od modelu (prompt, nie twarda reguła).
