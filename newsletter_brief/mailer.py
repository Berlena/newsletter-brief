"""Send the finished brief to yourself. SMTP uses the mailbox app password."""

from __future__ import annotations

import json
import smtplib
import urllib.request
from collections.abc import Callable
from contextlib import AbstractContextManager
from datetime import date
from email.message import EmailMessage
from email.utils import formataddr
from typing import Any

from newsletter_brief.email_html import glance_lines
from newsletter_brief.models import Brief

class DeliveryError(RuntimeError):
    """Raised when the brief could not be sent. The message does not include secrets."""


_SUBJECT_LIMIT = 92
_SUBJECT_GAP = " · "
_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


SmtpFactory = Callable[[str, int], AbstractContextManager[smtplib.SMTP]]
ResendOpener = Callable[..., Any]
RESEND_URL = "https://api.resend.com/emails"
RESEND_BROADCAST_URL = "https://api.resend.com/broadcasts"
RESEND_UNSUBSCRIBE_URL = "{{{RESEND_UNSUBSCRIBE_URL}}}"
_RESEND_TEXT = "Your brief is in the HTML part of this message."
_BROADCAST_TEXT = (
    "Your brief is in the HTML part of this message.\n"
    f"Unsubscribe: {RESEND_UNSUBSCRIBE_URL}"
)


def _connect(host: str, port: int) -> smtplib.SMTP:
    if port == 465:
        return smtplib.SMTP_SSL(host, port, timeout=30)
    return smtplib.SMTP(host, port, timeout=30)


def _subject_date(day: date) -> str:
    return f"{day.day} {_MONTHS[day.month - 1]} {day.year}"


def subject_line(brief: Brief, *, title: str) -> str:
    """Join the short headlines until about 92 characters.

    The 30-second lines come first. With none of those, the big-story headline
    and the section headlines are used. An empty brief falls back to the title
    and the edition date. A first line that is itself too long is cut with an
    ellipsis.
    """

    cleaned_title = " ".join(title.split())
    stamp = _subject_date(brief.edition_date)
    fallback = f"{cleaned_title} · {stamp}" if cleaned_title else stamp
    headlines = glance_lines(brief)
    if not headlines:
        return fallback
    first = headlines[0]
    if len(first) > _SUBJECT_LIMIT:
        cut = first[: _SUBJECT_LIMIT - 1].rstrip()
        return (cut or first[: _SUBJECT_LIMIT - 1]) + "…"
    chosen = [first]
    used = len(first)
    for headline in headlines[1:]:
        extra = len(_SUBJECT_GAP) + len(headline)
        if used + extra > _SUBJECT_LIMIT:
            break
        chosen.append(headline)
        used += extra
    return _SUBJECT_GAP.join(chosen)


def from_header(sender_name: str, sender_email: str) -> str:
    """Format ``Name <address>`` so the inbox shows the brief, not the raw mailbox."""

    return formataddr((" ".join(sender_name.split()), sender_email), charset="utf-8")


def _without_breaks(value: str) -> str:
    return value.replace("\r", " ").replace("\n", " ")


def resend_from(sender_name: str, sender_email: str) -> str:
    """Plain UTF-8 ``Name <address>`` for Resend JSON. No RFC 2047 encoding."""

    name = " ".join(_without_breaks(sender_name).split())
    address = "".join(_without_breaks(sender_email).split())
    if name:
        return f"{name} <{address}>"
    return address


def _resend_open(opener: ResendOpener | Any | None, request: urllib.request.Request) -> Any:
    if opener is None:
        return urllib.request.urlopen(request, timeout=30)
    open_method = getattr(opener, "open", None)
    if callable(open_method):
        return open_method(request, timeout=30)
    return opener(request, timeout=30)


def send_brief_resend(
    *,
    api_key: str,
    from_email: str,
    recipient: str,
    subject: str,
    html: str,
    sender_name: str = "",
    bcc: tuple[str, ...] = (),
    opener: ResendOpener | Any | None = None,
) -> None:
    payload: dict[str, object] = {
        "from": resend_from(sender_name, from_email),
        "to": [recipient],
        "subject": subject,
        "html": html,
        "text": _RESEND_TEXT,
    }
    if bcc:
        payload["bcc"] = list(bcc)
    request = urllib.request.Request(
        RESEND_URL,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": "newsletter-brief",
        },
        method="POST",
    )
    try:
        with _resend_open(opener, request) as response:
            status = getattr(response, "status", 200)
            if not isinstance(status, int) or status < 200 or status >= 300:
                raise DeliveryError("sending the brief failed")
    except DeliveryError:
        raise
    except Exception:
        raise DeliveryError("sending the brief failed") from None


def send_brief_broadcast(
    *,
    api_key: str,
    from_email: str,
    segment_id: str,
    subject: str,
    html: str,
    sender_name: str = "",
    name: str = "",
    opener: ResendOpener | Any | None = None,
) -> None:
    if not str(api_key or "").strip():
        raise DeliveryError("RESEND_API_KEY is required to send a broadcast")
    cleaned_segment = str(segment_id or "").strip()
    if not cleaned_segment:
        raise DeliveryError("segment_id is required to send a broadcast")
    edition_name = " ".join((name or subject).split()) or subject
    payload: dict[str, object] = {
        "segment_id": cleaned_segment,
        "from": resend_from(sender_name, from_email),
        "subject": subject,
        "html": html,
        "text": _BROADCAST_TEXT,
        "name": edition_name,
        "send": True,
    }
    request = urllib.request.Request(
        RESEND_BROADCAST_URL,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": "newsletter-brief",
        },
        method="POST",
    )
    try:
        with _resend_open(opener, request) as response:
            status = getattr(response, "status", 200)
            if not isinstance(status, int) or status < 200 or status >= 300:
                raise DeliveryError("sending the brief failed")
    except DeliveryError:
        raise
    except Exception:
        raise DeliveryError("sending the brief failed") from None


def send_brief(
    *,
    host: str,
    port: int,
    user: str,
    password: str,
    recipient: str,
    subject: str,
    html: str,
    client_factory: SmtpFactory | None = None,
    bcc: tuple[str, ...] = (),
    sender_name: str = "",
) -> None:
    message = EmailMessage()
    message["From"] = from_header(sender_name, user)
    message["To"] = recipient
    if bcc:
        # Bcc stays off the copies people see. The SMTP client uses it for the envelope.
        message["Bcc"] = ", ".join(bcc)
    message["Subject"] = subject
    message.set_content("Your brief is in the HTML part of this message.")
    message.add_alternative(html, subtype="html")
    factory = client_factory or _connect
    try:
        with factory(host, port) as smtp:
            smtp.debuglevel = 0
            if port != 465:
                smtp.ehlo()
                smtp.starttls()
                smtp.ehlo()
            smtp.login(user, password)
            smtp.send_message(message)
    except DeliveryError:
        raise
    except Exception:
        raise DeliveryError("sending the brief failed") from None
