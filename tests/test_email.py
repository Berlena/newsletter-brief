"""Email fallback and a long section list, for the page and the message."""

from __future__ import annotations

import re
import unittest
from datetime import date
from html import escape

from newsletter_brief.email_html import render_email
from newsletter_brief.models import Brief, Figure, Section, Story
from newsletter_brief.renderer import render_html
from newsletter_brief.synthesis import assemble_edition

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
    """Drop the style block, the way Gmail strips a head style."""

    return re.sub(r"<style\b[^>]*>.*?</style>", "", html, flags=re.IGNORECASE | re.DOTALL)


class MarketsFallbackTests(unittest.TestCase):
    def test_email_markets_is_one_visible_column_without_a_toggle(self) -> None:
        html = render_email(_brief())
        self.assertNotIn("<details", html.casefold())
        self.assertNotIn("<summary", html.casefold())
        self.assertNotIn("markets-compact", html)
        self.assertNotIn("markets-full", html)
        self.assertNotIn("width=\"50%\"", html)
        self.assertEqual(1, html.count(">Markets<"))
        self.assertIn("EUR/USD", html)
        self.assertIn("1.1000", html)
        self.assertIn("Bitcoin", html)
        self.assertIn("unavailable", html)
        self.assertNotIn("EUR/USD 1.1000", html)
        self.assertNotIn("Markets ·", html)
        source = "ECB · 2026-11-17 · CoinGecko · not fetched"
        self.assertEqual(1, html.count(source))
        self.assertNotIn("ECB reference rate", html)
        self.assertNotIn("Show the figures", html)

        stripped = _gmail(html)
        self.assertIn("EUR/USD", stripped)
        self.assertIn("1.1000", stripped)
        self.assertIn("Bitcoin", stripped)
        self.assertIn(source, stripped)
        markets = stripped.split('id="figures"', 1)[1]
        self.assertNotIn("display:none", markets)

    def test_page_shows_markets_without_a_toggle(self) -> None:
        html = render_html(_brief())
        self.assertIn('id="figures"', html)
        self.assertIn("EUR / USD", html)
        self.assertIn("1.1000", html)
        self.assertNotIn(">Show<", html)
        self.assertNotIn(">Hide<", html)
        self.assertNotIn("Not written by the summary.", html)
        self.assertNotIn("Fetched on their own.", html)
        self.assertIn("ECB · 2026-11-17", html)
        self.assertIn("CoinGecko · not fetched", html)
        self.assertNotIn("ECB reference rate", html)
        self.assertIn(">Radar<", html)
        email = render_email(_brief())
        self.assertNotIn("Not written by the summary.", email)
        self.assertNotIn("Fetched on their own.", email)
        self.assertIn("ECB · 2026-11-17", email)
        self.assertIn("CoinGecko · not fetched", email)


class ManySectionTests(unittest.TestCase):
    def test_sections_keep_config_order_as_kickers(self) -> None:
        page = render_html(_brief())
        email = render_email(_brief())
        for html in (page, email):
            markers = [f">{escape(name)}<" for name in NAMES]
            positions = [html.index(marker) for marker in markers]
            self.assertEqual(sorted(positions), positions)
        self.assertNotIn("border-radius:999px", email)
        self.assertIn("border-bottom:2px solid #34466C", email)
        self.assertIn('bgcolor="#F9FAFB"', email)
        self.assertIn("1.", email)
        self.assertIn("Georgia", email)
        self.assertIn("--ai:", page)
        self.assertIn("--fin:", page)
        self.assertIn("--mkt:", page)
        self.assertIn("Lena Air", page)
        self.assertNotIn("Lena Air", email)
        self.assertNotIn("Inter", page)
        self.assertNotIn("Inter", email)
        self.assertIn("#232730", page)
        self.assertIn("#7c93c3", page)
        self.assertNotIn("#4a1028", page)
        self.assertNotIn("#d0e79b", page)

    def test_email_forces_light_mode_and_drops_the_dev_footer(self) -> None:
        html = render_email(_brief())
        self.assertIn('<meta name="color-scheme" content="light only">', html)
        self.assertIn('<meta name="supported-color-schemes" content="light">', html)
        self.assertIn("color-scheme: light only", html)
        self.assertIn("supported-color-schemes: light", html)
        self.assertNotIn("prefers-color-scheme", html)
        self.assertIn('bgcolor="#F8F9FA"', html)
        self.assertIn('bgcolor="#FFFFFF"', html)
        self.assertIn("#111827", html)
        self.assertIn("#4B5563", html)
        self.assertIn("#E5E7EB", html)
        self.assertIn("#25324B", html)
        self.assertIn("#34466C", html)
        self.assertNotIn("Why it matters.", html)
        self.assertNotIn("Key fact.", html)
        self.assertIn("It belongs in the brief.", html)
        self.assertIn("Why·", html)
        self.assertIn("That's it for today.", html)
        self.assertNotIn("The links above are the ones that were in the inputs.", html)
        self.assertNotIn("Today's through-line", html)
        self.assertNotIn("One quiet line.", html)


class QuietDayEmailTests(unittest.TestCase):
    def test_one_source_omits_the_through_line_and_two_sources_keep_it(self) -> None:
        single = _brief()
        quiet = render_email(single)
        self.assertNotIn("Today's through-line", quiet)

        other = _story("A second card with its own source")
        other = Story(
            title=other.title,
            summary="A different placeholder about a second source.",
            why_it_matters="It is a second story.",
            key_fact="Two sources",
            source_label="Other Notes",
            source_url="https://other-notes.example/story",
        )
        paired = Brief(
            synthetic=False,
            title=single.title,
            edition=single.edition,
            edition_date=single.edition_date,
            read_time_minutes=single.read_time_minutes,
            opening_note="Two letters share a thread.",
            why_this_matters=single.why_this_matters,
            top_lines=single.top_lines,
            lead_story=single.lead_story,
            sections=(Section(name="City", stories=(other,)),),
            public_demo=False,
        )
        shown = render_email(paired)
        self.assertIn("Today's through-line", shown)
        self.assertIn("Two letters share a thread.", shown)
        self.assertIn(">City<", shown)

    def test_assembly_caps_one_story_and_drops_the_repeated_card(self) -> None:
        story = _story("One letter fills the morning")
        brief = _brief()
        padded = Brief(
            synthetic=False,
            title=brief.title,
            edition=brief.edition,
            edition_date=brief.edition_date,
            read_time_minutes=brief.read_time_minutes,
            opening_note="The same letter, restated.",
            why_this_matters="It is still one letter.",
            top_lines=(
                "The council posted one letter about the library budget",
                "That same letter says the library budget is the whole note",
                "The letter repeats the library budget as the only item",
                "Readers get the library budget again in a fourth line",
                "A fifth line restates the library budget from the letter",
            ),
            lead_story=story,
            sections=(
                Section(name="City", stories=(story,)),
                Section(name="Read Longer", stories=(story,)),
            ),
            public_demo=False,
        )
        shaped = assemble_edition(padded, fact_count=5)
        self.assertEqual((), shaped.sections)
        self.assertEqual("", shaped.opening_note)
        self.assertLessEqual(len(shaped.top_lines), 2)
        self.assertGreaterEqual(len(shaped.top_lines), 1)
        email = render_email(shaped)
        self.assertNotIn("Today's through-line", email)
        self.assertNotIn(">City<", email)
        self.assertNotIn(">Read Longer<", email)
        self.assertEqual(1, email.count("One letter fills the morning"))


if __name__ == "__main__":
    unittest.main()
