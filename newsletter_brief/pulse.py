"""Hacker News and Reddit threads for the pulse strip.

Each source is optional. A rate limit or an outage leaves that source out and
does not stop the brief. Links point at the discussion page, not the outbound
article. Titles stay verbatim; nothing here goes through the model.

Hacker News tries Algolia first, then the public Firebase feed when Algolia is
empty or unreachable. Reddit prefers application-only OAuth when
REDDIT_CLIENT_ID and REDDIT_CLIENT_SECRET are set (the path that works from
GitHub Actions); otherwise it tries anonymous JSON and, when min_score is 0,
RSS with a short pause between subreddits.
"""

from __future__ import annotations

import base64
import json
import logging
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from xml.etree import ElementTree

from defusedxml.ElementTree import ParseError
from defusedxml.ElementTree import fromstring as xml_fromstring

from newsletter_brief.http_get import HttpError, read_https
from newsletter_brief.models import PulseItem

LOGGER = logging.getLogger("newsletter_brief")

_SUBREDDIT = re.compile(r"^[A-Za-z0-9_]{2,21}$")
_UA = "web:newsletter-brief:v1.0 (personal newsletter digest)"
_HN = "https://hn.algolia.com/api/v1/search?tags=front_page&hitsPerPage={limit}"
_HN_FIREBASE_TOP = "https://hacker-news.firebaseio.com/v0/topstories.json"
_HN_FIREBASE_ITEM = "https://hacker-news.firebaseio.com/v0/item/{item_id}.json"
_REDDIT_JSON = "https://www.reddit.com/r/{name}/hot.json?limit={limit}&raw_json=1"
_REDDIT_OAUTH = "https://oauth.reddit.com/r/{name}/top?t=day&limit={limit}&raw_json=1"
_REDDIT_RSS = "https://www.reddit.com/r/{name}/top/.rss?t=day&limit={limit}"
_REDDIT_TOKEN = "https://www.reddit.com/api/v1/access_token"
_REDDIT_ID_ENV = "REDDIT_CLIENT_ID"
_REDDIT_SECRET_ENV = "REDDIT_CLIENT_SECRET"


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
    reddit_oauth_token: str | None = None,
) -> tuple[tuple[PulseItem, ...], tuple[str, ...]]:
    """Return the top threads that could be read, plus short status notes.

    Missing sources are skipped. Notes are safe to print in CI; they never
    include credentials.
    """

    notes: list[str] = []
    found: list[PulseItem] = []
    if hn and hn_limit > 0:
        found.extend(_hn(limit=hn_limit, timeout=timeout, get=get, notes=notes))
    token = reddit_oauth_token
    if token is None and subreddits and per_subreddit > 0:
        token = _reddit_token(timeout=timeout, get=get, notes=notes)
    first_reddit = True
    for name in subreddits:
        if len(found) >= max_items:
            break
        if _SUBREDDIT.fullmatch(name) is None:
            notes.append("pulse: skipped a reddit source with an unusual name")
            LOGGER.info("skipping reddit source with an unusual name")
            continue
        if per_subreddit <= 0:
            continue
        if not first_reddit and token is None and get is None:
            # Anonymous Reddit throttles rapid sequential subreddit requests.
            time.sleep(2)
        first_reddit = False
        found.extend(
            _reddit(
                name=name,
                limit=per_subreddit,
                min_score=min_score,
                timeout=timeout,
                get=get,
                token=token,
                notes=notes,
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
    notes.append(
        f"pulse: {sum(1 for i in unique if i.source == 'Hacker News')} hn, "
        f"{sum(1 for i in unique if i.source.startswith('r/'))} reddit"
    )
    return tuple(unique), tuple(notes)


def _read(
    url: str,
    *,
    timeout: int,
    get,
    extra_headers: dict[str, str] | None = None,
) -> bytes:
    return read_https(
        url,
        timeout=timeout,
        max_bytes=1_000_000,
        accept="application/json, application/atom+xml, application/rss+xml, */*",
        get=get,
        user_agent=_UA,
        extra_headers=extra_headers,
    )


def _hn(*, limit: int, timeout: int, get, notes: list[str]) -> list[PulseItem]:
    items = _hn_algolia(limit=limit, timeout=timeout, get=get)
    if items:
        return items
    notes.append("pulse: algolia empty or down; trying firebase hn")
    LOGGER.info("hacker news algolia was empty; trying firebase")
    items = _hn_firebase(limit=limit, timeout=timeout, get=get)
    if items:
        return items
    notes.append("pulse: hacker news unavailable")
    LOGGER.info("hacker news was unavailable; the pulse strip continues without it")
    return []


def _hn_algolia(*, limit: int, timeout: int, get) -> list[PulseItem]:
    url = _HN.format(limit=max(1, min(limit, 20)))
    try:
        payload = json.loads(_read(url, timeout=timeout, get=get))
    except (HttpError, json.JSONDecodeError, UnicodeError, ValueError):
        return []
    hits = payload.get("hits") if isinstance(payload, dict) else None
    if not isinstance(hits, list):
        return []
    items: list[PulseItem] = []
    for hit in hits:
        if not isinstance(hit, dict):
            continue
        title = str(hit.get("title") or "").strip()
        if not title:
            continue
        object_id = str(hit.get("objectID") or "").strip()
        if not object_id.isdigit():
            # Discussion id is required so the row links to the thread, not an article.
            continue
        items.append(
            PulseItem(
                source="Hacker News",
                title=title[:180],
                url=f"https://news.ycombinator.com/item?id={object_id}"[:500],
                points=_count(hit.get("points")),
                comments=_count(hit.get("num_comments")),
            )
        )
        if len(items) >= limit:
            break
    return items


def _hn_firebase(*, limit: int, timeout: int, get) -> list[PulseItem]:
    try:
        payload = json.loads(_read(_HN_FIREBASE_TOP, timeout=timeout, get=get))
    except (HttpError, json.JSONDecodeError, UnicodeError, ValueError):
        return []
    if not isinstance(payload, list):
        return []
    items: list[PulseItem] = []
    for raw_id in payload[: max(limit * 3, limit)]:
        if len(items) >= limit:
            break
        if not isinstance(raw_id, int):
            continue
        item_url = _HN_FIREBASE_ITEM.format(item_id=raw_id)
        try:
            raw = json.loads(_read(item_url, timeout=timeout, get=get))
        except (HttpError, json.JSONDecodeError, UnicodeError, ValueError):
            continue
        if not isinstance(raw, dict) or raw.get("type") != "story":
            continue
        title = str(raw.get("title") or "").strip()
        if not title:
            continue
        items.append(
            PulseItem(
                source="Hacker News",
                title=title[:180],
                url=f"https://news.ycombinator.com/item?id={raw_id}"[:500],
                points=_count(raw.get("score")),
                comments=_count(raw.get("descendants")),
            )
        )
    return items


def _reddit_token(*, timeout: int, get, notes: list[str]) -> str | None:
    client_id = os.environ.get(_REDDIT_ID_ENV, "").strip()
    client_secret = os.environ.get(_REDDIT_SECRET_ENV, "").strip()
    if not client_id or not client_secret:
        return None
    if get is not None:
        # Tests inject a token through reddit_oauth_token; live get mocks skip
        # the real token POST. Env present without an injected token means the
        # caller intends the live urllib path below.
        return None
    basic = base64.b64encode(f"{client_id}:{client_secret}".encode()).decode("ascii")
    body = urllib.parse.urlencode({"grant_type": "client_credentials"}).encode()
    request = urllib.request.Request(
        _REDDIT_TOKEN,
        data=body,
        method="POST",
        headers={
            "User-Agent": _UA,
            "Authorization": f"Basic {basic}",
            "Content-Type": "application/x-www-form-urlencoded",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read(10_000))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, UnicodeError, ValueError):
        notes.append("pulse: reddit oauth token failed; trying anonymous fetch")
        LOGGER.info("reddit oauth token failed; falling back to anonymous fetch")
        return None
    token = str(payload.get("access_token") or "").strip() if isinstance(payload, dict) else ""
    if not token:
        notes.append("pulse: reddit oauth token empty; trying anonymous fetch")
        return None
    notes.append("pulse: reddit oauth ok")
    return token


def _reddit(
    *,
    name: str,
    limit: int,
    min_score: int,
    timeout: int,
    get,
    token: str | None,
    notes: list[str],
) -> list[PulseItem]:
    # Pull a wider page when filtering by score so quiet hours still fill the strip.
    page = limit if min_score <= 0 else max(limit, min(10, limit * 3))
    if token:
        oauth_url = _REDDIT_OAUTH.format(name=name, limit=max(1, min(page, 10)))
        try:
            payload = json.loads(
                _read(
                    oauth_url,
                    timeout=timeout,
                    get=get,
                    extra_headers={"Authorization": f"bearer {token}"},
                )
            )
            items = _reddit_json(payload, name=name, limit=limit, min_score=min_score)
            if items:
                return items
        except (HttpError, json.JSONDecodeError, UnicodeError, ValueError):
            notes.append(f"pulse: r/{name} oauth fetch failed")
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
        notes.append(f"pulse: r/{name} json blocked; skipped rss (min_score={min_score})")
        LOGGER.info(
            "r/%s json was unavailable; skipping rss because min_score=%s",
            name,
            min_score,
        )
        return []
    rss_url = _REDDIT_RSS.format(name=name, limit=max(1, min(limit, 10)))
    try:
        data = _read(rss_url, timeout=timeout, get=get)
        items = _reddit_rss(data, name=name, limit=limit)
        if not items:
            notes.append(f"pulse: r/{name} rss empty")
        return items
    except (HttpError, ParseError, ElementTree.ParseError, UnicodeError, ValueError):
        notes.append(f"pulse: r/{name} unavailable")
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
    # Reddit sometimes returns an HTML wall instead of Atom; treat that as empty.
    if b"<html" in data[:200].casefold():
        return []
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
