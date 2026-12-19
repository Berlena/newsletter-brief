from __future__ import annotations

import re
import unittest
from dataclasses import replace
from pathlib import Path

from newsletter_brief.presentation import (
    DARK,
    FACTS_PILL,
    LIGHT,
    NUMBER_BG,
    NUMBER_FG,
    PILL_COLORS,
    STORY_PILL,
)
from newsletter_brief.renderer import _CSS, render_html
from newsletter_brief.schema import load_brief

ROOT = Path(__file__).resolve().parents[1]


def css_color(variable: str) -> str:
    match = re.search(rf"--{re.escape(variable)}:\s*(#[0-9a-fA-F]{{6}});", _CSS)
    if match is None:
        raise AssertionError(f"CSS color variable --{variable} was not found")
    return match.group(1)


def relative_luminance(color: str) -> float:
    channels = [int(color[index : index + 2], 16) / 255 for index in (1, 3, 5)]
    linear = [
        channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4
        for channel in channels
    ]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast_ratio(first: str, second: str) -> float:
    lighter, darker = sorted(
        (relative_luminance(first), relative_luminance(second)),
        reverse=True,
    )
    return (lighter + 0.05) / (darker + 0.05)


class RendererTests(unittest.TestCase):
    def setUp(self) -> None:
        self.brief = load_brief(ROOT / "demo" / "prepared_response.json")

    def test_render_is_deterministic(self) -> None:
        self.assertEqual(render_html(self.brief), render_html(self.brief))

    def test_text_and_attributes_are_escaped(self) -> None:
        hostile_lead = replace(
            self.brief.lead_story,
            title='<script>alert("title")</script>',
            source_label='Source "quoted" <unsafe>',
        )
        hostile = replace(
            self.brief,
            opening_note="<img src=x onerror=alert(1)>",
            lead_story=hostile_lead,
        )
        rendered = render_html(hostile)
        self.assertNotIn("<script>alert", rendered)
        self.assertNotIn("<img src=x", rendered)
        self.assertIn("&lt;script&gt;", rendered)
        self.assertIn("&lt;unsafe&gt;", rendered)

    def test_output_has_responsive_and_accessible_landmarks(self) -> None:
        rendered = render_html(self.brief)
        self.assertIn("@media (max-width: 560px)", rendered)
        self.assertIn('class="skip-link"', rendered)
        self.assertIn("<nav", rendered)
        self.assertIn("<footer>", rendered)
        self.assertIn("Synthetic demo", rendered)
        self.assertIn("the newsletter of the too many newsletters", rendered)
        self.assertIn('class="tagline"', rendered)
        self.assertNotIn("Only what matters", rendered)
        self.assertNotIn("Nothing you have to skim past", rendered)
        self.assertNotIn("Source check", rendered)
        self.assertNotIn('aria-label="Demo architecture"', rendered)

    def test_editorial_palette_meets_wcag_aa(self) -> None:
        paper = css_color("bg")
        self.assertGreaterEqual(contrast_ratio(paper, css_color("ink")), 4.5)
        self.assertGreaterEqual(contrast_ratio(paper, css_color("ink2")), 4.5)
        self.assertGreaterEqual(contrast_ratio(DARK["paper"], DARK["ink"]), 4.5)
        self.assertGreaterEqual(contrast_ratio(DARK["paper"], DARK["muted"]), 4.5)
        self.assertGreaterEqual(contrast_ratio(DARK["paper"], DARK["clay"]), 4.5)
        self.assertGreaterEqual(contrast_ratio(NUMBER_BG, NUMBER_FG), 4.5)
        self.assertGreaterEqual(contrast_ratio(LIGHT["paper"], LIGHT["clay"]), 4.5)
        self.assertGreaterEqual(contrast_ratio(FACTS_PILL[0], FACTS_PILL[1]), 4.5)
        self.assertGreaterEqual(contrast_ratio(STORY_PILL[0], STORY_PILL[1]), 4.5)
        for background, foreground in PILL_COLORS:
            self.assertGreaterEqual(contrast_ratio(background, foreground), 4.5)
        self.assertIn("Lena Air", _CSS)
        self.assertIn("LenaAirStudy-Regular.ttf", _CSS)
        self.assertIn("LenaAirStudy-Medium.ttf", _CSS)
        self.assertIn("LenaAirStudy-Semibold.ttf", _CSS)
        self.assertNotIn("Inter", _CSS)
        self.assertIn("prefers-color-scheme: dark", _CSS)
        self.assertIn("prefers-reduced-motion", _CSS)
        self.assertEqual(_CSS.count("font-weight: 600"), 1)
        self.assertEqual(_CSS.count("font-weight: 700"), 0)

    def test_output_matches_the_v5_layout(self) -> None:
        rendered = render_html(self.brief)
        self.assertIn("<h2>30 seconds</h2>", rendered)
        self.assertIn(">30 seconds</a>", rendered)
        self.assertNotIn("things to know", rendered)
        self.assertNotIn(">Top 5</a>", rendered)
        self.assertIn("Big Story", rendered)
        self.assertIn(">Radar<", rendered)
        self.assertIn("Expand all", rendered)
        self.assertIn("gm-glance", rendered)
        self.assertIn("gm-blink", rendered)
        self.assertIn("nav-mascot", rendered)
        self.assertIn("curated for friends", rendered)
        self.assertNotIn("curated for Lena", rendered)
        self.assertIn('id="navread"', rendered)
        self.assertIn('id="figures"', rendered)
        self.assertNotIn("Why it matters.", rendered)
        self.assertNotIn("Key fact.", rendered)
        self.assertNotIn(">Markets</a>", rendered)
        self.assertNotIn(">Models</a>", rendered)
        self.assertNotIn(">Pulse</a>", rendered)
        self.assertNotIn(">Berlin</a>", rendered)
        self.assertNotIn("openrouter", rendered.casefold())
        self.assertIn("class=\"story\"", rendered)
        hostile = replace(
            self.brief.lead_story,
            title="The US GDP print was 25",
            summary="Why it matters. The US number was 25.",
            why_it_matters="Key fact. Already said.",
            key_fact="Key fact. 25",
        )
        page = render_html(replace(self.brief, lead_story=hostile))
        self.assertNotIn("<b>US</b>", page)
        self.assertNotIn("<b>25</b>", page)
        self.assertNotIn("Why it matters.", page)
        self.assertNotIn("Key fact.", page)

    def test_footer_omits_the_source_check(self) -> None:
        rendered = render_html(self.brief)
        self.assertNotIn("Source check", rendered)
        self.assertNotIn("each one matched to an item in the inputs", rendered)
        self.assertNotIn("stops the build", rendered)
        self.assertNotIn("class=\"source-check\"", rendered)

    def test_subtitle_is_configurable_and_an_empty_one_is_omitted(self) -> None:
        from newsletter_brief.email_html import render_email

        custom = "a line for the fixture"
        page = render_html(self.brief, subtitle=custom)
        email = render_email(self.brief, subtitle=custom)
        self.assertIn(f'class="tagline">{custom}</p>', page)
        self.assertIn('class="tagline muted"', email)
        self.assertIn(custom, email)
        self.assertNotIn("the newsletter of the too many newsletters", page)
        self.assertNotIn("Only what matters", page)
        self.assertNotIn("Only what matters", email)
        blank_page = render_html(self.brief, subtitle="")
        blank_email = render_email(self.brief, subtitle="   ")
        self.assertNotIn('class="tagline"', blank_page)
        self.assertNotIn("class=\"tagline", blank_email)
        self.assertNotIn(custom, blank_page)
        self.assertNotIn("the newsletter of the too many newsletters", blank_email)


if __name__ == "__main__":
    unittest.main()
