"""Topic sections, Apple Mail toggles, and the text budget."""

from __future__ import annotations

import re
import unittest
from datetime import date

from newsletter_brief.email_html import MODEL_SRC, _count_label, related_images, render_email
from newsletter_brief.inbox import trim_to_budget
from newsletter_brief.models import Brief, Figure, NewsletterItem, Section, Story
from newsletter_brief.synthesis import EDITION_INSTRUCTIONS

from test_email import _brief, _gmail, _story


def _item(section: str, excerpt: str, item_id: str) -> NewsletterItem:
    return NewsletterItem(
        item_id=item_id,
        publication="Example Notes",
        topic=section,
        title=section,
        excerpt=excerpt,
        source_url=f"https://example-notes.example/{item_id}",
        section=section,
    )


class TopicSectionTests(unittest.TestCase):
    def test_topic_cards_collapse_without_repeating_the_body(self) -> None:
        html = render_email(_brief())
        self.assertIn("<details", html)
        self.assertIn("<summary", html)
        self.assertNotRegex(html, r"<details[^>]*\sopen\b")
        self.assertIn("::-webkit-details-marker", html)
        self.assertIn("list-style:none", html)
        self.assertIn(">Politics<", html)
        self.assertIn(">AI<", html)
        self.assertIn("1 story", html)
        self.assertIn("the gist", html)
        self.assertEqual(2, html.count(">the gist<"))
        self.assertNotIn(">Your Morning Brief<", html)
        self.assertIn("gp-chev", html)
        self.assertIn("display:none", html)
        self.assertIn("display: inline-block !important", html)
        self.assertIn("rotate(-135deg)", html)
        self.assertNotIn(">Quick hits<", html)
        def card(anchor: str) -> str:
            start = html.rfind("<details", 0, html.index(anchor))
            return html[start : html.find("</details>", start)]

        politics = card('id="sec-5"')
        self.assertIn("cid:icon-pol", politics)
        self.assertNotIn("cid:icon-hits", politics)
        self.assertNotIn("<svg", politics)
        read = card('id="read"')
        self.assertIn("cid:icon-read", read)
        self.assertNotIn("cid:icon-vc", read)
        self.assertNotIn("<svg", read)
        self.assertIn("1 story", politics)
        self.assertEqual("3 stories", _count_label(3, "story"))
        self.assertEqual("2 events", _count_label(2, "event"))
        self.assertEqual("1 model", _count_label(1, "model"))
        opened = html.split("<details", 1)[0]
        self.assertIn('id="numbers"', opened)
        self.assertNotIn('id="sec-', opened)

        sentence = "A placeholder sentence about the section."
        summaries = re.findall(r"<summary\b[^>]*>(.*?)</summary>", html, flags=re.DOTALL)
        self.assertGreaterEqual(len(summaries), 1)
        for summary in summaries:
            self.assertNotIn(sentence, summary)
            self.assertNotIn("1.1000", summary)
        self.assertGreaterEqual(html.count(sentence), 1)

        styled = _gmail(html)
        self.assertIn("1 story", styled)
        self.assertIn('class="gp-chev"', styled)
        self.assertIn("display:none", styled)
        self.assertNotIn("display: inline-block !important", styled)
        stripped = re.sub(r"</?details\b[^>]*>", "", styled, flags=re.IGNORECASE)
        stripped = re.sub(r"</?summary\b[^>]*>", "", stripped, flags=re.IGNORECASE)
        self.assertIn(">Politics<", stripped)
        self.assertIn(sentence, stripped)
        self.assertIn("1.1000", stripped)
        self.assertIn("1 story", stripped)

    def test_an_empty_section_is_left_out(self) -> None:
        lead = _story("A lead sentence for the long list")
        other = Story(
            title="A lab published a note",
            summary="The note is only in the AI card.",
            why_it_matters="It is a second source.",
            key_fact="One note",
            source_label="Example Notes",
            source_url="https://harbor-daily.example/note",
        )
        brief = Brief(
            synthetic=False,
            title="Your Morning Brief",
            edition="Wednesday",
            edition_date=date(2026, 11, 18),
            read_time_minutes=3,
            opening_note="",
            why_this_matters="",
            top_lines=("A lab published a note",),
            lead_story=lead,
            sections=(
                Section(name="AI", stories=(other,)),
                Section(name="Politics", stories=(lead,)),
                Section(name="Fintech", stories=()),
            ),
            public_demo=False,
            figures=(
                Figure(
                    figure_id="spx",
                    label="S&P 500",
                    value="100.00",
                    source_name="Yahoo Finance",
                    source_url="https://finance.yahoo.com/quote/%5EGSPC",
                    as_of="2026-11-17 15:00 UTC",
                    available=True,
                ),
                Figure(
                    figure_id="gold",
                    label="Gold",
                    value="unavailable",
                    source_name="Yahoo Finance",
                    source_url="https://finance.yahoo.com/quote/GC%3DF",
                    as_of="",
                    available=False,
                ),
            ),
        )
        html = render_email(brief)
        self.assertIn(">AI<", html)
        self.assertNotIn(">Politics<", html)
        self.assertNotIn(">Fintech<", html)
        self.assertIn("S&amp;P 500", html)
        self.assertIn(">Index<", html)
        self.assertNotIn("Gold", html)
        self.assertNotIn("unavailable", html)
        self.assertEqual(1, html.count("Yahoo Finance"))
        self.assertNotIn(MODEL_SRC, html)
        self.assertNotIn("🔮", html)
        self.assertNotIn("🧪", html)

    def test_model_icon_is_a_png_attachment(self) -> None:
        from pathlib import Path

        path = Path(__file__).resolve().parents[1] / "newsletter_brief" / "assets" / "model-mania.png"
        data = path.read_bytes()
        self.assertTrue(data.startswith(b"\x89PNG"))
        html = f'<img src="{MODEL_SRC}">'
        images = related_images(html)
        self.assertEqual(("model-mania-icon",), tuple(item[0] for item in images))
        self.assertEqual("png", images[0][2])
        self.assertEqual(path, images[0][1])

    def test_the_prompt_asks_for_every_named_section(self) -> None:
        self.assertIn("Do not drop a named section", EDITION_INSTRUCTIONS)
        self.assertIn("Omit a section only when it would have no cards", EDITION_INSTRUCTIONS)

    def test_budget_keeps_a_later_section(self) -> None:
        items = [
            _item("AI", "a" * 800, "ai-1"),
            _item("AI", "b" * 800, "ai-2"),
            _item("Politics", "c" * 100, "pol-1"),
        ]
        kept, trimmed = trim_to_budget(items, 900)
        self.assertTrue(trimmed)
        self.assertEqual(["ai-1", "pol-1"], [item.item_id for item in kept])


if __name__ == "__main__":
    unittest.main()
