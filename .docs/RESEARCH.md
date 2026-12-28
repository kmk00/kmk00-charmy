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
