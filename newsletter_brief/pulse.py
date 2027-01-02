"""Hacker News and Reddit threads for the pulse strip.

Each source is optional. A rate limit or an outage leaves that source out and
does not stop the brief. Links point at the discussion page, not the outbound
article. Titles stay verbatim; nothing here goes through the model.
"""

from __future__ import annotations

import json
import logging
import re
from xml.etree import ElementTree

from defusedxml.ElementTree import ParseError
from defusedxml.ElementTree import fromstring as xml_fromstring

from newsletter_brief.http_get import HttpError, read_https
from newsletter_brief.models import PulseItem

LOGGER = logging.getLogger("newsletter_brief")

_SUBREDDIT = re.compile(r"^[A-Za-z0-9_]{2,21}$")
_HN = "https://hn.algolia.com/api/v1/search?tags=front_page&hitsPerPage={limit}"
_REDDIT_JSON = "https://www.reddit.com/r/{name}/hot.json?limit={limit}&raw_json=1"
_REDDIT_RSS = "https://www.reddit.com/r/{name}/hot/.rss?limit={limit}"


def fetch_pulse(
    *,
    hn: bool = True,
    hn_limit: int = 3,
    subreddits: tuple[str, ...] = ("LocalLLaMA", "MachineLearning"),
    per_subreddit: int = 2,
    min_score: int = 0,
    timeout: int = 8,
    get=None,
    max_items: int = 8,
) -> tuple[PulseItem, ...]:
    """Return the top threads that could be read. Missing sources are skipped."""

    found: list[PulseItem] = []
    if hn and hn_limit > 0:
        found.extend(_hn(limit=hn_limit, timeout=timeout, get=get))
    for name in subreddits:
        if len(found) >= max_items:
            break
        if _SUBREDDIT.fullmatch(name) is None:
            LOGGER.info("skipping reddit source with an unusual name")
            continue
        if per_subreddit <= 0:
            continue
        found.extend(
            _reddit(
                name=name,
                limit=per_subreddit,
                min_score=min_score,
                timeout=timeout,
                get=get,
            )
        )
    unique: list[PulseItem] = []
    seen: set[str] = set()
    for item in found:
        if item.url in seen:
            continue
        seen.add(item.url)
        unique.append(item)
        if len(unique) >= max_items:
            break
    return tuple(unique)


def _read(url: str, *, timeout: int, get) -> bytes:
    return read_https(
        url,
        timeout=timeout,
        max_bytes=1_000_000,
        accept="application/json, application/atom+xml, application/rss+xml, */*",
        get=get,
    )


def _hn(*, limit: int, timeout: int, get) -> list[PulseItem]:
    url = _HN.format(limit=max(1, min(limit, 20)))
    try:
        payload = json.loads(_read(url, timeout=timeout, get=get))
    except (HttpError, json.JSONDecodeError, UnicodeError, ValueError):
        LOGGER.info("hacker news was unavailable; the pulse strip continues without it")
        return []
    hits = payload.get("hits") if isinstance(payload, dict) else None
    if not isinstance(hits, list):
        LOGGER.info("hacker news returned nothing usable")
        return []
    items: list[PulseItem] = []
    for hit in hits:
        if not isinstance(hit, dict):
            continue
        title = str(hit.get("title") or "").strip()
        if not title:
            continue
        object_id = str(hit.get("objectID") or "").strip()
        if object_id.isdigit():
            link = f"https://news.ycombinator.com/item?id={object_id}"
        else:
            # Discussion id is required so the row links to the thread, not an article.
            continue
        points = _count(hit.get("points"))
        comments = _count(hit.get("num_comments"))
        items.append(
            PulseItem(
                source="Hacker News",
                title=title[:180],
                url=link[:500],
                points=points,
                comments=comments,
            )
        )
        if len(items) >= limit:
            break
    return items


def _reddit(
    *, name: str, limit: int, min_score: int, timeout: int, get
) -> list[PulseItem]:
    # Pull a wider page when filtering by score so quiet hours still fill the strip.
    page = limit if min_score <= 0 else max(limit, min(10, limit * 3))
    json_url = _REDDIT_JSON.format(name=name, limit=max(1, min(page, 10)))
    try:
        payload = json.loads(_read(json_url, timeout=timeout, get=get))
        items = _reddit_json(payload, name=name, limit=limit, min_score=min_score)
        if items:
            return items
    except (HttpError, json.JSONDecodeError, UnicodeError, ValueError):
        items = []
    if min_score > 0:
        # RSS has no scores; skip it rather than show unfiltered noise.
        LOGGER.info(
            "r/%s json was unavailable; skipping rss because min_score=%s",
            name,
            min_score,
        )
        return []
    rss_url = _REDDIT_RSS.format(name=name, limit=max(1, min(limit, 10)))
    try:
        data = _read(rss_url, timeout=timeout, get=get)
        return _reddit_rss(data, name=name, limit=limit)
    except (HttpError, ParseError, ElementTree.ParseError, UnicodeError, ValueError):
        LOGGER.info("r/%s was unavailable; the pulse strip continues without it", name)
        return []


def _reddit_json(
    payload: object, *, name: str, limit: int, min_score: int
) -> list[PulseItem]:
    if not isinstance(payload, dict):
        return []
    data = payload.get("data")
    children = data.get("children") if isinstance(data, dict) else None
    if not isinstance(children, list):
        return []
    items: list[PulseItem] = []
    for child in children:
        if not isinstance(child, dict):
            continue
        post = child.get("data")
        if not isinstance(post, dict):
            continue
        title = str(post.get("title") or "").strip()
        if not title or title.casefold() in {"[deleted]", "[removed]"}:
            continue
        points = _count(post.get("score"))
        if points < min_score:
            continue
        permalink = str(post.get("permalink") or "").strip()
        if permalink.startswith("/"):
            link = "https://www.reddit.com" + permalink
        else:
            # Prefer the comments page; fall back only when permalink is missing.
            link = str(post.get("url") or "").strip()
            if not link.startswith("https://"):
                continue
        items.append(
            PulseItem(
                source=f"r/{name}",
                title=title[:180],
                url=link[:500],
                points=points,
                comments=_count(post.get("num_comments")),
            )
        )
        if len(items) >= limit:
            break
    return items


def _reddit_rss(data: bytes, *, name: str, limit: int) -> list[PulseItem]:
    root = xml_fromstring(data)
    items: list[PulseItem] = []
    for node in root.iter():
        if _local(node.tag) != "entry":
            continue
        title = ""
        link = ""
        for child in list(node):
            local = _local(child.tag)
            if local == "title" and child.text:
                title = " ".join(child.text.split())
            elif local == "link":
                href = child.attrib.get("href", "")
                # Atom entries usually expose the comments page as the entry link.
                if href.startswith("https://") and not link:
                    link = href
        if not title or not link:
            continue
        items.append(
            PulseItem(source=f"r/{name}", title=title[:180], url=link[:500])
        )
        if len(items) >= limit:
            break
    return items


def _local(tag: str) -> str:
    if "}" in tag:
        return tag.rsplit("}", 1)[-1]
    return tag


def _count(value: object) -> int:
    if isinstance(value, bool) or value is None:
        return 0
    if isinstance(value, int):
        return max(0, value)
    if isinstance(value, float):
        return max(0, int(value))
    text = str(value).strip().replace(",", "")
    if text.isdigit():
        return int(text)
    return 0
