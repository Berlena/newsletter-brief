"""Direction B email. One column of soft cards, forced to stay light.

Apple Mail and Outlook invert a message that opts into dark mode. This
template asks for light only, paints every table cell, and restates the
light colors under prefers-color-scheme: dark so the 390px layout does not
flip. The browser page keeps its own layout.
"""

from __future__ import annotations

import re
from datetime import date
from html import escape
from pathlib import Path
from urllib.parse import urlencode

from newsletter_brief.config import DEFAULT_ASSET_BASE_URL
from newsletter_brief.figures import quote_kind
from newsletter_brief.model_mania import ARTIFICIAL_ANALYSIS_URL, LMARENA_URL
from newsletter_brief.models import Brief, Figure, ModelRelease, PulseItem, Section, Story
from newsletter_brief.presentation import (
    DEFAULT_SUBTITLE,
    card_copy,
    dedupe_sentences,
    emphasize,
    market_source_line,
    repeats_stated_fact,
)
from newsletter_brief.renderer import _EXAMPLE_FIGURES, _edition_kind, _theme_for
from newsletter_brief.synthesis import show_through_line

_FONT = "'Lena Air',Arial,Helvetica,sans-serif"
_MONO = "ui-monospace,SFMono-Regular,'SF Mono',Menlo,Consolas,'DejaVu Sans Mono',monospace"

_CANVAS = "#f7f8fa"
_CARD = "#ffffff"
_INK = "#232730"
_INK2 = "#555c6b"
_INK3 = "#6f7685"
_UP = "#3d7a62"
_DOWN = "#b55252"
_WORDMARK = "the gist"
_LINE = "#eaecef"
_HAIR = "#f0f1f4"
_BAND = "#eef2fa"
_PERI = "#7c93c3"
_SOFT = "#eef2fa"

# Soft fills and accents from the page palette. Tag text stays ink.
_TOPIC = {
    "ai": ("AI", "#f3f0fa", "#9b8ec7"),
    "tech": ("Tech", "#f3f0fa", "#9b8ec7"),
    "fin": ("Fintech", "#edf6f1", "#6ea68e"),
    "vc": ("VC", "#fbf3ec", "#d49a6a"),
    "mkt": ("Markets", "#ddeaf0", "#5b9ea5"),
    "mod": ("Models", "#e3e5f6", "#7781c6"),
    "pulse": ("Pulse", "#f9e4e0", "#d97a68"),
    "ber": ("Berlin", "#f7e3e8", "#cd7590"),
    "big": ("AI", "#eef2fa", "#7c93c3"),
}

_HOSTED = Path(__file__).resolve().parents[1] / "docs" / "assets" / "email"
_ASSET_BASE = DEFAULT_ASSET_BASE_URL

BLINK_FILE = "gist-mascot-blink.gif"
WAVE_FILE = "gist-mascot-waving.gif"
MODEL_FILE = "model-mania.png"


def asset_url(filename: str, base: str = "") -> str:
    root = (base or _ASSET_BASE).rstrip("/")
    return f"{root}/{filename}"


BLINK_SRC = asset_url(BLINK_FILE, DEFAULT_ASSET_BASE_URL)
WAVE_SRC = asset_url(WAVE_FILE, DEFAULT_ASSET_BASE_URL)
MODEL_SRC = asset_url(MODEL_FILE, DEFAULT_ASSET_BASE_URL)


def mascot_files() -> tuple[tuple[str, Path], tuple[str, Path]]:
    """Hosted GIF path for the blink and wave mascots."""

    return (
        (BLINK_FILE, _HOSTED / BLINK_FILE),
        (WAVE_FILE, _HOSTED / WAVE_FILE),
    )


_HEAD_CSS = f"""
@font-face {{ font-family: 'Lena Air'; src: url('https://lenaschaefer.me/fonts/LenaAirStudy-Regular.ttf') format('truetype'); font-weight: 400; }}
@font-face {{ font-family: 'Lena Air'; src: url('https://lenaschaefer.me/fonts/LenaAirStudy-Medium.ttf') format('truetype'); font-weight: 500; }}
@font-face {{ font-family: 'Lena Air'; src: url('https://lenaschaefer.me/fonts/LenaAirStudy-Semibold.ttf') format('truetype'); font-weight: 600; }}
:root {{ color-scheme: light only; supported-color-schemes: light; }}
body, table, td, a, p {{ -webkit-text-size-adjust: 100%; -ms-text-size-adjust: 100%; text-size-adjust: 100%; }}
body {{ margin: 0; padding: 0; background: {_CANVAS}; color: {_INK}; }}
table, td {{ mso-table-lspace: 0pt; mso-table-rspace: 0pt; border-collapse:collapse; }}
img {{ border: 0; display: block; }}
.gp-font {{ font-family: {_FONT}; }}
.gp-mono {{ font-family: {_MONO}; }}
.gp-ink {{ color: {_INK}; }}
.gp-ink2 {{ color: {_INK2}; }}
.gp-ink3 {{ color: {_INK3}; }}
.gp-p {{ margin: 0; padding: 0; }}
.gp-card {{ background-color: {_CARD}; border: 1px solid {_LINE}; border-radius: 18px; max-width: 560px; }}
.gp-page {{ background-color: {_CANVAS}; }}
.gp-glass {{ background-color: {_BAND}; border-radius: 18px; }}
.gp-soft {{ background-color: {_SOFT}; }}
.gp-band {{ background-color: {_CANVAS}; }}
.gp-chip {{ display: inline-block; color: {_INK}; font-family: {_MONO}; font-size: 10px; font-weight: 400; letter-spacing: .06em; text-transform: uppercase; border-radius: 6px; padding: 2px 6px; line-height: 1.4; white-space: nowrap; vertical-align: middle; }}
.gp-via {{ display: inline-block; background: {_SOFT}; background-color: {_SOFT}; color: {_INK2}; font-family: {_MONO}; font-size: 10.5px; letter-spacing: .03em; border-radius: 6px; padding: 2px 6px; line-height: 1.4; white-space: nowrap; text-decoration: none; }}
.gp-rule {{ height: 0; line-height: 0; font-size: 0; border-top: 1px solid {_HAIR}; }}
.gp-ico {{ display: inline-block; width: 30px; height: 30px; border-radius: 9px; text-align: center; vertical-align: middle; }}
.gp-ico img {{ display: block; width: 16px; height: 16px; border: 0; margin: 7px auto; }}
.gp-kicker {{ font-family: {_MONO}; font-size: 10px; letter-spacing: .02em; text-transform: uppercase; color: {_INK2}; white-space: nowrap; }}
.gp-word {{ font-size: 42px; line-height: .98; font-weight: 500; letter-spacing: -.04em; color: {_INK}; white-space: nowrap; }}
.gp-sub, .tagline {{ font-family: {_FONT}; margin: 0; font-size: 15px; line-height: 1.45; color: {_INK2}; padding: 0 0 0 56px; }}
.gp-h16 {{ font-size: 16px; line-height: 1.35; font-weight: 600; letter-spacing: -.01em; color: {_INK}; }}
.gp-h17 {{ font-size: 17px; line-height: 1.34; font-weight: 500; letter-spacing: -.02em; color: {_INK}; }}
.gp-h18 {{ font-size: 18px; line-height: 1.32; font-weight: 500; letter-spacing: -.02em; color: {_INK}; }}
.gp-h21 {{ font-size: 21px; line-height: 1.25; font-weight: 500; letter-spacing: -.02em; color: {_INK}; }}
.gp-title {{ font-size: 20px; line-height: 1.2; font-weight: 500; letter-spacing: -.02em; color: {_INK}; white-space: nowrap; }}
.gp-title-sm {{ font-size: 18px; line-height: 1.2; font-weight: 500; letter-spacing: -.02em; color: {_INK}; white-space: nowrap; }}
.gp-copy {{ font-size: 14.5px; line-height: 1.6; color: {_INK2}; }}
.gp-lead {{ font-size: 15px; line-height: 1.6; color: {_INK}; }}
.gp-short {{ font-size: 14.5px; line-height: 1.5; color: {_INK2}; }}
.gp-why {{ font-size: 14px; line-height: 1.55; color: {_INK}; }}
.gp-quote {{ font-size: 15px; line-height: 1.5; color: {_INK2}; border-left: 2px solid {_PERI}; padding-left: 12px; }}
.gp-meta {{ font-family: {_MONO}; font-size: 11.5px; line-height: 1.5; color: {_INK3}; }}
.gp-src {{ color: {_INK3}; font-family: {_MONO}; text-decoration: none; }}
.gp-more {{ color: {_PERI}; text-decoration: underline; text-underline-offset: 3px; }}
.gp-link {{ color: {_INK}; text-decoration: none; }}
.gp-link-u {{ color: {_INK}; text-decoration: underline; text-decoration-color: {_PERI}80; text-underline-offset: 3px; }}
.gp-cmp {{ font-size: 13px; line-height: 1.5; color: {_INK3}; }}
.gp-cmp a {{ color: {_PERI}; text-decoration: none; }}
.gp-model {{ font-size: 15.5px; line-height: 1.35; font-weight: 500; color: {_INK}; }}
.gp-pulse {{ font-size: 15.5px; line-height: 1.4; font-weight: 500; color: {_INK}; }}
.gp-foot {{ font-size: 18px; font-weight: 500; letter-spacing: -.02em; color: {_INK}; }}
.gp-pill {{ display: inline-block; white-space: nowrap; font-family: {_FONT}; font-size: 11px; padding: 5px 4px; border-radius: 999px; }}
.gp-dot {{ display: inline-block; width: 5px; height: 5px; border-radius: 50%; margin: 0 3px 1px 0; vertical-align: middle; }}
.gp-count {{ font-family: {_FONT}; font-size: 12px; line-height: 1.2; color: {_INK3}; white-space: nowrap; vertical-align: middle; }}
.gp-num {{ font-family: {_FONT}; font-size: 15px; color: {_INK2}; }}
.gp-val {{ font-family: {_MONO}; font-size: 14px; font-weight: 500; color: {_INK}; font-variant-numeric: tabular-nums; white-space: nowrap; }}
.gp-chg {{ font-family: {_MONO}; font-size: 12px; font-weight: 500; font-variant-numeric: tabular-nums; white-space: nowrap; }}
.gp-up {{ color: {_UP}; }}
.gp-down {{ color: {_DOWN}; }}
.gp-flat {{ color: {_INK3}; }}
.gp-pad {{ padding: 0 18px 16px 18px; }}
.gp-foldpad {{ padding: 0 16px; }}
.gp-head {{ padding: 16px 0 14px; }}
.gp-head-sm {{ padding: 11px 0; }}
.gp-whybox {{ border-radius: 10px; padding: 11px 14px; }}
.gp-center {{ text-align: center; }}
.gp-right {{ text-align: right; }}
.gp-mid {{ vertical-align: middle; }}
.gp-nowrap {{ white-space: nowrap; }}
.gp-side {{ padding: 0 12px; }}
.gp-edge {{ padding: 0 20px; }}
.gp-numpad {{ padding: 12px 18px; }}
.gp-numline {{ padding: 12px 18px; border-top: 1px solid #f0f1f4; }}
.gp-iconcell {{ width: 30px; padding: 0 8px 0 0; }}
.gp-tagcell {{ padding: 0 0 0 8px; }}
.gp-g4 {{ height: 4px; line-height: 4px; font-size: 1px; }}
.gp-g5 {{ height: 5px; line-height: 5px; font-size: 1px; }}
.gp-g6 {{ height: 6px; line-height: 6px; font-size: 1px; }}
.gp-g7 {{ height: 7px; line-height: 7px; font-size: 1px; }}
.gp-g10 {{ height: 10px; line-height: 10px; font-size: 1px; }}
.gp-g12 {{ height: 12px; line-height: 12px; font-size: 1px; }}
.gp-g14 {{ height: 14px; line-height: 14px; font-size: 1px; }}
.gp-g16 {{ height: 16px; line-height: 16px; font-size: 1px; }}
.gp-g18 {{ height: 18px; line-height: 18px; font-size: 1px; }}
.gp-g20 {{ height: 20px; line-height: 20px; font-size: 1px; }}
.gp-g22 {{ height: 22px; line-height: 22px; font-size: 1px; }}
.gp-g30 {{ height: 30px; line-height: 30px; font-size: 1px; }}
.gp-g40 {{ height: 40px; line-height: 40px; font-size: 1px; }}
.gp-g48 {{ height: 48px; line-height: 48px; font-size: 1px; }}
.gp-pill-on {{ color: {_INK}; font-weight: 500; background-color: {_CARD}; }}
.gp-pill-off {{ color: {_INK2}; font-weight: 400; }}
.gp-sum {{ list-style: none; display: block; cursor: pointer; }}
.gp-foldbody {{ padding: 2px 0 14px; }}
.gp-numhead {{ padding: 16px 18px 12px; }}
.gp-note {{ border-top: 1px solid {_HAIR}; padding: 10px 18px 0; }}
.gp-take {{ font-weight: 600; }}
details.gp-fold {{ margin: 0; }}
[data-ogsc] body, [data-ogsb] body, body[data-ogsb], body[data-ogsc] {{ background-color: {_CANVAS} !important; color: {_INK} !important; }}
[data-ogsb] .gp-page, [data-ogsc] .gp-page {{ background-color: {_CANVAS} !important; }}
[data-ogsb] .gp-card, [data-ogsc] .gp-card {{ background-color: {_CARD} !important; }}
[data-ogsb] .gp-band, [data-ogsc] .gp-band {{ background-color: {_CANVAS} !important; }}
[data-ogsb] .gp-glass, [data-ogsc] .gp-glass {{ background-color: {_BAND} !important; }}
[data-ogsb] .gp-soft, [data-ogsc] .gp-soft {{ background-color: {_SOFT} !important; }}
[data-ogsc] .gp-ink, [data-ogsc] h1, [data-ogsc] p.gp-ink, [data-ogsc] .gp-ink span {{ color: {_INK} !important; }}
u + .body {{ background-color: {_CANVAS} !important; color: {_INK} !important; }}
details.gp-fold > summary {{ list-style: none; }}
details.gp-fold > summary::-webkit-details-marker {{ display: none; }}
details.gp-fold > summary::marker {{ content: none; }}
.gp-chev {{ display: inline-block !important; width: 7px; height: 7px; margin-left: 8px; border-right: 1.5px solid #6f7685; border-bottom: 1.5px solid #6f7685; transform: rotate(45deg); vertical-align: middle; }}
details.gp-fold[open] > summary .gp-chev {{ transform: rotate(-135deg) !important; }}
@media (prefers-color-scheme: dark) {{
  :root, html, body {{ color-scheme: light only !important; background-color: {_CANVAS} !important; color: {_INK} !important; }}
  .gp-page {{ background-color: {_CANVAS} !important; color: {_INK} !important; }}
  .gp-card {{ background-color: {_CARD} !important; color: {_INK} !important; }}
  .gp-band {{ background-color: {_CANVAS} !important; }}
  .gp-glass {{ background-color: {_BAND} !important; }}
  .gp-soft {{ background-color: {_SOFT} !important; }}
}}
"""

_ICON = {
    "seconds": ("#eef2fa", "#7c93c3"),
    "story": ("#eef2fa", "#7c93c3"),
    "hits": ("#f9e4e0", "#d97a68"),
    "numbers": ("#ddeaf0", "#5b9ea5"),
    "read": ("#fbf3ec", "#d49a6a"),
    "ai": ("#f3f0fa", "#9b8ec7"),
    "fin": ("#edf6f1", "#6ea68e"),
    "vc": ("#fbf3ec", "#d49a6a"),
    "pol": ("#e8eef6", "#6d84ad"),
    "chat": ("#fdeee8", "#d97a68"),
    "mkt": ("#ddeaf0", "#5b9ea5"),
    "pulse": ("#f9e4e0", "#d97a68"),
    "ber": ("#f7e3e8", "#cd7590"),
}

_KIND_BG = {
    "FX": "#eef2fa",
    "Crypto": "#f9e4e0",
    "Index": "#ddeaf0",
    "Commodity": "#fbf3ec",
}


def _table(bg: str, inner: str, *, extra: str = "", width: str = "100%", css: str = "") -> str:
    klass = f' class="{css}"' if css else ""
    width_attr = f' width="{width}"' if width else ""
    extra_style = extra if extra else ""
    return (
        f'<table{klass} role="presentation"{width_attr} cellpadding="0" cellspacing="0" border="0" '
        f'bgcolor="{bg}" style="background-color:{bg};border-collapse:collapse;{extra_style}">'
        f"{inner}</table>"
    )


def _tr(bg: str, inner: str, *, css: str = "") -> str:
    klass = f' class="{css}"' if css else ""
    return f'<tr{klass} bgcolor="{bg}">{inner}</tr>'


def _td(
    bg: str,
    inner: str,
    *,
    style: str = "",
    align: str = "",
    width: str = "",
    valign: str = "",
    css: str = "",
) -> str:
    attrs = [f'bgcolor="{bg}"']
    if style:
        attrs.append(f'style="{style}"')
    if align:
        attrs.append(f'align="{align}"')
    if width:
        attrs.append(f'width="{width}"')
    if valign:
        attrs.append(f'valign="{valign}"')
    if css:
        attrs.append(f'class="{css}"')
    return f"<td {' '.join(attrs)}>{inner}</td>"


def _gap(height: int) -> str:
    return f'<div class="gp-g{height}">&nbsp;</div>'


def _p(text: str, css: str) -> str:
    return f'<p class="gp-ink gp-p gp-font {css}">{text}</p>'


def _fresh(text: str, *earlier: str) -> str:
    cleaned = " ".join(text.split())
    if not cleaned:
        return ""
    prior = tuple(part for part in earlier if part and part.strip())
    if prior and repeats_stated_fact(cleaned, *prior):
        return ""
    return cleaned


def _norm_url(url: str) -> str:
    return url.strip().rstrip("/").casefold()


def _distinct_stories(brief: Brief) -> list[Story]:
    found: list[Story] = []
    seen: set[str] = set()
    stories = (brief.lead_story,) + tuple(
        story for section in brief.sections for story in section.stories
    )
    for story in stories:
        key = _norm_url(story.source_url) or " ".join(story.title.casefold().split())
        if not key or key in seen:
            continue
        seen.add(key)
        found.append(story)
    return found


def _line_tokens(text: str) -> set[str]:
    return {word for word in re.findall(r"[a-z0-9]+", text.casefold()) if len(word) > 3}


def _story_blob(story: Story) -> str:
    return " ".join(
        part
        for part in (
            story.title,
            story.summary,
            story.key_fact,
            story.why_it_matters,
            story.source_label,
        )
        if part
    )


def _match_story(line: str, stories: list[Story]) -> Story | None:
    """Pick the unused story this 30-second headline is actually about."""

    line_tokens = _line_tokens(line)
    scored: list[tuple[int, Story]] = []
    for story in stories:
        blob = _story_blob(story)
        shared = len(line_tokens & _line_tokens(blob))
        if repeats_stated_fact(line, story.title, story.summary, story.key_fact):
            shared += 8
        if story.source_label and story.source_label.casefold() in line.casefold():
            shared += 2
        if shared:
            scored.append((shared, story))
    if not scored:
        return None
    scored.sort(key=lambda item: item[0], reverse=True)
    best_score, best = scored[0]
    if len(scored) > 1 and scored[1][0] == best_score:
        return None
    return best


def _takeaway_short(brief: Brief, headline: str, story: Story) -> str:
    copy = card_copy(story)
    blocked = [headline]
    if story.source_url and _norm_url(story.source_url) == _norm_url(brief.lead_story.source_url):
        lead_copy = card_copy(brief.lead_story)
        blocked.extend(
            [lead_copy.summary, lead_copy.why_it_matters, brief.why_this_matters, brief.opening_note]
        )
    for candidate in (copy.summary, copy.why_it_matters, copy.key_fact):
        short = _fresh(candidate, *blocked)
        if short:
            return short
    return ""


def _takeaways(brief: Brief) -> list[tuple[str, str, Story]]:
    """Bind each 30-second headline to the story it describes.

    Facts and stories are separate lists. Prefer the fact's item_id, then a
    content match. Never pair by list index: that shifts every summary and
    source when the model writes facts in a different order from the cards.
    A headline that cannot be bound cleanly is dropped rather than mismatched.
    """

    from newsletter_brief.consistency import headline_matches_story

    sources = _distinct_stories(brief)
    if not sources:
        return []
    lines = [" ".join(line.split()) for line in brief.top_lines if line.strip()]
    fact_ids = list(brief.fact_item_ids)
    if len(fact_ids) < len(lines):
        fact_ids = fact_ids + [""] * (len(lines) - len(fact_ids))
    else:
        fact_ids = fact_ids[: len(lines)]
    items: list[tuple[str, str, Story]] = []
    unused = list(sources)
    by_id = {story.item_id: story for story in sources if story.item_id}

    def _accept(headline: str, story: Story) -> bool:
        if story not in unused:
            return False
        if not headline_matches_story(headline, story):
            return False
        return True

    if lines:
        for headline, item_id in zip(lines, fact_ids):
            story: Story | None = None
            if item_id and item_id in by_id:
                candidate = by_id[item_id]
                if _accept(headline, candidate):
                    story = candidate
            if story is None:
                story = _match_story(headline, unused)
                if story is not None and not headline_matches_story(headline, story):
                    story = None
            if story is None:
                continue
            unused.remove(story)
            items.append((headline, _takeaway_short(brief, headline, story), story))
        if items:
            return items
        # Facts could not be bound safely. Fall back to each card's own title
        # rather than pairing by index (which mixes summaries and sources).
        # Keep the same count budget as the facts list so a large brief does
        # not grow a 30-second block for every section card.
        budget = len(lines)
    else:
        budget = len(sources)
    for story in sources:
        if len(items) >= budget:
            break
        is_lead = bool(story.source_url) and _norm_url(story.source_url) == _norm_url(
            brief.lead_story.source_url
        )
        # Skip the lead when other cards exist; keep it when it is the only card
        # so a one-story brief still has a 30-second line.
        if is_lead and len(sources) > 1:
            continue
        items.append((story.title, _takeaway_short(brief, story.title, story), story))
    return items


def _long_read(name: str) -> bool:
    key = " ".join(name.casefold().split())
    return key in {"read longer", "worth a read", "worth reading"}


def _same_card(left: Story, right: Story) -> bool:
    if " ".join(left.title.casefold().split()) != " ".join(right.title.casefold().split()):
        return False
    left_url = _norm_url(left.source_url)
    right_url = _norm_url(right.source_url)
    return bool(left_url) and left_url == right_url


_KNOWN_TOPIC = {
    "ai": "AI",
    "tech": "Tech",
    "tech & saas": "Tech",
    "fintech": "Fintech",
    "finance": "Fintech",
    "markets": "Markets",
    "markets & big tech": "Markets",
    "models": "Models",
    "model mania": "Models",
    "politics": "Politics",
    "weekend": "Berlin",
    "berlin": "Berlin",
    "pulse": "Pulse",
    "hn & reddit pulse": "Pulse",
}


def _topic(name: str, index: int) -> tuple[str, str, str]:
    theme = _theme_for(name, index)
    folded = " ".join(name.casefold().split())
    label = _KNOWN_TOPIC.get(folded, name)
    key = "tech" if label == "Tech" else theme
    _known, background, accent = _TOPIC.get(key, _TOPIC["ai"])
    return label, background, accent


def _chip(label: str, background: str) -> str:
    return (
        f'<span class="gp-chip" style="background-color:{background};">'
        f"{escape(label)}</span>"
    )


def _img(src: str, alt: str, width: int, height: int) -> str:
    return (
        f'<img src="{escape(src, quote=True)}" width="{width}" height="{height}" '
        f'alt="{escape(alt)}" style="display:block;border:0;">'
    )


def _mascot_img(src: str, alt: str, size: int) -> str:
    return _img(src, alt, size, size)


def _icon_img(kind: str) -> str:
    return _img(asset_url(f"icon-{kind}.png"), "", 16, 16)


def _icon(kind: str) -> str:
    background, _accent = _ICON[kind]
    return (
        f'<span class="gp-ico" style="background-color:{background};">'
        f"{_icon_img(kind)}</span>"
    )


def _card_head(
    kind: str,
    title: str,
    tag: str = "",
    tag_bg: str = "",
    *,
    anchor: str = "",
    icon_html: str = "",
    compact: bool = False,
    trailing: str = "",
) -> str:
    tag_cell = ""
    if tag:
        tag_cell = _td(
            _CARD,
            _chip(tag, tag_bg or _SOFT),
            align="right",
            valign="middle",
            css="gp-mid gp-right gp-tagcell",
        )
    trail = ""
    if trailing:
        trail = _td(
            _CARD,
            trailing,
            align="right",
            valign="middle",
            css="gp-mid gp-right gp-nowrap gp-tagcell",
        )
    mark = icon_html or _icon(kind)
    ident = anchor or kind
    title_css = "gp-title-sm" if compact else "gp-title"
    row = _tr(
        _CARD,
        _td(
            _CARD,
            mark,
            width="30",
            valign="middle",
            css="gp-mid gp-iconcell",
        )
        + _td(
            _CARD,
            f'<span id="{escape(ident)}" class="gp-font {title_css}">{escape(title)}</span>',
            valign="middle",
            css="gp-mid gp-nowrap",
        )
        + tag_cell
        + trail,
    )
    pad = "gp-head-sm" if compact else "gp-head"
    return f'<div class="{pad}">' + _table(_CARD, row) + "</div>"


def _link(url: str, label: str, *, ink: bool, size: str, weight: str) -> str:
    shown = escape(label)
    size_css = {
        "16px": "gp-h16",
        "17px": "gp-h17",
        "18px": "gp-h18",
        "15.5px": "gp-pulse",
    }.get(size, "gp-h17")
    if not url:
        return f'<span class="gp-font {size_css}">{shown}</span>'
    klass = "gp-link-u" if ink else "gp-link"
    return (
        f'<a class="gp-font {size_css} {klass}" href="{escape(url, quote=True)}">{shown}</a>'
    )


def _via(label: str, url: str = "") -> str:
    """Muted source tag. A URL makes the whole ``via <source>`` chip a link."""

    cleaned = " ".join(label.split())
    if not cleaned:
        return ""
    inner = f"via {escape(cleaned)}"
    if url:
        tag = f'<a class="gp-via" href="{escape(url, quote=True)}">{inner}</a>'
    else:
        tag = f'<span class="gp-via">{inner}</span>'
    return f"{_gap(6)}{tag}"


def _linked_source(label: str, url: str) -> str:
    """Source attribution. With a URL it reads ``via <source>`` and is a link."""

    cleaned = " ".join(label.split())
    if not cleaned:
        return ""
    text = f"via {cleaned}" if url else cleaned
    shown = escape(text)
    if not url:
        return shown
    return f'<a class="gp-src" href="{escape(url, quote=True)}">{shown}</a>'


def glance_lines(brief: Brief) -> list[str]:
    """Short headlines from 30 seconds, else the big story and section headlines."""

    shorts = [" ".join(line.split()) for line in brief.top_lines if line and line.strip()]
    if shorts:
        return shorts
    found: list[str] = []
    seen: set[str] = set()
    lead = " ".join(brief.lead_story.title.split())
    if lead:
        found.append(lead)
        seen.add(lead.casefold())
    for section in brief.sections:
        for story in section.stories:
            title = " ".join(story.title.split())
            key = title.casefold()
            if not title or key in seen:
                continue
            seen.add(key)
            found.append(title)
    return found


def _meta(text: str) -> str:
    if not text:
        return ""
    return _p(escape(text), "gp-meta")


def _date_label(day: date) -> str:
    return f"{day:%A}, {day.day} {day:%B}"


def _pad_card(frame: str) -> str:
    return _tr(
        _CANVAS,
        _td(
            _CANVAS,
            _table(
                _CANVAS,
                _tr(_CANVAS, _td(_CANVAS, frame, align="center")),
                width="100%",
                extra="max-width:560px;",
            ),
            align="center",
            css="gp-side",
        ),
        css="gp-page",
    )


def _spacer(height: int, side: str = "20px") -> str:
    side_css = "gp-edge" if side == "20px" else "gp-side"
    return _tr(
        _CANVAS,
        _td(
            _CANVAS,
            _table(
                _CANVAS,
                _tr(_CANVAS, _td(_CANVAS, _gap(height))),
                width="100%",
                extra="max-width:560px;",
            ),
            align="center",
            css=side_css,
        ),
        css="gp-page",
    )


def _band(chips_in: list[tuple[str, str]]) -> str:
    chips = []
    first = True
    for label, dot in chips_in:
        klass = "gp-pill gp-pill-on" if first else "gp-pill gp-pill-off"
        chips.append(
            f'<span class="{klass}">'
            f'<span class="gp-dot" style="background-color:{dot};"></span>'
            f"{escape(label)}</span>"
        )
        first = False
    glass = (
        f'<div class="gp-glass" style="background-color:{_BAND};padding:8px 4px;">'
        f'<div class="gp-center">{"".join(chips)}</div></div>'
    )
    inner = (
        f'<table role="presentation" align="center" cellpadding="0" cellspacing="0" border="0" '
        f'bgcolor="{_BAND}" class="gp-glass" '
        f'style="background-color:{_BAND};border-collapse:collapse;margin:0 auto;max-width:560px;border-radius:18px;">'
        + _tr(
            _BAND,
            _td(
                _BAND,
                glass,
                align="center",
                css="gp-glass gp-center",
            ),
        )
        + "</table>"
    )
    column = (
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" '
        f'bgcolor="{_CANVAS}" style="background-color:{_CANVAS};border-collapse:collapse;">'
        "<tr>"
        f'<td align="center" bgcolor="{_CANVAS}" style="background-color:{_CANVAS};">'
        f"{inner}</td></tr></table>"
    )
    return _tr(
        _CANVAS,
        _td(
            _CANVAS,
            column,
            align="center",
            css="gp-band gp-center gp-side",
        ),
        css="gp-band",
    )


def _masthead(brief: Brief, subtitle: str, blink_src: str) -> str:
    wordmark = _table(
        _CANVAS,
        _tr(
            _CANVAS,
            _td(
                _CANVAS,
                _mascot_img(blink_src, "the gist mascot", 46),
                width="56",
                valign="middle",
                css="gp-mid",
            )
            + _td(
                _CANVAS,
                _p(escape(_WORDMARK), "gp-word"),
                valign="middle",
                css="gp-mid gp-nowrap",
            ),
        ),
    )
    tagline = ""
    text = " ".join(subtitle.split())
    if text:
        tagline = _gap(10) + f'<p class="tagline muted">{escape(text)}</p>'
    kicker = _p(
        escape(
            f"{_date_label(brief.edition_date)} · {_edition_kind(brief.edition_date)} · "
            f"{brief.read_time_minutes} min read"
        ),
        "gp-kicker",
    )
    block = _gap(30) + kicker + _gap(14) + wordmark + tagline + _gap(20)
    column = _table(
        _CANVAS,
        _tr(_CANVAS, _td(_CANVAS, block, align="left", css="gp-font gp-ink")),
        width="100%",
        extra="max-width:560px;",
    )
    return _tr(
        _CANVAS,
        _td(_CANVAS, column, align="center", css="gp-edge"),
        css="gp-page",
    )


def _thirty(items: list[tuple[str, str, Story]]) -> str:
    if not items:
        return ""
    chunks: list[str] = [_card_head("seconds", "30 seconds")]
    for index, (headline, short, story) in enumerate(items):
        if index:
            chunks.append(_gap(14) + _rule() + _gap(14))
        chunks.append(_p(_link(story.source_url, headline, ink=True, size="16px", weight="600"), "gp-h16"))
        if short:
            chunks.append(_gap(4) + _p(emphasize(short), "gp-short"))
        via = _via(story.source_label, story.source_url)
        if via:
            chunks.append(via)
    return _pad_card(
        _table(
            _CARD,
            _tr(_CARD, _td(_CARD, "".join(chunks), css="gp-pad gp-font gp-ink")),
            css="gp-card",
            extra=f"max-width:560px;border:1px solid {_LINE};border-radius:18px;",
        )
    )


def _rule() -> str:
    return '<div class="gp-rule"></div>'


def _big(brief: Brief) -> str:
    lead = brief.lead_story
    copy = card_copy(lead)
    summary = copy.summary
    why = _fresh(copy.why_it_matters, summary)
    opening = brief.opening_note if show_through_line(brief) else ""
    opening = _fresh(opening, summary, why)
    edition_why = _fresh(brief.why_this_matters, summary, why, opening)
    body = summary
    extra = " ".join(part for part in (opening, edition_why) if part)
    if extra:
        body = f"{body} {extra}" if body else extra
    paragraphs = ""
    if body:
        paragraphs = _gap(10) + _p(emphasize(body), "gp-lead")
    why_box = ""
    if why:
        why_box = (
            _gap(14)
            + _table(
                _SOFT,
                _tr(
                    _SOFT,
                    _td(
                        _SOFT,
                        _p(
                            f'<span class="gp-take" style="color:{_PERI};">Why it matters. </span>'
                            f"{emphasize(why)}",
                            "gp-why",
                        ),
                        css="gp-soft gp-whybox",
                    ),
                    css="gp-soft",
                ),
                css="gp-soft",
            )
        )
    quote = ""
    if copy.context:
        quote = _gap(12) + _p(emphasize(copy.context), "gp-quote")
    pieces: list[str] = []
    source_label = _linked_source(lead.source_label, lead.source_url)
    if source_label:
        pieces.append(source_label)
    pieces.append(escape(f"{brief.read_time_minutes} min read"))
    source = " · ".join(pieces)
    original = ""
    if lead.source_url:
        original = (
            f' · <a class="gp-more" href="{escape(lead.source_url, quote=True)}">'
            "Read the original</a>"
        )
    source_line = ""
    if source or original:
        source_line = _gap(12) + _p(
            f"{source}{original}" if source else original.lstrip(" · "),
            "gp-meta",
        )
    kind = _edition_kind(brief.edition_date)
    body_html = (
        _card_head("story", "Big story", kind, _SOFT)
        + _p(escape(lead.title), "gp-h21")
        + paragraphs
        + why_box
        + quote
        + source_line
    )
    return _pad_card(
        _table(
            _CARD,
            _tr(_CARD, _td(_CARD, body_html, css="gp-pad gp-font gp-ink")),
            css="gp-card",
            extra=f"max-width:560px;border:1px solid {_LINE};border-radius:18px;",
        )
    )


def _hit(
    tag: str,
    tag_bg: str,
    title_html: str,
    body: str,
    meta: str,
    extra_tag: str = "",
    meta_html: str = "",
) -> str:
    tags = _chip(tag, tag_bg)
    if extra_tag:
        tags += " &nbsp;" + extra_tag
    parts = [f'<div style="line-height:1;">{tags}</div>', _gap(7), title_html]
    if body:
        parts.append(_gap(6) + _p(emphasize(body), "gp-copy"))
    if meta_html:
        parts.append(_gap(7) + _p(meta_html, "gp-meta"))
    elif meta:
        parts.append(_gap(7) + _meta(meta))
    return "".join(parts)


def _model_hit(release: ModelRelease) -> str:
    _label, background, accent = _TOPIC["mod"]
    kind = "Open weights" if release.open_weights else "API"
    kind_bg = _TOPIC["fin"][1] if release.open_weights else background
    take = ""
    note = dedupe_sentences(release.note) if release.note_source else ""
    blurb = dedupe_sentences(release.blurb)
    line = note or blurb
    if line:
        take = f'<span class="gp-take" style="color:{accent};">Take. </span>{emphasize(line)}'
    bits: list[str] = []
    if release.maker:
        bits.append(release.maker)
    if release.context_length:
        bits.append(f"{release.context_length:,} tokens")
    price = []
    if release.input_per_million:
        price.append(f"{release.input_per_million} in")
    if release.output_per_million:
        price.append(f"{release.output_per_million} out")
    if price:
        bits.append(" / ".join(price) + " per 1M tokens")
    title = _p(escape(release.name), "gp-model")
    meta = " · ".join(bits)
    block = _hit(kind, kind_bg, title, "", "")
    if meta:
        block += _gap(4) + _meta(meta)
    if take:
        block += _gap(5) + _p(take, "gp-short")
    return block


def _compare_line() -> str:
    return _p(
        "Compare them on "
        f'<a href="{escape(LMARENA_URL, quote=True)}">LMArena</a>'
        " and "
        f'<a href="{escape(ARTIFICIAL_ANALYSIS_URL, quote=True)}">Artificial Analysis</a>.',
        "gp-cmp",
    )


def _model_mark() -> str:
    image = _img(asset_url(MODEL_FILE), "", 16, 16)
    return f'<span class="gp-ico" style="background-color:#e3e5f6;">{image}</span>'


def _join_blocks(blocks: list[str]) -> str:
    chunks: list[str] = []
    for index, block in enumerate(blocks):
        if index:
            chunks.append(_gap(16) + _rule() + _gap(16))
        chunks.append(block)
    return "".join(chunks)


def _count_label(count: int, noun: str) -> str:
    plural = {"story": "stories"}.get(noun, f"{noun}s")
    word = noun if count == 1 else plural
    return f"{count} {word}"


def _chevron() -> str:
    """CSS chevron. Hidden inline so a client that ignores the style block stays tidy."""

    return (
        '<span class="gp-chev" aria-hidden="true" style="display:none;"></span>'
    )


def _summary_meta(count: str) -> str:
    label = f'<span class="gp-count">{escape(count)}</span>' if count else ""
    return label + _chevron()


def _fold_card(
    anchor: str,
    title: str,
    body: str,
    *,
    icon: str,
    count: str,
    tag: str = "",
    tag_bg: str = "",
    icon_html: str = "",
) -> str:
    """Topic card. The summary is the title and a count, never the story text."""

    if not body.strip():
        return ""
    if len(title) > 16:
        tag = ""
    head = _card_head(
        icon,
        title,
        tag,
        tag_bg,
        anchor=anchor,
        icon_html=icon_html,
        compact=True,
        trailing=_summary_meta(count),
    )
    summary = f'<summary class="gp-sum">{head}</summary>'
    story = f'<div class="gp-foldbody">{body}</div>'
    details = f'<details class="gp-fold">{summary}{story}</details>'
    return _pad_card(
        _table(
            _CARD,
            _tr(
                _CARD,
                _td(_CARD, details, css="gp-foldpad gp-font gp-ink"),
            ),
            css="gp-card",
            extra=f"max-width:560px;border:1px solid {_LINE};border-radius:18px;",
        )
    )


def _header_tag(title: str, index: int) -> tuple[str, str]:
    label, background, _accent = _topic(title, index)
    if len(title) > 16:
        return "", ""
    if label.casefold() == " ".join(title.casefold().split()):
        return "", ""
    folded = title.casefold()
    if label.casefold() not in folded:
        return "", ""
    return label, background


def _section_icon(name: str, theme: str) -> str:
    folded = " ".join(name.casefold().split())
    if "politic" in folded:
        return "pol"
    if theme in _ICON:
        return theme
    return "ai"


def _accent_for(name: str, index: int) -> str:
    theme = _theme_for(name, index)
    _label, _background, accent = _TOPIC.get(theme, _TOPIC["ai"])
    return accent


def _story_body(story: Story) -> str:
    copy = card_copy(story)
    body = copy.summary
    why = _fresh(copy.why_it_matters, copy.summary)
    if why:
        body = f"{body} {why}" if body else why
    title = _p(
        _link(story.source_url, story.title, ink=False, size="17px", weight="500"),
        "gp-h17",
    )
    parts = [title]
    if body:
        parts.append(_gap(6) + _p(emphasize(body), "gp-copy"))
    source = _linked_source(story.source_label, story.source_url)
    if source:
        parts.append(_gap(7) + _p(source, "gp-meta"))
    return "".join(parts)


def _pulse_reddit(source: str) -> bool:
    folded = source.casefold()
    return folded.startswith("r/") or "reddit" in folded


def _pulse_title(items: tuple[PulseItem, ...]) -> str:
    reddit = any(_pulse_reddit(item.source) for item in items)
    hn = any("hacker" in item.source.casefold() for item in items)
    if reddit and hn:
        return "HN & Reddit"
    if reddit:
        return "Hot on Reddit"
    if hn:
        return "Hacker News"
    return "Pulse"


def _topic_cards(brief: Brief, *, demo: bool) -> list[tuple[str, str, str, str]]:
    """Collapsible topic cards in section order. Empty sections are skipped.

    Each item is (anchor, title, accent, html).
    """

    cards: list[tuple[str, str, str, str]] = []
    model_placed = False
    for index, section in enumerate(brief.sections):
        if _long_read(section.name):
            continue
        stories = [story for story in section.stories if not _same_card(story, brief.lead_story)]
        if not stories:
            continue
        theme = _theme_for(section.name, index)
        icon = _section_icon(section.name, theme)
        icon_html = _model_mark() if theme == "mod" else ""
        tag, tag_bg = _header_tag(section.name, index)
        anchor = f"sec-{index}"
        html = _fold_card(
            anchor,
            section.name,
            _join_blocks([_story_body(story) for story in stories]),
            icon=icon,
            count=_count_label(len(stories), "story"),
            tag=tag,
            tag_bg=tag_bg,
            icon_html=icon_html,
        )
        cards.append((anchor, section.name, _accent_for(section.name, index), html))
        if theme == "ai" and brief.model_releases and not model_placed:
            cards.append(_model_card(brief))
            model_placed = True
    if brief.model_releases and not model_placed:
        cards.insert(0, _model_card(brief))
        model_placed = True
    if not demo and brief.luma_events:
        cards.append(_berlin_card(brief))
    longer = _worth(brief.sections, brief.lead_story)
    if longer:
        cards.append(("read", "Worth a read", "#d49a6a", longer))
    return [(anchor, title, accent, html) for anchor, title, accent, html in cards]


def _model_card(brief: Brief) -> tuple[str, str, str, str]:
    blocks = [_model_hit(release) for release in brief.model_releases]
    blocks.append(_compare_line())
    html = _fold_card(
        "models",
        "Model Mania",
        _join_blocks(blocks),
        icon="ai",
        count=_count_label(len(brief.model_releases), "model"),
        icon_html=_model_mark(),
    )
    return ("models", "Model Mania", _TOPIC["mod"][2], html)


def _berlin_card(brief: Brief) -> tuple[str, str, str, str]:
    blocks = []
    for event in brief.luma_events:
        title = _p(
            _link(event.url, event.title, ink=False, size="17px", weight="500"),
            "gp-h17",
        )
        detail = " · ".join(part for part in (event.when, event.category) if part)
        meta = " ".join(part for part in (str(event.day), event.month) if part)
        blocks.append(_story_bits(title, detail, meta))
    html = _fold_card(
        "berlin",
        "What's on Berlin",
        _join_blocks(blocks),
        icon="ber",
        count=_count_label(len(brief.luma_events), "event"),
    )
    return ("berlin", "What's on Berlin", _TOPIC["ber"][2], html)


def _pulse_stats(item: PulseItem) -> str:
    bits: list[str] = []
    if item.points:
        unit = "pt" if item.points == 1 else "pts"
        bits.append(escape(f"{item.points} {unit}"))
    if item.comments:
        unit = "cmt" if item.comments == 1 else "cmts"
        bits.append(escape(f"{item.comments} {unit}"))
    if not bits:
        return ""
    return f'<span class="gp-val">{" · ".join(bits)}</span>'


def _pulse_strip(items: tuple[PulseItem, ...]) -> str:
    """Compact Numbers-style strip. Discussion links only; no fold card."""

    if not items:
        return ""
    title = _pulse_title(items)
    rows = []
    for index, item in enumerate(items):
        source = "HN" if item.source.casefold() == "hacker news" else item.source
        small = ""
        if source:
            small = "&nbsp;" + _chip(source, _TOPIC["pulse"][1])
        pad = "gp-numline" if index else "gp-numpad"
        label = (
            f'<a class="gp-link gp-num" href="{escape(item.url, quote=True)}" '
            f'rel="noopener noreferrer">{escape(item.title)}</a>{small}'
        )
        rows.append(
            _tr(
                _CARD,
                _td(_CARD, label, css=pad)
                + _td(
                    _CARD,
                    _pulse_stats(item),
                    align="right",
                    css=f"gp-right gp-nowrap {pad}",
                ),
            )
        )
    head = (
        '<div class="gp-numhead">'
        + _table(
            _CARD,
            _tr(
                _CARD,
                _td(
                    _CARD,
                    _icon("pulse"),
                    width="30",
                    valign="middle",
                    css="gp-mid gp-iconcell",
                )
                + _td(
                    _CARD,
                    f'<span id="pulse" class="gp-font gp-title">{escape(title)}</span>',
                    valign="middle",
                    css="gp-mid gp-nowrap",
                )
                + _td(
                    _CARD,
                    _chip("Threads", _TOPIC["pulse"][1]),
                    align="right",
                    valign="middle",
                    css="gp-mid gp-right gp-tagcell",
                ),
            ),
        )
        + "</div>"
    )
    body = head + _table(_CARD, "".join(rows)) + _gap(14)
    return _pad_card(
        _table(
            _CARD,
            _tr(_CARD, _td(_CARD, body)),
            css="gp-card",
            extra=f"max-width:560px;border:1px solid {_LINE};border-radius:18px;",
        )
    )


def _story_bits(title_html: str, body: str, meta: str, meta_html: str = "") -> str:
    parts = [title_html]
    if body:
        parts.append(_gap(6) + _p(emphasize(body), "gp-copy"))
    if meta_html:
        parts.append(_gap(7) + _p(meta_html, "gp-meta"))
    elif meta:
        parts.append(_gap(7) + _meta(meta))
    return "".join(parts)


def _figure_bits(figure: Figure) -> tuple[str, str]:
    kind = quote_kind(figure.figure_id)
    if figure.figure_id.startswith("eur-") and "-" in figure.figure_id:
        return "EUR / " + figure.figure_id.split("-", 1)[1].upper(), kind or "FX"
    if figure.figure_id == "btc-usd":
        return "Bitcoin", "Crypto"
    if figure.figure_id == "eth-usd":
        return "Ether", "Crypto"
    return figure.label, kind


def _shown_figures(figures: tuple[Figure, ...] | list[Figure]) -> tuple[Figure, ...]:
    """Drop a quote that failed. The row is omitted rather than marked unavailable."""

    return tuple(
        figure
        for figure in figures
        if figure.available and figure.value.strip().casefold() != "unavailable"
    )


def _change_html(change: str) -> str:
    text = " ".join(change.split())
    if not text or "%" not in text:
        return ""
    if text.startswith("-"):
        klass = "gp-down"
    elif text.startswith("+") and not text.startswith("+0.00"):
        klass = "gp-up"
    else:
        klass = "gp-flat"
    return f' <span class="gp-chg {klass}">{escape(text)}</span>'


def _numbers(figures: tuple[Figure, ...], note: str) -> str:
    figures = _shown_figures(figures)
    if not figures:
        return ""
    rows = []
    for index, figure in enumerate(figures):
        label, kind = _figure_bits(figure)
        small = ""
        if kind:
            small = "&nbsp;" + _chip(kind, _KIND_BG.get(kind, _SOFT))
        pad = "gp-numline" if index else "gp-numpad"
        rows.append(
            _tr(
                _CARD,
                _td(
                    _CARD,
                    f'<span class="gp-num">{escape(label)}</span>{small}',
                    css=pad,
                )
                + _td(
                    _CARD,
                    f'<span class="gp-val">{escape(figure.value)}</span>' + _change_html(figure.change),
                    align="right",
                    css=f"gp-right gp-nowrap {pad}",
                ),
            )
        )
    source = market_source_line(figures)
    bits = [part for part in (note.strip(), source) if part]
    note_html = ""
    if bits:
        note_html = (
            f'<div class="gp-meta gp-note">{escape(" ".join(bits))}</div>'
        )
    head = (
        '<div class="gp-numhead">'
        + _table(
            _CARD,
            _tr(
                _CARD,
                _td(
                    _CARD,
                    _icon("numbers"),
                    width="30",
                    valign="middle",
                    css="gp-mid gp-iconcell",
                )
                + _td(
                    _CARD,
                    '<span id="numbers" class="gp-font gp-title">Numbers</span>',
                    valign="middle",
                    css="gp-mid gp-nowrap",
                )
                + _td(
                    _CARD,
                    _chip("Figures", "#ddeaf0"),
                    align="right",
                    valign="middle",
                    css="gp-mid gp-right gp-tagcell",
                ),
            ),
        )
        + "</div>"
    )
    body = head + _table(_CARD, "".join(rows)) + note_html + _gap(14)
    return _pad_card(
        _table(
            _CARD,
            _tr(_CARD, _td(_CARD, body)),
            css="gp-card",
            extra=f"max-width:560px;border:1px solid {_LINE};border-radius:18px;",
        )
    )


def _worth(sections: tuple[Section, ...], lead: Story) -> str:
    rows: list[str] = []
    for section in sections:
        if not _long_read(section.name):
            continue
        for story in section.stories:
            if _same_card(story, lead):
                continue
            copy = card_copy(story)
            source = _linked_source(story.source_label, story.source_url)
            rows.append(
                _p(
                    _link(story.source_url, story.title, ink=False, size="18px", weight="500"),
                    "gp-h18",
                )
                + (_gap(6) + _p(emphasize(copy.summary), "gp-copy") if copy.summary else "")
                + (_gap(7) + _p(source, "gp-meta") if source else "")
            )
    if not rows:
        return ""
    return _fold_card(
        "read",
        "Worth a read",
        _join_blocks(rows),
        icon="read",
        count=_count_label(len(rows), "story"),
    )


_FEEDBACK_VOTES = (
    ("useful", "Useful"),
    ("too-long", "Too long"),
    ("missed", "Missed something"),
)
# Compact Horizon accents for the optional feedback row only.
_FEED_INK = "#25324b"
_FEED_MUTED = "#34466c"
_FEED_LINE = "#dde4d9"


def feedback_vote_url(base: str, *, edition: date, vote: str) -> str:
    """Build `{feedback_url}?edition=YYYY-MM-DD&vote=…` with encoded query values."""

    query = urlencode({"edition": edition.isoformat(), "vote": vote})
    joiner = "&" if "?" in base else "?"
    return f"{base}{joiner}{query}"


def _feedback_row(brief: Brief, feedback_url: str) -> str:
    """Subtle one-line reader feedback. Omitted when the URL is empty."""

    base = " ".join(feedback_url.split())
    if not base:
        return ""
    links = []
    for vote, label in _FEEDBACK_VOTES:
        href = feedback_vote_url(base, edition=brief.edition_date, vote=vote)
        links.append(
            f'<a href="{escape(href, quote=True)}" '
            f'style="color:{_FEED_MUTED};text-decoration:underline;'
            f'text-underline-offset:2px;">{escape(label)}</a>'
        )
    sep = f' <span style="color:{_FEED_LINE};">·</span> '
    prompt = (
        f'<span style="color:{_FEED_INK};">{escape("How was today\'s brief?", quote=False)}</span>'
        f"&nbsp;&nbsp;{sep.join(links)}"
    )
    line = (
        f'<p class="gp-p gp-font" style="margin:0;padding:0;font-size:12.5px;'
        f'line-height:1.5;color:{_FEED_INK};">{prompt}</p>'
    )
    block = _gap(22) + line + _gap(4)
    column = _table(
        _CANVAS,
        _tr(_CANVAS, _td(_CANVAS, block, align="left", css="gp-font")),
        width="100%",
        extra="max-width:560px;",
    )
    return _tr(
        _CANVAS,
        _td(_CANVAS, column, align="center", css="gp-edge"),
        css="gp-page",
    )


def _footer(brief: Brief, wave_src: str, unsubscribe_url: str | None = None) -> str:
    meta = _p(
        escape(f"{_WORDMARK} · {_date_label(brief.edition_date)}"),
        "gp-meta",
    )
    if unsubscribe_url:
        meta += _p(
            f'<a class="gp-src" href="{escape(unsubscribe_url, quote=True)}">Unsubscribe</a>',
            "gp-meta",
        )
    row = _table(
        _CANVAS,
        _tr(
            _CANVAS,
            _td(
                _CANVAS,
                _mascot_img(wave_src, "the gist mascot waving", 32),
                width="42",
                valign="middle",
                css="gp-mid",
            )
            + _td(
                _CANVAS,
                _p("That's it for today.", "gp-foot") + meta,
                valign="middle",
                css="gp-mid",
            ),
        ),
    )
    block = _gap(40) + _rule() + _gap(22) + row + _gap(48)
    column = _table(
        _CANVAS,
        _tr(_CANVAS, _td(_CANVAS, block, align="left", css="gp-font gp-ink")),
        width="100%",
        extra="max-width:560px;",
    )
    return _tr(
        _CANVAS,
        _td(_CANVAS, column, align="center", css="gp-edge"),
        css="gp-page",
    )


def _short_lines(html: str) -> str:
    """Break adjacent tags onto separate lines so quoted-printable stays small."""

    return html.replace("><", ">\n<")


def render_email(
    brief: Brief,
    *,
    subtitle: str = DEFAULT_SUBTITLE,
    blink_src: str = "",
    wave_src: str = "",
    asset_base_url: str = DEFAULT_ASSET_BASE_URL,
    unsubscribe_url: str | None = None,
    feedback_url: str = "",
) -> str:
    """Single-column Direction B brief. Inline colors carry the light design."""

    global _ASSET_BASE
    _ASSET_BASE = (asset_base_url or DEFAULT_ASSET_BASE_URL).rstrip("/")
    blink = blink_src or asset_url(BLINK_FILE)
    wave = wave_src or asset_url(WAVE_FILE)

    demo = brief.public_demo
    figures = _EXAMPLE_FIGURES if demo else brief.figures
    figure_note = "Example figures, not a live price." if demo else ""
    takeaways = _takeaways(brief)
    numbers = _numbers(figures, figure_note)
    pulse = "" if demo else _pulse_strip(brief.pulse)
    topics = _topic_cards(brief, demo=demo)
    chips: list[tuple[str, str]] = []
    if takeaways:
        chips.append(("30 seconds", "#7c93c3"))
    chips.append(("Big story", "#7c93c3"))
    if numbers:
        chips.append(("Numbers", "#5b9ea5"))
    if pulse:
        chips.append((_pulse_title(brief.pulse), _TOPIC["pulse"][2]))
    for _anchor, title, accent, _html in topics:
        chips.append((title, accent))
    blocks = [
        _masthead(brief, subtitle, blink),
        _band(chips),
        _spacer(18),
    ]
    ordered = []
    if takeaways:
        ordered.append(_thirty(takeaways))
    ordered.append(_big(brief))
    if numbers:
        ordered.append(numbers)
    if pulse:
        ordered.append(pulse)
    for _anchor, _title, _accent, html in topics:
        ordered.append(html)
    for index, block in enumerate(ordered):
        if index:
            blocks.append(_spacer(18))
        blocks.append(block)
    feedback = _feedback_row(brief, feedback_url)
    if feedback:
        blocks.append(feedback)
    blocks.append(_footer(brief, wave, unsubscribe_url))
    preheader = escape(takeaways[0][0]) if takeaways else escape(brief.lead_story.title)
    page = _table(_CANVAS, "".join(blocks), css="gp-page", width="100%")
    html = (
        "<!doctype html>\n"
        f'<html lang="en" style="color-scheme:light only;background:{_CANVAS};">\n'
        "<head>\n"
        '  <meta charset="utf-8">\n'
        '  <meta name="viewport" content="width=device-width, initial-scale=1">\n'
        '  <meta http-equiv="X-UA-Compatible" content="IE=edge">\n'
        '  <meta name="color-scheme" content="light only">\n'
        '  <meta name="supported-color-schemes" content="light">\n'
        f"  <title>{escape(_WORDMARK)}</title>\n"
        f'  <style type="text/css">{_HEAD_CSS}</style>\n'
        "</head>\n"
        f'<body bgcolor="{_CANVAS}" class="body" style="margin:0;padding:0;background:{_CANVAS};'
        f'background-color:{_CANVAS};color:{_INK};">\n'
        f'<div style="display:none;max-height:0;overflow:hidden;mso-hide:all;">'
        f"{brief.read_time_minutes} min read · {preheader}</div>\n"
        f"{page}\n"
        "</body>\n</html>\n"
    )
    return _short_lines(html)
