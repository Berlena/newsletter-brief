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

_NUMBER = re.compile(r"^(?:[$€£])?\d[\d,]*(?:\.\d+)?%?$")
_UNIT = {"billion", "million", "trillion"}
_ACRONYM = re.compile(r"^[A-Z]{2,}[A-Z0-9-]*$")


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


def _core(token: str) -> str:
    return token.strip(".,;:!?“”\"'()[]")


def _is_number(token: str) -> bool:
    return _NUMBER.fullmatch(_core(token)) is not None


def _is_unit(token: str) -> bool:
    return _core(token).casefold() in _UNIT


def _is_name(token: str) -> bool:
    """All-caps tokens such as ECB or USDC. Ordinary capitalized words stay plain."""

    core = _core(token)
    return _ACRONYM.fullmatch(core) is not None


def _bold(text: str, *, email: bool) -> str:
    if email:
        return f'<b style="font-weight:600">{text}</b>'
    return f"<b>{text}</b>"


def emphasize(text: str, *, email: bool = False) -> str:
    """Escape text, then bold numbers and names only.

    A number and a following unit such as "1.8 million" stay one phrase so the
    words are still readable as a unit.
    """

    escaped = escape(text)
    tokens = re.split(r"(\s+)", escaped)
    out: list[str] = []
    index = 0
    while index < len(tokens):
        token = tokens[index]
        if not token or token.isspace():
            out.append(token)
            index += 1
            continue
        if (
            _is_number(token)
            and index + 2 < len(tokens)
            and tokens[index + 1].isspace()
            and _is_unit(tokens[index + 2])
        ):
            phrase = token + tokens[index + 1] + tokens[index + 2]
            out.append(_bold(phrase, email=email))
            index += 3
            continue
        if _is_number(token) or _is_name(token):
            out.append(_bold(token, email=email))
        else:
            out.append(token)
        index += 1
    return "".join(out)


def short_figure_label(figure: Figure) -> str:
    if figure.figure_id.startswith("eur-") and "-" in figure.figure_id:
        return "EUR/" + figure.figure_id.split("-", 1)[1].upper()
    return figure.label


def figures_line(figures: tuple[Figure, ...] | list[Figure]) -> str:
    parts = [f"{escape(short_figure_label(figure))} {escape(figure.value)}" for figure in figures]
    return " · ".join(parts)
