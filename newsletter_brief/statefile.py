"""Local memory of recent headlines, links, and days a brief was already sent."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

from newsletter_brief.models import NewsletterItem
from newsletter_brief.prefilter import headline_key


class StateError(RuntimeError):
    """Raised when the state file cannot be trusted. The run stops."""


# Message-IDs outlive the headline window. Lena reads with unread_only off,
# so the same letter stays in the mailbox for the whole lookback.
_MESSAGE_ID_DAYS = 21


@dataclass
class Memory:
    seen: list[dict[str, str]]
    sent: list[str]
    message_ids: list[dict[str, str]]

    def already_sent(self, day: date) -> bool:
        return day.isoformat() in self.sent


def _message_entries(raw: object) -> list[dict[str, str]]:
    if not isinstance(raw, list):
        raise StateError("state file message_ids is not usable")
    found: list[dict[str, str]] = []
    for entry in raw:
        if not isinstance(entry, dict):
            continue
        day = str(entry.get("day", ""))
        message_id = str(entry.get("id", "")).strip().casefold()
        if day and message_id:
            found.append({"day": day, "id": message_id})
    return found


def load_memory(path: Path) -> Memory:
    if not path.exists():
        return Memory(seen=[], sent=[], message_ids=[])
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise StateError(f"could not read the state file {path.name}") from exc
    if not isinstance(raw, dict):
        raise StateError(f"state file {path.name} is not a table")
    seen_raw = raw.get("seen", [])
    sent_raw = raw.get("sent", [])
    if not isinstance(seen_raw, list) or not isinstance(sent_raw, list):
        raise StateError(f"state file {path.name} is not usable")
    if "message_ids" in raw and not isinstance(raw.get("message_ids"), list):
        raise StateError(f"state file {path.name} is not usable")
    seen: list[dict[str, str]] = []
    for entry in seen_raw:
        if not isinstance(entry, dict):
            continue
        day = str(entry.get("day", ""))
        title = str(entry.get("title", ""))
        url = str(entry.get("url", ""))
        if day and (title or url):
            seen.append({"day": day, "title": title, "url": url})
    sent = [str(item) for item in sent_raw if isinstance(item, str)]
    return Memory(seen=seen, sent=sent, message_ids=_message_entries(raw.get("message_ids", [])))


def _fresh(entries: list[dict[str, str]], *, today: date, days: int) -> list[dict[str, str]]:
    earliest = today - timedelta(days=days)
    kept: list[dict[str, str]] = []
    for entry in entries:
        try:
            day = date.fromisoformat(entry["day"])
        except ValueError:
            continue
        if day >= earliest:
            kept.append(entry)
    return kept


def drop_seen(
    items: list[NewsletterItem],
    memory: Memory,
    *,
    today: date,
    days: int,
) -> list[NewsletterItem]:
    recent = _fresh(memory.seen, today=today, days=days)
    urls = {entry["url"] for entry in recent if entry.get("url")}
    titles = {entry["title"] for entry in recent if entry.get("title")}
    message_ids = {
        entry["id"]
        for entry in _fresh(memory.message_ids, today=today, days=max(days, _MESSAGE_ID_DAYS))
        if entry.get("id")
    }
    kept: list[NewsletterItem] = []
    for item in items:
        key = headline_key(item.title)
        message_id = item.message_id.strip().casefold()
        if message_id and message_id in message_ids:
            continue
        if item.source_url in urls or (key and key in titles):
            continue
        kept.append(item)
    return kept


def remember(
    memory: Memory,
    items: list[NewsletterItem],
    titles: list[str],
    *,
    today: date,
    days: int,
    sent: bool,
) -> None:
    day = today.isoformat()
    for item in items:
        memory.seen.append(
            {
                "day": day,
                "title": headline_key(item.title),
                "url": item.source_url,
            }
        )
    for title in titles:
        key = headline_key(title)
        if key:
            memory.seen.append({"day": day, "title": key, "url": ""})
    known_ids = {entry["id"] for entry in memory.message_ids}
    for item in items:
        message_id = item.message_id.strip().casefold()
        if message_id and message_id not in known_ids:
            memory.message_ids.append({"day": day, "id": message_id})
            known_ids.add(message_id)
    memory.seen = _fresh(memory.seen, today=today, days=days)
    memory.message_ids = _fresh(
        memory.message_ids, today=today, days=max(days, _MESSAGE_ID_DAYS)
    )
    if sent and day not in memory.sent:
        memory.sent.append(day)
    earliest = today - timedelta(days=max(days, 14))
    memory.sent = [
        item
        for item in memory.sent
        if _is_on_or_after(item, earliest)
    ]


def _is_on_or_after(value: str, earliest: date) -> bool:
    try:
        return date.fromisoformat(value) >= earliest
    except ValueError:
        return False


def save_memory(path: Path, memory: Memory) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "seen": memory.seen,
        "sent": memory.sent,
        "message_ids": memory.message_ids,
    }
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def local_day(moment: datetime) -> date:
    if moment.tzinfo is None:
        moment = moment.astimezone()
    else:
        moment = moment.astimezone()
    return moment.date()
