"""Regression tests for cross-story field mixes. Placeholder stories only."""

from __future__ import annotations

import logging
import unittest
from datetime import date

from newsletter_brief.consistency import (
    FAIL_SAFE_DROP_RATIO,
    enforce_consistency,
    fields_match_item,
    headline_matches_story,
)
from newsletter_brief.email_html import render_email
from newsletter_brief.models import Brief, NewsletterFeed, NewsletterItem, Section, Story


def _item(
    item_id: str,
    *,
    title: str,
    excerpt: str,
    url: str,
    publication: str = "Example Notes",
) -> NewsletterItem:
    return NewsletterItem(
        item_id=item_id,
        publication=publication,
        topic="News",
        title=title,
        excerpt=excerpt,
        source_url=url,
    )


def _story(
    *,
    title: str,
    summary: str,
    url: str,
    label: str = "Example Notes",
    item_id: str = "",
    key_fact: str = "One fact",
    why: str = "It belongs in the brief.",
) -> Story:
    return Story(
        title=title,
        summary=summary,
        why_it_matters=why,
        key_fact=key_fact,
        source_label=label,
        source_url=url,
        item_id=item_id,
    )


class FieldOverlapTests(unittest.TestCase):
    def test_swapped_headline_and_summary_do_not_match_one_item(self) -> None:
        binance = _item(
            "m1-l1",
            title="Hackers stole billions from an exchange",
            excerpt="Attackers drained exchange wallets in twenty minutes.",
            url="https://crypto-wire.example/binance-hack",
            publication="Crypto Wire",
        )
        mixed = _story(
            title="Hackers stole $6.3 billion from Binance in 20 minutes",
            summary=(
                "France, the UK, Germany, and Mexico criticized the move, while US "
                "and European bonds fell on fears of escalation and higher government spending."
            ),
            url="https://bloomberg.example/cuba-policy",
            label="Bloomberg Businessweek",
            item_id="m2-l1",
        )
        cuba = _item(
            "m2-l1",
            title="Allies criticize a Cuba policy shift",
            excerpt=(
                "France, the UK, Germany, and Mexico criticized the move, while US "
                "and European bonds fell on fears of escalation and higher government spending."
            ),
            url="https://bloomberg.example/cuba-policy",
            publication="Bloomberg Businessweek",
        )
        self.assertFalse(fields_match_item(mixed, cuba))
        self.assertFalse(fields_match_item(mixed, binance))
        self.assertTrue(
            headline_matches_story(
                "Hackers stole $6.3 billion from Binance in 20 minutes",
                _story(
                    title="Hackers stole $6.3 billion from Binance in 20 minutes",
                    summary="Attackers drained exchange wallets in twenty minutes.",
                    url=binance.source_url,
                    item_id="m1-l1",
                ),
            )
        )


class EnforceConsistencyTests(unittest.TestCase):
    def test_drops_card_that_mixes_two_source_stories(self) -> None:
        binance = _item(
            "m1-l1",
            title="Hackers stole billions from an exchange",
            excerpt="Attackers drained Binance wallets in twenty minutes for $6.3 billion.",
            url="https://crypto-wire.example/binance-hack",
            publication="Crypto Wire",
        )
        cuba = _item(
            "m2-l1",
            title="Allies criticize a Cuba policy shift",
            excerpt=(
                "France, the UK, Germany, and Mexico criticized the move, while US "
                "and European bonds fell on fears of escalation and higher government spending."
            ),
            url="https://bloomberg.example/cuba-policy",
            publication="Bloomberg Businessweek",
        )
        mixed = _story(
            title="Hackers stole $6.3 billion from Binance in 20 minutes",
            summary=cuba.excerpt,
            url=cuba.source_url,
            label="Bloomberg Businessweek",
            item_id="m2-l1",
        )
        clean = _story(
            title="Allies criticize a Cuba policy shift",
            summary=cuba.excerpt,
            url=cuba.source_url,
            label="Bloomberg Businessweek",
            item_id="m2-l1",
            key_fact="Four countries criticized the move",
            why="Allied criticism raises the diplomatic cost of the policy.",
        )
        # Lead is the mixed card; section has a clean duplicate of Cuba (same URL)
        # so after the mixed lead is dropped, the clean Cuba card can remain.
        # Use Binance as a second clean card so the brief is not emptied.
        binance_card = _story(
            title="Hackers stole $6.3 billion from Binance in 20 minutes",
            summary="Attackers drained Binance wallets in twenty minutes for $6.3 billion.",
            url=binance.source_url,
            label="Crypto Wire",
            item_id="m1-l1",
            key_fact="$6.3 billion stolen",
            why="Large exchange losses can shake crypto markets.",
        )
        brief = Brief(
            synthetic=False,
            title="the gist",
            edition="Tuesday",
            edition_date=date(2026, 12, 30),
            read_time_minutes=4,
            opening_note="",
            why_this_matters="",
            top_lines=(
                "Hackers stole $6.3 billion from Binance in 20 minutes",
                "Allies criticize a Cuba policy shift",
            ),
            fact_item_ids=("m1-l1", "m2-l1"),
            lead_story=mixed,
            sections=(
                Section(name="Crypto", stories=(binance_card,)),
                Section(name="Politics", stories=(clean,)),
            ),
            public_demo=False,
        )
        feed = NewsletterFeed(
            synthetic=False,
            edition_date=date(2026, 12, 30),
            items=(binance, cuba),
        )
        with self.assertLogs("newsletter_brief", level="WARNING") as logs:
            shaped = enforce_consistency(brief, feed)
        self.assertTrue(any("fields_mismatch" in line for line in logs.output))
        titles = {shaped.lead_story.title} | {
            story.title for section in shaped.sections for story in section.stories
        }
        self.assertIn("Hackers stole $6.3 billion from Binance in 20 minutes", titles)
        # The mixed card used the Cuba URL; the clean Cuba card shares that URL and
        # is treated as a duplicate once Binance is promoted, or kept if lead dropped.
        html = render_email(shaped)
        block = html.split('id="seconds"', 1)[1].split('id="story"', 1)[0]
        # Binance headline must not sit above the Cuba summary / Bloomberg chip.
        binance_at = block.index("Hackers stole")
        slice_end = len(block)
        if "Allies criticize" in block:
            slice_end = block.index("Allies criticize")
        binance_slice = block[binance_at:slice_end]
        self.assertNotIn("France, the UK, Germany, and Mexico", binance_slice)
        self.assertNotIn("via Bloomberg Businessweek", binance_slice)
        self.assertIn("via Crypto Wire", binance_slice)

    def test_fail_safe_keeps_cards_when_too_many_would_drop(self) -> None:
        item = _item(
            "m1-l1",
            title="A quiet harbor note",
            excerpt="The harbor desk filed a short note about docks.",
            url="https://harbor-daily.example/docks",
        )
        # Titles and summaries about unrelated topics so every card fails overlap.
        bad = [
            _story(
                title=f"Unrelated headline number {index} about satellites",
                summary=f"A summary about orchards and rainfall count {index}.",
                url=f"https://harbor-daily.example/docks-{index}",
                item_id="m1-l1",
            )
            for index in range(1, 4)
        ]
        # Give each a unique URL not in the feed so they fail url_not_in_feed.
        brief = Brief(
            synthetic=False,
            title="the gist",
            edition="Tuesday",
            edition_date=date(2026, 12, 30),
            read_time_minutes=3,
            opening_note="",
            top_lines=(),
            lead_story=bad[0],
            sections=(Section(name="Notes", stories=tuple(bad[1:])),),
            public_demo=False,
        )
        feed = NewsletterFeed(
            synthetic=False, edition_date=date(2026, 12, 30), items=(item,)
        )
        with self.assertLogs("newsletter_brief", level="ERROR") as logs:
            shaped = enforce_consistency(brief, feed)
        self.assertTrue(any("near-empty brief" in line for line in logs.output))
        self.assertEqual(FAIL_SAFE_DROP_RATIO, 0.4)
        self.assertEqual(shaped.lead_story.title, bad[0].title)
        self.assertEqual(len(shaped.sections[0].stories), 2)

    def test_duplicate_urls_and_empty_summaries_are_dropped(self) -> None:
        item = _item(
            "m1-l1",
            title="Library budget vote is on Thursday",
            excerpt="The council votes on the library budget on Thursday.",
            url="https://harbor-daily.example/library-vote",
            publication="Harbor Daily",
        )
        lead = _story(
            title="Library budget vote is on Thursday",
            summary="The council votes on the library budget on Thursday.",
            url=item.source_url,
            label="Harbor Daily",
            item_id="m1-l1",
        )
        dup = _story(
            title="Library budget vote is on Thursday",
            summary="The council votes on the library budget on Thursday.",
            url=item.source_url,
            label="Harbor Daily",
            item_id="m1-l1",
        )
        empty = _story(
            title="River gauge crossed its winter line",
            summary="   ",
            url="https://harbor-daily.example/river",
            item_id="m2-l1",
        )
        brief = Brief(
            synthetic=False,
            title="the gist",
            edition="Wednesday",
            edition_date=date(2026, 11, 18),
            read_time_minutes=3,
            opening_note="",
            top_lines=("Library budget vote is on Thursday",),
            fact_item_ids=("m1-l1",),
            lead_story=lead,
            sections=(Section(name="City", stories=(dup, empty)),),
            public_demo=False,
        )
        feed = NewsletterFeed(
            synthetic=False,
            edition_date=date(2026, 11, 18),
            items=(item,),
        )
        with self.assertLogs("newsletter_brief", level="WARNING") as logs:
            shaped = enforce_consistency(brief, feed)
        joined = " ".join(logs.output)
        self.assertIn("duplicate_url", joined)
        self.assertIn("empty_summary", joined)
        self.assertEqual((), shaped.sections)
        self.assertEqual(shaped.lead_story.item_id, "m1-l1")


class EmailBindingRegressionTests(unittest.TestCase):
    def test_index_fallback_no_longer_pairs_binance_headline_with_cuba_summary(self) -> None:
        """Reproduce the reader bug: facts in one order, cards in another.

        Vague facts share no tokens with the cards, which used to trigger
        index pairing and put the Binance headline over the Cuba summary.
        """

        binance = _story(
            title="Hackers stole $6.3 billion from Binance in 20 minutes",
            summary="Attackers drained exchange wallets in minutes according to the letter.",
            url="https://crypto-wire.example/binance-hack",
            label="Crypto Wire",
            item_id="m1-l1",
            key_fact="$6.3 billion stolen",
            why="Large exchange losses can shake crypto markets.",
        )
        cuba = _story(
            title="Allies criticize a Cuba policy shift",
            summary=(
                "France, the UK, Germany, and Mexico criticized the move, while US "
                "and European bonds fell on fears of escalation and higher government spending."
            ),
            url="https://bloomberg.example/cuba-policy",
            label="Bloomberg Businessweek",
            item_id="m2-l1",
            key_fact="Four countries criticized the move",
            why="Allied criticism raises the diplomatic cost of the policy.",
        )
        brief = Brief(
            synthetic=False,
            title="the gist",
            edition="Tuesday",
            edition_date=date(2026, 12, 30),
            read_time_minutes=4,
            opening_note="",
            # Intentionally vague: no token overlap with either card.
            top_lines=(
                "A major vault was emptied overnight",
                "Four capitals issued a joint rebuke",
            ),
            fact_item_ids=(),
            lead_story=cuba,
            sections=(Section(name="Crypto", stories=(binance,)),),
            public_demo=False,
        )
        html = render_email(brief)
        self.assertIn('id="seconds"', html)
        block = html.split('id="seconds"', 1)[1].split('id="story"', 1)[0]
        # Safe fallback uses each card's own title, never the unbound vague facts.
        self.assertNotIn("A major vault was emptied overnight", block)
        self.assertIn("Hackers stole $6.3 billion from Binance", block)
        binance_at = block.index("Hackers stole $6.3 billion from Binance")
        binance_slice = block[binance_at:].split("Allies criticize", 1)[0]
        self.assertNotIn("France, the UK, Germany, and Mexico", binance_slice)
        self.assertNotIn("via Bloomberg Businessweek", binance_slice)
        self.assertIn("via Crypto Wire", binance_slice)

    def test_fact_item_ids_bind_headline_to_the_right_card(self) -> None:
        binance = _story(
            title="Hackers stole $6.3 billion from Binance in 20 minutes",
            summary="Attackers drained exchange wallets in minutes according to the letter.",
            url="https://crypto-wire.example/binance-hack",
            label="Crypto Wire",
            item_id="m1-l1",
            key_fact="$6.3 billion stolen",
            why="Large exchange losses can shake crypto markets.",
        )
        cuba = _story(
            title="Allies criticize a Cuba policy shift",
            summary=(
                "France, the UK, Germany, and Mexico criticized the move, while US "
                "and European bonds fell on fears of escalation and higher government spending."
            ),
            url="https://bloomberg.example/cuba-policy",
            label="Bloomberg Businessweek",
            item_id="m2-l1",
            key_fact="Four countries criticized the move",
            why="Allied criticism raises the diplomatic cost of the policy.",
        )
        brief = Brief(
            synthetic=False,
            title="the gist",
            edition="Tuesday",
            edition_date=date(2026, 12, 30),
            read_time_minutes=4,
            opening_note="",
            top_lines=(
                "Hackers stole $6.3 billion from Binance in 20 minutes",
                "Allies criticize a Cuba policy shift",
            ),
            # Facts intentionally ordered opposite the lead/section order.
            fact_item_ids=("m1-l1", "m2-l1"),
            lead_story=cuba,
            sections=(Section(name="Crypto", stories=(binance,)),),
            public_demo=False,
        )
        html = render_email(brief)
        block = html.split('id="seconds"', 1)[1].split('id="story"', 1)[0]
        binance_at = block.index("Hackers stole $6.3 billion from Binance")
        cuba_at = block.index("Allies criticize a Cuba policy shift")
        self.assertLess(binance_at, cuba_at)
        binance_slice = block[binance_at:cuba_at]
        self.assertIn("via Crypto Wire", binance_slice)
        self.assertNotIn("via Bloomberg Businessweek", binance_slice)
        self.assertNotIn("France, the UK, Germany, and Mexico", binance_slice)


if __name__ == "__main__":
    unittest.main()
