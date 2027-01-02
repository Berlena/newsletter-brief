from __future__ import annotations

import unittest
from pathlib import Path

from newsletter_brief.config import ConfigError, load_config

ROOT = Path(__file__).resolve().parents[1]


class ConfigTests(unittest.TestCase):
    def test_example_file_loads(self) -> None:
        config = load_config(ROOT / "config.example.toml")
        self.assertEqual("Your Morning Brief", config.title)
        self.assertEqual(24, config.mailbox.hours)
        self.assertEqual(993, config.mailbox.port)
        self.assertEqual("you@example.com", config.mailbox.user)
        self.assertEqual(
            ("eur-usd", "eur-gbp", "gold", "spx", "ndx", "dji", "dax", "stoxx50", "btc-usd", "eth-usd"),
            config.figures,
        )
        self.assertFalse(config.delivery.enabled)
        self.assertEqual(("city services", "climate"), config.topics)
        self.assertTrue(str(config.output_path).endswith("output/brief.html"))
        self.assertEqual("allow", config.sender_mode)
        self.assertTrue(config.mailbox.unread_only)
        self.assertEqual((), config.sections)
        self.assertEqual((), config.feeds)
        self.assertFalse(config.articles.enabled)
        self.assertFalse(config.context.lookup)
        self.assertEqual(5, config.fact_count)
        self.assertEqual(2, config.memory.days)
        self.assertFalse(config.model_mania.enabled)
        self.assertEqual(60, config.model_mania.window_hours)
        self.assertEqual("curated for friends", config.audience)
        self.assertEqual("the newsletter for all your newsletters", config.subtitle)
        self.assertEqual("", config.feedback_url)
        self.assertEqual((), config.delivery.bcc)
        self.assertTrue(config.luma.enabled)
        self.assertTrue(config.luma.berlin_only)
        self.assertFalse(config.pulse.enabled)
        self.assertEqual(("LocalLLaMA", "MachineLearning"), config.pulse.subreddits)
        self.assertEqual(3, config.pulse.hn_limit)
        self.assertEqual(0, config.pulse.min_score)
        self.assertEqual(0, config.max_messages)
        self.assertEqual(0, config.max_chars_per_message)
        self.assertEqual(0, config.max_total_chars)
        self.assertEqual("", config.delivery.sender_name)
        self.assertEqual("smtp", config.delivery.provider)
        self.assertEqual("", config.delivery.from_email)
        self.assertEqual("", config.delivery.segment_id)
        self.assertEqual(
            "https://berlena.github.io/newsletter-brief/assets/email",
            config.delivery.asset_base_url,
        )

    def test_subtitle_defaults_and_an_empty_string_is_kept(self) -> None:
        base = """
[mailbox]
host = "imap.example"
user = "you@example.com"
[senders]
allow = ["news.example"]
[output]
path = "brief.html"
[figures]
show = []
"""
        self.assertEqual(
            "the newsletter for all your newsletters",
            load_config(self._write(base)).subtitle,
        )
        cleared = load_config(self._write('subtitle = ""\n' + base))
        self.assertEqual("", cleared.subtitle)
        custom = load_config(self._write('subtitle = "desk copy"\n' + base))
        self.assertEqual("desk copy", custom.subtitle)
        padded = load_config(self._write('subtitle = "   "\n' + base))
        self.assertEqual("", padded.subtitle)

    def test_feedback_url_defaults_empty_and_accepts_https(self) -> None:
        base = """
[mailbox]
host = "imap.example"
user = "you@example.com"
[senders]
allow = ["news.example"]
[output]
path = "brief.html"
[figures]
show = []
"""
        self.assertEqual("", load_config(self._write(base)).feedback_url)
        blank = load_config(self._write('feedback_url = ""\n' + base))
        self.assertEqual("", blank.feedback_url)
        padded = load_config(self._write('feedback_url = "   "\n' + base))
        self.assertEqual("", padded.feedback_url)
        set_url = load_config(
            self._write('feedback_url = "https://feedback.example/gist"\n' + base)
        )
        self.assertEqual("https://feedback.example/gist", set_url.feedback_url)
        with self.assertRaisesRegex(ConfigError, "https"):
            load_config(self._write('feedback_url = "http://feedback.example/gist"\n' + base))
        # Assemble at runtime so the public-payload audit does not scan a credential URL.
        credentialed = "https://" + "reader:secret@" + "feedback.example/gist"
        with self.assertRaisesRegex(ConfigError, "credentials"):
            load_config(self._write(f'feedback_url = "{credentialed}"\n' + base))

    def test_hours_default_when_omitted(self) -> None:
        text = """
title = "Brief"
[mailbox]
host = "imap.example"
user = "you@example.com"
[senders]
allow = ["news.example"]
[output]
path = "brief.html"
[figures]
show = []
"""
        path = self._write(text)
        config = load_config(path)
        self.assertEqual(24, config.mailbox.hours)
        self.assertEqual((), config.figures)
        self.assertEqual("curated for friends", config.audience)

    def test_password_field_is_rejected(self) -> None:
        text = (ROOT / "config.example.toml").read_text(encoding="utf-8")
        text += '\npassword = "do-not-store-this"\n'
        with self.assertRaisesRegex(ConfigError, "not allowed in the config file"):
            load_config(self._write(text))

    def test_secret_shaped_value_is_rejected(self) -> None:
        forged = "sk-" + ("b" * 20)
        text = (ROOT / "config.example.toml").read_text(encoding="utf-8")
        text = text.replace("city services", forged)
        with self.assertRaisesRegex(ConfigError, "looks like a secret"):
            load_config(self._write(text))

    def test_unknown_figure_is_rejected(self) -> None:
        text = (ROOT / "config.example.toml").read_text(encoding="utf-8")
        text = text.replace('"eur-usd"', '"sp500"')
        with self.assertRaisesRegex(ConfigError, "eur-xxx"):
            load_config(self._write(text))

    def test_empty_sender_list_is_rejected(self) -> None:
        text = """
[mailbox]
host = "imap.example"
user = "you@example.com"
[senders]
allow = []
[output]
path = "brief.html"
"""
        with self.assertRaisesRegex(ConfigError, "at least one"):
            load_config(self._write(text))

    def test_unknown_section_is_rejected(self) -> None:
        text = (ROOT / "config.example.toml").read_text(encoding="utf-8")
        text += "\n[ranking]\nmode = \"private\"\n"
        with self.assertRaisesRegex(ConfigError, "unknown config fields"):
            load_config(self._write(text))

    def test_enabled_delivery_needs_a_host(self) -> None:
        text = """
[mailbox]
host = "imap.example"
user = "you@example.com"
[senders]
allow = ["news.example"]
[output]
path = "brief.html"
[delivery]
enabled = true
"""
        with self.assertRaisesRegex(ConfigError, "smtp_host"):
            load_config(self._write(text))

    def test_resend_delivery_needs_from_email_and_not_smtp_host(self) -> None:
        base = """
[mailbox]
host = "imap.example"
user = "you@example.com"
[senders]
allow = ["news.example"]
[output]
path = "brief.html"
[delivery]
enabled = true
provider = "Resend"
to = "you@example.com"
"""
        with self.assertRaisesRegex(ConfigError, "from_email"):
            load_config(self._write(base))
        loaded = load_config(self._write(base + 'from_email = "brief@example.com"\n'))
        self.assertEqual("resend", loaded.delivery.provider)
        self.assertEqual("brief@example.com", loaded.delivery.from_email)
        self.assertEqual("", loaded.delivery.smtp_host)
        self.assertEqual(587, loaded.delivery.smtp_port)
        named = load_config(
            self._write(base + 'from_email = "brief@example.com"\nsender_name = "📌 the gist"\n')
        )
        self.assertEqual("📌 the gist", named.delivery.sender_name)
        with self.assertRaisesRegex(ConfigError, "email address"):
            load_config(self._write(base + 'from_email = "not-an-address"\n'))
        with self.assertRaisesRegex(ConfigError, "email address"):
            load_config(self._write(base + 'from_email = "brief @example.com"\n'))

    def test_unknown_delivery_provider_is_rejected(self) -> None:
        text = """
[mailbox]
host = "imap.example"
user = "you@example.com"
[senders]
allow = ["news.example"]
[output]
path = "brief.html"
[delivery]
enabled = false
provider = "mailgun"
"""
        with self.assertRaisesRegex(ConfigError, "smtp.*resend"):
            load_config(self._write(text))
        smtp = load_config(self._write(text.replace('provider = "mailgun"', 'provider = "SMTP"')))
        self.assertEqual("smtp", smtp.delivery.provider)

    def test_resend_broadcast_needs_from_email_and_segment_id(self) -> None:
        base = """
[mailbox]
host = "imap.example"
user = "you@example.com"
[senders]
allow = ["news.example"]
[output]
path = "brief.html"
[delivery]
enabled = true
provider = "Resend_Broadcast"
from_email = "brief@example.com"
"""
        with self.assertRaisesRegex(ConfigError, "segment_id"):
            load_config(self._write(base))
        with self.assertRaisesRegex(ConfigError, "from_email"):
            load_config(
                self._write(
                    base.replace('from_email = "brief@example.com"\n', "")
                    + 'segment_id = "00000000-0000-4000-8000-000000000000"\n'
                )
            )
        loaded = load_config(
            self._write(base + 'segment_id = "00000000-0000-4000-8000-000000000000"\n')
        )
        self.assertEqual("resend_broadcast", loaded.delivery.provider)
        self.assertEqual("brief@example.com", loaded.delivery.from_email)
        self.assertEqual("00000000-0000-4000-8000-000000000000", loaded.delivery.segment_id)
        self.assertEqual("", loaded.delivery.smtp_host)
        ignored = load_config(
            self._write(
                base
                + 'segment_id = "00000000-0000-4000-8000-000000000000"\n'
                + 'to = "you@example.com"\n'
                + 'bcc = ["partner@example.com"]\n'
            )
        )
        self.assertEqual("you@example.com", ignored.delivery.to)
        self.assertEqual(("partner@example.com",), ignored.delivery.bcc)
        disabled = load_config(
            self._write(
                base.replace("enabled = true", "enabled = false").replace(
                    'from_email = "brief@example.com"\n', ""
                )
            )
        )
        self.assertFalse(disabled.delivery.enabled)
        self.assertEqual("resend_broadcast", disabled.delivery.provider)
        self.assertEqual("", disabled.delivery.segment_id)
        with self.assertRaisesRegex(ConfigError, "segment_id"):
            load_config(
                self._write(base + 'segment_id = "00000000 0000 4000 8000 000000000000"\n')
            )

    def test_output_path_is_relative_to_the_config_file(self) -> None:
        folder = Path(self._write("placeholder")).parent
        path = folder / "nested" / "config.toml"
        path.parent.mkdir()
        path.write_text(
            """
[mailbox]
host = "imap.example"
user = "you@example.com"
[senders]
allow = ["news.example"]
[output]
path = "out/brief.html"
[figures]
show = []
""",
            encoding="utf-8",
        )
        config = load_config(path)
        self.assertEqual((folder / "nested" / "out" / "brief.html").resolve(), config.output_path)

    def test_folder_mode_needs_a_dedicated_folder(self) -> None:
        base = """
[mailbox]
host = "imap.example"
user = "you@example.com"
folder = "FOLDER"
[senders]
mode = "folder"
[output]
path = "brief.html"
[figures]
show = []
"""
        config = load_config(self._write(base.replace("FOLDER", "Newsletters")))
        self.assertEqual("folder", config.sender_mode)
        self.assertEqual((), config.senders)
        for name in ("INBOX", "inbox", "Inbox"):
            with self.assertRaisesRegex(ConfigError, "INBOX"):
                load_config(self._write(base.replace("FOLDER", name)))
        nested = load_config(self._write(base.replace("FOLDER", "INBOX/Newsletters")))
        self.assertEqual("INBOX/Newsletters", nested.mailbox.folder)

    def test_folder_mode_rejects_an_allow_list(self) -> None:
        text = """
[mailbox]
host = "imap.example"
user = "you@example.com"
folder = "Newsletters"
[senders]
mode = "folder"
allow = ["news.example"]
[output]
path = "brief.html"
"""
        with self.assertRaisesRegex(ConfigError, "not used"):
            load_config(self._write(text))

    def test_sections_days_and_feeds(self) -> None:
        text = """
[mailbox]
host = "imap.example"
user = "you@example.com"
folder = "INBOX"
unread_only = false
[senders]
allow = ["news.example"]

[[sections]]
name = "AI"
folder = "Newsletters/AI"
hours = 24
days = "weekday"

[[sections]]
name = "Longform"
folder = "Newsletters/Fintech"
hours = 72
days = ["sat", "sun"]

[feeds]
hours = 48
max_entries = 4
urls = ["https://harbor-daily.example/feed.xml"]

[[feeds.sources]]
url = "https://canopy-notes.example/feed.xml"
section = "AI"
max_entries = 2

[articles]
enabled = false

[edition]
facts = 5
max_cards = 2

[output]
path = "brief.html"
[figures]
show = []
"""
        config = load_config(self._write(text))
        self.assertFalse(config.mailbox.unread_only)
        self.assertEqual(("weekday",), config.sections[0].days)
        self.assertEqual(("sat", "sun"), config.sections[1].days)
        self.assertEqual("Newsletters/AI", config.sections[0].folder)
        self.assertEqual(2, len(config.feeds))
        self.assertEqual("AI", config.feeds[1].section)
        self.assertEqual(2, config.feeds[1].max_entries)
        self.assertEqual(5, config.fact_count)
        self.assertEqual(2, config.max_cards)
        with self.assertRaisesRegex(ConfigError, "https"):
            load_config(
                self._write(text.replace("https://harbor-daily.example/feed.xml", "http://harbor-daily.example/feed.xml"))
            )

    def test_model_mania_is_off_until_the_flag_is_set(self) -> None:
        text = """
[mailbox]
host = "imap.example"
user = "you@example.com"
[senders]
allow = ["news.example"]
[output]
path = "brief.html"
[model_mania]
enabled = true
huggingface = true
huggingface_min_likes = 250
"""
        config = load_config(self._write(text))
        self.assertTrue(config.model_mania.enabled)
        self.assertTrue(config.model_mania.huggingface)
        self.assertEqual(60, config.model_mania.window_hours)
        self.assertEqual(6, config.model_mania.max_models)
        self.assertEqual(250, config.model_mania.huggingface_min_likes)
        with self.assertRaisesRegex(ConfigError, "at most 6|between 1 and 6"):
            load_config(self._write(text + "\nmax_models = 12\n"))

    def test_bcc_addresses_and_a_bad_subreddit_are_checked(self) -> None:
        text = """
[mailbox]
host = "imap.example"
user = "you@example.com"
[senders]
allow = ["news.example"]
[output]
path = "brief.html"
[delivery]
enabled = false
bcc = ["partner@example.com"]
[pulse]
enabled = true
subreddits = ["berlin", "startups"]
"""
        config = load_config(self._write(text))
        self.assertEqual(("partner@example.com",), config.delivery.bcc)
        self.assertTrue(config.pulse.enabled)
        self.assertEqual(("berlin", "startups"), config.pulse.subreddits)
        bad = text.replace('subreddits = ["berlin", "startups"]', 'subreddits = ["not a name"]')
        with self.assertRaisesRegex(ConfigError, "subreddit"):
            load_config(self._write(bad))

    def test_zero_turns_the_text_caps_off_and_negatives_stay_rejected(self) -> None:
        base = """
[mailbox]
host = "imap.example"
user = "you@example.com"
[senders]
allow = ["news.example"]
[output]
path = "brief.html"
[figures]
show = []
"""
        omitted = load_config(self._write(base))
        self.assertEqual(48, omitted.max_messages)
        self.assertEqual(20_000, omitted.max_chars_per_message)
        self.assertEqual(120_000, omitted.max_total_chars)
        self.assertEqual(8, omitted.max_items_per_section)
        opened = load_config(
            self._write(
                base
                + "\n[limits]\nmax_messages = 0\nmax_chars_per_message = 0\nmax_total_chars = 0\n"
            )
        )
        self.assertEqual(0, opened.max_messages)
        self.assertEqual(0, opened.max_chars_per_message)
        self.assertEqual(0, opened.max_total_chars)
        rejected = {
            "max_messages = -1": "0 \\(no cap\\) or between",
            "max_total_chars = 999": "0 \\(no cap\\) or between",
            "max_chars_per_message = 100": "0 \\(no cap\\) or between",
            "max_messages = true": "whole number",
            "max_items_per_section = 0": "between 1 and 40",
        }
        for line, message in rejected.items():
            with self.assertRaisesRegex(ConfigError, message):
                load_config(self._write(base + "\n[limits]\n" + line + "\n"))

    def test_sender_name_is_optional_and_a_blank_one_is_empty(self) -> None:
        base = """
[mailbox]
host = "imap.example"
user = "you@example.com"
[senders]
allow = ["news.example"]
[output]
path = "brief.html"
[delivery]
enabled = false
"""
        named = load_config(self._write(base + 'sender_name = "the gist"\n'))
        self.assertEqual("the gist", named.delivery.sender_name)
        blank = load_config(self._write(base + 'sender_name = "   "\n'))
        self.assertEqual("", blank.delivery.sender_name)
        custom = load_config(
            self._write(base + 'asset_base_url = "https://cdn.example/email/"\n')
        )
        self.assertEqual("https://cdn.example/email", custom.delivery.asset_base_url)
        with self.assertRaisesRegex(ConfigError, "https"):
            load_config(self._write(base + 'asset_base_url = "http://cdn.example/email"\n'))

    def _write(self, text: str) -> Path:
        import tempfile

        directory = tempfile.mkdtemp()
        path = Path(directory) / "config.toml"
        path.write_text(text, encoding="utf-8")
        self.addCleanup(lambda: path.unlink(missing_ok=True))
        return path


if __name__ == "__main__":
    unittest.main()
