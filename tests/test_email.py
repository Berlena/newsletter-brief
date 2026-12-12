"""Email fallback and a long section list, for the page and the message."""

from __future__ import annotations

import re
import unittest
from datetime import date
from html import escape

from newsletter_brief.email_html import render_email
from newsletter_brief.models import Brief, Figure, Section, Story
from newsletter_brief.presentation import DARK, LIGHT, NUMBER_BG, NUMBER_FG, PILL_COLORS
from newsletter_brief.renderer import render_html

NAMES = (
    "AI",
    "Tech & SaaS",
    "Fintech",
    "VC & Funds",
    "Markets & Big Tech",
    "Politics",
    "Weekend",
    "Read Longer",
)


def _story(title: str) -> Story:
    return Story(
        title=title,
        summary="A placeholder sentence about the section.",
        why_it_matters="It belongs in the brief.",
        key_fact="One placeholder",
        source_label="Example Notes",
        source_url="https://example-notes.example/story",
    )


def _brief() -> Brief:
    lead = _story("A lead sentence for the long list")
    return Brief(
        synthetic=False,
        title="Your Morning Brief",
        edition="Wednesday",
        edition_date=date(2026, 11, 18),
        read_time_minutes=4,
        opening_note="One quiet line.",
        why_this_matters="The section list is the thing under test.",
        top_lines=("First fact", "Second fact", "Third fact"),
        lead_story=lead,
        sections=tuple(Section(name=name, stories=(_story(name),)) for name in NAMES),
        public_demo=False,
        figures=(
            Figure(
                figure_id="eur-usd",
                label="EUR to USD",
                value="1.1000",
                source_name="ECB reference rate",
                source_url="https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html",
                as_of="2026-11-17",
                available=True,
            ),
            Figure(
                figure_id="btc-usd",
                label="Bitcoin",
                value="unavailable",
                source_name="CoinGecko",
                source_url="https://www.coingecko.com/en/coins/bitcoin",
                as_of="",
                available=False,
            ),
        ),
    )


def _gmail(html: str) -> str:
    """Drop the style block and unwrap details, the way Gmail strips them."""

    html = re.sub(r"<style\b[^>]*>.*?</style>", "", html, flags=re.IGNORECASE | re.DOTALL)
    html = re.sub(r"</?details\b[^>]*>", "", html, flags=re.IGNORECASE)
    html = re.sub(r"</?summary\b[^>]*>", "", html, flags=re.IGNORECASE)
    return html


class MarketsFallbackTests(unittest.TestCase):
    def test_email_keeps_a_compact_line_when_details_are_stripped(self) -> None:
        html = render_email(_brief())
        self.assertIn("<details", html)
        self.assertIn("<summary", html)
        self.assertIn('class="markets-compact wine"', html)
        self.assertIn('class="sum-label wine"', html)
        self.assertIn('class="markets-full"', html)
        self.assertIn("details.markets-details > summary .sum-label", html)
        self.assertIn("details.markets-details[open] .markets-full", html)
        self.assertIn("details.markets-details + .markets-compact", html)
        self.assertRegex(html, r'class="sum-label wine"[^>]*style="[^"]*display:none')
        self.assertRegex(html, r'class="markets-full"[^>]*style="[^"]*display:none')
        compact = html.split('class="markets-compact wine"', 1)[1]
        self.assertIn("EUR/USD 1.1000", compact)
        self.assertIn("Bitcoin unavailable", compact)
        self.assertNotIn("display:none", compact.split(">", 1)[0])

        stripped = _gmail(html)
        self.assertNotIn("<details", stripped.casefold())
        self.assertNotIn("<summary", stripped.casefold())
        self.assertIn("EUR/USD 1.1000", stripped)
        self.assertIn("Bitcoin unavailable", stripped)
        self.assertRegex(stripped, r'class="markets-full"[^>]*style="[^"]*display:none')
        self.assertRegex(stripped, r'class="sum-label wine"[^>]*style="[^"]*display:none')
        self.assertNotIn("Show the figures", stripped)

    def test_page_shows_markets_without_a_toggle(self) -> None:
        html = render_html(_brief())
        self.assertIn('id="figures"', html)
        self.assertIn("EUR / USD", html)
        self.assertIn("1.1000", html)
        self.assertNotIn(">Show<", html)
        self.assertNotIn(">Hide<", html)
        self.assertNotIn("Not written by the summary.", html)
        self.assertNotIn("Fetched on their own.", html)
        self.assertIn("ECB reference rate · 2026-11-17", html)
        self.assertIn("CoinGecko · not fetched", html)
        self.assertIn(">Radar<", html)
        email = render_email(_brief())
        self.assertNotIn("Not written by the summary.", email)
        self.assertNotIn("Fetched on their own.", email)
        self.assertIn("ECB reference rate", email)
        self.assertIn("2026-11-17", email)
        self.assertIn("CoinGecko", email)
        self.assertIn("not fetched", email)


class ManySectionTests(unittest.TestCase):
    def test_sections_keep_config_order_and_cycle_pill_colors(self) -> None:
        page = render_html(_brief())
        email = render_email(_brief())
        for html in (page, email):
            markers = [f">{escape(name)}<" for name in NAMES]
            positions = [html.index(marker) for marker in markers]
            self.assertEqual(sorted(positions), positions)
        backgrounds = []
        for name in NAMES:
            label = escape(name)
            match = re.search(
                rf"background:(#[0-9a-fA-F]{{6}});color:#[0-9a-fA-F]{{6}}[^>]*>{re.escape(label)}<",
                email,
            )
            self.assertIsNotNone(match, name)
            assert match is not None
            backgrounds.append(match.group(1).lower())
        self.assertEqual(PILL_COLORS[0][0], backgrounds[0])
        self.assertEqual(PILL_COLORS[1][0], backgrounds[1])
        self.assertEqual(PILL_COLORS[0][0], backgrounds[2])
        self.assertEqual(PILL_COLORS[1][0], backgrounds[7])
        self.assertIn("--ai:", page)
        self.assertIn("--fin:", page)
        self.assertIn("--mkt:", page)
        self.assertIn("Lena Air", page)
        self.assertIn("Lena Air", email)
        self.assertNotIn("Inter", page)
        self.assertNotIn("Inter", email)
        self.assertIn("#232730", page)
        self.assertIn("#7c93c3", page)
        self.assertIn(LIGHT["ink"], email)
        self.assertIn(NUMBER_BG, email)
        self.assertIn("#dce5ee", email)
        self.assertNotIn("#4a1028", page)
        self.assertNotIn("#d0e79b", page)

    def test_dark_mode_paints_the_circle_and_lifts_faint_text(self) -> None:
        html = render_email(_brief())
        self.assertNotRegex(html, r'<td[^>]*class="num"')
        self.assertIn('<div class="num"', html)
        self.assertIn('class="sum-label wine"', html)
        self.assertIn('class="markets-compact wine"', html)
        self.assertNotIn("Why it matters.", html)
        self.assertNotIn("Key fact.", html)
        self.assertIn("It belongs in the brief.", html)
        dark = html.split("prefers-color-scheme: dark", 1)[1]
        for color in (DARK["paper"], DARK["ink"], DARK["muted"], DARK["clay"], NUMBER_BG, NUMBER_FG):
            self.assertIn(color, dark)
        self.assertIn(".label", dark)
        self.assertIn("a.link", dark)
        self.assertIn("span.wine", dark)


if __name__ == "__main__":
    unittest.main()
