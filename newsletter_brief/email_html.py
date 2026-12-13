"""Email-safe brief. One column, inline CSS, forced light mode.

Apple Mail on iOS will invert a message that opts into dark mode. This
template asks for light only, paints the canvas and the card with bgcolor,
and does not ship a dark-scheme override. Markets is a single-column table.
"""

from __future__ import annotations

from html import escape
from urllib.parse import urlsplit

from newsletter_brief.model_mania import ARTIFICIAL_ANALYSIS_URL, LMARENA_URL
from newsletter_brief.models import Brief, Figure, ModelRelease, Story
from newsletter_brief.presentation import (
    DEFAULT_SUBTITLE,
    card_copy,
    dedupe_sentences,
    emphasize,
    market_source_line,
    section_anchor,
    short_figure_label,
)
from newsletter_brief.renderer import _EXAMPLE_FIGURES
from newsletter_brief.synthesis import show_through_line

_SERIF = "Georgia, 'Times New Roman', Times, serif"
_SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"

_CANVAS = "#F8F9FA"
_CARD = "#FFFFFF"
_CARD_SOFT = "#F9FAFB"
_INK = "#111827"
_MUTED = "#4B5563"
_LINE = "#E5E7EB"
_NAVY = "#25324B"
_SLATE = "#34466C"
_TINT = "#F4F6F8"
_SAGE_BG = "#E7F2E4"
_SAGE_INK = "#3F6B4A"
_TAG_BG = "#F3F4F6"
_TAG_INK = "#6B7280"

_HEAD_CSS = f"""
:root {{ color-scheme: light only; supported-color-schemes: light; }}
body, table, td, a, p, li, h1, h2, h3 {{ -webkit-text-size-adjust: 100%; -ms-text-size-adjust: 100%; }}
table, td {{ mso-table-lspace: 0pt; mso-table-rspace: 0pt; }}
body {{ margin: 0; padding: 0; background: {_CANVAS}; color: {_INK}; }}
a {{ color: {_SLATE}; }}
@media only screen and (max-width: 620px) {{
  .wrapper {{ width: 100% !important; }}
  .pad {{ padding-left: 20px !important; padding-right: 20px !important; }}
}}
"""


def _date_label(brief: Brief) -> str:
    day = brief.edition_date
    return f"{day:%A} {day.day} {day:%B %Y}"


def _gap(height: int) -> str:
    return (
        f'<div style="height:{height}px;line-height:{height}px;font-size:1px;">&nbsp;</div>'
    )


def _kicker(anchor: str, label: str) -> str:
    return (
        f'<p id="{escape(anchor, quote=True)}" style="margin:0 0 16px 0;padding:0 0 8px 0;'
        f"font-family:{_SANS};font-size:12px;line-height:1.3;font-weight:600;"
        f"letter-spacing:0.14em;text-transform:uppercase;color:{_NAVY};"
        f'border-bottom:2px solid {_SLATE};">{escape(label)}</p>'
    )


def _muted_kicker(anchor: str, label: str) -> str:
    return (
        f'<p id="{escape(anchor, quote=True)}" style="margin:0 0 14px 0;'
        f"font-family:{_SANS};font-size:11px;line-height:1.3;font-weight:600;"
        f"letter-spacing:0.14em;text-transform:uppercase;color:{_MUTED};\">"
        f"{escape(label)}</p>"
    )


def _quiet_link(url: str, label: str) -> str:
    if not url:
        return ""
    shown = label or urlsplit(url).hostname or "Source"
    return (
        f'<a href="{escape(url, quote=True)}" style="color:{_SLATE};text-decoration:none;">'
        f"{escape(shown)}</a>"
    )


def _summary_line(text: str) -> str:
    if not text:
        return ""
    return (
        f'<p style="margin:0;font-family:{_SANS};font-size:16px;line-height:1.55;color:{_INK};">'
        f"{emphasize(text, email=True)}</p>"
    )


def _plain_line(text: str) -> str:
    if not text:
        return ""
    return (
        f'<p style="margin:10px 0 0 0;font-family:{_SANS};font-size:16px;line-height:1.55;color:{_INK};">'
        f"{emphasize(text, email=True)}</p>"
    )


def _why_box(text: str) -> str:
    if not text:
        return ""
    return (
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" '
        f'style="margin:14px 0 0 0;"><tr><td bgcolor="{_TINT}" '
        f'style="padding:12px 14px;background:{_TINT};border:1px solid {_LINE};border-radius:8px;'
        f"font-family:{_SANS};font-size:15px;line-height:1.5;color:{_NAVY};\">"
        f'<span style="font-weight:600;color:{_SLATE};">Why· </span>'
        f"{emphasize(text, email=True)}</td></tr></table>"
    )


def _pull_quote(text: str, source: str) -> str:
    if not text:
        return ""
    link = ""
    if source:
        host = urlsplit(source).hostname or "source"
        link = " " + _quiet_link(source, host)
    return (
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" '
        'style="margin:12px 0 0 0;"><tr><td style="border-left:2px solid '
        f'{_SLATE};padding:2px 0 2px 12px;font-family:{_SERIF};font-size:16px;'
        f'line-height:1.5;color:{_MUTED};">{emphasize(text, email=True)}{link}</td></tr></table>'
    )


def _story(story: Story, *, rule: bool) -> str:
    copy = card_copy(story)
    rule_html = ""
    if rule:
        rule_html = (
            f'<div style="height:1px;line-height:1px;font-size:1px;background:{_LINE};'
            'margin:0 0 18px 0;">&nbsp;</div>'
        )
    source = ""
    if story.source_url:
        source = (
            f'<p style="margin:12px 0 0 0;font-family:{_SANS};font-size:13px;line-height:1.4;">'
            f"{_quiet_link(story.source_url, story.source_label or 'Source')}</p>"
        )
    return (
        f"{rule_html}"
        f'<h3 style="margin:0 0 8px 0;font-family:{_SERIF};font-size:22px;line-height:1.25;'
        f'font-weight:700;color:{_INK};">{emphasize(story.title, email=True)}</h3>'
        f"{_summary_line(copy.summary)}"
        f"{_why_box(copy.why_it_matters)}"
        f"{_pull_quote(copy.context, story.context_source)}"
        f"{_plain_line(copy.key_fact)}"
        f"{_plain_line(copy.reactions)}"
        f"{source}"
    )


def _start_here(lines: tuple[str, ...]) -> str:
    if not lines:
        return ""
    rows = []
    for index, line in enumerate(lines, start=1):
        rows.append(
            "<tr>"
            f'<td valign="top" width="28" style="width:28px;padding:0 8px 12px 0;'
            f"font-family:{_SANS};font-size:16px;line-height:1.5;font-weight:600;color:{_SLATE};\">"
            f"{index}.</td>"
            f'<td valign="top" style="padding:0 0 12px 0;font-family:{_SANS};font-size:16px;'
            f'line-height:1.5;color:{_INK};">{emphasize(line, email=True)}</td>'
            "</tr>"
        )
    return (
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" '
        f'bgcolor="{_CARD_SOFT}" style="background:{_CARD_SOFT};border:1px solid {_LINE};'
        f'border-radius:12px;"><tr><td bgcolor="{_CARD_SOFT}" '
        f'style="padding:18px 18px 6px 18px;background:{_CARD_SOFT};border-radius:12px;">'
        f"{_muted_kicker('facts', 'Start here')}"
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">'
        f"{''.join(rows)}</table></td></tr></table>"
    )


def _markets(figures: tuple[Figure, ...], note: str) -> str:
    if not figures:
        return ""
    rows = []
    for figure in figures:
        rows.append(
            "<tr>"
            f'<td align="left" valign="middle" style="padding:12px 16px 12px 0;'
            f"border-bottom:1px solid {_LINE};font-family:{_SANS};font-size:15px;"
            f'line-height:1.4;color:{_MUTED};">{escape(short_figure_label(figure))}</td>'
            f'<td align="right" valign="middle" style="padding:12px 0;border-bottom:1px solid {_LINE};'
            f"font-family:{_SANS};font-size:16px;line-height:1.4;font-weight:700;color:{_INK};"
            f'font-variant-numeric:tabular-nums;">{escape(figure.value)}</td>'
            "</tr>"
        )
    source = market_source_line(figures)
    bits = [part for part in (note.strip(), source) if part]
    note_html = ""
    if bits:
        note_html = (
            f'<p style="margin:10px 0 0 0;font-family:{_SANS};font-size:12px;line-height:1.45;'
            f'color:{_MUTED};">{escape(" ".join(bits))}</p>'
        )
    return (
        f"{_gap(32)}"
        f"{_kicker('figures', 'Markets')}"
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">'
        f"{''.join(rows)}</table>"
        f"{note_html}"
    )


def _weight_tag(open_weights: bool) -> str:
    if open_weights:
        background, foreground, label = _SAGE_BG, _SAGE_INK, "OPEN-WEIGHT"
    else:
        background, foreground, label = _TAG_BG, _TAG_INK, "PROPRIETARY"
    return (
        f'<span style="display:inline-block;margin-left:8px;padding:2px 6px;background:{background};'
        f"color:{foreground};font-family:{_SANS};font-size:10px;font-weight:600;"
        f'letter-spacing:0.06em;line-height:1.4;border-radius:4px;vertical-align:middle;">'
        f"{label}</span>"
    )


def _model_meta(release: ModelRelease) -> str:
    parts: list[str] = []
    if release.maker:
        parts.append(release.maker)
    if release.context_length:
        parts.append(f"{release.context_length:,} tokens")
    if release.input_per_million:
        parts.append(f"{release.input_per_million} in")
    if release.output_per_million:
        parts.append(f"{release.output_per_million} out")
    return " · ".join(parts)


def _models(releases: tuple[ModelRelease, ...]) -> str:
    if not releases:
        return ""
    rows = []
    for release in releases:
        note = dedupe_sentences(release.note) if release.note_source else ""
        blurb = dedupe_sentences(release.blurb)
        take = note or blurb
        take_html = ""
        if take:
            take_html = (
                f'<p style="margin:6px 0 0 0;font-family:{_SANS};font-size:14px;line-height:1.5;color:{_INK};">'
                f"{emphasize(take, email=True)}</p>"
            )
        meta = _model_meta(release)
        meta_html = ""
        if meta:
            meta_html = (
                f'<p style="margin:4px 0 0 0;font-family:{_SANS};font-size:13px;line-height:1.45;color:{_MUTED};">'
                f"{escape(meta)}</p>"
            )
        rows.append(
            f'<tr><td style="padding:14px 0;border-bottom:1px solid {_LINE};font-family:{_SANS};">'
            f'<p style="margin:0;font-size:16px;line-height:1.35;font-weight:700;color:{_INK};">'
            f"{escape(release.name)}{_weight_tag(release.open_weights)}</p>"
            f"{meta_html}{take_html}</td></tr>"
        )
    boards = (
        f'<p style="margin:12px 0 0 0;font-family:{_SANS};font-size:13px;line-height:1.5;color:{_MUTED};">'
        "Compare them on "
        f"{_quiet_link(LMARENA_URL, 'LMArena')}"
        " and "
        f"{_quiet_link(ARTIFICIAL_ANALYSIS_URL, 'Artificial Analysis')}"
        ".</p>"
    )
    return (
        f"{_gap(32)}"
        f"{_kicker('models', 'Model Mania')}"
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">'
        f"{''.join(rows)}</table>"
        f"{boards}"
    )


def _email_extras(brief: Brief) -> str:
    """Pulse threads and Luma tickets. Macro calendar dates are not listed here."""

    parts: list[str] = []
    if brief.pulse:
        rows = []
        for item in brief.pulse:
            rows.append(
                f'<tr><td style="padding:12px 0;border-bottom:1px solid {_LINE};font-family:{_SANS};">'
                f"{_quiet_link(item.url, item.title)}"
                f'<div style="margin-top:4px;font-size:12px;line-height:1.4;color:{_MUTED};">'
                f"{escape(item.source)}</div></td></tr>"
            )
        parts.append(
            f"{_gap(32)}{_kicker('pulse', 'HN & Reddit pulse')}"
            '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">'
            f"{''.join(rows)}</table>"
        )
    if brief.luma_events:
        rows = []
        for event in brief.luma_events:
            rows.append(
                f'<tr><td style="padding:12px 0;border-bottom:1px solid {_LINE};font-family:{_SANS};'
                f'font-size:15px;line-height:1.45;color:{_INK};">'
                f'<span style="font-weight:600;color:{_NAVY};">{event.day} {escape(event.month)}</span>'
                f" · {_quiet_link(event.url, event.title)}"
                f'<div style="margin-top:4px;font-size:13px;color:{_MUTED};">'
                f"{escape(event.when)} · {escape(event.category)}</div></td></tr>"
            )
        parts.append(
            f"{_gap(32)}{_kicker('berlin', 'Luma · Berlin')}"
            '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">'
            f"{''.join(rows)}</table>"
        )
    return "".join(parts)


def _subtitle(subtitle: str) -> str:
    text = " ".join(subtitle.split())
    if not text:
        return ""
    return (
        f'<p class="tagline muted" style="margin:0 0 8px 0;font-family:{_SANS};font-size:15px;'
        f'line-height:1.4;color:{_MUTED};">{escape(text)}</p>\n'
    )


def _through_line(brief: Brief) -> str:
    if not show_through_line(brief):
        return ""
    return (
        f'<p style="margin:18px 0 0 0;font-family:{_SANS};font-size:15px;line-height:1.5;color:{_MUTED};">'
        f'<span style="display:block;margin:0 0 4px 0;font-size:11px;font-weight:600;'
        f"letter-spacing:0.14em;text-transform:uppercase;color:{_SLATE};\">"
        f"Today's through-line</span>"
        f"{emphasize(brief.opening_note, email=True)}</p>"
    )


def render_email(brief: Brief, *, subtitle: str = DEFAULT_SUBTITLE) -> str:
    """Single-column light brief. Inline styles and bgcolor carry the design."""

    demo = brief.public_demo
    figures = _EXAMPLE_FIGURES if demo else brief.figures
    figure_note = "Example figures, not a live price." if demo else ""
    used = {"facts", "story", "models", "figures", "events"}
    anchors = [
        section_anchor(section.name, index, used)
        for index, section in enumerate(brief.sections, start=1)
    ]
    sections = []
    for section, anchor in zip(brief.sections, anchors, strict=True):
        cards = []
        for card_index, story in enumerate(section.stories):
            cards.append(f'<div style="padding:0 0 18px 0;">{_story(story, rule=card_index > 0)}</div>')
        sections.append(f"{_gap(32)}{_kicker(anchor, section.name)}{''.join(cards)}")
    lead = brief.lead_story
    why = ""
    if brief.why_this_matters:
        why = (
            f"{_gap(14)}"
            f'<p style="margin:0;font-family:{_SANS};font-size:16px;line-height:1.55;color:{_INK};">'
            f"{emphasize(brief.why_this_matters, email=True)}</p>"
        )
    extras = _email_extras(brief) if not demo else ""
    preheader = escape(brief.top_lines[0]) if brief.top_lines else escape(brief.title)
    demo_line = ""
    if demo:
        demo_line = (
            f'<p style="margin:0 0 18px 0;font-family:{_SANS};font-size:12px;line-height:1.5;'
            f'color:{_MUTED};">Public demo · Synthetic inputs. '
            "Names and figures here are examples.</p>"
        )
    minutes = brief.read_time_minutes
    return (
        "<!doctype html>\n"
        f'<html lang="en" style="color-scheme: light only;">\n'
        "<head>\n"
        '  <meta charset="utf-8">\n'
        '  <meta name="viewport" content="width=device-width, initial-scale=1">\n'
        '  <meta http-equiv="X-UA-Compatible" content="IE=edge">\n'
        '  <meta name="color-scheme" content="light only">\n'
        '  <meta name="supported-color-schemes" content="light">\n'
        f"  <title>{escape(brief.title)}</title>\n"
        f'  <style type="text/css">{_HEAD_CSS}</style>\n'
        "</head>\n"
        f'<body bgcolor="{_CANVAS}" style="margin:0;padding:0;background:{_CANVAS};color:{_INK};">\n'
        '<div style="display:none;max-height:0;overflow:hidden;mso-hide:all;">'
        f"{minutes} min · {preheader}</div>\n"
        f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" '
        f'bgcolor="{_CANVAS}" style="background:{_CANVAS};">\n'
        f'<tr><td align="center" bgcolor="{_CANVAS}" style="padding:24px 16px 40px 16px;background:{_CANVAS};">\n'
        f'<table role="presentation" class="wrapper" width="600" cellpadding="0" cellspacing="0" border="0" '
        f'bgcolor="{_CARD}" style="width:600px;max-width:600px;background:{_CARD};border:1px solid {_LINE};">\n'
        f'<tr><td class="pad" bgcolor="{_CARD}" style="padding:28px 28px 36px 28px;background:{_CARD};'
        f'font-family:{_SANS};color:{_INK};">\n'
        f"{demo_line}"
        f'<h1 style="margin:0 0 8px 0;font-family:{_SERIF};font-size:32px;line-height:1.15;'
        f'font-weight:700;color:{_INK};">{escape(brief.title)}</h1>\n'
        f"{_subtitle(subtitle)}"
        f'<p style="margin:0 0 28px 0;font-family:{_SANS};font-size:14px;line-height:1.4;color:{_MUTED};">'
        f"{escape(_date_label(brief))} · {minutes} min read</p>\n"
        f"{_start_here(brief.top_lines)}\n"
        f"{_gap(32)}"
        f"{_kicker('story', 'The big story')}"
        f"{_story(lead, rule=False)}\n"
        f"{_through_line(brief)}\n"
        f"{why}\n"
        f"{''.join(sections)}\n"
        f"{_models(brief.model_releases)}\n"
        f"{_markets(figures, figure_note)}\n"
        f"{extras}\n"
        f"{_gap(32)}"
        f'<p style="margin:0;font-family:{_SERIF};font-size:22px;line-height:1.3;font-weight:700;color:{_NAVY};">'
        "That's it for today.</p>\n"
        "</td></tr></table>\n"
        "</td></tr></table>\n"
        "</body>\n</html>\n"
    )
