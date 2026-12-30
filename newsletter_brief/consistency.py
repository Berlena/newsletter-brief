"""Pre-send checks that keep headline, summary, link, and source on one story.

The live model returns stories and a separate facts list. Without a shared
item id, a wrong URL on a card or an index-paired 30-second line can mix
fields from different input items. This module binds each card to one feed
item and drops (or, when too many would vanish, refuses to gut) mismatches.
"""

from __future__ import annotations

import logging
import re
from dataclasses import replace

from newsletter_brief.models import Brief, NewsletterFeed, NewsletterItem, Section, Story

LOGGER = logging.getLogger("newsletter_brief")

# If more than this share of story cards fail the check, keep the original
# cards and log a loud warning instead of shipping a near-empty brief.
FAIL_SAFE_DROP_RATIO = 0.4

# Minimum content-token overlap between a card field and its source item
# (or between a headline and its paired summary) before we treat them as
# the same story. Two shared tokens avoids weak single-word false positives
# such as "four" or "move".
_MIN_FIELD_OVERLAP = 2
_MIN_HEADLINE_SUMMARY_OVERLAP = 2

_WORD = re.compile(r"[a-z0-9]+(?:\.[0-9]+)?", re.IGNORECASE)
_STOPWORDS = frozenset(
    """
    a an the of to and or in on for by with is are was were be been being
    it this that its from as at into than then so if not no but about
    over after before their his her they them you your we our
    said says say will can could may might has have had does did do
    new more most other also just only into over under again further
    """.split()
)


def _tokens(text: str) -> set[str]:
    found: set[str] = set()
    for match in _WORD.finditer(text):
        word = match.group(0).casefold()
        if word in _STOPWORDS or len(word) < 4:
            continue
        if len(word) > 4 and word.endswith("s") and not word.endswith("ss"):
            stem = word[:-1]
            if len(stem) >= 4:
                word = stem
        found.add(word)
    return found


def _overlap(left: str, right: str) -> int:
    return len(_tokens(left) & _tokens(right))


def _item_blob(item: NewsletterItem) -> str:
    return " ".join(
        part for part in (item.title, item.excerpt, item.publication, item.topic) if part
    )


def _norm_url(url: str) -> str:
    return url.strip().rstrip("/").casefold()


def _all_stories(brief: Brief) -> list[Story]:
    return [brief.lead_story, *(story for section in brief.sections for story in section.stories)]


def resolve_item(
    story: Story,
    by_id: dict[str, NewsletterItem],
    by_url: dict[str, NewsletterItem],
) -> NewsletterItem | None:
    """Map a story to exactly one feed item via item_id, else source_url."""

    if story.item_id:
        item = by_id.get(story.item_id)
        if item is None:
            return None
        if story.source_url and _norm_url(story.source_url) != _norm_url(item.source_url):
            return None
        return item
    if story.source_url:
        return by_url.get(_norm_url(story.source_url))
    return None


def fields_match_item(story: Story, item: NewsletterItem) -> bool:
    """True when the headline and summary both belong to this source item."""

    blob = _item_blob(item)
    if not story.summary.strip():
        return False
    title_ok = _overlap(story.title, blob) >= _MIN_FIELD_OVERLAP or _overlap(
        story.title, item.title
    ) >= _MIN_FIELD_OVERLAP
    summary_ok = _overlap(story.summary, blob) >= _MIN_FIELD_OVERLAP
    # A rewritten headline can share few tokens with a teaser title; require
    # the summary to ground in the excerpt, and the title to agree with either
    # the item or the summary (so title+summary stay one story).
    if not summary_ok:
        return False
    if title_ok:
        return True
    return _overlap(story.title, story.summary) >= _MIN_HEADLINE_SUMMARY_OVERLAP


def headline_matches_story(headline: str, story: Story) -> bool:
    """True when a 30-second line and a story card describe the same item."""

    if not headline.strip() or not story.summary.strip():
        return False
    blob = " ".join(
        part
        for part in (story.title, story.summary, story.key_fact, story.why_it_matters)
        if part
    )
    if _overlap(headline, blob) >= _MIN_FIELD_OVERLAP:
        return True
    return _overlap(headline, story.summary) >= _MIN_HEADLINE_SUMMARY_OVERLAP


def _drop_reason(
    story: Story,
    item: NewsletterItem | None,
    *,
    seen_urls: set[str],
) -> str | None:
    """Return a short drop reason, or None when the story may stay."""

    if not story.summary.strip():
        return "empty_summary"
    url_key = _norm_url(story.source_url)
    if url_key and url_key in seen_urls:
        return "duplicate_url"
    if item is None:
        if story.item_id:
            return "unknown_item_id"
        if story.source_url:
            return "url_not_in_feed"
        return "no_source"
    if story.item_id and story.item_id != item.item_id:
        return "item_id_mismatch"
    if not fields_match_item(story, item):
        return "fields_mismatch"
    return None


def check_story(story: Story, feed: NewsletterFeed) -> tuple[bool, str]:
    """Return (ok, reason). reason is empty when ok."""

    by_id = {item.item_id: item for item in feed.items if item.item_id}
    by_url = {_norm_url(item.source_url): item for item in feed.items if item.source_url}
    item = resolve_item(story, by_id, by_url)
    reason = _drop_reason(story, item, seen_urls=set())
    if reason:
        return False, reason
    return True, ""


def _with_item_id(story: Story, item: NewsletterItem | None) -> Story:
    if item is None or story.item_id:
        return story
    return replace(story, item_id=item.item_id)


def _filter_facts(brief: Brief) -> Brief:
    """Keep 30-second lines that still point at a surviving story."""

    lines = list(brief.top_lines)
    ids = list(brief.fact_item_ids)
    if not lines:
        return brief
    if len(ids) < len(lines):
        ids = ids + [""] * (len(lines) - len(ids))
    else:
        ids = ids[: len(lines)]

    by_id = {
        story.item_id: story
        for story in _all_stories(brief)
        if story.item_id
    }
    kept_lines: list[str] = []
    kept_ids: list[str] = []
    for line, item_id in zip(lines, ids):
        text = " ".join(line.split())
        if not text:
            continue
        if item_id:
            story = by_id.get(item_id)
            if story is None:
                LOGGER.warning(
                    "consistency: dropped fact for missing item_id=%s",
                    item_id,
                )
                continue
            if not headline_matches_story(text, story):
                LOGGER.warning(
                    "consistency: dropped fact/story mismatch item_id=%s",
                    item_id,
                )
                continue
            kept_lines.append(text)
            kept_ids.append(item_id)
            continue
        matches = [
            story
            for story in _all_stories(brief)
            if headline_matches_story(text, story)
        ]
        if len(matches) != 1:
            LOGGER.warning("consistency: dropped unbound fact with no unique story")
            continue
        kept_lines.append(text)
        kept_ids.append(matches[0].item_id)
    return replace(brief, top_lines=tuple(kept_lines), fact_item_ids=tuple(kept_ids))


def _soft_clean(brief: Brief, feed: NewsletterFeed) -> Brief:
    """Fail-safe path: only drop empty summaries and duplicate URLs."""

    by_id = {item.item_id: item for item in feed.items if item.item_id}
    by_url = {_norm_url(item.source_url): item for item in feed.items if item.source_url}
    lead = _with_item_id(brief.lead_story, resolve_item(brief.lead_story, by_id, by_url))
    seen = {_norm_url(lead.source_url)} if lead.source_url else set()
    sections: list[Section] = []
    for section in brief.sections:
        stories: list[Story] = []
        for story in section.stories:
            if not story.summary.strip():
                LOGGER.warning(
                    "consistency: dropped empty_summary item_id=%s",
                    story.item_id or "-",
                )
                continue
            url_key = _norm_url(story.source_url)
            if url_key and url_key in seen:
                LOGGER.warning(
                    "consistency: dropped duplicate_url item_id=%s",
                    story.item_id or "-",
                )
                continue
            fixed = _with_item_id(story, resolve_item(story, by_id, by_url))
            if url_key:
                seen.add(url_key)
            stories.append(fixed)
        if stories:
            sections.append(Section(name=section.name, stories=tuple(stories)))
    return _filter_facts(replace(brief, lead_story=lead, sections=tuple(sections)))


def enforce_consistency(
    brief: Brief,
    feed: NewsletterFeed,
    *,
    drop_ratio_limit: float = FAIL_SAFE_DROP_RATIO,
) -> Brief:
    """Drop cross-story field mixes before the brief is rendered or sent.

    Each surviving card must map to one feed item, carry a non-empty summary,
    use a unique source_url, and show title/summary overlap with that item.
    Facts that name an item_id must point at a surviving card; unbound or
    mismatched facts are dropped.

    If more than ``drop_ratio_limit`` of the original cards would be removed,
    the story set is left largely unchanged (fail-safe) and a loud warning is
    logged. Empty summaries and duplicate URLs are still cleaned in that mode.
    """

    by_id = {item.item_id: item for item in feed.items if item.item_id}
    by_url = {_norm_url(item.source_url): item for item in feed.items if item.source_url}

    # Evaluate lead, then each section card in order.
    slots: list[tuple[str, str | None, Story, str | None]] = []
    # (kind, section_name, fixed_story, reason)
    seen_urls: set[str] = set()

    lead_item = resolve_item(brief.lead_story, by_id, by_url)
    lead_fixed = _with_item_id(brief.lead_story, lead_item)
    lead_reason = _drop_reason(lead_fixed, lead_item, seen_urls=seen_urls)
    if lead_reason is None and lead_fixed.source_url:
        seen_urls.add(_norm_url(lead_fixed.source_url))
    slots.append(("lead", None, lead_fixed, lead_reason))

    for section in brief.sections:
        for story in section.stories:
            item = resolve_item(story, by_id, by_url)
            fixed = _with_item_id(story, item)
            reason = _drop_reason(fixed, item, seen_urls=seen_urls)
            if reason is None and fixed.source_url:
                seen_urls.add(_norm_url(fixed.source_url))
            slots.append(("card", section.name, fixed, reason))

    failed = [(story, reason) for _kind, _name, story, reason in slots if reason]
    total = len(slots)
    drop_count = len(failed)
    fail_safe = total > 0 and (drop_count / total) > drop_ratio_limit

    if fail_safe and drop_count:
        LOGGER.error(
            "consistency: %s/%s stories failed checks; keeping cards to avoid a "
            "near-empty brief (limit=%s). reasons=%s",
            drop_count,
            total,
            drop_ratio_limit,
            ",".join(sorted({reason for _story, reason in failed if reason})),
        )
        return _soft_clean(brief, feed)

    for story, reason in failed:
        LOGGER.warning(
            "consistency: dropped %s item_id=%s",
            reason,
            story.item_id or "-",
        )

    survivors = [(kind, name, story) for kind, name, story, reason in slots if reason is None]
    if not survivors:
        LOGGER.error("consistency: every story failed; leaving the lead in place")
        lead = brief.lead_story
        if not lead.summary.strip():
            lead = replace(
                lead,
                summary="The source item could not be checked cleanly.",
            )
        return _filter_facts(replace(brief, lead_story=lead, sections=()))

    lead = next((story for kind, _name, story in survivors if kind == "lead"), None)
    if lead is None:
        lead = survivors[0][2]
        survivors = survivors[1:]

    sections: list[Section] = []
    current_name = None
    current_stories: list[Story] = []
    for kind, name, story in survivors:
        if kind == "lead" or story is lead:
            continue
        if name != current_name:
            if current_stories and current_name is not None:
                sections.append(Section(name=current_name, stories=tuple(current_stories)))
            current_name = name or "More"
            current_stories = [story]
        else:
            current_stories.append(story)
    if current_stories and current_name is not None:
        sections.append(Section(name=current_name, stories=tuple(current_stories)))

    shaped = replace(brief, lead_story=lead, sections=tuple(sections))
    return _filter_facts(shaped)
