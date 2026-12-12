"""Berlin event tickets from Luma mail and Luma links.

A ticket is emitted only when the message contains a lu.ma or luma.com event
URL. Macro dates such as a Fed meeting never become tickets.
"""

from __future__ import annotations

import re
from datetime import datetime
from email import message_from_bytes
from email.message import Message
from html import unescape
from urllib.parse import urlsplit

from newsletter_brief.inbox import clean_url, message_bodies
from newsletter_brief.models import LumaEvent

_LUMA_HOSTS = {"lu.ma", "www.lu.ma", "luma.com", "www.luma.com"}
_SKIP_SLUGS = {
    "unsubscribe",
    "privacy",
    "signin",
    "login",
    "signup",
    "settings",
    "home",
    "discover",
    "user",
    "calendar",
    "pricing",
    "help",
    "about",
}
_BERLIN = (
    "berlin",
    "mitte",
    "kreuzberg",
    "neukölln",
    "neukoelln",
    "prenzlauer",
    "friedrichshain",
    "charlottenburg",
    "schöneberg",
    "schoeneberg",
    "wedding",
    "moabit",
    "pankow",
    "lichtenberg",
    "treptow",
    "köpenick",
    "koepenick",
    "spandau",
    "reinickendorf",
)
_OTHER_CITIES = (
    "london",
    "paris",
    "munich",
    "münchen",
    "muenchen",
    "new york",
    "amsterdam",
    "zurich",
    "zürich",
    "zuerich",
    "vienna",
    "wien",
    "hamburg",
    "frankfurt",
    "lisbon",
    "dublin",
    "stockholm",
    "copenhagen",
    "madrid",
    "barcelona",
    "san francisco",
    "los angeles",
    "singapore",
    "tokyo",
)
_MONTHS = {
    "jan": 1,
    "january": 1,
    "feb": 2,
    "february": 2,
    "mar": 3,
    "march": 3,
    "apr": 4,
    "april": 4,
    "may": 5,
    "jun": 6,
    "june": 6,
    "jul": 7,
    "july": 7,
    "aug": 8,
    "august": 8,
    "sep": 9,
    "sept": 9,
    "september": 9,
    "oct": 10,
    "october": 10,
    "nov": 11,
    "november": 11,
    "dec": 12,
    "december": 12,
}
_MONTH_ABBR = ("", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
_WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
_NEIGHBORHOODS = tuple(word for word in _BERLIN if word != "berlin")
_URL = re.compile(r"https://(?:www\.)?(?:lu\.ma|luma\.com)/[^\s<>\"']+", re.IGNORECASE)
_TAG = re.compile(r"<[^>]+>")
_SUBJECT_NOISE = re.compile(
    r"^(?:you(?:'|’)re invited(?: to)?|invitation:|rsvp:|reminder:|event:)\s*",
    re.IGNORECASE,
)
_MONTH_PATTERN = (
    r"Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|"
    r"Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?"
)


def events_from_email(raw: bytes, *, berlin_only: bool = True) -> tuple[LumaEvent, ...]:
    """Read one message. Returns nothing when it is not a Luma invite."""

    if not raw or len(raw) > 2_000_000:
        return ()
    message = message_from_bytes(raw)
    plain, html = message_bodies(message)
    subject = _SUBJECT_NOISE.sub("", " ".join((message.get("Subject") or "").split())).strip()
    found = list(_events_from_ics(message, berlin_only=berlin_only, fallback_title=subject))
    found.extend(
        events_from_text(
            plain + "\n" + _html_text(html),
            berlin_only=berlin_only,
            fallback_title=subject,
            html=html,
        )
    )
    return _dedupe(found)


def events_from_text(
    text: str,
    *,
    berlin_only: bool = True,
    fallback_title: str = "",
    html: str = "",
) -> tuple[LumaEvent, ...]:
    """Pull tickets from already-decoded newsletter text."""

    if not text or "lu.ma" not in text.casefold() and "luma.com" not in text.casefold():
        return ()
    found: list[LumaEvent] = []
    for match in _URL.finditer(text):
        url = _event_url(match.group(0).rstrip(").,;]"))
        if url is None:
            continue
        window = text[max(0, match.start() - 500) : match.end() + 500]
        if not _keep(window, berlin_only=berlin_only):
            continue
        when = _date_in(window)
        if when is None:
            continue
        title = _link_title(html, url) or _title_near(window, fallback_title)
        if not title:
            continue
        category, accent = _category(title + " " + window)
        found.append(
            LumaEvent(
                title=title[:140],
                url=url,
                day=when.day,
                month=_MONTH_ABBR[when.month],
                when=_when_line(when, window),
                category=category,
                accent=accent,
            )
        )
    return _dedupe(found)


def _events_from_ics(
    message: Message,
    *,
    berlin_only: bool,
    fallback_title: str,
) -> list[LumaEvent]:
    chunks: list[str] = []
    for part in message.walk():
        kind = part.get_content_type()
        if kind not in {"text/calendar", "application/ics"}:
            continue
        payload = part.get_payload(decode=True)
        if isinstance(payload, bytes):
            chunks.append(payload.decode("utf-8", errors="replace"))
    if not chunks:
        return []
    return _events_from_calendar("\n".join(chunks), berlin_only=berlin_only, fallback_title=fallback_title)


def _events_from_calendar(
    text: str,
    *,
    berlin_only: bool,
    fallback_title: str,
) -> list[LumaEvent]:
    unfolded = _unfold_ics(text)
    found: list[LumaEvent] = []
    for block in re.findall(r"BEGIN:VEVENT(.*?)END:VEVENT", unfolded, flags=re.IGNORECASE | re.DOTALL):
        fields = _ics_fields(block)
        url = _event_url(fields.get("url", ""))
        if url is None:
            continue
        blob = " ".join(
            fields.get(name, "") for name in ("summary", "location", "description", "categories")
        )
        if not _keep(blob, berlin_only=berlin_only):
            continue
        when = _ics_when(fields.get("dtstart", ""))
        if when is None:
            when = _date_in(blob)
        if when is None:
            continue
        title = fields.get("summary", "").strip() or fallback_title
        title = _SUBJECT_NOISE.sub("", title).strip()
        if not title:
            continue
        category, accent = _category(title + " " + fields.get("categories", ""))
        found.append(
            LumaEvent(
                title=title[:140],
                url=url,
                day=when.day,
                month=_MONTH_ABBR[when.month],
                when=_when_line(when, fields.get("location", "")),
                category=category,
                accent=accent,
            )
        )
    return found


def _unfold_ics(text: str) -> str:
    return re.sub(r"\r?\n[ \t]", "", text)


def _ics_fields(block: str) -> dict[str, str]:
    found: dict[str, str] = {}
    for line in block.splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        name = key.split(";", 1)[0].strip().casefold()
        if name and name not in found:
            found[name] = value.strip()
    return found


def _ics_when(value: str) -> datetime | None:
    match = re.search(r"(\d{4})(\d{2})(\d{2})(?:T(\d{2})(\d{2}))?", value)
    if match is None:
        return None
    year, month, day, hour, minute = match.groups()
    try:
        return datetime(int(year), int(month), int(day), int(hour or 0), int(minute or 0))
    except ValueError:
        return None


def _event_url(raw: str) -> str | None:
    if not raw:
        return None
    cleaned = clean_url(raw.strip().strip("<>"))
    if cleaned is None:
        return None
    parsed = urlsplit(cleaned)
    host = (parsed.hostname or "").casefold()
    if host not in _LUMA_HOSTS:
        return None
    path = parsed.path.strip("/")
    if not path:
        return None
    slug = path.split("/", 1)[0].casefold()
    if slug in _SKIP_SLUGS:
        return None
    return cleaned


def _keep(text: str, *, berlin_only: bool) -> bool:
    if not berlin_only:
        return True
    lowered = text.casefold()
    if any(word in lowered for word in _BERLIN):
        return True
    if any(word in lowered for word in _OTHER_CITIES):
        return False
    return True


def _date_in(text: str) -> datetime | None:
    iso = re.search(r"\b(20\d{2})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2}))?", text)
    if iso:
        return _safe_date(*iso.groups())
    day_first = re.search(rf"\b(\d{{1,2}})\s+({_MONTH_PATTERN})\b(?:\s+(20\d{{2}}))?", text, re.IGNORECASE)
    if day_first:
        day, month_name, year = day_first.groups()
        return _from_parts(day, month_name, year, text[day_first.end() : day_first.end() + 24])
    month_first = re.search(rf"\b({_MONTH_PATTERN})\s+(\d{{1,2}})\b(?:\s+(20\d{{2}}))?", text, re.IGNORECASE)
    if month_first:
        month_name, day, year = month_first.groups()
        return _from_parts(day, month_name, year, text[month_first.end() : month_first.end() + 24])
    return None


def _month_number(name: str) -> int | None:
    key = name.casefold()
    if key in _MONTHS:
        return _MONTHS[key]
    return _MONTHS.get(key[:3])


def _from_parts(day: str, month_name: str, year: str | None, after: str) -> datetime | None:
    month = _month_number(month_name)
    if month is None:
        return None
    hour, minute = _clock(after)
    chosen_year = int(year) if year else datetime.now().year
    return _safe_date(
        str(chosen_year),
        f"{month:02d}",
        day,
        None if hour is None else f"{hour:02d}",
        None if minute is None else f"{minute:02d}",
    )


def _safe_date(
    year: str,
    month: str,
    day: str,
    hour: str | None,
    minute: str | None,
) -> datetime | None:
    try:
        return datetime(int(year), int(month), int(day), int(hour or 0), int(minute or 0))
    except ValueError:
        return None


def _clock(text: str) -> tuple[int | None, int | None]:
    match = re.search(r"\b(\d{1,2})[:.](\d{2})\s*(am|pm)?\b", text, re.IGNORECASE)
    if match is None:
        return None, None
    hour = int(match.group(1))
    minute = int(match.group(2))
    meridian = (match.group(3) or "").casefold()
    if meridian == "pm" and hour < 12:
        hour += 12
    if meridian == "am" and hour == 12:
        hour = 0
    if hour > 23 or minute > 59:
        return None, None
    return hour, minute


def _when_line(moment: datetime, text: str) -> str:
    hour, minute = moment.hour, moment.minute
    has_time = bool(hour or minute)
    if not has_time:
        found_hour, found_minute = _clock(text)
        if found_hour is not None and found_minute is not None:
            hour, minute = found_hour, found_minute
            has_time = True
    pieces = [_WEEKDAYS[moment.weekday()]]
    if has_time:
        pieces.append(f"{hour:02d}:{minute:02d}")
    neighborhood = _neighborhood(text)
    left = " ".join(pieces)
    if neighborhood:
        return f"{left} · {neighborhood}" if left else neighborhood
    return left


def _neighborhood(text: str) -> str:
    lowered = text.casefold()
    for word in _NEIGHBORHOODS:
        if word in lowered:
            if word in {"neukoelln", "neukölln"}:
                return "Neukölln"
            if word in {"schoeneberg", "schöneberg"}:
                return "Schöneberg"
            if word == "koepenick":
                return "Köpenick"
            return word[:1].upper() + word[1:]
    if "berlin" in lowered:
        return "Berlin"
    return ""


def _category(text: str) -> tuple[str, str]:
    lowered = text.casefold()
    if "fintech" in lowered or "finance" in lowered:
        return "Fintech", "fin"
    if "founder" in lowered:
        return "Founders", "vc"
    if re.search(r"\bvc\b", lowered) or "fund" in lowered:
        return "VC", "vc"
    if re.search(r"\bai\b", lowered) or "builder" in lowered or "agent" in lowered:
        label = "AI · Builders" if "builder" in lowered else "AI"
        return label, "ai"
    return "Berlin", "ber"


def _title_near(window: str, fallback: str) -> str:
    for line in window.splitlines():
        cleaned = " ".join(line.split())
        if len(cleaned) < 8 or "http" in cleaned.casefold():
            continue
        if cleaned.casefold().startswith("http"):
            continue
        noisy = _SUBJECT_NOISE.sub("", cleaned).strip(" -–—")
        if len(noisy) >= 8:
            return noisy
    return _SUBJECT_NOISE.sub("", fallback).strip()


def _link_title(html: str, url: str) -> str:
    if not html:
        return ""
    pattern = re.compile(
        r'<a\b[^>]*href=["\']' + re.escape(url) + r'["\'][^>]*>(.*?)</a>',
        re.IGNORECASE | re.DOTALL,
    )
    match = pattern.search(html)
    if match is None:
        return ""
    text = " ".join(_TAG.sub(" ", unescape(match.group(1))).split())
    if len(text) < 4 or text.casefold() in {"rsvp", "link", "here", "lu.ma"}:
        return ""
    return text


def _html_text(html: str) -> str:
    if not html:
        return ""
    return unescape(_TAG.sub(" ", html))


def _dedupe(events: list[LumaEvent]) -> tuple[LumaEvent, ...]:
    seen: set[str] = set()
    kept: list[LumaEvent] = []
    for event in events:
        if event.url in seen:
            continue
        seen.add(event.url)
        kept.append(event)
    return tuple(kept)
