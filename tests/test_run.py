from __future__ import annotations

import io
import json
import logging
import os
import tempfile
import types
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from newsletter_brief.cli import main
from newsletter_brief.config import load_config
from newsletter_brief.models import NewsletterItem
from newsletter_brief.run import TEXT_CAP_NOTICE, _trim_total, run_brief
from own_inbox_samples import (
    MODEL_NUMBER,
    SAMPLE_CONFIG,
    eml_bytes,
    figure_bytes,
    sample_edition,
    write_sample_mail,
)

API_KEY = "test-api-key-value"
MAILBOX_SECRET = "test-mailbox-secret"
FROZEN = datetime(2026, 11, 18, 8, 0, tzinfo=timezone.utc)


class FrozenDateTime(datetime):
    @classmethod
    def now(cls, tz: object = None) -> datetime:
        return FROZEN


class FakeResponses:
    def __init__(self, output_text: str) -> None:
        self.output_text = output_text
        self.request: dict[str, object] | None = None

    def create(self, **kwargs: object) -> SimpleNamespace:
        self.request = kwargs
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=self.output_text))]
        )


def _install_openai(responses: FakeResponses) -> types.ModuleType:
    module = types.ModuleType("openai")

    class FakeOpenAI:
        def __init__(self, api_key: str, base_url: str | None = None) -> None:
            self.api_key = api_key
            self.base_url = base_url
            self.chat = SimpleNamespace(completions=responses)

    module.OpenAI = FakeOpenAI  # type: ignore[attr-defined]
    return module


class RunTests(unittest.TestCase):
    def test_end_to_end_with_five_letters_and_a_mocked_model(self) -> None:
        responses = FakeResponses(json.dumps(sample_edition()))
        records: list[str] = []
        handler = logging.Handler()
        handler.emit = lambda record: records.append(record.getMessage())  # type: ignore[method-assign]
        logger = logging.getLogger("newsletter_brief")
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        stdout = io.StringIO()
        try:
            with tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                mail = root / "mail"
                write_sample_mail(mail)
                config_path = root / "config.toml"
                config_path.write_text(SAMPLE_CONFIG, encoding="utf-8")
                env = {
                    "LLM_API_KEY": API_KEY,
                    "LLM_MODEL": "mock-model",
                    "NEWSLETTER_BRIEF_MAILBOX_PASSWORD": MAILBOX_SECRET,
                }
                with (
                    patch.dict(os.environ, env, clear=False),
                    patch.dict("sys.modules", {"openai": _install_openai(responses)}),
                    patch("newsletter_brief.figures._http_get", side_effect=figure_bytes),
                    patch("newsletter_brief.run.datetime", FrozenDateTime),
                    redirect_stdout(stdout),
                ):
                    result = main(
                        ["run", "--config", str(config_path), "--eml-dir", str(mail), "--no-send"]
                    )
                html_path = root / "brief.html"
                self.assertEqual(0, result, stdout.getvalue())
                html = html_path.read_text(encoding="utf-8")
        finally:
            logger.removeHandler(handler)

        self.assertIn("Your Morning Brief", html)
        self.assertIn("city services and climate", html)
        self.assertIn('id="figures"', html)
        self.assertIn("1.1000", html)
        self.assertIn("unavailable", html)
        self.assertIn("2,000", html)
        self.assertIn("Library budget vote", html)
        self.assertIn("https://north-stand.example/saturday-ground", html)
        self.assertIn('class="story"', html)
        self.assertIn(">Radar<", html)
        self.assertIn("Expand all", html)
        self.assertNotIn("Why it matters.", html)
        self.assertNotIn("Key fact.", html)
        self.assertNotIn("<script>alert", html)
        self.assertNotIn("Public demo", html)
        self.assertNotIn("Source check", html)
        self.assertNotIn("Only what matters", html)
        self.assertNotIn("Fetched on their own.", html)
        self.assertIn("the newsletter of the too many newsletters", html)
        self.assertIn("https://harbor-daily.example/library-vote", html)
        self.assertIn("https://quiet-shelf.example/three-novels", html)
        self.assertIn(MODEL_NUMBER, html)
        start = html.index('id="figures"')
        box = html[start : html.index("</section>", start)]
        self.assertNotIn(MODEL_NUMBER, box)
        self.assertNotIn(API_KEY, html)
        self.assertNotIn(MAILBOX_SECRET, html)
        self.assertNotIn(API_KEY, "\n".join(records))
        self.assertNotIn(MAILBOX_SECRET, "\n".join(records))
        self.assertIsNotNone(responses.request)
        assert responses.request is not None
        self.assertFalse(responses.request["store"])
        self.assertIn("brief.html", stdout.getvalue())

    def test_an_invented_event_link_is_left_out_and_the_brief_is_written(self) -> None:
        payload = sample_edition()
        payload["events"][0]["source_url"] = "https://invented.example/no-such-letter"  # type: ignore[index]
        responses = FakeResponses(json.dumps(payload))
        stderr = io.StringIO()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            mail = root / "mail"
            write_sample_mail(mail)
            config_path = root / "config.toml"
            config_path.write_text(SAMPLE_CONFIG, encoding="utf-8")
            env = {"LLM_API_KEY": API_KEY, "LLM_MODEL": "mock-model"}
            with (
                patch.dict(os.environ, env, clear=False),
                patch.dict("sys.modules", {"openai": _install_openai(responses)}),
                patch("newsletter_brief.figures._http_get", side_effect=figure_bytes),
                patch("newsletter_brief.run.datetime", FrozenDateTime),
                redirect_stderr(stderr),
            ):
                result = main(
                    ["run", "--config", str(config_path), "--eml-dir", str(mail), "--no-send"]
                )
            self.assertEqual(0, result)
            html = (root / "brief.html").read_text(encoding="utf-8")
        self.assertNotIn("https://invented.example/no-such-letter", html)
        self.assertIn("Library budget vote", html)
        self.assertNotIn(API_KEY, stderr.getvalue())

    def test_no_mail_does_not_call_the_model(self) -> None:
        called: list[str] = []

        def forbid_get(url: str) -> bytes:
            return figure_bytes(url)

        module = types.ModuleType("openai")

        class Boom:
            def __init__(self, api_key: str) -> None:
                called.append(api_key)

        module.OpenAI = Boom  # type: ignore[attr-defined]
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "mail").mkdir()
            config_path = root / "config.toml"
            config_path.write_text(SAMPLE_CONFIG, encoding="utf-8")
            with (
                patch.dict(os.environ, {}, clear=True),
                patch.dict("sys.modules", {"openai": module}),
                patch("newsletter_brief.figures._http_get", side_effect=forbid_get),
                patch("newsletter_brief.run.datetime", FrozenDateTime),
                redirect_stdout(io.StringIO()),
            ):
                result = main(
                    ["run", "--config", str(config_path), "--eml-dir", str(root / "mail"), "--no-send"]
                )
            html = (root / "brief.html").read_text(encoding="utf-8")
        self.assertEqual(0, result)
        self.assertEqual([], called)
        self.assertIn("Nothing new arrived", html)
        self.assertIn('data-brief="empty"', html)
        self.assertNotIn("No newsletters arrived", html)
        self.assertNotIn('class="story"', html)
        self.assertIn("unavailable", html)

    def test_mail_without_a_key_writes_nothing(self) -> None:
        stderr = io.StringIO()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            mail = root / "mail"
            write_sample_mail(mail)
            config_path = root / "config.toml"
            config_path.write_text(SAMPLE_CONFIG, encoding="utf-8")
            with (
                patch.dict(os.environ, {"LLM_MODEL": "mock-model"}, clear=True),
                patch("newsletter_brief.figures._http_get", side_effect=figure_bytes),
                patch("newsletter_brief.run.datetime", FrozenDateTime),
                redirect_stderr(stderr),
            ):
                result = main(
                    ["run", "--config", str(config_path), "--eml-dir", str(mail), "--no-send"]
                )
            self.assertEqual(2, result)
            self.assertFalse((root / "brief.html").exists())
        self.assertIn("LLM_API_KEY", stderr.getvalue())

    def test_smtp_send_is_called_when_delivery_is_on(self) -> None:
        sent: list[str] = []

        class FakeSMTP:
            def __enter__(self) -> "FakeSMTP":
                return self

            def __exit__(self, *args: object) -> bool:
                return False

            debuglevel = 0

            def ehlo(self) -> None:
                return None

            def starttls(self) -> None:
                return None

            def login(self, user: str, password: str) -> None:
                sent.append(password)

            def send_message(self, message: object) -> None:
                sent.append("sent")

        responses = FakeResponses(json.dumps(sample_edition()))
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            mail = root / "mail"
            write_sample_mail(mail)
            config_path = root / "config.toml"
            text = SAMPLE_CONFIG.replace(
                "[delivery]\nenabled = false\n",
                "[delivery]\nenabled = true\n"
                'smtp_host = "smtp.example"\n'
                "smtp_port = 587\n"
                'to = "you@example.com"\n',
            )
            config_path.write_text(text, encoding="utf-8")
            config = load_config(config_path)
            self.assertTrue(config.delivery.enabled)
            env = {
                "LLM_API_KEY": API_KEY,
                "LLM_MODEL": "mock-model",
                "NEWSLETTER_BRIEF_MAILBOX_PASSWORD": MAILBOX_SECRET,
            }
            with (
                patch.dict(os.environ, env, clear=False),
                patch.dict("sys.modules", {"openai": _install_openai(responses)}),
                patch("newsletter_brief.figures._http_get", side_effect=figure_bytes),
                patch("newsletter_brief.run.datetime", FrozenDateTime),
            ):
                run_brief(
                    config,
                    eml_dir=mail,
                    send=True,
                    smtp_factory=lambda host, port: FakeSMTP(),
                )
        self.assertIn(MAILBOX_SECRET, sent)
        self.assertIn("sent", sent)

    def test_resend_send_is_called_when_provider_is_resend(self) -> None:
        captured: dict[str, object] = {}
        smtp_called: list[str] = []

        class FakeResponse:
            status = 200

            def __enter__(self) -> "FakeResponse":
                return self

            def __exit__(self, *args: object) -> bool:
                return False

        def opener(request: object, timeout: float | None = None) -> FakeResponse:
            captured["url"] = request.full_url  # type: ignore[attr-defined]
            captured["auth"] = request.get_header("Authorization")  # type: ignore[attr-defined]
            captured["payload"] = json.loads(request.data.decode("utf-8"))  # type: ignore[attr-defined]
            captured["timeout"] = timeout
            return FakeResponse()

        def forbid_smtp(host: str, port: int) -> None:
            smtp_called.append(host)
            raise AssertionError("SMTP must not run when provider is resend")

        responses = FakeResponses(json.dumps(sample_edition()))
        resend_secret = "re_test_secret_value"
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            mail = root / "mail"
            write_sample_mail(mail)
            config_path = root / "config.toml"
            text = SAMPLE_CONFIG.replace(
                "[delivery]\nenabled = false\n",
                "[delivery]\nenabled = true\n"
                'provider = "resend"\n'
                'from_email = "brief@example.com"\n'
                'sender_name = "📌 the gist"\n'
                'to = "you@example.com"\n'
                'bcc = ["partner@example.com"]\n',
            )
            config_path.write_text(text, encoding="utf-8")
            config = load_config(config_path)
            self.assertEqual("resend", config.delivery.provider)
            env = {
                "LLM_API_KEY": API_KEY,
                "LLM_MODEL": "mock-model",
                "RESEND_API_KEY": resend_secret,
            }
            with (
                patch.dict(os.environ, env, clear=False),
                patch.dict("sys.modules", {"openai": _install_openai(responses)}),
                patch("newsletter_brief.figures._http_get", side_effect=figure_bytes),
                patch("newsletter_brief.run.datetime", FrozenDateTime),
            ):
                run_brief(
                    config,
                    eml_dir=mail,
                    send=True,
                    smtp_factory=forbid_smtp,
                    resend_opener=opener,
                )
        self.assertEqual([], smtp_called)
        self.assertEqual("https://api.resend.com/emails", captured["url"])
        self.assertEqual(f"Bearer {resend_secret}", captured["auth"])
        payload = captured["payload"]
        assert isinstance(payload, dict)
        self.assertEqual("📌 the gist <brief@example.com>", payload["from"])
        self.assertEqual(["you@example.com"], payload["to"])
        self.assertEqual(["partner@example.com"], payload["bcc"])
        self.assertEqual("Your brief is in the HTML part of this message.", payload["text"])
        self.assertIn("html", payload)

    def test_resend_failure_redacts_the_api_key(self) -> None:
        resend_secret = "re_test_secret_value"

        def opener(request: object, timeout: float | None = None) -> None:
            raise OSError(f"upstream rejected {resend_secret}")

        responses = FakeResponses(json.dumps(sample_edition()))
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            mail = root / "mail"
            write_sample_mail(mail)
            config_path = root / "config.toml"
            text = SAMPLE_CONFIG.replace(
                "[delivery]\nenabled = false\n",
                "[delivery]\nenabled = true\n"
                'provider = "resend"\n'
                'from_email = "brief@example.com"\n'
                'to = "you@example.com"\n',
            )
            config_path.write_text(text, encoding="utf-8")
            config = load_config(config_path)
            env = {
                "LLM_API_KEY": API_KEY,
                "LLM_MODEL": "mock-model",
                "RESEND_API_KEY": resend_secret,
            }
            with (
                patch.dict(os.environ, env, clear=False),
                patch.dict("sys.modules", {"openai": _install_openai(responses)}),
                patch("newsletter_brief.figures._http_get", side_effect=figure_bytes),
                patch("newsletter_brief.run.datetime", FrozenDateTime),
                self.assertRaises(Exception) as caught,
            ):
                run_brief(
                    config,
                    eml_dir=mail,
                    send=True,
                    resend_opener=opener,
                )
        self.assertNotIn(resend_secret, str(caught.exception))
        self.assertIn("sending the brief failed", str(caught.exception))

    def test_broadcast_send_uses_the_segment_and_unsubscribe_placeholder(self) -> None:
        captured: dict[str, object] = {}
        smtp_called: list[str] = []

        class FakeResponse:
            status = 200

            def __enter__(self) -> "FakeResponse":
                return self

            def __exit__(self, *args: object) -> bool:
                return False

        def opener(request: object, timeout: float | None = None) -> FakeResponse:
            captured["url"] = request.full_url  # type: ignore[attr-defined]
            captured["auth"] = request.get_header("Authorization")  # type: ignore[attr-defined]
            captured["payload"] = json.loads(request.data.decode("utf-8"))  # type: ignore[attr-defined]
            captured["timeout"] = timeout
            return FakeResponse()

        def forbid_smtp(host: str, port: int) -> None:
            smtp_called.append(host)
            raise AssertionError("SMTP must not run when provider is resend_broadcast")

        responses = FakeResponses(json.dumps(sample_edition()))
        resend_secret = "re_test_secret_value"
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            mail = root / "mail"
            write_sample_mail(mail)
            config_path = root / "config.toml"
            text = SAMPLE_CONFIG.replace(
                "[delivery]\nenabled = false\n",
                "[delivery]\nenabled = true\n"
                'provider = "resend_broadcast"\n'
                'from_email = "brief@example.com"\n'
                'segment_id = "00000000-0000-4000-8000-000000000000"\n'
                'sender_name = "📌 the gist"\n'
                'to = "you@example.com"\n',
            )
            config_path.write_text(text, encoding="utf-8")
            config = load_config(config_path)
            self.assertEqual("resend_broadcast", config.delivery.provider)
            env = {
                "LLM_API_KEY": API_KEY,
                "LLM_MODEL": "mock-model",
                "RESEND_API_KEY": resend_secret,
            }
            with (
                patch.dict(os.environ, env, clear=False),
                patch.dict("sys.modules", {"openai": _install_openai(responses)}),
                patch("newsletter_brief.figures._http_get", side_effect=figure_bytes),
                patch("newsletter_brief.run.datetime", FrozenDateTime),
            ):
                output = run_brief(
                    config,
                    eml_dir=mail,
                    send=True,
                    smtp_factory=forbid_smtp,
                    resend_opener=opener,
                )
            written = output.read_text(encoding="utf-8")
        self.assertEqual([], smtp_called)
        self.assertEqual("https://api.resend.com/broadcasts", captured["url"])
        self.assertEqual(f"Bearer {resend_secret}", captured["auth"])
        payload = captured["payload"]
        assert isinstance(payload, dict)
        self.assertEqual("00000000-0000-4000-8000-000000000000", payload["segment_id"])
        self.assertEqual("📌 the gist <brief@example.com>", payload["from"])
        self.assertTrue(payload["send"])
        self.assertIn("{{{RESEND_UNSUBSCRIBE_URL}}}", str(payload["html"]))
        self.assertIn("Unsubscribe: {{{RESEND_UNSUBSCRIBE_URL}}}", str(payload["text"]))
        self.assertNotIn("to", payload)
        self.assertNotIn("{{{RESEND_UNSUBSCRIBE_URL}}}", written)

    def test_already_sent_skips_the_model(self) -> None:
        called: list[str] = []

        class Boom:
            def create(self, **kwargs: object) -> None:
                called.append("model")

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            mail = root / "mail"
            write_sample_mail(mail)
            config_path = root / "config.toml"
            text = SAMPLE_CONFIG.replace(
                "[delivery]\nenabled = false\n",
                "[delivery]\nenabled = true\n"
                'smtp_host = "smtp.example"\n'
                "smtp_port = 587\n"
                'to = "you@example.com"\n',
            )
            text += '\n[memory]\npath = "state.json"\ndays = 2\n'
            config_path.write_text(text, encoding="utf-8")
            (root / "state.json").write_text(
                '{"seen": [], "sent": ["2026-11-18"]}\n',
                encoding="utf-8",
            )
            config = load_config(config_path)
            with (
                patch("newsletter_brief.run.datetime", FrozenDateTime),
                self.assertRaises(Exception) as caught,
            ):
                try:
                    run_brief(
                        config,
                        eml_dir=mail,
                        send=True,
                        now=FROZEN,
                        client=SimpleNamespace(chat=SimpleNamespace(completions=Boom())),
                    )
                except Exception as exc:
                    self.assertIn("Already sent today", str(exc))
                    raise
        self.assertEqual([], called)
        self.assertIn("Already sent", str(caught.exception))

    def test_feed_items_reach_the_model_and_an_invented_link_is_refused(self) -> None:
        rss = (Path(__file__).parent / "fixtures" / "harbor-rss.xml").read_bytes()
        url = "https://harbor-daily.example/library-vote?id=3"
        story = {
            "title": "Library budget vote",
            "summary": "The council posted the agenda.",
            "why_it_matters": "The vote is the feed item.",
            "key_fact": "Thursday",
            "source_label": "Harbor Daily",
            "source_url": url,
            "reactions": "The letter calls it the week's main vote.",
            "context": "",
            "context_source": "",
        }
        good = {
            "title": "Brief",
            "edition": "Wednesday",
            "date": "2026-11-18",
            "read_time_minutes": 2,
            "opening_note": "One item.",
            "why_this_matters": "The library vote is the item.",
            "facts": ["Library budget vote is on Thursday"],
            "lead_story": story,
            "sections": [{"name": "City", "stories": [story]}],
            "events": [],
        }
        bad_story = dict(story, source_url="https://invented.example/not-in-the-feed")
        bad = dict(good, lead_story=bad_story, sections=[{"name": "City", "stories": [bad_story]}])
        env = {"LLM_API_KEY": API_KEY, "LLM_MODEL": "mock-model"}
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            mail = root / "mail"
            mail.mkdir()
            config_path = root / "config.toml"
            config_path.write_text(
                SAMPLE_CONFIG + '\n[feeds]\nurls = ["https://harbor-daily.example/feed.xml"]\nhours = 24\n',
                encoding="utf-8",
            )
            config = load_config(config_path)
            responses = FakeResponses(json.dumps(good))
            records: list[str] = []
            handler = logging.Handler()
            handler.emit = lambda record: records.append(record.getMessage())  # type: ignore[method-assign]
            logger = logging.getLogger("newsletter_brief")
            logger.addHandler(handler)
            logger.setLevel(logging.INFO)
            try:
                with (
                    patch.dict(os.environ, env, clear=False),
                    patch("newsletter_brief.figures._http_get", side_effect=figure_bytes),
                    patch("newsletter_brief.run.datetime", FrozenDateTime),
                ):
                    run_brief(
                        config,
                        eml_dir=mail,
                        send=False,
                        now=FROZEN,
                        client=SimpleNamespace(chat=SimpleNamespace(completions=responses)),
                        feed_get=lambda feed_url: rss,
                    )
            finally:
                logger.removeHandler(handler)
            html = (root / "brief.html").read_text(encoding="utf-8")
            self.assertIn("main vote", html)
            assert responses.request is not None
            payload = json.loads(responses.request["messages"][1]["content"])  # type: ignore[index]
            tokens = [item["source_url"] for item in payload["items"]]
            self.assertTrue(tokens)
            self.assertTrue(all(isinstance(token, str) and token.startswith("u") for token in tokens))
            self.assertIn(url, html)
            self.assertTrue(any("items before prefilter:" in line for line in records))

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            mail = root / "mail"
            mail.mkdir()
            config_path = root / "config.toml"
            config_path.write_text(
                SAMPLE_CONFIG + '\n[feeds]\nurls = ["https://harbor-daily.example/feed.xml"]\nhours = 24\n',
                encoding="utf-8",
            )
            config = load_config(config_path)
            responses_bad = FakeResponses(json.dumps(bad))
            with (
                patch.dict(os.environ, env, clear=False),
                patch("newsletter_brief.figures._http_get", side_effect=figure_bytes),
                patch("newsletter_brief.run.datetime", FrozenDateTime),
                self.assertLogs("newsletter_brief", level="WARNING") as logs,
            ):
                run_brief(
                    config,
                    eml_dir=mail,
                    send=False,
                    now=FROZEN,
                    client=SimpleNamespace(chat=SimpleNamespace(completions=responses_bad)),
                    feed_get=lambda feed_url: rss,
                )
            html = (root / "brief.html").read_text(encoding="utf-8")
            self.assertIn("Library budget vote", html)
            self.assertNotIn("invented.example", html)
            self.assertIn("unverified", "\n".join(logs.output).casefold())

    def test_a_rerun_with_no_new_mail_keeps_the_brief_unless_forced(self) -> None:
        responses = FakeResponses(json.dumps(sample_edition()))
        records: list[str] = []
        handler = logging.Handler()
        handler.emit = lambda record: records.append(record.getMessage())  # type: ignore[method-assign]
        logger = logging.getLogger("newsletter_brief")
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        try:
            with tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                mail = root / "mail"
                write_sample_mail(mail)
                config_path = root / "config.toml"
                config_path.write_text(SAMPLE_CONFIG + '\n[memory]\npath = "state.json"\ndays = 2\n', encoding="utf-8")
                env = {"LLM_API_KEY": API_KEY, "LLM_MODEL": "mock-model"}
                with (
                    patch.dict(os.environ, env, clear=False),
                    patch("newsletter_brief.figures._http_get", side_effect=figure_bytes),
                    patch("newsletter_brief.run.datetime", FrozenDateTime),
                ):
                    config = load_config(config_path)
                    run_brief(
                        config,
                        eml_dir=mail,
                        send=True,
                        now=FROZEN,
                        client=SimpleNamespace(chat=SimpleNamespace(completions=responses)),
                    )
                    first = (root / "brief.html").read_text(encoding="utf-8")
                    self.assertNotIn('data-brief="empty"', first)
                    calls_after_first = responses.request is not None
                    responses.request = None
                    run_brief(
                        config,
                        eml_dir=mail,
                        send=True,
                        now=FROZEN,
                        client=SimpleNamespace(chat=SimpleNamespace(completions=responses)),
                    )
                    second = (root / "brief.html").read_text(encoding="utf-8")
                    self.assertEqual(first, second)
                    self.assertIsNone(responses.request)
                    run_brief(
                        config,
                        eml_dir=mail,
                        send=True,
                        now=FROZEN,
                        force=True,
                        client=SimpleNamespace(chat=SimpleNamespace(completions=responses)),
                    )
                    self.assertIsNotNone(responses.request)
                    self.assertTrue(calls_after_first)
        finally:
            logger.removeHandler(handler)
        self.assertTrue(any("left the existing brief" in line for line in records))
        self.assertTrue(any("including items already seen" in line for line in records))

    def test_text_cap_notice_is_logged_and_left_off_the_page_and_email(self) -> None:
        story = {
            "title": "The library budget vote is on Thursday",
            "summary": "Harbor Daily says the council votes on the library budget on Thursday.",
            "why_it_matters": "A library budget decides what stays open.",
            "key_fact": "The vote is Thursday",
            "source_label": "Harbor Daily",
            "source_url": "https://harbor-daily.example/library-vote",
            "reactions": "",
            "context": "",
            "context_source": "",
        }
        edition = {
            "title": "A title the code will replace",
            "edition": "Wednesday brief",
            "date": "2026-11-18",
            "read_time_minutes": 2,
            "opening_note": "One letter stayed inside the text cap.",
            "why_this_matters": "The library vote is the item that fit.",
            "facts": ["The library budget vote is on Thursday"],
            "lead_story": story,
            "sections": [{"name": "City", "stories": [story]}],
            "events": [],
        }
        responses = FakeResponses(json.dumps(edition))
        sent: list[str] = []

        class FakeSMTP:
            def __enter__(self) -> "FakeSMTP":
                return self

            def __exit__(self, *args: object) -> bool:
                return False

            debuglevel = 0

            def ehlo(self) -> None:
                return None

            def starttls(self) -> None:
                return None

            def login(self, user: str, password: str) -> None:
                return None

            def send_message(self, message: object) -> None:
                part = message.get_body(preferencelist=("html",))  # type: ignore[attr-defined]
                sent.append(part.get_content())

        stderr = io.StringIO()
        stdout = io.StringIO()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            mail = root / "mail"
            write_sample_mail(mail)
            long_letter = {
                "name": "Canopy Notes",
                "address": "ed@canopy-notes.example",
                "subject": "A long note that should be left out",
                "href": "https://canopy-notes.example/long-note",
                "link": "Long note",
                "paragraph": "Placeholder sentence about a story past the cap. " * 80,
            }
            (mail / "99-long.eml").write_bytes(eml_bytes(long_letter))
            config_path = root / "config.toml"
            text = SAMPLE_CONFIG.replace(
                "[delivery]\nenabled = false\n",
                "[delivery]\nenabled = true\n"
                'smtp_host = "smtp.example"\n'
                "smtp_port = 587\n"
                'to = "you@example.com"\n',
            )
            text += "\n[limits]\nmax_total_chars = 1000\n"
            config_path.write_text(text, encoding="utf-8")
            config = load_config(config_path)
            env = {
                "LLM_API_KEY": API_KEY,
                "LLM_MODEL": "mock-model",
                "NEWSLETTER_BRIEF_MAILBOX_PASSWORD": MAILBOX_SECRET,
            }
            with (
                patch.dict(os.environ, env, clear=False),
                patch("newsletter_brief.figures._http_get", side_effect=figure_bytes),
                patch("newsletter_brief.run.datetime", FrozenDateTime),
                redirect_stderr(stderr),
                redirect_stdout(stdout),
            ):
                run_brief(
                    config,
                    eml_dir=mail,
                    send=True,
                    now=FROZEN,
                    smtp_factory=lambda host, port: FakeSMTP(),
                    client=SimpleNamespace(chat=SimpleNamespace(completions=responses)),
                )
            html = (root / "brief.html").read_text(encoding="utf-8")
        self.assertEqual(stderr.getvalue().count(TEXT_CAP_NOTICE), 1)
        self.assertNotIn(TEXT_CAP_NOTICE, stdout.getvalue())
        self.assertNotIn(TEXT_CAP_NOTICE, html)
        self.assertNotIn("foot-note", html)
        self.assertIn("library budget", html.casefold())
        self.assertEqual(1, len(sent))
        self.assertNotIn(TEXT_CAP_NOTICE, sent[0])
        self.assertNotIn("foot-note", sent[0])
        self.assertIn("library budget", sent[0].casefold())
        self.assertNotIn("long-note", html)
        self.assertNotIn("long-note", sent[0])

    def test_zero_total_cap_does_not_drop_stories_or_count_as_trimmed(self) -> None:
        items = [
            NewsletterItem(
                item_id=f"m{index}",
                publication="Harbor Daily",
                topic="City",
                title=f"Story {index}",
                excerpt="x" * 80,
                source_url=f"https://harbor-daily.example/story-{index}",
            )
            for index in range(41)
        ]
        kept, trimmed = _trim_total(items, 0)
        self.assertEqual(41, len(kept))
        self.assertFalse(trimmed)
        short, was_trimmed = _trim_total(items, 1000)
        self.assertLess(len(short), 41)
        self.assertTrue(was_trimmed)


if __name__ == "__main__":
    unittest.main()
