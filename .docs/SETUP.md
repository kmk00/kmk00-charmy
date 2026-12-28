# Setup — co przygotować i jak uruchomić

Status na 2026-12-28: dokument przygotowawczy. Konkretne komendy uruchomienia pojawią się po M0 (`DOC-07`, `CORE-07`).

---

## 1. Co po stronie użytkownika

| Rzecz | Do czego | Kiedy | Jak |
|---|---|---|---|
| Klip referencyjny głosu | Zero-shot klon w TTS i bake-off | M0 (mile widziany od razu) | 8–15 s czystej mowy jednej osoby, bez muzyki; format WAV/FLAC/MP3; **transkrypt po japońsku** w pliku `.txt`. Opcjonalnie 2–3 dodatkowe klipy na emocje (zły, złośliwy, miękki). Wrzuć do `data/voices/<nazwa>/refs/` — katalog jest poza repo |
| Klucz OpenCode | Mózg w chmurze (Go lub Console pay-as-you-go) | przed M1.3 (wcześniej działa Ollama) | Konto na <https://opencode.ai/console> → subskrypcja Go ($10/mc) lub balance → personal API key. Klucz wpiszesz w panelu (Ustawienia globalne → Konta i API). Uwaga: Go jest zaprojektowane pod agentów kodujących — możliwe limity przy companionie; awaryjnie Ollama |
| Ollama | Mózg lokalny (działa od M1.1 bez żadnych kosztów) | już zainstalowana | Powinna działać usługa na `127.0.0.1:11434`; modele można wybierać w panelu (lista z `/api/tags`) |
| Decyzja o drugiej postaci testowej | Test przełączania companionów | M1.1 | Domyślnie proponuję oryginalną, dorosłą postać o kontrastowym charakterze (spokojna, uprzejma, nieco kuudere). Nazwa i charakter do ustalenia |
| Docelowy awatar Kany | Zamiast sample w M1 | M2 | VRM z VRoid Studio (darmowo, własna postać) **albo** zlecony model Live2D (koszt czasowo-pieniężny) |
| Decyzja o licencji repo | Publikacja kodu | M3 / przed upublicznieniem | Domyślnie brak licencji = wszystkie prawa zastrzeżone |

> **Prywatność:** klipy głosu, wygenerowane próbki, modele i bazy pamięci trzymamy w `data/` (`.gitignore`). Nigdy nie commitujemy ich do repozytorium.

---

## 2. Środowisko (stan obecny)

| Element | Stan |
|---|---|
| System | CachyOS, Cinnamon na X11 |
| GPU | NVIDIA RTX 5070 Ti 16 GB (sterownik 615.x) |
| RAM / dysk | 30 GB / ~190 GB wolne na `/home` |
| Python | systemowy 3.14 — nie używać bezpośrednio; `uv` tworzy środowiska 3.12 (core, Qwen3-TTS, VoxCPM) i 3.10 (CosyVoice) |
| Node / npm | Node v22.23.2 |
| Narzędzia | `git`, `gh` (zalogowany), `uv`, `ffmpeg`, `docker`, `ollama` |

---

## 3. Uruchomienie (docelowo — do uzupełnienia w M0)

Szkic docelowych komend (zostaną zaktualizowane po `CORE-07`):

```bash
# 1. Zależności core
cd services/core && uv sync

# 2. Zależności desktop
cd ../../apps/desktop && npm install

# 3. Tryb deweloperski (core + electron)
cd ../.. && ./scripts/dev.sh
```

- Core nasłuchuje tylko na `127.0.0.1` (losowy port + token w `data/runtime.json`).
- Workery TTS/ASR są uruchamiane przez Core na żądanie — nie trzeba ich startować ręcznie.
- Ollama musi działać, jeśli wybrano profil lokalny (`ollama serve` / usługa systemowa).

---

## 4. Pierwsze uruchomienie (docelowy onboarding w panelu)

1. Otwórz panel (start aplikacji).
2. Wybierz postać (np. Kana) → **Uruchom**.
3. Wybierz mózg: wykryta Ollama + model **albo** dodaj klucz OpenCode Go i przetestuj.
4. Wybierz głos: placeholder **albo** wgraj swój klip referencyjny z transkryptem i przetestuj.
5. Gotowe: przytrzymaj hotkey PTT (lub kliknij 💬 i wpisz tekst), żeby porozmawiać.

---

## 5. Rozwiązywanie problemów (będzie rozwijane)

- **Brak przezroczystości overlayu / czarne tło:** sprawdź compositing w Cinnamon (efekty okien), flagi GPU Electrona; szczegóły po spike'u `OVL-08`.
- **PTT nie działa poza aplikacją:** hotkey musi być globalny (`uiohook-napi`); zobacz `OVL-06`.
- **Ollama nie odpowiada:** `curl http://127.0.0.1:11434/api/tags`; sprawdź, czy usługa działa.
- **Brak miejsca na VRAM w trybie lokalnym:** użyj mniejszego modelu (np. `gemma-4-abliterated:e4b`) lub trybu API; patrz `PROJECT.md` §9.4.
- **Klucz API odrzucony:** sprawdź, czy to klucz z aktywnej subskrypcji Go lub salda Console; przetestuj w panelu („Testuj połączenie”).
