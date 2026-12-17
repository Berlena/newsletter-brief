"""Send the finished brief to yourself. Uses the same app password as the mailbox."""

from __future__ import annotations

import smtplib
from collections.abc import Callable
from contextlib import AbstractContextManager
from datetime import date
from email.message import EmailMessage
from email.utils import formataddr

from newsletter_brief.email_html import BLINK_SRC, glance_lines, mascot_files
from newsletter_brief.models import Brief

class DeliveryError(RuntimeError):
    """Raised when the brief could not be sent. The message does not include secrets."""


_SUBJECT_LIMIT = 92
_SUBJECT_GAP = " · "
_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


SmtpFactory = Callable[[str, int], AbstractContextManager[smtplib.SMTP]]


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
    if BLINK_SRC in html:
        html_part = message.get_body(preferencelist=("html",))
        if html_part is not None:
            for cid, path in mascot_files():
                html_part.add_related(
                    path.read_bytes(),
                    maintype="image",
                    subtype="gif",
                    cid=f"<{cid}>",
                    disposition="inline",
                    filename=path.name,
                )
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
