from __future__ import annotations

import unittest

from newsletter_brief.luma import events_from_email, events_from_text


def _mail(body: str, *, subject: str = "Invite", content_type: str = "text/plain") -> bytes:
    return (
        f"From: Luma <invites@luma.example>\r\n"
        f"Subject: {subject}\r\n"
        "MIME-Version: 1.0\r\n"
        f"Content-Type: {content_type}\r\n"
        "\r\n"
        f"{body}"
    ).encode("utf-8")


class LumaTests(unittest.TestCase):
    def test_calendar_invite_becomes_a_berlin_ticket(self) -> None:
        raw = _mail(
            "BEGIN:VCALENDAR\r\n"
            "BEGIN:VEVENT\r\n"
            "SUMMARY:Agents in Production meetup\r\n"
            "DTSTART:20261215T173000Z\r\n"
            "LOCATION:Mitte, Berlin\r\n"
            "URL:https://lu.ma/agents-prod\r\n"
            "END:VEVENT\r\n"
            "END:VCALENDAR\r\n",
            subject="You're invited to Agents in Production meetup",
            content_type="text/calendar",
        )
        events = events_from_email(raw)
        self.assertEqual(1, len(events))
        event = events[0]
        self.assertEqual("Agents in Production meetup", event.title)
        self.assertEqual("https://lu.ma/agents-prod", event.url)
        self.assertEqual(15, event.day)
        self.assertEqual("Dec", event.month)
        self.assertIn("Mitte", event.when)
        self.assertIn("17:30", event.when)
        self.assertEqual("ai", event.accent)

    def test_a_fed_date_without_a_luma_link_is_not_an_event(self) -> None:
        raw = _mail("The Fed meets on Thursday 17 Dec 2026. Markets will read the projections.")
        self.assertEqual((), events_from_email(raw))

    def test_a_london_luma_link_is_left_out_when_berlin_only(self) -> None:
        text = "Join us in London on 19 Dec 2026.\nhttps://lu.ma/london-night\n"
        self.assertEqual((), events_from_text(text, fallback_title="London night"))
        kept = events_from_text(text, berlin_only=False, fallback_title="London night")
        self.assertEqual(1, len(kept))

    def test_a_newsletter_link_in_berlin_is_kept(self) -> None:
        text = (
            "Kreuzberg meetup\n"
            "Tue 15 Dec 2026 18:30\n"
            "https://lu.ma/berlin-builders?utm_source=newsletter\n"
        )
        events = events_from_text(text, fallback_title="Sample")
        self.assertEqual(1, len(events))
        self.assertEqual("https://lu.ma/berlin-builders", events[0].url)
        self.assertEqual(15, events[0].day)
        self.assertIn("Kreuzberg", events[0].when)


if __name__ == "__main__":
    unittest.main()
