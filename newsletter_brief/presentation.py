"""Shared type and color choices for the page and the email.

Colors follow the live site: navy text, slate headings and links, paper,
sage chips, and a header blue for pills. Text on each pair clears WCAG AA
in both color schemes.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from html import escape

from newsletter_brief.models import Figure, Story

# Under the wordmark. An empty config value leaves the element out.
DEFAULT_SUBTITLE = "the newsletter of the too many newsletters"

# Light palette. Headings use the same navy as body text. Slate is for links
# and the short labels. Sage is the number chip. Pills use the header blue.
LIGHT = {
    "paper": "#f5f4f0",
    "ink": "#25324b",
    "muted": "#58667e",
    "accent": "#34466c",
    "accent-dark": "#25324b",
    "remember-bg": "#eef2f6",
    "line": "#bcc6d0",
    "wine": "#25324b",
    "lime": "#dde4d9",
    "clay": "#34466c",
    "warm": "#eef2f6",
}

# Dark palette. The page stays navy, and the type flips to paper and header blue.
# Sage number chips keep navy text in both themes.
DARK = {
    "paper": "#1b2433",
    "ink": "#f5f4f0",
    "muted": "#c5d0de",
    "accent": "#dce5ee",
    "accent-dark": "#f5f4f0",
    "remember-bg": "#243044",
    "line": "#3d4e66",
    "wine": "#f5f4f0",
    "lime": "#dde4d9",
    "clay": "#dce5ee",
    "warm": "#243044",
}

# Header blue and sage. The same pair repeats when there are more sections.
PILL_COLORS = (
    ("#dce5ee", "#25324b"),
    ("#dde4d9", "#25324b"),
)

FACTS_PILL = ("#dde4d9", "#25324b")
STORY_PILL = ("#34466c", "#f5f4f0")
MARKETS_PILL = ("#dde4d9", "#25324b")
MODELS_PILL = ("#dce5ee", "#25324b")

NUMBER_BG = "#dde4d9"
NUMBER_FG = "#25324b"
HEADER_BAR = "#dce5ee"

def pill_colors(index: int) -> tuple[str, str]:
    """Background and text for the section at this position. The palette cycles."""

    return PILL_COLORS[index % len(PILL_COLORS)]


def section_anchor(name: str, index: int, used: set[str]) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.casefold()).strip("-") or f"section-{index}"
    base = slug
    extra = 2
    while slug in used:
        slug = f"{base}-{extra}"
        extra += 1
    used.add(slug)
    return slug


_LABEL_PREFIX = re.compile(
    r"^(?:why it matters|why this matters|key fact|context)\s*[.:;\-–—]\s*",
    re.IGNORECASE,
)


def strip_labels(text: str) -> str:
    """Drop a repeated boilerplate prefix such as ``Why it matters.`` or ``Key fact.``."""

    cleaned = " ".join(text.split())
    while True:
        stripped = _LABEL_PREFIX.sub("", cleaned).strip()
        if stripped == cleaned:
            return cleaned
        cleaned = stripped


_STOPWORDS = frozenset(
    """
    a an the of to and or in on for by with is are was were be been being
    it this that its from as at into than then so if not no but about
    over after before their his her they them you your we our
    """.split()
)
_SENTENCE_BREAK = re.compile(r"(?<=[.!?])\s+")
_WORD = re.compile(r"[a-z0-9]+(?:\.[0-9]+)?", re.IGNORECASE)
# Definitional filler. A sourced line that only explains a common term is not context.
_TEXTBOOK = re.compile(
    r"(?:"
    r"\binterest rates?\b.{0,60}\baffect(?:s|ing)?\b.{0,40}\b(?:loans?|mortgages?|borrowing|savings)\b"
    r"|"
    r"\baffect(?:s|ing)?\b.{0,40}\b(?:loans?|mortgages?|borrowing)\b"
    r"|"
    r"\bgdp(?:\s+figures?)?\b.{0,80}\b(?:signal(?:s|ing)?|health of the economy|measure)\b"
    r"|"
    r"\bhealth of the economy\b.{0,40}\bgdp\b"
    r"|"
    r"\bsignal(?:s|ing)? the health of the economy\b"
    r"|"
    r"\bgross domestic product\b"
    r"|"
    r"\bis (?:a|the) measure of\b"
    r"|"
    r"\brefers to\b"
    r"|"
    r"\bis defined as\b"
    r")",
    re.IGNORECASE,
)


def _sentence_key(text: str) -> str:
    return " ".join(match.group(0).casefold() for match in _WORD.finditer(text))


def _content_tokens(text: str) -> set[str]:
    tokens: set[str] = set()
    for match in _WORD.finditer(text):
        word = match.group(0).casefold()
        if word in _STOPWORDS:
            continue
        if len(word) > 4 and word.endswith("s") and not word.endswith("ss"):
            stem = word[:-1]
            if len(stem) >= 4:
                word = stem
        tokens.add(word)
    return tokens


def dedupe_sentences(text: str) -> str:
    """Keep the first copy of a sentence and drop later repeats."""

    cleaned = " ".join(text.split())
    if not cleaned:
        return ""
    parts = [part.strip() for part in _SENTENCE_BREAK.split(cleaned) if part.strip()]
    kept: list[str] = []
    seen: set[str] = set()
    for part in parts:
        key = _sentence_key(part)
        if not key or key in seen:
            continue
        seen.add(key)
        kept.append(part)
    return " ".join(kept)


def is_textbook_filler(text: str) -> bool:
    """True for a definition that explains a term instead of adding a fact."""

    return _TEXTBOOK.search(text) is not None


def repeats_stated_fact(text: str, *earlier: str) -> bool:
    """True when this line restates a sentence or fact already on the card."""

    key = _sentence_key(text)
    if not key:
        return False
    tokens = _content_tokens(text)
    for raw in earlier:
        if not raw or not raw.strip():
            continue
        if _sentence_key(raw) == key:
            return True
        for sentence in _SENTENCE_BREAK.split(raw.strip()):
            if _sentence_key(sentence) == key:
                return True
        if len(tokens) >= 2 and tokens <= _content_tokens(raw):
            return True
    return False


def tighten_line(text: str, *earlier: str, drop_textbook: bool = True) -> str:
    """Drop textbook padding and any sentence already stated above it."""

    cleaned = strip_labels(text)
    if not cleaned:
        return ""
    kept: list[str] = []
    for sentence in _SENTENCE_BREAK.split(cleaned):
        sentence = sentence.strip()
        if not sentence:
            continue
        if drop_textbook and is_textbook_filler(sentence):
            continue
        if repeats_stated_fact(sentence, *earlier, *kept):
            continue
        kept.append(sentence)
    return " ".join(kept)


@dataclass(frozen=True, slots=True)
class CardCopy:
    """The lines a card should show: headline stays on the story itself."""

    summary: str
    why_it_matters: str
    key_fact: str
    reactions: str
    context: str


def card_copy(story: Story) -> CardCopy:
    """Headline plus a tight summary, then only lines that add a new fact.

    Context is omitted when it is a textbook definition or a fact the card
    already states. An empty context renders as no context line.
    """

    summary = tighten_line(story.summary, story.title)
    why = tighten_line(story.why_it_matters, story.title, summary)
    fact = tighten_line(story.key_fact, story.title, summary, why)
    reactions = tighten_line(
        story.reactions,
        story.title,
        summary,
        why,
        fact,
        drop_textbook=False,
    )
    context = tighten_line(story.context, story.title, summary, why, fact, reactions)
    return CardCopy(
        summary=summary,
        why_it_matters=why,
        key_fact=fact,
        reactions=reactions,
        context=context,
    )


def emphasize(text: str, *, email: bool = False) -> str:
    """Escape text without bolding acronyms or numbers.

    ``email`` is kept so callers do not change. The page and the message use
    one weight for the sentence.
    """

    del email
    return escape(strip_labels(text))


def short_figure_label(figure: Figure) -> str:
    if figure.figure_id.startswith("eur-") and "-" in figure.figure_id:
        return "EUR/" + figure.figure_id.split("-", 1)[1].upper()
    return figure.label


def figures_line(figures: tuple[Figure, ...] | list[Figure]) -> str:
    parts = [f"{escape(short_figure_label(figure))} {escape(figure.value)}" for figure in figures]
    return " · ".join(parts)


def _short_market_source(name: str) -> str:
    cleaned = " ".join(name.split())
    if not cleaned or cleaned.casefold() == "example":
        return ""
    folded = cleaned.casefold()
    if "ecb" in folded:
        return "ECB"
    if "coingecko" in folded:
        return "CoinGecko"
    return cleaned


def market_source_line(figures: tuple[Figure, ...] | list[Figure]) -> str:
    """One muted source line, deduped by source. Cells do not repeat it."""

    order: list[str] = []
    seen: dict[str, str] = {}
    for figure in figures:
        short = _short_market_source(figure.source_name)
        if not short:
            continue
        when = figure.as_of.strip() or "not fetched"
        if short not in seen:
            seen[short] = when
            order.append(short)
            continue
        if seen[short] == "not fetched" and when != "not fetched":
            seen[short] = when
    return " · ".join(f"{name} · {seen[name]}" for name in order)
