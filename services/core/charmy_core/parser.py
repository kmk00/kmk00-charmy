"""Parser „protokołu linii” LLM (JSON Lines) – odporny na typowe usterki.

Obsługuje:
- pełny strumień lub porcje (feed/finish),
- płotki markdown (```json ... ```),
- obiekty JSON zawinięte w {"lines": [...]} lub listę,
- naprawę typowych błędów (przecinki na końcu, pojedyncze cudzysłowy, brak cudzysłowów),
- fallback tekstowy (zwykły tekst → jedna linia z emotion=neutral).
"""

from __future__ import annotations

import ast
import json
import re
from dataclasses import dataclass
from typing import Any

from .config import EMOTIONS, MOTIONS
from .util import clamp

_STAGE_DIRECTION_RE = re.compile(r"\*[^*\n]{1,80}\*")
_FIELD_RE = re.compile(r'"(ja|gloss|emotion|motion)"\s*:\s*"((?:[^"\\]|\\.)*)"')
_INTENSITY_RE = re.compile(r'"intensity"\s*:\s*"?(-?\d+(?:\.\d+)?)"?')
_SINGLE_QUOTED_FIELD_RE = re.compile(r"'([^']*)'")


@dataclass
class Line:
    """Pojedyncza linia odpowiedzi (protokół z CONTRACT §5)."""

    ja: str
    gloss: str
    emotion: str = "neutral"
    intensity: float = 0.5
    motion: str | None = None

    def to_payload(self) -> dict[str, Any]:
        return {
            "ja": self.ja,
            "gloss": self.gloss,
            "emotion": self.emotion,
            "intensity": self.intensity,
            "motion": self.motion,
        }


def clean_ja(text: str) -> str:
    """Usuwa typowe zanieczyszczenia z tekstu japońskiego (gwiazdki, cudzysłowy)."""
    text = text.replace("\r", " ").replace("\n", " ")
    text = _STAGE_DIRECTION_RE.sub("", text)
    text = text.strip()
    # zdejmij otaczające cudzysłowy (np. "…" albo "...")
    for pair in (('"', '"'), ("'", "'"), ("“", "”"), ("「", "」")):
        if len(text) >= 2 and text.startswith(pair[0]) and text.endswith(pair[1]):
            text = text[len(pair[0]) : -len(pair[1])].strip()
    text = re.sub(r"\s+", " ", text)
    return text


def _clean_gloss(text: str) -> str:
    text = str(text).replace("\r", " ").replace("\n", " ").strip()
    text = re.sub(r"\s+", " ", text)
    return text


def normalize_line_dict(raw: Any, *, gloss_language: str = "en") -> Line | None:
    """Waliduje i normalizuje słownik linii; zwraca ``None`` gdy brak sensownego ``ja``."""
    if not isinstance(raw, dict):
        return None
    ja_raw = None
    for key in ("ja", "jp", "japanese", "text", "line"):
        if isinstance(raw.get(key), str) and raw[key].strip():
            ja_raw = raw[key]
            break
    if ja_raw is None:
        return None
    ja = clean_ja(ja_raw)
    if not ja:
        return None
    gloss_raw = None
    for key in ("gloss", "translation", "bubble", "en", "pl"):
        if isinstance(raw.get(key), str) and raw[key].strip():
            gloss_raw = raw[key]
            break
    gloss = _clean_gloss(gloss_raw) if gloss_raw is not None else ""
    if not gloss:
        gloss = ja

    emotion_raw = raw.get("emotion")
    emotion = "neutral"
    if isinstance(emotion_raw, str):
        candidate = emotion_raw.strip().lower()
        if candidate in EMOTIONS:
            emotion = candidate

    intensity_raw = raw.get("intensity", 0.5)
    if isinstance(intensity_raw, bool):
        intensity = 0.5
    elif isinstance(intensity_raw, (int, float)):
        intensity = float(intensity_raw)
    elif isinstance(intensity_raw, str):
        try:
            intensity = float(intensity_raw.strip().rstrip("%")) / (100.0 if intensity_raw.strip().endswith("%") else 1.0)
        except ValueError:
            intensity = 0.5
    else:
        intensity = 0.5
    intensity = round(clamp(intensity, 0.0, 1.0), 3)

    motion_raw = raw.get("motion")
    motion: str | None = None
    if isinstance(motion_raw, str):
        candidate_motion = motion_raw.strip().lower()
        if candidate_motion in MOTIONS:
            motion = candidate_motion
    return Line(ja=ja, gloss=gloss, emotion=emotion, intensity=intensity, motion=motion)


def _strip_trailing_commas(text: str) -> str:
    return re.sub(r",\s*([}\]])", r"\1", text)


def _find_object_end(text: str, start: int = 0) -> int:
    """Zwraca indeks znaku po zamykającym ``}`` pasującego do ``{`` na ``start`` (lub -1)."""
    depth = 0
    in_string = False
    escape = False
    for idx in range(start, len(text)):
        ch = text[idx]
        if in_string:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_string = False
            continue
        if ch == '"':
            in_string = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return idx + 1
    return -1


def _parse_json_candidate(candidate: str) -> Any | None:
    """Próbuje sparsować obiekt JSON z kilkoma poziomami naprawy."""
    attempts = [candidate, _strip_trailing_commas(candidate)]
    for attempt in attempts:
        try:
            return json.loads(attempt)
        except ValueError:
            pass
    # pojedyncze cudzysłowy / pythonowy dict
    try:
        value = ast.literal_eval(candidate)
        if isinstance(value, (dict, list)):
            return value
    except (ValueError, SyntaxError):
        pass
    return None


def _repair_dict_with_regex(text: str) -> dict[str, Any] | None:
    """Ostatnia deska ratunku: wyciąga pola regexem z uszkodzonego obiektu."""
    fields: dict[str, Any] = {}
    for match in _FIELD_RE.finditer(text):
        key = match.group(1)
        raw_val = match.group(2)
        try:
            fields[key] = json.loads(f'"{raw_val}"')
        except ValueError:
            fields[key] = raw_val
    if "intensity" not in fields:
        m = _INTENSITY_RE.search(text)
        if m:
            fields["intensity"] = m.group(1)
    if "ja" not in fields:
        # obiekt z pojedynczymi cudzysłowami: 'ja': '...'
        single = dict(
            (m.group(1), m.group(2))
            for m in re.finditer(r"'([a-z_]+)'\s*:\s*'((?:[^'\\]|\\.)*)'", text)
        )
        if "ja" in single:
            return single
        return None
    return fields


def _objects_to_lines(value: Any, *, gloss_language: str, max_lines: int) -> list[Line]:
    """Zamienia sparsowaną strukturę (dict / lista / {"lines": [...]}) na linie."""
    raw_items: list[Any]
    if isinstance(value, dict):
        if isinstance(value.get("lines"), list):
            raw_items = value["lines"]
        elif "ja" in value or "jp" in value or "text" in value or "line" in value:
            raw_items = [value]
        else:
            raw_items = []
    elif isinstance(value, list):
        raw_items = value
    else:
        raw_items = []
    lines: list[Line] = []
    for item in raw_items:
        line = normalize_line_dict(item, gloss_language=gloss_language)
        if line is not None:
            lines.append(line)
        if len(lines) >= max_lines:
            break
    return lines


class LineStreamParser:
    """Strumieniowy parser odpowiedzi LLM → :class:`Line`."""

    def __init__(self, *, gloss_language: str = "en", max_lines: int = 3):
        self.gloss_language = gloss_language
        self.max_lines = max(1, min(3, max_lines))
        self._buf = ""
        self._lines: list[Line] = []
        self._plain: list[str] = []
        self._finished = False

    @property
    def lines(self) -> list[Line]:
        return list(self._lines)

    def feed(self, chunk: str) -> list[Line]:
        """Dokłada porcję tekstu i zwraca linie, które właśnie się ukończyły."""
        if not chunk:
            return []
        self._buf += chunk
        return self._drain(final=False)

    def finish(self) -> list[Line]:
        """Zamyka strumień: przetwarza resztę bufora i stosuje fallback tekstowy."""
        if self._finished:
            return []
        self._finished = True
        out = self._drain(final=True)
        if not self._lines and self._plain:
            text = _clean_gloss(" ".join(self._plain))
            if text:
                line = Line(ja=text, gloss=text, emotion="neutral", intensity=0.5, motion=None)
                self._lines.append(line)
                out.append(line)
        return out

    # ------------------------------------------------------------- internal
    def _drain(self, *, final: bool) -> list[Line]:
        out: list[Line] = []
        while True:
            self._buf = self._buf.lstrip()
            if not self._buf:
                break
            if len(self._lines) >= self.max_lines:
                # mamy już komplet linii – reszty nie parsujemy
                self._buf = ""
                break
            if self._buf.startswith("```"):
                nl = self._buf.find("\n")
                if nl == -1:
                    if not final:
                        break
                    self._buf = ""
                    break
                self._buf = self._buf[nl + 1 :]
                continue
            if self._buf.startswith("{"):
                end = _find_object_end(self._buf)
                if end == -1:
                    if not final:
                        break
                    candidate = self._buf
                    self._buf = ""
                else:
                    candidate = self._buf[:end]
                    self._buf = self._buf[end:]
                parsed_lines = self._parse_object_text(candidate, final=final)
                if parsed_lines:
                    for line in parsed_lines:
                        if len(self._lines) >= self.max_lines:
                            break
                        self._lines.append(line)
                        out.append(line)
                continue
            # zwykły tekst albo śmieci między obiektami
            nl = self._buf.find("\n")
            if nl == -1:
                if not final:
                    break
                raw_line = self._buf
                self._buf = ""
            else:
                raw_line = self._buf[:nl]
                self._buf = self._buf[nl + 1 :]
            raw_line = raw_line.strip()
            if not raw_line or raw_line.startswith("```"):
                continue
            # nagłówek typu "Assistant:" ignorujemy jako prozę, ale reszta może być JSON-em
            if raw_line.startswith("{") and raw_line.endswith("}"):
                parsed_lines = self._parse_object_text(raw_line, final=True)
                if parsed_lines:
                    for line in parsed_lines:
                        if len(self._lines) >= self.max_lines:
                            break
                        self._lines.append(line)
                        out.append(line)
                    continue
            self._plain.append(raw_line)
        return out

    def _parse_object_text(self, candidate: str, *, final: bool) -> list[Line]:
        value = _parse_json_candidate(candidate)
        if value is None:
            repaired = _repair_dict_with_regex(candidate)
            if repaired is None:
                return []
            value = repaired
        return _objects_to_lines(value, gloss_language=self.gloss_language, max_lines=self.max_lines)


def parse_lines(text: str, *, gloss_language: str = "en", max_lines: int = 3) -> list[Line]:
    """Parsuje pełny tekst odpowiedzi LLM na listę linii."""
    parser = LineStreamParser(gloss_language=gloss_language, max_lines=max_lines)
    lines = parser.feed(text or "")
    lines.extend(parser.finish())
    return lines[: max(1, min(3, max_lines))]


def parse_json_loose(text: str) -> Any:
    """Wyciąga pojedynczy obiekt JSON z dowolnego tekstu (np. decyzja dyrektora).

    Podnosi ``ValueError`` gdy się nie uda.
    """
    if not isinstance(text, str):
        raise ValueError("brak tekstu")
    stripped = text.strip()
    # usuń płotki markdown
    if stripped.startswith("```"):
        lines = [ln for ln in stripped.splitlines() if not ln.strip().startswith("```")]
        stripped = "\n".join(lines).strip()
    try:
        return json.loads(stripped)
    except ValueError:
        pass
    start = stripped.find("{")
    while start != -1:
        end = _find_object_end(stripped, start)
        if end == -1:
            candidate = stripped[start:]
        else:
            candidate = stripped[start:end]
        value = _parse_json_candidate(candidate)
        if value is not None:
            return value
        start = stripped.find("{", start + 1)
    raise ValueError("nie znaleziono poprawnego obiektu JSON")


def parse_line_dicts(raw_lines: list[Any], *, gloss_language: str = "en", max_lines: int = 3) -> list[Line]:
    """Normalizuje listę surowych słowników (np. z decyzji autonomii) do linii."""
    return _objects_to_lines(raw_lines, gloss_language=gloss_language, max_lines=max_lines)
