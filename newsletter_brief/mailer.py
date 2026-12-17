"""Send the finished brief to yourself. Uses the same app password as the mailbox."""

from __future__ import annotations

import smtplib
from collections.abc import Callable
from contextlib import AbstractContextManager
from email.message import EmailMessage

from newsletter_brief.email_html import BLINK_SRC, mascot_files

class DeliveryError(RuntimeError):
    """Raised when the brief could not be sent. The message does not include secrets."""


SmtpFactory = Callable[[str, int], AbstractContextManager[smtplib.SMTP]]


def _connect(host: str, port: int) -> smtplib.SMTP:
    if port == 465:
        return smtplib.SMTP_SSL(host, port, timeout=30)
    return smtplib.SMTP(host, port, timeout=30)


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
) -> None:
    message = EmailMessage()
    message["From"] = user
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
