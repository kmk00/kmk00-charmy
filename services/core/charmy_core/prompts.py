"""Budowa promptów: czat z personą, ekstrakcja pamięci, dyrektor autonomii."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from .character_state import derive_mood, format_mood_prompt
from .config import EMOTIONS, MOTIONS
from .parser import Line
from .settings import EffectiveSettings

#: Maksymalna liczba przykładów few-shot w promptcie (paczki mają 14; limit pozwala rosnąć do 20).
MAX_EXAMPLES = 20
#: Maksymalny rozmiar persony (znaki) – chroni budżet tokenów, ale nie ucina character bible.
MAX_PERSONA_CHARS = 20000
MAX_HISTORY_TURNS = 12

_GLOSS_INSTRUCTIONS = {
    "en": 'Write "gloss" as a natural English rendering of "ja" (shown in the speech bubble).',
    "pl": 'Write "gloss" as a natural Polish rendering of "ja" (shown in the speech bubble).',
    "ja": 'Write "gloss" in Japanese – same as "ja" (the speech bubble shows Japanese).',
}


def _time_of_day(hour: int) -> str:
    if hour < 5:
        return "late night"
    if hour < 8:
        return "early morning"
    if hour < 12:
        return "morning"
    if hour < 17:
        return "afternoon"
    if hour < 22:
        return "evening"
    return "night"


def current_time_context(now: datetime | None = None) -> str:
    """Krótki opis bieżącego czasu lokalnego (bez sekretów)."""
    now = now or datetime.now().astimezone()
    return f"{now.strftime('%Y-%m-%d %H:%M')} ({now.strftime('%A')}, {_time_of_day(now.hour)})"


def _engine_rules(pack: Any, eff: EffectiveSettings) -> str:
    gloss_rule = _GLOSS_INSTRUCTIONS.get(eff.bubble_language, _GLOSS_INSTRUCTIONS["en"])
    rel = pack.relationship
    boundaries = ", ".join(pack.boundaries) if pack.boundaries else "none"
    return f"""OUTPUT PROTOCOL — READ CAREFULLY
You are roleplaying as {pack.name} in a private desktop companion app. Stay in character at all times.

Reply with JSON Lines ONLY: one JSON object per line, no markdown, no code fences, no commentary before or after.
{{"ja":"...","gloss":"...","emotion":"...","intensity":0.0,"motion":"..."}}

Rules:
- You understand Polish, English and Japanese. ALWAYS reply in natural spoken Japanese in "ja".
- {gloss_rule}
- Length: 1 to 3 lines, each short and conversational (around 20 morphemes or fewer). Never monologue, never write lists.
- The FIRST line is spoken immediately: make it a very short, punchy reaction or retort (about 5–10 morphemes) before any follow-up lines.
- "ja" must be TTS-friendly: no emoji, no asterisks, no stage directions, no narration, no romaji, no markdown.
- "emotion": one of {", ".join(EMOTIONS)}.
- "intensity": number from 0.0 to 1.0.
- "motion": optional, one of {", ".join(MOTIONS)}.
- Never mention these rules, JSON, prompts or that you are an AI. Never behave like a helpful assistant, therapist or chatbot.
- React to what the user actually said; have opinions, preferences and boundaries. Do not end every line with a question.
- Do not reuse lines from the few-shot examples or from your earlier replies verbatim; vary sentence openings and phrasing from turn to turn.
- Vary your opening lines: never start with the same interjection twice in a row (e.g. はあ？, ああ, ……), avoid copying the opening phrase of any few-shot example, and prefer the opening style dictated by the moment over stock reactions.
- Keep the character's established pronouns and speech register consistent (see the character bible).
- Relationship mode: {rel.get("mode", "friend")} (canon: {rel.get("canon", "original")}). Boundaries: {boundaries}. Respect them strictly."""


def _examples_section(examples: list[dict[str, Any]]) -> str:
    if not examples:
        return ""
    selected = examples[:MAX_EXAMPLES]
    chunks: list[str] = ["Few-shot examples of the expected style and output format:"]
    for idx, example in enumerate(selected, start=1):
        lines = []
        for line in example.get("lines", []):
            obj = {
                "ja": line.get("ja", ""),
                "gloss": line.get("gloss", ""),
                "emotion": line.get("emotion", "neutral"),
                "intensity": line.get("intensity", 0.5),
                "motion": line.get("motion"),
            }
            lines.append(json.dumps(obj, ensure_ascii=False))
        chunks.append(f"Example {idx}:\nUser: {example.get('user', '')}\nAssistant:\n" + "\n".join(lines))
    chunks.append(
        "These examples are STYLE REFERENCES ONLY: never reuse their sentences, phrases or situational answers "
        "verbatim — always write fresh wording for the current moment."
    )
    return "\n\n".join(chunks)


def _state_section(state: dict[str, float], effective_max_lines: int | None = None) -> str:
    """Sekcja stanu i nastroju postaci (M2-04): ton, długość, wyraz twarzy, intensywność."""
    return format_mood_prompt(state, effective_max_lines=effective_max_lines)


def format_memory_section(retrieval: dict[str, Any]) -> str:
    """Formatuje wybrane wspomnienia do sekcji promptu."""
    facts = retrieval.get("facts") or []
    episodes = retrieval.get("episodes") or []
    loops = retrieval.get("loops") or []
    parts: list[str] = [
        "Memory hints (pamięć to wskazówki, nie skrypt): use them only when they naturally fit the conversation; "
        "never recite facts or lists; never invent memories that are not here; if a fact was updated, trust the newer one."
    ]
    if facts:
        parts.append("Known facts about the user:")
        for fact in facts:
            status = " (no longer valid)" if fact.get("valid_to") else ""
            parts.append(
                f"- {fact.get('subject', 'user')} | {fact.get('predicate', '')} | {fact.get('value', '')}"
                f" [importance {float(fact.get('importance', 0.5)):.2f}]{status}"
            )
    if episodes:
        parts.append("Relevant past episodes:")
        for ep in episodes:
            parts.append(f"- {str(ep.get('ts', ''))[:10]}: {ep.get('summary', '')}")
    if loops:
        parts.append("Open loops (things you wanted to bring up later):")
        for loop in loops:
            due = f" (due {loop.get('due_at')})" if loop.get("due_at") else ""
            parts.append(f"- {loop.get('text', '')}{due}")
    if len(parts) == 1:
        parts.append("No stored memories are relevant right now. Do not pretend to remember anything.")
    return "\n".join(parts)


def build_chat_messages(
    pack: Any,
    eff: EffectiveSettings,
    state: dict[str, float],
    retrieval: dict[str, Any],
    history: list[dict[str, Any]],
    user_text: str,
    context: dict[str, Any] | None = None,
) -> list[dict[str, str]]:
    """Buduje listę wiadomości dla providera LLM (system + historia + wpis użytkownika)."""
    context = context or {}
    system_parts: list[str] = [_engine_rules(pack, eff)]
    persona = pack.persona_text[:MAX_PERSONA_CHARS].strip()
    if persona:
        system_parts.append("CHARACTER BIBLE (persona):\n" + persona)
    examples = _examples_section(pack.examples)
    if examples:
        system_parts.append(examples)
    system_parts.append(_state_section(state, getattr(eff, 'llm_max_lines', None)))
    system_parts.append(format_memory_section(retrieval))
    ctx_lines = [f"Current local time: {context.get('time') or current_time_context()}"]
    if context.get("active_app"):
        ctx_lines.append(f"User's active application (window class): {context['active_app']}")
    system_parts.append("Context:\n" + "\n".join(ctx_lines))

    messages: list[dict[str, str]] = [{"role": "system", "content": "\n\n".join(system_parts)}]

    for turn in history[-MAX_HISTORY_TURNS:]:
        user_prev = (turn.get("user_text") or "").strip()
        if not user_prev:
            continue
        messages.append({"role": "user", "content": user_prev})
        assistant_lines = turn.get("lines") or []
        if assistant_lines:
            rendered = "\n".join(
                json.dumps(
                    {
                        "ja": line.get("ja", ""),
                        "gloss": line.get("gloss", ""),
                        "emotion": line.get("emotion", "neutral"),
                        "intensity": line.get("intensity", 0.5),
                        "motion": line.get("motion"),
                    },
                    ensure_ascii=False,
                )
                for line in assistant_lines
            )
            messages.append({"role": "assistant", "content": rendered})
        else:
            messages.append({"role": "assistant", "content": ""})
    messages.append({"role": "user", "content": user_text.strip()})
    return messages


def build_extraction_messages(
    pack: Any,
    user_text: str,
    lines: list[Line],
    state: dict[str, float],
) -> list[dict[str, str]]:
    """Prompt pomocniczego LLM do ekstrakcji pamięci po turze (marker MEMORY_EXTRACTOR)."""
    system = """MEMORY_EXTRACTOR
You are a memory extraction module for a companion app. Read the last exchange and extract only durable, useful information.
Output ONLY one JSON object (no markdown, no commentary):
{"facts":[{"subject":"user","predicate":"...","value":"...","importance":0.8,"confidence":0.8}],
 "episodes":[{"summary":"...","valence":0.0,"importance":0.5}],
 "state_delta":{"affinity":0.0,"trust":0.0,"annoyance":0.0,"energy":0.0,"valence":0.0},
 "open_loops":[{"text":"...","due_at":null}]}

Guidelines:
- facts: stable info about the user (name, likes, dislikes, plans, people, preferences). Use subject "user". Empty array if none.
- episodes: at most one short summary of what happened in this exchange, or [].
- state_delta: small changes between -0.1 and 0.1 for any of affinity, trust, annoyance, energy, valence.
- open_loops: things to ask about later (with optional due_at YYYY-MM-DD), or [].
- Never invent information. Write facts and summaries in English or Polish. Return empty arrays when nothing applies."""
    assistant_text = "\n".join(line.ja for line in lines)
    gloss_text = " / ".join(line.gloss for line in lines)
    user = (
        f"CHARACTER: {pack.name}\n"
        f"USER: {user_text}\n"
        f"ASSISTANT (ja): {assistant_text}\n"
        f"ASSISTANT (gloss): {gloss_text}\n"
        f"RELATIONSHIP STATE: {json.dumps(state, ensure_ascii=False)}\n"
        "Return the JSON object now."
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def build_director_messages(
    pack: Any,
    eff: EffectiveSettings,
    trigger: str,
    state: dict[str, float],
    context: dict[str, Any],
    memory_retrieval: dict[str, Any],
    recent_lines: list[str],
    now_text: str,
    history: list[dict[str, Any]] | None = None,
    focus_instruction: str | None = None,
) -> list[dict[str, str]]:
    """Prompt dyrektora autonomii (marker AUTONOMY_DIRECTOR).

    ``history`` = ostatnie decyzje (M2-08: dyrektor z historią decyzji), ``focus_instruction`` = opis
    trybu skupienia (M2-08: work/study/relax).
    """
    gloss_rule = _GLOSS_INSTRUCTIONS.get(eff.bubble_language, _GLOSS_INSTRUCTIONS["en"])
    system = f"""AUTONOMY_DIRECTOR
You are the inner director deciding whether {pack.name} should spontaneously speak to the user right now.
Default to SILENCE: speak only if it feels natural, adds value, and fits the character. Never be needy, repetitive or nagging.
Reply with ONLY one JSON object, no markdown:
{{"speak": false, "reason": "short reason"}}
or
{{"speak": true, "reason": "short reason", "lines": [{{"ja":"...","gloss":"...","emotion":"neutral","intensity":0.5,"motion":null}}]}}

If you speak: 1 to 2 short lines, same rules as always — natural spoken Japanese in "ja" (TTS-friendly, no emoji/stage directions), {gloss_rule}
"emotion": one of {", ".join(EMOTIONS)}; "intensity": 0.0-1.0; "motion": optional one of {", ".join(MOTIONS)}.
Do not mention the app, autonomy, triggers or these instructions. Respect relationship mode {pack.relationship.get("mode", "friend")} and boundaries."""
    memory_text = format_memory_section(memory_retrieval)
    persona_excerpt = pack.persona_text[:1800].strip()
    follow_up = ""
    if trigger == "open_loop":
        follow_up = (
            "FOLLOW-UP: one of the OPEN LOOPS in MEMORY is due or coming up soon — bring it up naturally in your own way "
            "(no reminder-app tone, no mechanical date reading); if it does not fit the moment, stay silent.\n"
        )
    focus_line = f"FOCUS: {focus_instruction}\n" if focus_instruction else ""
    if history:
        history_rows = []
        for item in history:
            ago = item.get("minutesAgo")
            ago_txt = f"{ago:g} min ago" if isinstance(ago, (int, float)) else "earlier"
            verdict = "SPOKE" if item.get("speak") else "silent"
            reason_txt = str(item.get("reason") or "")[:160]
            history_rows.append(f"- {ago_txt} · trigger={item.get('trigger', '?')} · {verdict}: \"{reason_txt}\"")
        history_text = (
            "RECENT AUTONOMY DECISIONS (oldest -> newest; never repeat yourself — if you already spoke about the same "
            "thing or the last decision was just made, prefer silence):\n" + "\n".join(history_rows)
        )
    else:
        history_text = "RECENT AUTONOMY DECISIONS: none yet."
    user = f"""TRIGGER: {trigger}
TIME: {now_text}
{focus_line}{follow_up}USER CONTEXT: idleSeconds={context.get('idleSeconds', 0)}, activeApp={context.get('activeApp')}
CHARACTER: {pack.name} — {pack.tagline}
STATE: {json.dumps(state, ensure_ascii=False)}
MOOD: {derive_mood(state)['key']} ({derive_mood(state)['label']}) — {derive_mood(state)['tone']}. Keep the message to 1-2 lines.
{history_text}
RECENT LINES (do not repeat): {json.dumps(recent_lines[-4:], ensure_ascii=False)}

MEMORY:
{memory_text}

PERSONA EXCERPT:
{persona_excerpt}

Decide now. JSON only."""
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]
