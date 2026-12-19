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

BLINK_CID = "gist-mascot-blink"
WAVE_CID = "gist-mascot-waving"
MODEL_CID = "model-mania-icon"
BLINK_SRC = f"cid:{BLINK_CID}"
WAVE_SRC = f"cid:{WAVE_CID}"
MODEL_SRC = f"cid:{MODEL_CID}"

_ASSETS = Path(__file__).resolve().parent / "assets"
_SHEEN = (
    "background-image:linear-gradient(180deg,rgba(255,255,255,.55) 0%,rgba(255,255,255,.12) 100%);"
    "border:1px solid rgba(255,255,255,.85);box-shadow:inset 0 1px 0 rgba(255,255,255,.75);"
)
_ICON_SHEEN = (
    "background-image:linear-gradient(180deg,rgba(255,255,255,.62) 0%,rgba(255,255,255,.22) 46%,rgba(255,255,255,0) 100%);"
    "border:1px solid rgba(255,255,255,.92);"
    "box-shadow:inset 0 1px 0 rgba(255,255,255,.9),0 4px 14px rgba(37,50,75,.07);"
    "box-sizing:border-box;"
)


def mascot_files() -> tuple[tuple[str, Path], tuple[str, Path]]:
    """CID name and GIF path for the blink and wave mascots."""

    return (
        (BLINK_CID, _ASSETS / "gist-mascot-blink.gif"),
        (WAVE_CID, _ASSETS / "gist-mascot-waving.gif"),
    )


def related_images(html: str) -> tuple[tuple[str, Path, str], ...]:
    """CID images this HTML actually references. Subtype is gif or png."""

    found: list[tuple[str, Path, str]] = []
    if BLINK_SRC in html:
        for cid, path in mascot_files():
            found.append((cid, path, "gif"))
    if MODEL_SRC in html:
        found.append((MODEL_CID, _ASSETS / "model-mania.png", "png"))
    for kind in _ICON:
        cid = f"icon-{kind}"
        if f"cid:{cid}" in html:
            found.append((cid, _ASSETS / f"{cid}.png", "png"))
    return tuple(found)


_HEAD_CSS = f"""
@font-face {{ font-family: 'Lena Air'; src: url('https://lenaschaefer.me/fonts/LenaAirStudy-Regular.ttf') format('truetype'); font-weight: 400; }}
@font-face {{ font-family: 'Lena Air'; src: url('https://lenaschaefer.me/fonts/LenaAirStudy-Medium.ttf') format('truetype'); font-weight: 500; }}
@font-face {{ font-family: 'Lena Air'; src: url('https://lenaschaefer.me/fonts/LenaAirStudy-Semibold.ttf') format('truetype'); font-weight: 600; }}
:root {{ color-scheme: light only; supported-color-schemes: light; }}
body, table, td, a, p {{ -webkit-text-size-adjust: 100%; -ms-text-size-adjust: 100%; text-size-adjust: 100%; }}
body {{ margin: 0; padding: 0; background: {_CANVAS}; color: {_INK}; }}
table, td {{ mso-table-lspace: 0pt; mso-table-rspace: 0pt; }}
img, svg {{ border: 0; }}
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
.gp-chev {{ display: inline-block !important; }}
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


def _paint(bg: str) -> str:
    return (
        f'bgcolor="{bg}" style="background:{bg};background-color:{bg};'
        f"background-image:linear-gradient({bg},{bg});"
    )


def _table(bg: str, inner: str, *, extra: str = "", width: str = "100%", css: str = "") -> str:
    klass = f' class="{css}"' if css else ""
    width_style = "width:100%;" if width == "100%" else f"width:{width};max-width:{width};"
    return (
        f'<table{klass} role="presentation" width="{width}" cellpadding="0" cellspacing="0" border="0" '
        f'{_paint(bg)}border-collapse:collapse;{width_style}{extra}">'
        f"{inner}</table>"
    )


def _tr(bg: str, inner: str, *, css: str = "") -> str:
    klass = f' class="{css}"' if css else ""
    return f'<tr{klass} bgcolor="{bg}" style="background-color:{bg};">{inner}</tr>'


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
    attrs = [f'bgcolor="{bg}"', f'style="background-color:{bg};background:{bg};border:0;{style}"']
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
    return (
        f'<div style="height:{height}px;line-height:{height}px;font-size:1px;">&nbsp;</div>'
    )


def _p(text: str, style: str) -> str:
    return f'<p class="gp-ink" style="font-family:{_FONT};margin:0;padding:0;{style}">{text}</p>'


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

    Facts and stories are separate lists. Pairing them by index shifts every
    summary and source when the model writes the facts in a different order
    from the lead and section cards.
    """

    sources = _distinct_stories(brief)
    if not sources:
        return []
    lines = [" ".join(line.split()) for line in brief.top_lines if line.strip()]
    items: list[tuple[str, str, Story]] = []
    unused = list(sources)
    if lines:
        matched = [_match_story(headline, sources) for headline in lines]
        if any(story is not None for story in matched):
            for headline in lines:
                story = _match_story(headline, unused)
                if story is None:
                    continue
                unused.remove(story)
                items.append((headline, _takeaway_short(brief, headline, story), story))
            return items
        for index, story in enumerate(sources):
            if index >= len(lines):
                break
            headline = lines[index]
            items.append((headline, _takeaway_short(brief, headline, story), story))
        return items
    for story in sources:
        if _norm_url(story.source_url) == _norm_url(brief.lead_story.source_url) and story.source_url:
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
        f'<span style="display:inline-block;background:{background};background-color:{background};'
        f"{_SHEEN}color:{_INK};font-family:{_MONO};font-size:10px;font-weight:400;"
        f"letter-spacing:.06em;text-transform:uppercase;border-radius:6px;padding:2px 6px;"
        f'line-height:1.4;white-space:nowrap;vertical-align:middle;">{escape(label)}</span>'
    )


def _mascot_img(src: str, alt: str, size: int) -> str:
    return (
        f'<img alt="{escape(alt)}" height="{size}" width="{size}" src="{escape(src, quote=True)}" '
        f'style="display:block;width:{size}px;height:{size}px;border:0;">'
    )


def _icon_img(kind: str) -> str:
    cid = f"icon-{kind}"
    return (
        f'<img alt="" height="16" width="16" src="cid:{cid}" '
        f'style="display:block;width:16px;height:16px;border:0;margin:7px auto;">'
    )


def _icon(kind: str) -> str:
    background, _accent = _ICON[kind]
    return (
        f'<span style="display:inline-block;width:30px;height:30px;border-radius:9px;'
        f"background:{background};background-color:{background};{_ICON_SHEEN}"
        f'text-align:center;vertical-align:middle;">{_icon_img(kind)}</span>'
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
            style="vertical-align:middle;text-align:right;padding:0 0 0 8px;",
        )
    trail = ""
    if trailing:
        trail = _td(
            _CARD,
            trailing,
            align="right",
            valign="middle",
            style="vertical-align:middle;text-align:right;padding:0 0 0 8px;white-space:nowrap;",
        )
    mark = icon_html or _icon(kind)
    ident = anchor or kind
    size = "18px" if compact else "20px"
    row = _tr(
        _CARD,
        _td(
            _CARD,
            mark,
            width="30",
            valign="middle",
            style="width:30px;vertical-align:middle;padding:0 8px 0 0;",
        )
        + _td(
            _CARD,
            f'<span id="{escape(ident)}" style="font-family:{_FONT};font-size:{size};line-height:1.2;'
            f"font-weight:500;letter-spacing:-.02em;color:{_INK};white-space:nowrap;\">"
            f"{escape(title)}</span>",
            valign="middle",
            style="vertical-align:middle;padding:0;white-space:nowrap;",
        )
        + tag_cell
        + trail,
    )
    pad = "11px 0" if compact else "16px 0 14px"
    return (
        f'<div style="padding:{pad};">'
        + _table(_CARD, row)
        + "</div>"
    )


def _link(url: str, label: str, *, ink: bool, size: str, weight: str) -> str:
    shown = escape(label)
    if not url:
        return (
            f'<span style="font-family:{_FONT};font-size:{size};line-height:1.35;font-weight:{weight};'
            f'letter-spacing:-.01em;color:{_INK};">{shown}</span>'
        )
    decoration = "none" if not ink else f"underline;text-decoration-color:{_PERI}80;text-underline-offset:3px"
    color = _INK
    return (
        f'<a href="{escape(url, quote=True)}" style="font-family:{_FONT};font-size:{size};'
        f"line-height:1.35;font-weight:{weight};letter-spacing:-.01em;color:{color};"
        f'text-decoration:{decoration};">{shown}</a>'
    )


def _via(label: str, url: str = "") -> str:
    """Muted source tag. A URL makes the whole ``via <source>`` chip a link."""

    cleaned = " ".join(label.split())
    if not cleaned:
        return ""
    style = (
        f"display:inline-block;background:{_SOFT};color:{_INK2};"
        f"font-family:{_MONO};font-size:10.5px;letter-spacing:.03em;border-radius:6px;"
        f"padding:2px 6px;line-height:1.4;white-space:nowrap;text-decoration:none;"
    )
    inner = f"via {escape(cleaned)}"
    if url:
        tag = f'<a href="{escape(url, quote=True)}" style="{style}">{inner}</a>'
    else:
        tag = f'<span style="{style}">{inner}</span>'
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
    return (
        f'<a href="{escape(url, quote=True)}" style="color:{_INK3};'
        f'font-family:{_MONO};text-decoration:none;">{shown}</a>'
    )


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
    return _p(
        escape(text),
        f"font-family:{_MONO};font-size:11.5px;line-height:1.5;color:{_INK3};",
    )


def _date_label(day: date) -> str:
    return f"{day:%A}, {day.day} {day:%B}"


def _pad_card(frame: str) -> str:
    return _tr(
        _CANVAS,
        _td(
            _CANVAS,
            _table(
                _CANVAS,
                _tr(_CANVAS, _td(_CANVAS, frame, align="center", style="padding:0;")),
                width="100%",
                extra="max-width:560px;",
            ),
            align="center",
            style="padding:0 12px;",
        ),
        css="gp-page",
    )


def _spacer(height: int, side: str = "20px") -> str:
    return _tr(
        _CANVAS,
        _td(
            _CANVAS,
            _table(
                _CANVAS,
                _tr(_CANVAS, _td(_CANVAS, _gap(height), style="padding:0;")),
                width="100%",
                extra="max-width:560px;",
            ),
            align="center",
            style=f"padding:0 {side};",
        ),
        css="gp-page",
    )


def _band(chips_in: list[tuple[str, str]]) -> str:
    chips = []
    first = True
    for label, dot in chips_in:
        weight = "500" if first else "400"
        color = _INK if first else _INK2
        fill = f"background:{_CARD};" if first else ""
        chips.append(
            f'<span style="display:inline-block;white-space:nowrap;font-family:{_FONT};'
            f"font-size:11px;color:{color};font-weight:{weight};padding:5px 4px;border-radius:999px;"
            f'{fill}">'
            f'<span style="display:inline-block;width:5px;height:5px;border-radius:50%;'
            f'background:{dot};margin:0 3px 1px 0;vertical-align:middle;"></span>'
            f"{escape(label)}</span>"
        )
        first = False
    glass = (
        f'<div class="gp-glass" style="color-scheme:light only;border-radius:18px;background:{_BAND};'
        "background-color:rgba(238,242,250,.72);"
        "background-image:linear-gradient(180deg,rgba(255,255,255,.78) 0%,rgba(255,255,255,.34) 52%,rgba(255,255,255,.5) 100%);"
        "border:1px solid rgba(255,255,255,.92);"
        "box-shadow:inset 0 1px 0 rgba(255,255,255,.95),0 10px 30px rgba(37,50,75,.07);"
        "padding:8px 4px;-webkit-backdrop-filter:blur(14px) saturate(1.15);"
        f'backdrop-filter:blur(14px) saturate(1.15);">'
        f'<div style="line-height:1;text-align:center;">{"".join(chips)}</div></div>'
    )
    # Solid periwinkle behind the sheen so Gmail and Outlook keep a pill.
    inner = (
        f'<table role="presentation" align="center" cellpadding="0" cellspacing="0" border="0" '
        f'{_paint(_BAND)}border-collapse:collapse;margin:0 auto;max-width:560px;border-radius:18px;" '
        f'class="gp-glass">'
        + _tr(
            _BAND,
            _td(
                _BAND,
                glass,
                align="center",
                style=(
                    "color-scheme:light only;text-align:center;padding:0;border-radius:18px;"
                    "background-image:linear-gradient(180deg,rgba(255,255,255,.78) 0%,rgba(255,255,255,.34) 52%,rgba(255,255,255,.5) 100%);"
                ),
                css="gp-glass",
            ),
        )
        + "</table>"
    )
    column = (
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" '
        f'{_paint(_CANVAS)}border-collapse:collapse;width:100%;">'
        "<tr>"
        f'<td align="center" bgcolor="{_CANVAS}" style="background-color:{_CANVAS};background:{_CANVAS};'
        'border:0;text-align:center;padding:0;">'
        f"{inner}</td></tr></table>"
    )
    return _tr(
        _CANVAS,
        _td(
            _CANVAS,
            column,
            align="center",
            style=(
                "color-scheme:light only;padding:6px 12px;text-align:center;"
                "background-image:radial-gradient(70% 120% at 18% 50%,rgba(155,142,199,.20) 0%,rgba(155,142,199,0) 70%),"
                "radial-gradient(70% 120% at 82% 50%,rgba(91,158,165,.16) 0%,rgba(91,158,165,0) 70%),"
                "radial-gradient(60% 120% at 50% 50%,rgba(124,147,195,.16) 0%,rgba(124,147,195,0) 75%);"
            ),
            css="gp-band",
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
                style="width:56px;vertical-align:middle;padding:0;",
            )
            + _td(
                _CANVAS,
                _p(
                    escape(_WORDMARK),
                    f"font-size:42px;line-height:.98;font-weight:500;letter-spacing:-.04em;color:{_INK};"
                    "white-space:nowrap;",
                ),
                valign="middle",
                style="vertical-align:middle;padding:0;white-space:nowrap;",
            ),
        ),
    )
    tagline = ""
    text = " ".join(subtitle.split())
    if text:
        tagline = (
            _gap(10)
            + f'<p class="tagline muted" style="font-family:{_FONT};margin:0;padding:0 0 0 56px;'
            f'font-size:15px;line-height:1.45;color:{_INK2};">{escape(text)}</p>'
        )
    kicker = _p(
        escape(
            f"{_date_label(brief.edition_date)} · {_edition_kind(brief.edition_date)} · "
            f"{brief.read_time_minutes} min read"
        ),
        f"font-family:{_MONO};font-size:10px;letter-spacing:.02em;text-transform:uppercase;color:{_INK2};white-space:nowrap;",
    )
    block = _gap(30) + kicker + _gap(14) + wordmark + tagline + _gap(20)
    column = _table(
        _CANVAS,
        _tr(_CANVAS, _td(_CANVAS, block, align="left", style=f"font-family:{_FONT};color:{_INK};padding:0;")),
        width="100%",
        extra="max-width:560px;",
    )
    return _tr(
        _CANVAS,
        _td(_CANVAS, column, align="center", style="padding:0 20px;"),
        css="gp-page",
    )


def _thirty(items: list[tuple[str, str, Story]]) -> str:
    if not items:
        return ""
    chunks: list[str] = [_card_head("seconds", "30 seconds")]
    for index, (headline, short, story) in enumerate(items):
        if index:
            chunks.append(_gap(14) + _rule() + _gap(14))
        chunks.append(
            _p(
                _link(story.source_url, headline, ink=True, size="16px", weight="600"),
                f"font-size:16px;line-height:1.35;font-weight:600;letter-spacing:-.01em;color:{_INK};",
            )
        )
        if short:
            chunks.append(_gap(4) + _p(emphasize(short), f"font-size:14.5px;line-height:1.5;color:{_INK2};"))
        via = _via(story.source_label, story.source_url)
        if via:
            chunks.append(via)
    return _pad_card(_table(_CARD, _tr(_CARD, _td(_CARD, "".join(chunks), style=f"padding:0 18px 16px 18px;font-family:{_FONT};color:{_INK};")), css="gp-card", extra=f"max-width:560px;border:1px solid {_LINE};border-radius:18px;"))


def _rule() -> str:
    return f'<div style="height:0;line-height:0;font-size:0;border-top:1px solid {_HAIR};"></div>'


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
        paragraphs = _gap(10) + _p(emphasize(body), f"font-size:15px;line-height:1.6;color:{_INK};")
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
                            f'<span style="font-weight:600;color:{_PERI};">Why it matters. </span>'
                            f"{emphasize(why)}",
                            f"font-size:14px;line-height:1.55;color:{_INK};",
                        ),
                        style="border-radius:10px;padding:11px 14px;",
                        css="gp-soft",
                    ),
                    css="gp-soft",
                ),
                css="gp-soft",
            )
        )
    quote = ""
    if copy.context:
        quote = (
            _gap(12)
            + _p(
                emphasize(copy.context),
                f"font-size:15px;line-height:1.5;color:{_INK2};border-left:2px solid {_PERI};padding-left:12px;",
            )
        )
    pieces: list[str] = []
    source_label = _linked_source(lead.source_label, lead.source_url)
    if source_label:
        pieces.append(source_label)
    pieces.append(escape(f"{brief.read_time_minutes} min read"))
    source = " · ".join(pieces)
    original = ""
    if lead.source_url:
        original = (
            f' · <a href="{escape(lead.source_url, quote=True)}" style="color:{_PERI};'
            f'text-decoration:underline;text-decoration-color:{_PERI}66;text-underline-offset:3px;">'
            "Read the original</a>"
        )
    source_line = ""
    if source or original:
        source_line = _gap(12) + _p(
            f"{source}{original}" if source else original.lstrip(" · "),
            f"font-family:{_MONO};font-size:11.5px;line-height:1.5;color:{_INK3};",
        )
    kind = _edition_kind(brief.edition_date)
    body_html = (
        _card_head("story", "Big story", kind, _SOFT)
        + _p(
            escape(lead.title),
            f"font-size:21px;line-height:1.25;font-weight:500;letter-spacing:-.02em;color:{_INK};",
        )
        + paragraphs
        + why_box
        + quote
        + source_line
    )
    return _pad_card(
        _table(
            _CARD,
            _tr(_CARD, _td(_CARD, body_html, style=f"padding:0 18px 16px 18px;font-family:{_FONT};color:{_INK};")),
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
        parts.append(_gap(6) + _p(emphasize(body), f"font-size:14.5px;line-height:1.6;color:{_INK2};"))
    if meta_html:
        parts.append(
            _gap(7)
            + _p(
                meta_html,
                f"font-family:{_MONO};font-size:11.5px;line-height:1.5;color:{_INK3};",
            )
        )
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
        take = f'<span style="font-weight:600;color:{accent};">Take. </span>{emphasize(line)}'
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
    title = _p(
        escape(release.name),
        f"font-size:15.5px;line-height:1.35;font-weight:500;color:{_INK};",
    )
    meta = " · ".join(bits)
    block = _hit(kind, kind_bg, title, "", "")
    if meta:
        block += _gap(4) + _meta(meta)
    if take:
        block += _gap(5) + _p(take, f"font-size:14.5px;line-height:1.55;color:{_INK2};")
    return block


def _compare_line() -> str:
    return _p(
        "Compare them on "
        f'<a href="{escape(LMARENA_URL, quote=True)}" style="color:{_PERI};text-decoration:none;">LMArena</a>'
        " and "
        f'<a href="{escape(ARTIFICIAL_ANALYSIS_URL, quote=True)}" style="color:{_PERI};text-decoration:none;">Artificial Analysis</a>.',
        f"font-size:13px;line-height:1.5;color:{_INK3};",
    )


def _model_mark() -> str:
    image = (
        f'<img alt="" height="16" width="16" src="{escape(MODEL_SRC, quote=True)}" '
        f'style="display:block;width:16px;height:16px;border:0;margin:7px auto;">'
    )
    return (
        f'<span style="display:inline-block;width:30px;height:30px;border-radius:9px;'
        f"background:#e3e5f6;background-color:#e3e5f6;{_ICON_SHEEN}"
        f'text-align:center;line-height:28px;vertical-align:middle;">{image}</span>'
    )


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
    """CSS shape, hidden unless the client keeps the style block. Gmail drops that block."""

    return (
        '<span class="gp-chev" aria-hidden="true" style="display:none;width:7px;height:7px;'
        "margin-left:8px;border-right:1.5px solid #6f7685;border-bottom:1.5px solid #6f7685;"
        'transform:rotate(45deg);vertical-align:middle;"></span>'
    )


def _summary_meta(count: str) -> str:
    label = (
        f'<span style="font-family:{_FONT};font-size:12px;line-height:1.2;color:{_INK3};'
        f'white-space:nowrap;vertical-align:middle;">{escape(count)}</span>'
        if count
        else ""
    )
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
    summary = f'<summary style="list-style:none;display:block;cursor:pointer;">{head}</summary>'
    story = f'<div style="padding:2px 0 14px;">{body}</div>'
    details = f'<details class="gp-fold" style="margin:0;">{summary}{story}</details>'
    return _pad_card(
        _table(
            _CARD,
            _tr(
                _CARD,
                _td(_CARD, details, style=f"padding:0 16px;font-family:{_FONT};color:{_INK};"),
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
        f"font-size:17px;line-height:1.34;font-weight:500;letter-spacing:-.02em;color:{_INK};",
    )
    parts = [title]
    if body:
        parts.append(_gap(6) + _p(emphasize(body), f"font-size:14.5px;line-height:1.6;color:{_INK2};"))
    source = _linked_source(story.source_label, story.source_url)
    if source:
        parts.append(
            _gap(7)
            + _p(
                source,
                f"font-family:{_MONO};font-size:11.5px;line-height:1.5;color:{_INK3};",
            )
        )
    return "".join(parts)


def _pulse_title(items: tuple[PulseItem, ...]) -> str:
    sources = {item.source.casefold() for item in items}
    reddit = any("reddit" in source for source in sources)
    hn = any("hacker" in source for source in sources)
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
    if not demo and brief.pulse:
        cards.append(_pulse_card(brief))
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
            f"font-size:17px;line-height:1.34;font-weight:500;letter-spacing:-.02em;color:{_INK};",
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


def _pulse_card(brief: Brief) -> tuple[str, str, str, str]:
    title = _pulse_title(brief.pulse)
    blocks = []
    for item in brief.pulse:
        source = "HN" if item.source.casefold() == "hacker news" else item.source
        bits: list[str] = []
        if source:
            bits.append(_linked_source(source, item.url))
        if item.points:
            unit = "point" if item.points == 1 else "points"
            bits.append(escape(f"{item.points} {unit}"))
        if item.comments:
            unit = "comment" if item.comments == 1 else "comments"
            bits.append(escape(f"{item.comments} {unit}"))
        heading = _p(
            _link(item.url, item.title, ink=False, size="15.5px", weight="500"),
            f"font-size:15.5px;line-height:1.4;font-weight:500;color:{_INK};",
        )
        blocks.append(
            _story_bits(heading, "", "", meta_html=" · ".join(bit for bit in bits if bit))
        )
    html = _fold_card(
        "pulse",
        title,
        _join_blocks(blocks),
        icon="chat",
        count=_count_label(len(brief.pulse), "story"),
    )
    return ("pulse", title, _TOPIC["pulse"][2], html)


def _story_bits(title_html: str, body: str, meta: str, meta_html: str = "") -> str:
    parts = [title_html]
    if body:
        parts.append(_gap(6) + _p(emphasize(body), f"font-size:14.5px;line-height:1.6;color:{_INK2};"))
    if meta_html:
        parts.append(
            _gap(7)
            + _p(
                meta_html,
                f"font-family:{_MONO};font-size:11.5px;line-height:1.5;color:{_INK3};",
            )
        )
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
        color = _DOWN
    elif text.startswith("+") and not text.startswith("+0.00"):
        color = _UP
    else:
        color = _INK3
    return (
        f' <span style="font-family:{_MONO};font-size:12px;font-weight:500;color:{color};'
        f'font-variant-numeric:tabular-nums;white-space:nowrap;">{escape(text)}</span>'
    )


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
        border = f"border-top:1px solid {_HAIR};" if index else ""
        rows.append(
            _tr(
                _CARD,
                _td(
                    _CARD,
                    f'<span style="font-family:{_FONT};font-size:15px;color:{_INK2};">{escape(label)}</span>{small}',
                    style=f"padding:12px 18px;{border}",
                )
                + _td(
                    _CARD,
                    escape(figure.value) + _change_html(figure.change),
                    align="right",
                    style=(
                        f"padding:12px 18px;text-align:right;font-family:{_MONO};font-size:14px;"
                        f"font-weight:500;color:{_INK};font-variant-numeric:tabular-nums;white-space:nowrap;{border}"
                    ),
                ),
            )
        )
    source = market_source_line(figures)
    bits = [part for part in (note.strip(), source) if part]
    note_html = ""
    if bits:
        note_html = (
            f'<div style="border-top:1px solid {_HAIR};padding:10px 18px 0;font-family:{_MONO};'
            f'font-size:11.5px;line-height:1.5;color:{_INK3};">{escape(" ".join(bits))}</div>'
        )
    head = (
        '<div style="padding:16px 18px 12px;">'
        + _table(
            _CARD,
            _tr(
                _CARD,
                _td(_CARD, _icon("numbers"), width="30", valign="middle", style="width:30px;vertical-align:middle;padding:0 8px 0 0;")
                + _td(
                    _CARD,
                    f'<span id="numbers" style="font-family:{_FONT};font-size:20px;line-height:1.2;font-weight:500;'
                    f"letter-spacing:-.02em;color:{_INK};white-space:nowrap;\">Numbers</span>",
                    valign="middle",
                    style="vertical-align:middle;padding:0;white-space:nowrap;",
                )
                + _td(_CARD, _chip("Figures", "#ddeaf0"), align="right", valign="middle", style="vertical-align:middle;text-align:right;padding:0 0 0 8px;"),
            ),
        )
        + "</div>"
    )
    body = head + _table(_CARD, "".join(rows)) + note_html + _gap(14)
    return _pad_card(
        _table(
            _CARD,
            _tr(_CARD, _td(_CARD, body, style="padding:0;")),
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
                    f"font-size:18px;line-height:1.32;font-weight:500;letter-spacing:-.02em;color:{_INK};",
                )
                + (_gap(6) + _p(emphasize(copy.summary), f"font-size:14.5px;line-height:1.6;color:{_INK2};") if copy.summary else "")
                + (
                    _gap(7)
                    + _p(
                        source,
                        f"font-family:{_MONO};font-size:11.5px;line-height:1.5;color:{_INK3};",
                    )
                    if source
                    else ""
                )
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


def _footer(brief: Brief, wave_src: str) -> str:
    row = _table(
        _CANVAS,
        _tr(
            _CANVAS,
            _td(
                _CANVAS,
                _mascot_img(wave_src, "the gist mascot waving", 32),
                width="42",
                valign="middle",
                style="width:42px;vertical-align:middle;padding:0;",
            )
            + _td(
                _CANVAS,
                _p(
                    "That's it for today.",
                    f"font-size:18px;font-weight:500;letter-spacing:-.02em;color:{_INK};",
                )
                + _p(
                    escape(f"{_WORDMARK} · {_date_label(brief.edition_date)}"),
                    f"font-family:{_MONO};font-size:11.5px;color:{_INK3};",
                ),
                valign="middle",
                style="vertical-align:middle;padding:0;",
            ),
        ),
    )
    block = _gap(40) + _rule() + _gap(22) + row + _gap(48)
    column = _table(
        _CANVAS,
        _tr(_CANVAS, _td(_CANVAS, block, align="left", style=f"font-family:{_FONT};color:{_INK};padding:0;")),
        width="100%",
        extra="max-width:560px;",
    )
    return _tr(
        _CANVAS,
        _td(_CANVAS, column, align="center", style="padding:0 20px;"),
        css="gp-page",
    )


def render_email(
    brief: Brief,
    *,
    subtitle: str = DEFAULT_SUBTITLE,
    blink_src: str = BLINK_SRC,
    wave_src: str = WAVE_SRC,
) -> str:
    """Single-column Direction B brief. Inline colors carry the light design."""

    demo = brief.public_demo
    figures = _EXAMPLE_FIGURES if demo else brief.figures
    figure_note = "Example figures, not a live price." if demo else ""
    takeaways = _takeaways(brief)
    numbers = _numbers(figures, figure_note)
    topics = _topic_cards(brief, demo=demo)
    chips: list[tuple[str, str]] = []
    if takeaways:
        chips.append(("30 seconds", "#7c93c3"))
    chips.append(("Big story", "#7c93c3"))
    if numbers:
        chips.append(("Numbers", "#5b9ea5"))
    for _anchor, title, accent, _html in topics:
        chips.append((title, accent))
    blocks = [
        _masthead(brief, subtitle, blink_src),
        _band(chips),
        _spacer(18),
    ]
    ordered = []
    if takeaways:
        ordered.append(_thirty(takeaways))
    ordered.append(_big(brief))
    if numbers:
        ordered.append(numbers)
    for _anchor, _title, _accent, html in topics:
        ordered.append(html)
    for index, block in enumerate(ordered):
        if index:
            blocks.append(_spacer(18))
        blocks.append(block)
    blocks.append(_footer(brief, wave_src))
    preheader = escape(takeaways[0][0]) if takeaways else escape(brief.lead_story.title)
    page = _table(_CANVAS, "".join(blocks), css="gp-page", width="100%")
    return (
        "<!doctype html>\n"
        f'<html lang="en" style="color-scheme:light only;background:{_CANVAS};">\n'
        "<head>\n"
        '  <meta charset="utf-8">\n'
        '  <meta name="viewport" content="width=device-width, initial-scale=1">\n'
        '  <meta http-equiv="X-UA-Compatible" content="IE=edge">\n'
        '  <meta name="color-scheme" content="light only">\n'
        '  <meta name="supported-color-schemes" content="light">\n'
        f"  <title>{escape(_WORDMARK)}</title>\n"
        f"  <style type=\"text/css\">{_HEAD_CSS}</style>\n"
        "</head>\n"
        f'<body bgcolor="{_CANVAS}" class="body" style="margin:0;padding:0;background:{_CANVAS};'
        f'background-color:{_CANVAS};color:{_INK};">\n'
        f'<div style="display:none;max-height:0;overflow:hidden;mso-hide:all;">'
        f"{brief.read_time_minutes} min read · {preheader}</div>\n"
        f"{page}\n"
        "</body>\n</html>\n"
    )
