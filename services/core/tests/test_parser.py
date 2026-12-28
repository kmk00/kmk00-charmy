"""Testy parsera protokołu linii LLM."""

from __future__ import annotations

import json

from charmy_core.parser import LineStreamParser, normalize_line_dict, parse_json_loose, parse_lines


def test_parse_valid_json_lines() -> None:
    text = (
        '{"ja":"はあ？別に。","gloss":"Huh? Whatever.","emotion":"teasing","intensity":0.7,"motion":"turn_away"}\n'
        '{"ja":"……風邪、引いてない？","gloss":"...You haven\'t caught a cold?","emotion":"soft","intensity":0.4,"motion":"nod"}'
    )
    lines = parse_lines(text)
    assert len(lines) == 2
    assert lines[0].ja == "はあ？別に。"
    assert lines[0].emotion == "teasing"
    assert lines[0].intensity == 0.7
    assert lines[0].motion == "turn_away"
    assert lines[1].gloss == "...You haven't caught a cold?"
    assert lines[1].motion == "nod"


def test_markdown_fences_and_wrapper() -> None:
    payload = {
        "lines": [
            {"ja": "おはよう。", "gloss": "Morning.", "emotion": "happy", "intensity": 0.6, "motion": "greet"},
            {"ja": "よく寝た？", "gloss": "Slept well?", "emotion": "soft", "intensity": 0.5, "motion": None},
        ]
    }
    text = "```json\n" + json.dumps(payload, ensure_ascii=False, indent=2) + "\n```\n"
    lines = parse_lines(text)
    assert [l.ja for l in lines] == ["おはよう。", "よく寝た？"]
    assert lines[0].emotion == "happy"


def test_repairs_trailing_commas_and_single_quotes() -> None:
    text = "{'ja': 'だめ。', 'gloss': 'No way.', 'emotion': 'annoyed', 'intensity': 0.8, 'motion': 'shake',}\n"
    lines = parse_lines(text)
    assert len(lines) == 1
    assert lines[0].ja == "だめ。"
    assert lines[0].emotion == "annoyed"
    assert lines[0].motion == "shake"


def test_repairs_truncated_json_with_regex() -> None:
    text = '{"ja": "うるさいわね", "gloss": "You are noisy", "emotion": "pout", "intensity": 0.65, "motion": "pout"'
    lines = parse_lines(text)
    assert len(lines) == 1
    assert lines[0].ja == "うるさいわね"
    assert lines[0].gloss == "You are noisy"
    assert lines[0].emotion == "pout"
    assert lines[0].motion == "pout"


def test_repairs_unescaped_quotes_falls_back_to_regex() -> None:
    text = '{"ja": "本当？", "gloss": "He said "hi" to me", "emotion": "surprised", "intensity": 0.9}\n'
    lines = parse_lines(text)
    assert len(lines) == 1
    assert lines[0].ja == "本当？"
    assert lines[0].emotion == "surprised"


def test_plain_text_fallback() -> None:
    lines = parse_lines("ごめん、ちょっとよくわかんない。\nもう一回言って？")
    assert len(lines) == 1
    assert lines[0].emotion == "neutral"
    assert lines[0].intensity == 0.5
    assert lines[0].motion is None
    assert "ごめん" in lines[0].ja
    assert lines[0].gloss == lines[0].ja


def test_preamble_is_ignored_when_json_follows() -> None:
    text = 'Sure, here you go:\n{"ja":"はい。","gloss":"Yes.","emotion":"happy","intensity":0.5}\n'
    lines = parse_lines(text)
    assert len(lines) == 1
    assert lines[0].gloss == "Yes."


def test_validation_clamps_intensity_and_enums() -> None:
    raw = {"ja": "  *にっこり* やったね！ ", "gloss": "Yay!", "emotion": "ecstatic", "intensity": 2.5, "motion": "backflip"}
    line = normalize_line_dict(raw)
    assert line is not None
    assert line.ja == "やったね！"
    assert line.emotion == "neutral"
    assert line.intensity == 1.0
    assert line.motion is None

    low = normalize_line_dict({"ja": "ふん", "gloss": "Hmph", "emotion": "ANGRY", "intensity": -0.3, "motion": "SHAKE"})
    assert low is not None
    assert low.emotion == "angry"
    assert low.intensity == 0.0
    assert low.motion == "shake"

    percent = normalize_line_dict({"ja": "え", "gloss": "Eh", "emotion": "surprised", "intensity": "70%"})
    assert percent is not None
    assert percent.intensity == 0.7


def test_missing_gloss_falls_back_to_ja() -> None:
    line = normalize_line_dict({"ja": "ねえ", "emotion": "soft"})
    assert line is not None
    assert line.gloss == "ねえ"
    assert line.intensity == 0.5


def test_streaming_split_chunks_and_max_lines() -> None:
    parser = LineStreamParser(max_lines=3)
    text = (
        '{"ja":"一","gloss":"One","emotion":"neutral","intensity":0.5}\n'
        '{"ja":"二","gloss":"Two","emotion":"happy","intensity":0.5}\n'
        '{"ja":"三","gloss":"Three","emotion":"soft","intensity":0.5}\n'
        '{"ja":"四","gloss":"Four","emotion":"angry","intensity":0.5}\n'
    )
    out = []
    for i in range(0, len(text), 7):
        out.extend(parser.feed(text[i : i + 7]))
    out.extend(parser.finish())
    assert [l.gloss for l in out] == ["One", "Two", "Three"]
    assert len(out) == 3


def test_streaming_incremental_emits_before_end() -> None:
    parser = LineStreamParser()
    first = parser.feed('{"ja":"あ","gloss":"A","emotion":"happy","intensity":0.5}\n{"ja":"い')
    assert len(first) == 1
    assert first[0].gloss == "A"
    rest = parser.feed('","gloss":"B","emotion":"soft","intensity":0.5}\n')
    assert len(rest) == 1
    assert rest[0].gloss == "B"
    assert parser.finish() == []


def test_garbage_between_objects_skipped() -> None:
    text = '{"ja":"あ","gloss":"A"}\nnot json at all\n{"ja":"い","gloss":"B"}\n'
    lines = parse_lines(text)
    assert [l.gloss for l in lines] == ["A", "B"]


def test_parse_json_loose_variants() -> None:
    assert parse_json_loose('```json\n{"speak": false, "reason": "ok"}\n```') == {"speak": False, "reason": "ok"}
    assert parse_json_loose('bla bla {"speak": true, "reason": "x"} trailing') == {"speak": True, "reason": "x"}
    try:
        parse_json_loose("no json here")
    except ValueError:
        pass
    else:  # pragma: no cover
        raise AssertionError("oczekiwano ValueError")
