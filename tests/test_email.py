"""Email fallback and a long section list, for the page and the message."""

from __future__ import annotations

import re
import unittest
from datetime import date
from html import escape

from newsletter_brief.email_html import BLINK_SRC, WAVE_SRC, mascot_files, render_email
from newsletter_brief.models import Brief, Figure, PulseItem, Section, Story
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
        self.assertNotIn("markets-compact", html)
        self.assertNotIn("markets-full", html)
        self.assertNotIn('width="50%"', html)
        self.assertIn(">Numbers<", html)
        self.assertIn("Markets &amp; Big Tech", html)
        self.assertEqual(0, html.count(">Markets<"))
        numbers = html.split('id="numbers"', 1)[1].split("<details", 1)[0]
        self.assertNotIn("<summary", numbers)
        self.assertIn("EUR / USD", numbers)
        self.assertIn("1.1000", numbers)
        self.assertIn(">FX<", numbers)
        self.assertNotIn("Bitcoin", numbers)
        self.assertNotIn("unavailable", numbers)
        self.assertNotIn("EUR/USD 1.1000", html)
        self.assertNotIn("Markets ·", html)
        source = "ECB · 2026-11-17"
        self.assertEqual(1, html.count(source))
        self.assertNotIn("CoinGecko", html)
        self.assertNotIn("not fetched", html)
        self.assertNotIn("ECB reference rate", html)
        self.assertNotIn("Show the figures", html)

        stripped = _gmail(html)
        self.assertIn("EUR / USD", stripped)
        self.assertIn("1.1000", stripped)
        self.assertNotIn("Bitcoin", stripped)
        self.assertIn(source, stripped)
        markets = stripped.split('id="numbers"', 1)[1].split("<details", 1)[0]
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
        self.assertNotIn("CoinGecko · not fetched", email)


class ManySectionTests(unittest.TestCase):
    def test_sections_keep_config_order_as_topic_tags(self) -> None:
        page = render_html(_brief())
        email = render_email(_brief())
        markers = [f">{escape(name)}<" for name in NAMES]
        positions = [email.index(marker) for marker in markers]
        self.assertEqual(sorted(positions), positions)
        self.assertIn(">30 seconds<", email)
        self.assertIn(">Big story<", email)
        self.assertIn(">Numbers<", email)
        self.assertIn(">Politics<", email)
        self.assertIn(">Worth a read<", email)
        self.assertNotIn(">Quick hits<", email)
        self.assertIn("<details", email)
        self.assertLess(email.index('id="numbers"'), email.index('id="sec-0"'))
        self.assertLess(email.index('id="sec-0"'), email.index('id="read"'))
        self.assertLess(email.index('id="read"'), email.index(">Read Longer<"))
        self.assertLess(email.index(">AI<"), email.index('id="read"'))
        opened = email.split("<details", 1)[0]
        self.assertIn('id="seconds"', opened)
        self.assertIn('id="story"', opened)
        self.assertIn('id="numbers"', opened)
        self.assertNotIn(">1.<", email)
        self.assertIn("Lena Air", email)
        self.assertIn('bgcolor="#f7f8fa"', email)
        self.assertIn('bgcolor="#ffffff"', email)
        self.assertIn("#f3f0fa", email)
        self.assertIn("#edf6f1", email)
        self.assertIn("#ddeaf0", email)
        self.assertIn("#e8eef6", email)
        self.assertIn("#f7e3e8", email)
        self.assertNotIn("Inter", email)
        self.assertNotIn("Georgia", email)
        self.assertIn("--ai:", page)
        self.assertIn("--fin:", page)
        self.assertIn("--mkt:", page)
        self.assertIn("Lena Air", page)
        self.assertNotIn("Inter", page)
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
        self.assertIn("prefers-color-scheme: dark", html)
        self.assertIn("color-scheme: light only !important", html)
        self.assertIn("[data-ogsc]", html)
        self.assertIn("[data-ogsb]", html)
        self.assertIn("u + .body", html)
        self.assertIn('bgcolor="#f7f8fa"', html)
        self.assertIn('bgcolor="#ffffff"', html)
        self.assertIn("background-color:#f7f8fa", html)
        self.assertIn("background-color:#ffffff", html)
        self.assertIn("border-collapse:collapse", html)
        self.assertNotIn("#1b2433", html)
        self.assertNotIn("#111827", html)
        self.assertIn("Why it matters.", html)
        self.assertNotIn("Key fact.", html)
        self.assertIn("It belongs in the brief.", html)
        self.assertIn("That's it for today.", html)
        self.assertIn(f'src="{BLINK_SRC}"', html)
        self.assertIn(f'src="{WAVE_SRC}"', html)
        self.assertIn('alt="the gist mascot"', html)
        self.assertIn('alt="the gist mascot waving"', html)
        self.assertIn('width="46"', html)
        self.assertIn('height="46"', html)
        self.assertIn('width="32"', html)
        self.assertIn('height="32"', html)
        self.assertIn("gp-glass", html)
        self.assertIn("backdrop-filter:blur(14px)", html)
        self.assertIn("text-align:center", html)
        self.assertNotIn("The links above are the ones that were in the inputs.", html)
        self.assertNotIn("Today's through-line", html)
        self.assertNotIn("One quiet line.", html)
        self.assertIn("First fact", html)
        self.assertNotIn("Second fact", html)
        self.assertNotIn("Third fact", html)


class MascotGifTests(unittest.TestCase):
    def test_each_gif_is_animated_and_opens_on_a_still_frame(self) -> None:
        files = mascot_files()
        self.assertEqual(("gist-mascot-blink", "gist-mascot-waving"), tuple(item[0] for item in files))
        for _cid, path in files:
            data = path.read_bytes()
            self.assertTrue(data.startswith(b"GIF89a"), path.name)
            self.assertGreater(data.count(b"\x21\xf9"), 1, path.name)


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
        self.assertNotIn("Today's through-line", shown)
        self.assertEqual(1, shown.count("Two letters share a thread."))
        self.assertIn(">City<", shown)
        self.assertNotIn(">Quick hits<", shown)
        self.assertIn("<details", shown)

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
        self.assertLessEqual(email.count("library budget"), 2)


def _linked_brief() -> Brief:
    lead = Story(
        title="The library vote is Thursday",
        summary="The council votes on Thursday.",
        why_it_matters="A budget decides what stays open.",
        key_fact="Thursday",
        source_label='Strictly <vc> "notes"',
        source_url="https://strictly.example/lead",
    )
    fund = Story(
        title="A fund closed",
        summary="A placeholder fund closed its round.",
        why_it_matters="It is a second source.",
        key_fact="Closed",
        source_label="Strictlyvc",
        source_url="https://strictly.example/fund",
    )
    essay = Story(
        title="A long essay",
        summary="A longer placeholder.",
        why_it_matters="It is worth the time.",
        key_fact="Long",
        source_label="Long Notes",
        source_url="https://essays.example/long",
    )
    plain = Story(
        title="No link here",
        summary="This card has a source name and no URL.",
        why_it_matters="The label should stay plain text.",
        key_fact="Plain",
        source_label="Plain Notes",
        source_url="",
    )
    return Brief(
        synthetic=False,
        title="the gist",
        edition="Thursday",
        edition_date=date(2026, 12, 17),
        read_time_minutes=3,
        opening_note="",
        why_this_matters="",
        top_lines=("Library vote is Thursday",),
        lead_story=lead,
        sections=(
            Section(name="AI", stories=(fund,)),
            Section(name="City", stories=(plain,)),
            Section(name="Read Longer", stories=(essay,)),
        ),
        public_demo=False,
        pulse=(
            PulseItem(
                source="r/startups",
                title="Hot thread",
                url="https://threads.example/hot",
                points=12,
                comments=3,
            ),
        ),
    )


class SourceLinkTests(unittest.TestCase):
    def test_via_labels_are_links_and_headlines_stay_linked(self) -> None:
        email = render_email(_linked_brief())
        page = render_html(_linked_brief())

        def anchor(html: str, url: str, label: str) -> str:
            match = re.search(
                rf'<a\b[^>]*href="{re.escape(url)}"[^>]*>{re.escape(label)}</a>',
                html,
            )
            self.assertIsNotNone(match, f"missing link {label} -> {url}")
            return match.group(0)

        chip = anchor(email, "https://strictly.example/lead", 'via Strictly &lt;vc&gt; &quot;notes&quot;')
        self.assertIn("text-decoration:none", chip)
        self.assertIn("color:#555c6b", chip)
        self.assertIn("background:#eef2fa", chip)
        self.assertNotIn("underline", chip)
        headline = anchor(email, "https://strictly.example/lead", "Library vote is Thursday")
        self.assertIn("color:#232730", headline)
        anchor(email, "https://strictly.example/fund", "A fund closed")
        fund_via = anchor(email, "https://strictly.example/fund", "via Strictlyvc")
        self.assertIn("text-decoration:none", fund_via)
        self.assertIn("color:#6f7685", fund_via)
        anchor(email, "https://essays.example/long", "A long essay")
        anchor(email, "https://essays.example/long", "via Long Notes")
        reddit = anchor(email, "https://threads.example/hot", "via r/startups")
        self.assertIn("text-decoration:none", reddit)
        anchor(email, "https://threads.example/hot", "Hot thread")
        self.assertIn(">Plain Notes<", email)
        self.assertNotRegex(email, r"<a[^>]*>Plain Notes</a>")
        self.assertNotRegex(email, r"<a[^>]*>via Plain Notes</a>")
        self.assertIn("Lena Air", email)
        self.assertNotIn("Inter", email)
        self.assertIn('content="light only"', email)

        page_lead = anchor(
            page,
            "https://strictly.example/lead",
            'via Strictly &lt;vc&gt; &quot;notes&quot; ↗',
        )
        self.assertIn('class="src-link"', page_lead)
        anchor(page, "https://strictly.example/fund", "via Strictlyvc ↗")
        anchor(page, "https://essays.example/long", "via Long Notes ↗")
        self.assertIn('href="https://threads.example/hot"', page)
        self.assertIn("via r/startups", page)
        self.assertIn(">Hot thread<", page)
        self.assertNotIn("via Plain Notes", page)
        self.assertIn("Lena Air", page)
        self.assertNotIn("Inter", page)
        self.assertIn("text-decoration: none", page)
        self.assertIn("color: var(--ink2)", page)


class GmailLayoutTests(unittest.TestCase):
    def test_category_pills_are_centered_with_nested_tables(self) -> None:
        html = render_email(_brief())
        band = html.split('class="gp-band"', 2)[-1]
        self.assertIn('<table role="presentation" width="100%"', html)
        self.assertIn('<table role="presentation" align="center"', html)
        self.assertIn("margin:0 auto", html)
        self.assertIn('align="center"', band)

    def test_section_icons_are_cid_pngs_not_svg(self) -> None:
        from newsletter_brief.email_html import related_images

        html = render_email(_brief())
        self.assertNotIn("<svg", html)
        self.assertIn('src="cid:icon-seconds"', html)
        self.assertIn('src="cid:icon-story"', html)
        self.assertIn('src="cid:icon-numbers"', html)
        self.assertIn('width="16"', html)
        self.assertIn("display:block", html)
        images = related_images(html)
        names = {item[0] for item in images}
        self.assertIn("icon-seconds", names)
        self.assertIn("icon-story", names)
        self.assertIn("icon-numbers", names)
        for cid, path, subtype in images:
            if cid.startswith("icon-"):
                self.assertEqual("png", subtype)
                self.assertTrue(path.read_bytes().startswith(b"\x89PNG"))


class ThirtySecondBindingTests(unittest.TestCase):
    def test_headlines_stay_with_their_own_summary_and_source(self) -> None:
        lead = Story(
            title="Harbor officials open the G20 summit",
            summary="Harbor Daily says the G20 summit opened this morning.",
            why_it_matters="The summit sets the week's trade talks.",
            key_fact="Summit opened",
            source_label="Harbor Daily",
            source_url="https://harbor-daily.example/g20",
        )
        lutnick = Story(
            title="A commerce note on Howard roles",
            summary="The finance letter profiles Howard and the commerce desk.",
            why_it_matters="The desk shapes the next tariff note.",
            key_fact="Commerce desk",
            source_label="Ledger Notes",
            source_url="https://ledger-notes.example/howard",
        )
        lyria = Story(
            title="A lab ships the Lyria music model",
            summary="The AI letter says Lyria can write a short song.",
            why_it_matters="Music tools are showing up in more apps.",
            key_fact="Lyria music model",
            source_label="Model Notes",
            source_url="https://model-notes.example/lyria",
        )
        reddit = Story(
            title="Reddit names one million moderators",
            summary="The forum letter counts one million volunteer moderators.",
            why_it_matters="The count shows how the forum is staffed.",
            key_fact="One million moderators",
            source_label="Forum Notes",
            source_url="https://forum-notes.example/mods",
        )
        brief = Brief(
            synthetic=False,
            title="the gist",
            edition="Thursday",
            edition_date=date(2026, 12, 17),
            read_time_minutes=4,
            opening_note="",
            why_this_matters="",
            top_lines=(
                "Harbor officials open the G20 summit",
                "A commerce note on Howard roles",
                "A lab ships the Lyria music model",
                "Reddit names one million moderators",
            ),
            lead_story=lutnick,
            sections=(
                Section(name="Politics", stories=(lead,)),
                Section(name="AI", stories=(lyria,)),
                Section(name="Tech", stories=(reddit,)),
            ),
            public_demo=False,
        )
        html = render_email(brief)
        block = html.split('id="seconds"', 1)[1].split('id="story"', 1)[0]
        expected = (
            ("Harbor officials open the G20 summit", "G20 summit opened this morning", "via Harbor Daily", "https://harbor-daily.example/g20"),
            ("A commerce note on Howard roles", "", "via Ledger Notes", "https://ledger-notes.example/howard"),
            ("A lab ships the Lyria music model", "Lyria can write a short song", "via Model Notes", "https://model-notes.example/lyria"),
            ("Reddit names one million moderators", "one million volunteer moderators", "via Forum Notes", "https://forum-notes.example/mods"),
        )
        positions = []
        for headline, summary, via, url in expected:
            head_at = block.index(headline)
            via_at = block.index(via, head_at)
            self.assertLess(head_at, via_at)
            if summary:
                summary_at = block.index(summary, head_at)
                self.assertLess(head_at, summary_at)
                self.assertLess(summary_at, via_at)
            self.assertIn(f'href="{url}"', block[head_at:via_at + len(via) + 80])
            positions.append(head_at)
        self.assertEqual(positions, sorted(positions))
        # A shifted pairing would put the Howard summary under the G20 headline.
        g20 = block.split("Harbor officials open the G20 summit", 1)[1].split(
            "A commerce note on Howard roles", 1
        )[0]
        self.assertIn("G20 summit opened", g20)
        self.assertNotIn("Howard and the commerce desk", g20)
        self.assertIn("via Harbor Daily", g20)
        self.assertNotIn("via Ledger Notes", g20)


if __name__ == "__main__":
    unittest.main()
