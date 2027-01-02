"""Email fallback and a long section list, for the page and the message."""

from __future__ import annotations

import re
import unittest
from datetime import date
from html import escape

from newsletter_brief.email_html import BLINK_SRC, WAVE_SRC, mascot_files, render_email
from newsletter_brief.models import Brief, Figure, ModelRelease, PulseItem, Section, Story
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
        self.assertNotIn("{{{RESEND_UNSUBSCRIBE_URL}}}", html)
        self.assertNotIn(">Unsubscribe<", html)
        self.assertIn(f'src="{BLINK_SRC}"', html)
        self.assertIn(f'src="{WAVE_SRC}"', html)
        self.assertIn('alt="the gist mascot"', html)
        self.assertIn('alt="the gist mascot waving"', html)
        self.assertIn('width="46"', html)
        self.assertIn('height="46"', html)
        self.assertIn('width="32"', html)
        self.assertIn('height="32"', html)
        self.assertIn("gp-glass", html)
        self.assertIn("gp-glass", html)
        self.assertIn("text-align: center", html)
        self.assertNotIn("cid:", html)
        self.assertNotIn("backdrop-filter", html)
        self.assertNotIn("The links above are the ones that were in the inputs.", html)
        self.assertNotIn("Today's through-line", html)
        self.assertNotIn("One quiet line.", html)
        # Unbound placeholder facts must not be index-paired onto the lead.
        # The 30-second line uses the card's own title instead.
        self.assertNotIn("First fact", html)
        self.assertNotIn("Second fact", html)
        self.assertNotIn("Third fact", html)
        self.assertIn("A lead sentence for the long list", html)


class MascotGifTests(unittest.TestCase):
    def test_hosted_mascot_gifs_match_package_assets(self) -> None:
        from pathlib import Path

        files = mascot_files()
        self.assertEqual(
            ("gist-mascot-blink.gif", "gist-mascot-waving.gif"),
            tuple(item[0] for item in files),
        )
        package = Path(__file__).resolve().parents[1] / "newsletter_brief" / "assets"
        hosted = Path(__file__).resolve().parents[1] / "docs" / "assets" / "email"
        for name, path in files:
            data = path.read_bytes()
            self.assertTrue(data.startswith(b"GIF89a"), path.name)
            self.assertGreater(data.count(b"\x21\xf9"), 1, path.name)
            self.assertEqual(data, (package / name).read_bytes(), name)
            self.assertIn("docs/assets/email", str(path))
        self.assertFalse((hosted / "gist-mascot-blink.png").exists())
        self.assertFalse((hosted / "gist-mascot-waving.png").exists())
        html = render_email(_brief())
        self.assertIn('src="https://berlena.github.io/newsletter-brief/assets/email/gist-mascot-blink.gif"', html)
        self.assertIn('src="https://berlena.github.io/newsletter-brief/assets/email/gist-mascot-waving.gif"', html)
        self.assertNotIn("gist-mascot-blink.png", html)
        self.assertNotIn("gist-mascot-waving.png", html)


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
        # Unbound facts fall back to the card title, so the title may appear in
        # the preheader, the 30-second line, and the big story — not in dropped
        # section cards.
        self.assertLessEqual(email.count("One letter fills the morning"), 3)
        self.assertGreaterEqual(email.count("One letter fills the morning"), 1)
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
        self.assertIn('class="gp-via"', chip)
        self.assertNotIn("underline", chip)
        self.assertIn(".gp-via {", email)
        self.assertIn("text-decoration: none", email)
        self.assertIn("color: #555c6b", email)
        headline = anchor(email, "https://strictly.example/lead", "Library vote is Thursday")
        self.assertIn("gp-link-u", headline)
        self.assertIn("#232730", email)
        anchor(email, "https://strictly.example/fund", "A fund closed")
        fund_via = anchor(email, "https://strictly.example/fund", "via Strictlyvc")
        self.assertIn("gp-src", fund_via)
        self.assertIn("color: #6f7685", email)
        anchor(email, "https://essays.example/long", "A long essay")
        anchor(email, "https://essays.example/long", "via Long Notes")
        chip = anchor(email, "https://threads.example/hot", "Hot thread")
        self.assertIn("gp-link", chip)
        self.assertIn(">r/startups<", email)
        self.assertIn("12 pts", email)
        self.assertIn("3 cmts", email)
        self.assertIn(">Hot on Reddit<", email)
        self.assertIn('id="pulse"', email)
        self.assertIn("gp-numhead", email)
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

    def test_section_icons_are_hosted_pngs_not_svg(self) -> None:
        from pathlib import Path

        html = render_email(_brief())
        self.assertNotIn("<svg", html)
        self.assertNotIn("cid:", html)
        base = "https://berlena.github.io/newsletter-brief/assets/email"
        self.assertIn(f'src="{base}/icon-seconds.png"', html)
        self.assertIn(f'src="{base}/icon-story.png"', html)
        self.assertIn(f'src="{base}/icon-numbers.png"', html)
        self.assertIn('width="16"', html)
        self.assertIn("display:block", html)
        hosted = Path(__file__).resolve().parents[1] / "docs" / "assets" / "email"
        for name in ("icon-seconds.png", "icon-story.png", "icon-numbers.png"):
            self.assertTrue((hosted / name).read_bytes().startswith(b"\x89PNG"))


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


def _qp_size(html: str) -> int:
    import quopri

    return len(quopri.encodestring(html.encode("utf-8")))


def _large_brief() -> Brief:
    def story(index: int, section: str) -> Story:
        slug = section.casefold().replace(" ", "-")
        return Story(
            title=f"{section} headline number {index} about a concrete development",
            summary=(
                f"A realistic summary sentence for {section} story {index}. "
                "It names the actor, the action, and the immediate result."
            ),
            why_it_matters=(
                f"This matters because {section} readers need the follow-on effect "
                f"of story {index} before markets open."
            ),
            key_fact=f"Fact {index}",
            source_label=f"{section} Notes",
            source_url=f"https://example-notes.example/{slug}-{index}",
        )

    figures = tuple(
        Figure(
            figure_id=figure_id,
            label=label,
            value=value,
            source_name="Example",
            source_url="https://example-notes.example/quote",
            as_of="2026-12-18",
            available=True,
            change=change,
        )
        for figure_id, label, value, change in (
            ("eur-usd", "EUR to USD", "1.0842", "+0.12%"),
            ("eur-gbp", "EUR to GBP", "0.8311", "-0.08%"),
            ("gold", "Gold", "2644.10", "+0.40%"),
            ("spx", "S&P 500", "5120.22", "+0.31%"),
            ("ndx", "Nasdaq 100", "18110.40", "+0.55%"),
            ("dji", "Dow Jones", "39120.10", "-0.12%"),
            ("dax", "DAX", "18440.00", "+0.22%"),
            ("stoxx50", "Euro Stoxx 50", "4988.10", "+0.18%"),
            ("btc-usd", "Bitcoin", "68420", "+1.10%"),
        )
    )
    names = (
        "AI",
        "Tech & SaaS",
        "Fintech",
        "VC & Funds",
        "Markets & Big Tech",
        "Politics",
        "Weekend",
        "Climate",
    )
    sections = tuple(
        Section(name=name, stories=tuple(story(index, name) for index in range(1, 4)))
        for name in names
    ) + (Section(name="Read Longer", stories=(story(1, "Read Longer"), story(2, "Read Longer"))),)
    releases = tuple(
        ModelRelease(
            model_id=f"example-lab/model-{index}",
            name=f"Model {index}",
            maker="Example Lab",
            context_length=128000,
            input_per_million="$1.00",
            output_per_million="$3.00",
            source_urls=(f"https://huggingface.co/example-lab/model-{index}",),
            blurb="A complete catalog sentence about this model.",
            open_weights=index % 2 == 0,
            note="Example Lab says the model is aimed at long documents.",
            note_source="https://lmarena.ai/",
        )
        for index in range(1, 5)
    )
    pulse = tuple(
        PulseItem(
            source="Reddit" if index % 2 else "Hacker News",
            title=f"Thread {index} about a shipping change",
            url=f"https://threads.example/{index}",
            points=100 + index,
            comments=20 + index,
        )
        for index in range(1, 7)
    )
    return Brief(
        synthetic=False,
        title="the gist",
        edition="Friday",
        edition_date=date(2026, 12, 18),
        read_time_minutes=8,
        opening_note="Several desks moved on the same constraint today.",
        why_this_matters="The constraint shows up in chips, funding, and policy.",
        top_lines=tuple(f"Thirty second line {index} about a distinct story" for index in range(1, 9)),
        lead_story=story(0, "Lead"),
        sections=sections,
        public_demo=False,
        figures=figures,
        model_releases=releases,
        pulse=pulse,
    )


class SizeBudgetTests(unittest.TestCase):
    def test_demo_and_large_brief_stay_under_85kb(self) -> None:
        from newsletter_brief.cli import DEFAULT_INPUTS, DEFAULT_PREPARED_RESPONSE
        from newsletter_brief.inputs import load_feed
        from newsletter_brief.synthesis import prepared_synthesis

        demo = render_email(prepared_synthesis(DEFAULT_PREPARED_RESPONSE, load_feed(DEFAULT_INPUTS)))
        large = render_email(_large_brief())
        budget = 85 * 1024
        for label, html in (("demo", demo), ("large", large)):
            raw = len(html.encode("utf-8"))
            encoded = _qp_size(html)
            self.assertLess(raw, budget, f"{label} raw HTML is {raw} bytes")
            self.assertLess(encoded, budget, f"{label} quoted-printable HTML is {encoded} bytes")
            self.assertNotIn("cid:", html)
            self.assertNotIn("{{{RESEND_UNSUBSCRIBE_URL}}}", html)
        self.assertIn(">Politics<", large)
        self.assertIn("Model Mania", large)
        self.assertIn("HN &amp; Reddit", large)
        self.assertIn('id="pulse"', large)
        self.assertIn("101 pts", large)
        self.assertGreaterEqual(large.count("<details"), 9)
        self.assertEqual(9, large.count("1.0842") + large.count("0.8311") + large.count("2644.10") + large.count("5120.22") + large.count("18110.40") + large.count("39120.10") + large.count("18440.00") + large.count("4988.10") + large.count("68420"))


class UnsubscribeFooterTests(unittest.TestCase):
    def test_unsubscribe_link_appears_only_when_the_url_is_passed(self) -> None:
        brief = _brief()
        default = render_email(brief)
        self.assertNotIn("{{{RESEND_UNSUBSCRIBE_URL}}}", default)
        self.assertNotIn(">Unsubscribe<", default)

        token = "{{{RESEND_UNSUBSCRIBE_URL}}}"
        broadcast = render_email(brief, unsubscribe_url=token)
        self.assertIn(token, broadcast)
        self.assertIn(">Unsubscribe<", broadcast)
        footer = broadcast.split("That's it for today.", 1)[1]
        self.assertIn(f'href="{token}"', footer)
        self.assertIn(">Unsubscribe<", footer)
        self.assertIn('class="gp-src"', footer)
        self.assertIn("gp-meta", footer)

        hosted = render_email(brief, unsubscribe_url="https://unsubscribe.example/leave")
        self.assertIn('href="https://unsubscribe.example/leave"', hosted)
        self.assertNotIn(token, hosted)

        budget = 85 * 1024
        raw = len(broadcast.encode("utf-8"))
        encoded = _qp_size(broadcast)
        self.assertLess(raw, budget, f"broadcast HTML is {raw} bytes")
        self.assertLess(encoded, budget, f"broadcast quoted-printable HTML is {encoded} bytes")
        self.assertLess(raw, 102 * 1024)


class FeedbackFooterTests(unittest.TestCase):
    def test_feedback_row_is_omitted_when_the_url_is_empty(self) -> None:
        brief = _brief()
        for html in (
            render_email(brief),
            render_email(brief, feedback_url=""),
            render_email(brief, feedback_url="   "),
        ):
            self.assertNotIn("How was today's brief?", html)
            self.assertNotIn("vote=useful", html)
            self.assertNotIn(">Useful<", html)
            self.assertNotIn(">Too long<", html)
            self.assertNotIn(">Missed something<", html)

    def test_feedback_row_renders_encoded_edition_and_vote_links(self) -> None:
        from newsletter_brief.email_html import feedback_vote_url

        brief = _brief()
        base = "https://feedback.example/gist"
        html = render_email(brief, feedback_url=base)
        self.assertIn("How was today's brief?", html)
        self.assertIn(">Useful<", html)
        self.assertIn(">Too long<", html)
        self.assertIn(">Missed something<", html)
        edition = brief.edition_date.isoformat()
        self.assertEqual("2026-11-18", edition)
        for vote, label in (
            ("useful", "Useful"),
            ("too-long", "Too long"),
            ("missed", "Missed something"),
        ):
            href = feedback_vote_url(base, edition=brief.edition_date, vote=vote)
            # Attribute escaping turns & into &amp; in the HTML source.
            self.assertIn(f'href="{href.replace("&", "&amp;")}"', html)
            self.assertIn(f"edition={edition}", href)
            self.assertIn(f"vote={vote}", href)
            self.assertIn(label, html)
        # Keep the row above the closing footer note.
        self.assertLess(
            html.index("How was today's brief?"),
            html.index("That's it for today."),
        )
        # Existing query strings stay intact; vote params are appended.
        with_query = render_email(
            brief, feedback_url="https://feedback.example/gist?source=email"
        )
        self.assertIn(
            'href="https://feedback.example/gist?source=email&amp;edition=2026-11-18&amp;vote=useful"',
            with_query,
        )
        # Stay tiny under Gmail's clipping limit.
        budget = 85 * 1024
        raw = len(html.encode("utf-8"))
        encoded = _qp_size(html)
        self.assertLess(raw, budget, f"feedback HTML is {raw} bytes")
        self.assertLess(encoded, budget, f"feedback quoted-printable HTML is {encoded} bytes")
        self.assertLess(raw, 102 * 1024)
        large = render_email(_large_brief(), feedback_url=base)
        self.assertLess(len(large.encode("utf-8")), 102 * 1024)


if __name__ == "__main__":
    unittest.main()
