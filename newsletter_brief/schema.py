"""Strict validation and the public demo's JSON Schema."""

from __future__ import annotations

import json
import logging
from collections.abc import Mapping
from datetime import date
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

LOGGER = logging.getLogger("newsletter_brief")

from newsletter_brief.models import Brief, Event, ModelNote, Section, Story


class SchemaError(ValueError):
    """Raised when structured synthesis does not match the public schema."""


_STORY_KEYS = {
    "title",
    "summary",
    "why_it_matters",
    "key_fact",
    "source_label",
    "source_url",
}
_SECTION_KEYS = {"name", "stories"}
_BRIEF_KEYS = {
    "synthetic",
    "title",
    "edition",
    "date",
    "read_time_minutes",
    "opening_note",
    "top_lines",
    "lead_story",
    "sections",
}


def _object(value: Any, path: str, keys: set[str]) -> Mapping[str, Any]:
    if not isinstance(value, dict):
        raise SchemaError(f"{path} must be an object")
    missing = keys - value.keys()
    extra = value.keys() - keys
    if missing:
        raise SchemaError(f"{path} is missing: {', '.join(sorted(missing))}")
    if extra:
        raise SchemaError(f"{path} has unexpected fields: {', '.join(sorted(extra))}")
    return value


def _text(value: Any, path: str, *, maximum: int) -> str:
    if not isinstance(value, str):
        raise SchemaError(f"{path} must be a string")
    cleaned = value.strip()
    if not cleaned:
        raise SchemaError(f"{path} must not be empty")
    if len(cleaned) > maximum:
        raise SchemaError(f"{path} must be at most {maximum} characters")
    return cleaned


def _https_url(value: Any, path: str, *, allow_empty: bool = False) -> str:
    if allow_empty:
        if not isinstance(value, str):
            raise SchemaError(f"{path} must be a string")
        if not value.strip():
            return ""
    url = _text(value, path, maximum=500)
    parsed = urlsplit(url)
    if parsed.scheme != "https" or not parsed.netloc:
        raise SchemaError(f"{path} must be an absolute HTTPS URL")
    if parsed.username or parsed.password:
        raise SchemaError(f"{path} must not contain credentials")
    return url


def _story(value: Any, path: str) -> Story:
    obj = _object(value, path, _STORY_KEYS)
    return _story_fields(obj, path)


def _optional_text(value: Any, path: str, *, maximum: int) -> str:
    if not isinstance(value, str):
        raise SchemaError(f"{path} must be a string")
    cleaned = value.strip()
    if len(cleaned) > maximum:
        raise SchemaError(f"{path} must be at most {maximum} characters")
    return cleaned


def _story_fields(
    obj: Mapping[str, Any],
    path: str,
    *,
    reactions: str = "",
    context: str = "",
    context_source: str = "",
    item_id: str = "",
    allow_empty_url: bool = False,
) -> Story:
    return Story(
        title=_text(obj["title"], f"{path}.title", maximum=140),
        summary=_text(obj["summary"], f"{path}.summary", maximum=420),
        why_it_matters=_text(
            obj["why_it_matters"], f"{path}.why_it_matters", maximum=300
        ),
        key_fact=_text(obj["key_fact"], f"{path}.key_fact", maximum=160),
        source_label=_text(obj["source_label"], f"{path}.source_label", maximum=140),
        source_url=_https_url(
            obj["source_url"], f"{path}.source_url", allow_empty=allow_empty_url
        ),
        reactions=reactions,
        context=context,
        context_source=context_source,
        item_id=item_id,
    )


def _drop(path: str, reason: str) -> None:
    LOGGER.warning("edition: dropped %s; %s", path, reason)


def _lenient_text(value: Any, path: str, *, maximum: int) -> str:
    """Keep a usable string. An empty or oversized optional line is dropped."""

    if not isinstance(value, str):
        _drop(path, "not a string")
        return ""
    cleaned = value.strip()
    if len(cleaned) > maximum:
        _drop(path, "too long")
        return cleaned[:maximum].rstrip()
    return cleaned


def _context_pair(
    obj: Mapping[str, Any], path: str, *, lenient: bool = False
) -> tuple[str, str]:
    if lenient:
        context = _lenient_text(obj.get("context", ""), f"{path}.context", maximum=220)
        if len(context.split()) > 25:
            _drop(f"{path}.context", "more than 25 words")
            context = ""
        source = obj.get("context_source", "")
        if not isinstance(source, str):
            _drop(f"{path}.context_source", "not a string")
            source = ""
        source = source.strip()
    else:
        context = _optional_text(obj["context"], f"{path}.context", maximum=220)
        if len(context.split()) > 25:
            raise SchemaError(f"{path}.context must be at most about 25 words")
        source = obj["context_source"]
        if not isinstance(source, str):
            raise SchemaError(f"{path}.context_source must be a string")
        source = source.strip()
    if context and not source:
        if not lenient:
            raise SchemaError(f"{path}.context needs a context_source URL")
        _drop(f"{path}.context", "no context_source")
        context = ""
    if source and not context:
        if not lenient:
            raise SchemaError(f"{path}.context_source needs context text")
        _drop(f"{path}.context_source", "no context text")
        source = ""
    if source:
        try:
            source = _https_url(source, f"{path}.context_source")
        except SchemaError:
            if not lenient:
                raise
            _drop(f"{path}.context", "context_source was not a usable HTTPS URL")
            context, source = "", ""
    return context, source


def _edition_item_id(value: Any, path: str, *, lenient: bool = False) -> str:
    if not isinstance(value, str):
        if lenient:
            _drop(path, "not a string")
            return ""
        raise SchemaError(f"{path} must be a string")
    cleaned = value.strip()
    if len(cleaned) > 80:
        if lenient:
            _drop(path, "too long")
            return cleaned[:80].rstrip()
        raise SchemaError(f"{path} must be at most 80 characters")
    return cleaned


def _edition_story(value: Any, path: str, *, lenient: bool = False) -> Story:
    if not isinstance(value, dict):
        raise SchemaError(f"{path} must be an object")
    allowed = _STORY_KEYS | {"reactions", "context", "context_source", "item_id"}
    missing = (_STORY_KEYS | {"reactions", "context", "context_source"}) - value.keys()
    extra = value.keys() - allowed
    if missing:
        raise SchemaError(f"{path} is missing: {', '.join(sorted(missing))}")
    if extra:
        raise SchemaError(f"{path} has unexpected fields: {', '.join(sorted(extra))}")
    obj = value
    context, context_source = _context_pair(obj, path, lenient=lenient)
    if lenient:
        reactions = _lenient_text(obj.get("reactions", ""), f"{path}.reactions", maximum=300)
        item_id = _edition_item_id(obj.get("item_id", ""), f"{path}.item_id", lenient=True)
    else:
        reactions = _optional_text(obj["reactions"], f"{path}.reactions", maximum=300)
        raw_id = obj.get("item_id", "")
        item_id = _edition_item_id(raw_id, f"{path}.item_id", lenient=False)
    return _story_fields(
        obj,
        path,
        reactions=reactions,
        context=context,
        context_source=context_source,
        item_id=item_id,
        allow_empty_url=True,
    )


def parse_brief(value: Any) -> Brief:
    """Validate untrusted structured data and return an immutable Brief."""

    obj = _object(value, "brief", _BRIEF_KEYS)
    if obj["synthetic"] is not True:
        raise SchemaError("brief.synthetic must be true for this public demo")

    raw_date = _text(obj["date"], "brief.date", maximum=10)
    try:
        edition_date = date.fromisoformat(raw_date)
    except ValueError as exc:
        raise SchemaError("brief.date must use YYYY-MM-DD") from exc

    read_time = obj["read_time_minutes"]
    if isinstance(read_time, bool) or not isinstance(read_time, int):
        raise SchemaError("brief.read_time_minutes must be an integer")
    if not 1 <= read_time <= 30:
        raise SchemaError("brief.read_time_minutes must be between 1 and 30")

    raw_top_lines = obj["top_lines"]
    if not isinstance(raw_top_lines, list):
        raise SchemaError("brief.top_lines must be an array")
    if not 3 <= len(raw_top_lines) <= 5:
        raise SchemaError("brief.top_lines must contain 3 to 5 items")
    top_lines = tuple(
        _text(line, f"brief.top_lines[{index}]", maximum=120)
        for index, line in enumerate(raw_top_lines)
    )

    raw_sections = obj["sections"]
    if not isinstance(raw_sections, list):
        raise SchemaError("brief.sections must be an array")
    if not 1 <= len(raw_sections) <= 6:
        raise SchemaError("brief.sections must contain 1 to 6 sections")

    sections: list[Section] = []
    section_names: set[str] = set()
    for section_index, raw_section in enumerate(raw_sections):
        section_path = f"brief.sections[{section_index}]"
        section_obj = _object(raw_section, section_path, _SECTION_KEYS)
        name = _text(section_obj["name"], f"{section_path}.name", maximum=70)
        normalized_name = name.casefold()
        if normalized_name in section_names:
            raise SchemaError(f"{section_path}.name must be unique")
        section_names.add(normalized_name)

        raw_stories = section_obj["stories"]
        if not isinstance(raw_stories, list):
            raise SchemaError(f"{section_path}.stories must be an array")
        if not 1 <= len(raw_stories) <= 3:
            raise SchemaError(f"{section_path}.stories must contain 1 to 3 stories")
        stories = tuple(
            _story(story, f"{section_path}.stories[{story_index}]")
            for story_index, story in enumerate(raw_stories)
        )
        sections.append(Section(name=name, stories=stories))

    return Brief(
        synthetic=True,
        title=_text(obj["title"], "brief.title", maximum=80),
        edition=_text(obj["edition"], "brief.edition", maximum=80),
        edition_date=edition_date,
        read_time_minutes=read_time,
        opening_note=_text(obj["opening_note"], "brief.opening_note", maximum=360),
        top_lines=top_lines,
        lead_story=_story(obj["lead_story"], "brief.lead_story"),
        sections=tuple(sections),
        public_demo=True,
    )


def load_brief(path: Path) -> Brief:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise SchemaError(f"{path} is not valid JSON: {exc.msg}") from exc
    return parse_brief(value)


_STORY_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "title": {"type": "string", "maxLength": 140},
        "summary": {"type": "string", "maxLength": 420},
        "why_it_matters": {"type": "string", "maxLength": 300},
        "key_fact": {"type": "string", "maxLength": 160},
        "source_label": {"type": "string", "maxLength": 140},
        "source_url": {"type": "string", "maxLength": 500},
    },
    "required": sorted(_STORY_KEYS),
}

BRIEF_JSON_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "synthetic": {"type": "boolean", "const": True},
        "title": {"type": "string", "maxLength": 80},
        "edition": {"type": "string", "maxLength": 80},
        "date": {"type": "string", "maxLength": 10},
        "read_time_minutes": {
            "type": "integer",
            "minimum": 1,
            "maximum": 30,
        },
        "opening_note": {"type": "string", "maxLength": 360},
        "top_lines": {
            "type": "array",
            "minItems": 3,
            "maxItems": 5,
            "items": {"type": "string", "maxLength": 120},
        },
        "lead_story": _STORY_SCHEMA,
        "sections": {
            "type": "array",
            "minItems": 1,
            "maxItems": 6,
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "name": {"type": "string", "maxLength": 70},
                    "stories": {
                        "type": "array",
                        "minItems": 1,
                        "maxItems": 3,
                        "items": _STORY_SCHEMA,
                    },
                },
                "required": sorted(_SECTION_KEYS),
            },
        },
    },
    "required": sorted(_BRIEF_KEYS),
}


_EVENT_KEYS = {"title", "when", "detail", "source_label", "source_url"}
_EDITION_KEYS = {
    "title",
    "edition",
    "date",
    "read_time_minutes",
    "opening_note",
    "why_this_matters",
    "facts",
    "lead_story",
    "sections",
    "events",
}


def _event(value: Any, path: str) -> Event:
    obj = _object(value, path, _EVENT_KEYS)
    return Event(
        title=_text(obj["title"], f"{path}.title", maximum=140),
        when=_text(obj["when"], f"{path}.when", maximum=80),
        detail=_text(obj["detail"], f"{path}.detail", maximum=300),
        source_label=_text(obj["source_label"], f"{path}.source_label", maximum=140),
        source_url=_https_url(obj["source_url"], f"{path}.source_url", allow_empty=True),
    )


def _parse_fact_line(
    value: Any, path: str, *, lenient: bool
) -> tuple[str, str] | None:
    """Accept a plain string or ``{text, item_id}``. item_id may be empty."""

    if isinstance(value, str):
        cleaned = value.strip()
        if not cleaned or len(cleaned) > 120:
            if lenient:
                _drop(path, "not a short line")
                return None
            raise SchemaError(f"{path} must be a short string or fact object")
        return cleaned, ""
    if isinstance(value, dict):
        allowed = {"text", "item_id"}
        extra = value.keys() - allowed
        if extra:
            if not lenient:
                raise SchemaError(
                    f"{path} has unexpected fields: {', '.join(sorted(extra))}"
                )
            _drop(path, "unexpected fields")
            return None
        if "text" not in value:
            if lenient:
                _drop(path, "missing text")
                return None
            raise SchemaError(f"{path} is missing: text")
        text = value["text"]
        if not isinstance(text, str) or not text.strip() or len(text.strip()) > 120:
            if lenient:
                _drop(path, "not a short line")
                return None
            raise SchemaError(f"{path}.text must be a short string")
        item_id = value.get("item_id", "")
        if not isinstance(item_id, str):
            if lenient:
                _drop(f"{path}.item_id", "not a string")
                item_id = ""
            else:
                raise SchemaError(f"{path}.item_id must be a string")
        item_id = item_id.strip()
        if len(item_id) > 80:
            if lenient:
                _drop(f"{path}.item_id", "too long")
                item_id = item_id[:80].rstrip()
            else:
                raise SchemaError(f"{path}.item_id must be at most 80 characters")
        return text.strip(), item_id
    if lenient:
        _drop(path, "not a short line")
        return None
    raise SchemaError(f"{path} must be a short string or fact object")


def _parse_facts(
    raw_facts: list[Any], *, fact_count: int, lenient: bool
) -> tuple[tuple[str, ...], tuple[str, ...]]:
    if lenient:
        kept_lines: list[str] = []
        kept_ids: list[str] = []
        for index, line in enumerate(raw_facts):
            if len(kept_lines) >= fact_count:
                _drop("brief.facts", "extra lines")
                break
            parsed = _parse_fact_line(line, f"brief.facts[{index}]", lenient=True)
            if parsed is None:
                continue
            text, item_id = parsed
            kept_lines.append(text)
            kept_ids.append(item_id)
        return tuple(kept_lines), tuple(kept_ids)
    if not 1 <= len(raw_facts) <= fact_count:
        raise SchemaError(f"brief.facts must contain 1 to {fact_count} items")
    lines: list[str] = []
    ids: list[str] = []
    for index, line in enumerate(raw_facts):
        parsed = _parse_fact_line(line, f"brief.facts[{index}]", lenient=False)
        if parsed is None:
            raise SchemaError(f"brief.facts[{index}] must be a short string or fact object")
        text, item_id = parsed
        lines.append(text)
        ids.append(item_id)
    return tuple(lines), tuple(ids)


def _model_note(value: Any, path: str) -> ModelNote | None:
    """A note with a bad URL is kept unsourced so the caller can drop it."""

    obj = _object(value, path, {"model_id", "note", "source_url"})
    model_id = _text(obj["model_id"], f"{path}.model_id", maximum=200)
    note = _optional_text(obj["note"], f"{path}.note", maximum=280)
    source = obj["source_url"]
    if not isinstance(source, str):
        raise SchemaError(f"{path}.source_url must be a string")
    source = source.strip()
    if not note:
        return None
    if source:
        try:
            source = _https_url(source, f"{path}.source_url")
        except SchemaError:
            source = ""
    return ModelNote(model_id=model_id, text=note, source_url=source)


def _model_notes(value: Any) -> tuple[ModelNote, ...]:
    if not isinstance(value, list):
        raise SchemaError("brief.model_notes must be an array")
    if len(value) > 6:
        raise SchemaError("brief.model_notes must contain at most 6 notes")
    notes: list[ModelNote] = []
    for index, item in enumerate(value):
        note = _model_note(item, f"brief.model_notes[{index}]")
        if note is not None:
            notes.append(note)
    return tuple(notes)


def parse_edition(
    value: Any,
    *,
    fact_count: int = 5,
    max_cards: int = 3,
    expect_notes: bool = False,
    lenient: bool = False,
) -> Brief:
    """Validate a personal-inbox brief. This path is not the synthetic demo.

    ``lenient`` drops optional fields that the model left incomplete, such as a
    context line with no source. A missing lead story is still an error.
    """

    if not isinstance(value, dict):
        raise SchemaError("brief must be an object")
    raw_notes = value.get("model_notes") if expect_notes else None
    payload = dict(value)
    payload.pop("model_notes", None)
    obj = _object(payload, "brief", _EDITION_KEYS)
    model_notes = _model_notes(raw_notes) if expect_notes else ()
    raw_date = _text(obj["date"], "brief.date", maximum=10)
    try:
        edition_date = date.fromisoformat(raw_date)
    except ValueError as exc:
        raise SchemaError("brief.date must use YYYY-MM-DD") from exc

    read_time = obj["read_time_minutes"]
    if isinstance(read_time, bool) or not isinstance(read_time, int):
        raise SchemaError("brief.read_time_minutes must be an integer")
    if not 1 <= read_time <= 30:
        raise SchemaError("brief.read_time_minutes must be between 1 and 30")

    raw_facts = obj["facts"]
    if not isinstance(raw_facts, list):
        raise SchemaError("brief.facts must be an array")
    top_lines, fact_item_ids = _parse_facts(
        raw_facts, fact_count=fact_count, lenient=lenient
    )

    raw_sections = obj["sections"]
    if not isinstance(raw_sections, list):
        raise SchemaError("brief.sections must be an array")
    if len(raw_sections) > 12:
        raise SchemaError("brief.sections must contain at most 12 sections")

    sections: list[Section] = []
    section_names: set[str] = set()
    for section_index, raw_section in enumerate(raw_sections):
        section_path = f"brief.sections[{section_index}]"
        section_obj = _object(raw_section, section_path, _SECTION_KEYS)
        name = _text(section_obj["name"], f"{section_path}.name", maximum=70)
        normalized_name = name.casefold()
        if normalized_name in section_names:
            if not lenient:
                raise SchemaError(f"{section_path}.name must be unique")
            _drop(section_path, "duplicate name")
            continue
        section_names.add(normalized_name)
        raw_stories = section_obj["stories"]
        if not isinstance(raw_stories, list):
            raise SchemaError(f"{section_path}.stories must be an array")
        if lenient:
            if len(raw_stories) > max_cards:
                _drop(f"{section_path}.stories", "extra cards")
                raw_stories = raw_stories[:max_cards]
            if not raw_stories:
                _drop(section_path, "no stories")
                continue
        elif not 1 <= len(raw_stories) <= max_cards:
            raise SchemaError(
                f"{section_path}.stories must contain 1 to {max_cards} stories"
            )
        stories: list[Story] = []
        for story_index, story in enumerate(raw_stories):
            story_path = f"{section_path}.stories[{story_index}]"
            try:
                stories.append(_edition_story(story, story_path, lenient=lenient))
            except SchemaError:
                if not lenient:
                    raise
                _drop(story_path, "not a usable card")
        if not stories:
            if not lenient:
                raise SchemaError(f"{section_path}.stories must contain 1 to {max_cards} stories")
            _drop(section_path, "no usable stories")
            continue
        sections.append(Section(name=name, stories=tuple(stories)))

    raw_events = obj["events"]
    if not isinstance(raw_events, list):
        raise SchemaError("brief.events must be an array")
    if len(raw_events) > 8:
        if not lenient:
            raise SchemaError("brief.events must contain at most 8 events")
        _drop("brief.events", "extra events")
        raw_events = raw_events[:8]
    kept_events = []
    for index, event in enumerate(raw_events):
        try:
            kept_events.append(_event(event, f"brief.events[{index}]"))
        except SchemaError:
            if not lenient:
                raise
            _drop(f"brief.events[{index}]", "not a usable event")
    events = tuple(kept_events)

    if lenient:
        opening_note = _lenient_text(obj.get("opening_note", ""), "brief.opening_note", maximum=360)
        why_this_matters = _lenient_text(
            obj.get("why_this_matters", ""), "brief.why_this_matters", maximum=400
        )
    else:
        opening_note = _optional_text(obj["opening_note"], "brief.opening_note", maximum=360)
        why_this_matters = _optional_text(
            obj["why_this_matters"], "brief.why_this_matters", maximum=400
        )

    return Brief(
        synthetic=False,
        title=_text(obj["title"], "brief.title", maximum=80),
        edition=_text(obj["edition"], "brief.edition", maximum=80),
        edition_date=edition_date,
        read_time_minutes=read_time,
        opening_note=opening_note,
        why_this_matters=why_this_matters,
        top_lines=top_lines,
        lead_story=_edition_story(obj["lead_story"], "brief.lead_story", lenient=lenient),
        sections=tuple(sections),
        events=events,
        public_demo=False,
        model_notes=model_notes,
        fact_item_ids=fact_item_ids,
    )


_EVENT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "title": {"type": "string", "maxLength": 140},
        "when": {"type": "string", "maxLength": 80},
        "detail": {"type": "string", "maxLength": 300},
        "source_label": {"type": "string", "maxLength": 140},
        "source_url": {"type": "string", "maxLength": 500},
    },
    "required": sorted(_EVENT_KEYS),
}

_HEADLINE_RULE = (
    "A plain, complete statement of who did what, with the key number if there is one. "
    "About 15 words. Everyday words. No teasers, jargon, puns, clickbait, or vague three-word phrases."
)
_WHY_LINE_RULE = (
    "One line, in plain words, saying why it matters, and not a fact already stated "
    "or a textbook definition."
)
_SUMMARY_RULE = (
    "One tight factual summary in plain complete sentences. "
    "No textbook definition. Do not repeat the headline."
)
_FACT_RULE = (
    "One short fact from the item that is not already in the headline or the summary. "
    "Not a textbook definition."
)
_CONTEXT_RULE = (
    "Optional. One plain line, about 25 words: who a lesser-known company or person is and why they matter, "
    "or one useful perspective fact that is not already in the headline, summary, or other card text. "
    "Empty when the line would be a textbook definition, trivia, or a fact already stated in the card. "
    "Empty unless a provided source supports it. Not trivia."
)
_CONTEXT_SOURCE_RULE = (
    "HTTPS URL of the provided source for context: a fetched article, another item in this edition, "
    "or a lookup. Empty when context is empty."
)


_ITEM_ID_RULE = (
    "Copy the input item id (such as m1-l1) for the newsletter item this card "
    "was built from. Every field on the card must come from that same item."
)
_FACT_ITEM_RULE = (
    "Copy the input item id of the story this line is about. "
    "The line must describe that same item."
)


def _edition_story_schema() -> dict[str, Any]:
    properties = {key: dict(value) for key, value in _STORY_SCHEMA["properties"].items()}
    properties["title"]["description"] = _HEADLINE_RULE
    properties["summary"]["description"] = _SUMMARY_RULE
    properties["why_it_matters"]["description"] = _WHY_LINE_RULE
    properties["key_fact"]["description"] = _FACT_RULE
    properties["reactions"] = {"type": "string", "maxLength": 300}
    properties["context"] = {"type": "string", "maxLength": 220, "description": _CONTEXT_RULE}
    properties["context_source"] = {
        "type": "string",
        "maxLength": 500,
        "description": _CONTEXT_SOURCE_RULE,
    }
    properties["item_id"] = {
        "type": "string",
        "maxLength": 80,
        "description": _ITEM_ID_RULE,
    }
    return {
        "type": "object",
        "additionalProperties": False,
        "properties": properties,
        "required": sorted(
            _STORY_KEYS | {"reactions", "context", "context_source", "item_id"}
        ),
    }


def build_edition_schema(
    *,
    fact_count: int = 5,
    max_cards: int = 3,
    include_notes: bool = False,
) -> dict[str, Any]:
    """Personal-run schema. There is no figures field: code fills that box."""

    story = _edition_story_schema()
    properties: dict[str, Any] = {
        "title": {"type": "string", "maxLength": 80},
        "edition": {"type": "string", "maxLength": 80},
        "date": {"type": "string", "maxLength": 10},
        "read_time_minutes": {"type": "integer", "minimum": 1, "maximum": 30},
        "opening_note": {
            "type": "string",
            "maxLength": 360,
            "description": (
                "Through-line only when two or more distinct stories share a thread. "
                "Empty when there is one story or one source."
            ),
        },
        "why_this_matters": {"type": "string", "maxLength": 400},
        "facts": {
            "type": "array",
            "minItems": 1,
            "maxItems": fact_count,
            "description": (
                "At most fact_count lines, scaled to the items. "
                "At most 2 when the input is one story or one source. "
                "Do not restate one story as several lines. "
                "Each entry is an object with text and the item_id of that story."
            ),
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "text": {
                        "type": "string",
                        "maxLength": 120,
                        "description": _HEADLINE_RULE,
                    },
                    "item_id": {
                        "type": "string",
                        "maxLength": 80,
                        "description": _FACT_ITEM_RULE,
                    },
                },
                "required": ["text", "item_id"],
            },
        },
        "lead_story": story,
        "sections": {
            "type": "array",
            "minItems": 0,
            "maxItems": 12,
            "description": (
                "Story groups that are not the lead. "
                "Omit a section that would only repeat the lead. "
                "Empty when the lead is the only story."
            ),
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "name": {"type": "string", "maxLength": 70},
                    "stories": {
                        "type": "array",
                        "minItems": 1,
                        "maxItems": max_cards,
                        "items": story,
                    },
                },
                "required": sorted(_SECTION_KEYS),
            },
        },
        "events": {
            "type": "array",
            "minItems": 0,
            "maxItems": 8,
            "items": _EVENT_SCHEMA,
        },
    }
    required = set(_EDITION_KEYS)
    if include_notes:
        properties["model_notes"] = {
            "type": "array",
            "maxItems": 6,
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "model_id": {"type": "string", "maxLength": 200},
                    "note": {"type": "string", "maxLength": 280},
                    "source_url": {"type": "string", "maxLength": 500},
                },
                "required": ["model_id", "note", "source_url"],
            },
        }
        required.add("model_notes")
    return {
        "type": "object",
        "additionalProperties": False,
        "properties": properties,
        "required": sorted(required),
    }


# Defaults: five short facts, at most three cards in a section.
EDITION_JSON_SCHEMA: dict[str, Any] = build_edition_schema()
