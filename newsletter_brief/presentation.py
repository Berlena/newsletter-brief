"""Shared type and color choices for the page and the email.

Colors follow the live site: navy text, slate headings and links, paper,
sage chips, and a header blue for pills. Text on each pair clears WCAG AA
in both color schemes.
"""

from __future__ import annotations

import re
from html import escape

from newsletter_brief.models import Figure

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
