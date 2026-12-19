from __future__ import annotations

import logging
import smtplib
import unittest
from datetime import date

from newsletter_brief.mailer import DeliveryError, from_header, send_brief, subject_line
from newsletter_brief.models import Brief, Section, Story


class FakeSMTP:
    def __init__(self) -> None:
        self.calls: list[str] = []
        self.debuglevel = 99
        self.password = ""
        self.message = None

    def __enter__(self) -> "FakeSMTP":
        return self

    def __exit__(self, *args: object) -> bool:
        return False

    def ehlo(self) -> None:
        self.calls.append("ehlo")

    def starttls(self) -> None:
        self.calls.append("starttls")

    def login(self, user: str, password: str) -> None:
        self.calls.append("login")
        self.password = password

    def send_message(self, message: object) -> None:
        self.calls.append("send")
        self.message = message


class MailerTests(unittest.TestCase):
    def test_send_uses_starttls_and_the_html_part(self) -> None:
        fake = FakeSMTP()
        records: list[str] = []
        handler = logging.Handler()
        handler.emit = lambda record: records.append(record.getMessage())  # type: ignore[method-assign]
        logger = logging.getLogger()
        logger.addHandler(handler)
        try:
            send_brief(
                host="smtp.example",
                port=587,
                user="you@example.com",
                password="mailbox-secret-value",
                recipient="you@example.com",
                subject="Your Morning Brief",
                html="<p>Hello</p>",
                client_factory=lambda host, port: fake,
            )
        finally:
            logger.removeHandler(handler)
        self.assertEqual(["ehlo", "starttls", "ehlo", "login", "send"], fake.calls)
        self.assertEqual(0, fake.debuglevel)
        self.assertEqual("mailbox-secret-value", fake.password)
        rendered = fake.message.as_string() if fake.message is not None else ""
        self.assertIn("<p>Hello</p>", rendered)
        self.assertNotIn("mailbox-secret-value", "\n".join(records))
        self.assertNotIn("Content-ID", rendered)

    def test_hosted_images_are_not_attached(self) -> None:
        from newsletter_brief.email_html import BLINK_SRC, WAVE_SRC

        fake = FakeSMTP()
        html = (
            f'<img src="{BLINK_SRC}" width="46" height="46" alt="the gist mascot" style="display:block;border:0;">'
            f'<img src="{WAVE_SRC}" width="32" height="32" alt="the gist mascot waving" style="display:block;border:0;">'
        )
        send_brief(
            host="smtp.example",
            port=587,
            user="you@example.com",
            password="mailbox-secret-value",
            recipient="you@example.com",
            subject="Your Morning Brief",
            html=html,
            client_factory=lambda host, port: fake,
        )
        rendered = fake.message.as_string()
        html_part = fake.message.get_body(preferencelist=("html",))
        decoded = html_part.get_content() if html_part is not None else ""
        self.assertIn("multipart/alternative", rendered)
        self.assertNotIn("Content-ID", rendered)
        self.assertNotIn("Content-Disposition", rendered)
        self.assertNotIn("image/gif", rendered)
        self.assertNotIn("image/png", rendered)
        self.assertNotIn("multipart/related", rendered)
        self.assertIn(BLINK_SRC, decoded)
        self.assertIn(WAVE_SRC, decoded)
        self.assertTrue(BLINK_SRC.endswith("/gist-mascot-blink.gif"))
        self.assertTrue(WAVE_SRC.endswith("/gist-mascot-waving.gif"))

    def test_bcc_is_set_without_replacing_the_to_address(self) -> None:
        fake = FakeSMTP()
        send_brief(
            host="smtp.example",
            port=587,
            user="you@example.com",
            password="mailbox-secret-value",
            recipient="you@example.com",
            subject="Your Morning Brief",
            html="<p>Hello</p>",
            bcc=("partner@example.com", "friend@example.com"),
            client_factory=lambda host, port: fake,
        )
        self.assertEqual("you@example.com", fake.message["To"])
        self.assertEqual("partner@example.com, friend@example.com", fake.message["Bcc"])
        self.assertNotIn("partner@example.com", fake.message["To"])

    def test_send_failure_does_not_include_the_password(self) -> None:
        class Boom(FakeSMTP):
            def login(self, user: str, password: str) -> None:
                raise smtplib.SMTPAuthenticationError(535, password.encode())

        with self.assertRaises(DeliveryError) as caught:
            send_brief(
                host="smtp.example",
                port=587,
                user="you@example.com",
                password="mailbox-secret-value",
                recipient="you@example.com",
                subject="Your Morning Brief",
                html="<p>Hello</p>",
                client_factory=lambda host, port: Boom(),
            )
        self.assertNotIn("mailbox-secret-value", str(caught.exception))
        self.assertIn("sending the brief failed", str(caught.exception))

    def test_from_header_uses_the_display_name(self) -> None:
        self.assertEqual("the gist <you@example.com>", from_header("the gist", "you@example.com"))
        self.assertEqual("you@example.com", from_header("", "you@example.com"))
        quoted = from_header("Lena, desk", "you@example.com")
        self.assertIn("Lena, desk", quoted)
        self.assertIn("you@example.com", quoted)
        fake = FakeSMTP()
        send_brief(
            host="smtp.example",
            port=587,
            user="you@example.com",
            password="mailbox-secret-value",
            recipient="you@example.com",
            sender_name="the gist",
            subject="Library vote · River gauge",
            html="<p>Hello</p>",
            client_factory=lambda host, port: fake,
        )
        self.assertEqual("the gist <you@example.com>", fake.message["From"])
        self.assertEqual("Library vote · River gauge", fake.message["Subject"])
        self.assertEqual("you@example.com", fake.message["To"])


def _story(title: str, url: str = "https://harbor-daily.example/story") -> Story:
    return Story(
        title=title,
        summary="A placeholder sentence.",
        why_it_matters="It belongs in the brief.",
        key_fact="One fact",
        source_label="Harbor Daily",
        source_url=url,
    )


def _brief(*, lines: tuple[str, ...] = (), lead: str = "", sections: tuple[Section, ...] = ()) -> Brief:
    return Brief(
        synthetic=False,
        title="the gist",
        edition="Thursday",
        edition_date=date(2026, 12, 17),
        read_time_minutes=2,
        opening_note="",
        top_lines=lines,
        lead_story=_story(lead) if lead else _story(""),
        sections=sections,
        public_demo=False,
    )


class SubjectLineTests(unittest.TestCase):
    def test_subject_joins_thirty_second_lines_until_the_cap(self) -> None:
        stories = (
            Section(
                name="City",
                stories=(
                    _story("River card", "https://canopy-notes.example/river"),
                    _story("Stall card", "https://field-table.example/stall"),
                ),
            ),
        )
        short = subject_line(
            _brief(
                lines=("Library vote", "River gauge", "Winter stall"),
                lead="Ignored lead",
                sections=stories,
            ),
            title="the gist",
        )
        self.assertEqual("Library vote · River gauge · Winter stall", short)
        first = "A" * 80
        second = "B" * 20
        stopped = subject_line(
            _brief(
                lines=(first, second),
                lead="Ignored",
                sections=(
                    Section(
                        name="City",
                        stories=(_story("Other card", "https://canopy-notes.example/other"),),
                    ),
                ),
            ),
            title="the gist",
        )
        self.assertEqual(first, stopped)
        self.assertNotIn(second, stopped)

    def test_a_long_first_line_is_trimmed_with_an_ellipsis(self) -> None:
        line = "Word " * 30
        subject = subject_line(_brief(lines=(line.strip(),), lead="Ignored"), title="the gist")
        self.assertLessEqual(len(subject), 92)
        self.assertTrue(subject.endswith("…"))
        self.assertNotIn(" · ", subject)

    def test_without_glance_lines_the_subject_uses_story_headlines(self) -> None:
        brief = _brief(
            lead="The library vote is Thursday",
            sections=(
                Section(
                    name="City",
                    stories=(
                        _story(
                            "The river gauge crossed its line",
                            "https://canopy-notes.example/gauge",
                        ),
                    ),
                ),
                Section(
                    name="Markets",
                    stories=(
                        _story(
                            "The library vote is Thursday",
                            "https://field-table.example/repeat",
                        ),
                    ),
                ),
            ),
        )
        subject = subject_line(brief, title="the gist")
        self.assertEqual(
            "The library vote is Thursday · The river gauge crossed its line",
            subject,
        )

    def test_an_empty_brief_falls_back_to_the_title_and_date(self) -> None:
        empty = Brief(
            synthetic=False,
            title="the gist",
            edition="Thursday",
            edition_date=date(2026, 12, 17),
            read_time_minutes=1,
            opening_note="",
            top_lines=(),
            lead_story=Story(
                title="",
                summary="",
                why_it_matters="",
                key_fact="",
                source_label="",
                source_url="",
            ),
            sections=(),
            public_demo=False,
        )
        self.assertEqual("the gist · 17 Dec 2026", subject_line(empty, title="the gist"))


if __name__ == "__main__":
    unittest.main()
