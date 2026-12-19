"""Model Mania uses saved catalog fixtures. These tests do not touch the network."""

from __future__ import annotations

import json
import unittest
from datetime import date, datetime, timezone
from pathlib import Path
from types import SimpleNamespace

from newsletter_brief.email_html import render_email
from newsletter_brief.model_mania import (
    ARTIFICIAL_ANALYSIS_URL,
    HF_URL,
    LMARENA_URL,
    OPENROUTER_URL,
    accept_model_note,
    bind_notes,
    fetch_model_releases,
    note_source_allowlist,
    note_sources_for,
    releases_from_huggingface,
    releases_from_openrouter,
)
from newsletter_brief.models import Brief, ModelNote, ModelRelease, NewsletterFeed, NewsletterItem, Section, Story
from newsletter_brief.renderer import render_html
from newsletter_brief.schema import SchemaError, parse_edition
from newsletter_brief.synthesis import live_edition_synthesis

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures"
NOW = datetime(2026, 11, 18, 12, 0, tzinfo=timezone.utc)


def _load(name: str) -> bytes:
    return (FIXTURES / name).read_bytes()


def _story() -> dict[str, str]:
    return {
        "title": "The council votes Thursday on a library budget",
        "summary": "Harbor Daily says the vote is Thursday.",
        "why_it_matters": "The vote decides what the library can keep open.",
        "key_fact": "The vote is Thursday",
        "source_label": "Harbor Daily",
        "source_url": "https://harbor-daily.example/library-vote",
        "reactions": "",
        "context": "",
        "context_source": "",
    }


def _edition_payload(notes: list[dict[str, str]]) -> dict[str, object]:
    story = _story()
    return {
        "title": "Your Morning Brief",
        "edition": "Wednesday brief",
        "date": "2026-11-18",
        "read_time_minutes": 3,
        "opening_note": "One letter, about the library.",
        "why_this_matters": "The vote is the only item.",
        "facts": ["The council votes Thursday on a library budget"],
        "lead_story": story,
        "sections": [{"name": "City", "stories": [story]}],
        "events": [],
        "model_notes": notes,
    }


class CatalogFilterTests(unittest.TestCase):
    def test_openrouter_keeps_six_newest_text_models_inside_the_window(self) -> None:
        releases = releases_from_openrouter(
            _load("openrouter-models.json"),
            now=NOW,
            window_hours=60,
            limit=6,
        )
        names = [item.name for item in releases]
        self.assertEqual(
            ["Cedar Large", "Pine Mid", "Birch", "Alder", "Maple", "Ash"],
            names,
        )
        self.assertNotIn("Yew", names)
        self.assertNotIn("Old Oak", names)
        self.assertNotIn("Embed Mini", names)
        self.assertNotIn("Pixel", names)
        self.assertNotIn("Voice", names)
        self.assertNotIn("Painter", names)
        self.assertNotIn("Narrator", names)
        self.assertNotIn("Horn", names)
        self.assertTrue(all(":" not in item.model_id for item in releases))
        self.assertNotIn("(batch)", " ".join(names))
        self.assertNotIn("(free)", " ".join(names))
        cedar = releases[0]
        self.assertEqual("Example Lab", cedar.maker)
        self.assertEqual(128000, cedar.context_length)
        self.assertEqual("$3.00", cedar.input_per_million)
        self.assertEqual("$15.00", cedar.output_per_million)
        self.assertEqual("", cedar.blurb)
        self.assertIn("https://huggingface.co/example-lab/cedar-large", cedar.source_urls)
        self.assertEqual("", releases[-1].input_per_million)
        self.assertIsNone(releases[-1].context_length)

    def test_quant_repacks_are_dropped_and_a_base_model_is_listed_once(self) -> None:
        created = "2026-11-17T12:00:00.000Z"

        def row(model_id: str, tags: list[str] | None = None) -> dict[str, object]:
            payload: dict[str, object] = {
                "id": model_id,
                "likes": 400,
                "pipeline_tag": "text-generation",
                "createdAt": created,
                "gated": False,
            }
            if tags:
                payload["tags"] = tags
            return payload

        releases = releases_from_huggingface(
            json.dumps(
                [
                    row("example-lab/north-text"),
                    row("example-lab/north-text-gguf", ["gguf"]),
                    row("example-lab/north-text-fp8"),
                    row("example-lab/north-text-awq"),
                    row("example-lab/north-text-gptq"),
                    row("example-lab/north-text-exl2"),
                    row("example-lab/north-text-mlx"),
                    row("example-lab/north-text-bnb-4bit"),
                    row("example-lab/north-text-uncensored"),
                    row("example-lab/north-text-abliterated"),
                    row("bartowski/north-text-pack"),
                    row("example-lab/north-text-instruct"),
                    row("example-lab/north-text-base"),
                    row("example-lab/south-open"),
                ]
            ).encode(),
            now=NOW,
            max_age_hours=168,
            min_likes=100,
            limit=6,
        )
        ids = [item.model_id for item in releases]
        self.assertEqual(["example-lab/north-text", "example-lab/south-open"], ids)
        self.assertTrue(all("gguf" not in item.model_id for item in releases))
        self.assertNotIn("instruct", " ".join(ids))

        catalog = json.dumps(
            {
                "data": [
                    {
                        "id": "example-lab/north-text",
                        "name": "North Text",
                        "created": 1794999600,
                        "context_length": 8000,
                        "architecture": {"modality": "text->text", "output_modalities": ["text"]},
                        "pricing": {"prompt": "0.000001", "completion": "0.000002"},
                    },
                    {
                        "id": "example-lab/north-text-gguf",
                        "name": "North Text GGUF",
                        "created": 1794999600,
                        "context_length": 8000,
                        "architecture": {"modality": "text->text", "output_modalities": ["text"]},
                        "pricing": {"prompt": "0", "completion": "0"},
                    },
                    {
                        "id": "example-lab/north-text-instruct",
                        "name": "North Text Instruct",
                        "created": 1794999500,
                        "context_length": 8000,
                        "architecture": {"modality": "text->text", "output_modalities": ["text"]},
                        "pricing": {"prompt": "0.000001", "completion": "0.000002"},
                    },
                    {
                        "id": "example-lab/south-open",
                        "name": "South Open",
                        "created": 1794999400,
                        "context_length": 8000,
                        "architecture": {"modality": "text->text", "output_modalities": ["text"]},
                        "pricing": {"prompt": "0.000001", "completion": "0.000002"},
                    },
                ]
            }
        ).encode()
        routed = releases_from_openrouter(catalog, now=NOW, window_hours=60, limit=6)
        self.assertEqual(
            ["example-lab/north-text", "example-lab/south-open"],
            [item.model_id for item in routed],
        )

    def test_huggingface_keeps_recent_open_models_above_the_like_floor(self) -> None:
        releases = releases_from_huggingface(
            _load("huggingface-models.json"),
            now=NOW,
            max_age_hours=168,
            min_likes=100,
            limit=6,
        )
        self.assertEqual(
            ["example-lab/cedar-large", "example-lab/spruce-open"],
            [item.model_id for item in releases],
        )
        spruce = releases[1]
        self.assertTrue(spruce.open_weights)
        self.assertEqual(8192, spruce.context_length)
        self.assertEqual("", spruce.input_per_million)
        self.assertEqual("Example Lab", spruce.maker)
        self.assertNotIn("example-lab/horn", [item.model_id for item in releases])
        self.assertNotIn("example-lab/painter", [item.model_id for item in releases])

    def test_a_failed_fetch_logs_and_returns_nothing(self) -> None:
        def boom(url: str) -> bytes:
            raise OSError(f"down {url}")

        with self.assertLogs("newsletter_brief.model_mania", level="WARNING") as logs:
            releases = fetch_model_releases(
                enabled=True,
                huggingface=True,
                now=NOW,
                get=boom,
            )
        self.assertEqual((), releases)
        text = "\n".join(logs.output).casefold()
        self.assertIn("model mania", text)
        self.assertNotIn("sk-", text)

    def test_fetch_uses_https_fixtures_and_skips_a_failed_second_source(self) -> None:
        calls: list[str] = []

        def get(url: str) -> bytes:
            calls.append(url)
            if url == OPENROUTER_URL:
                return _load("openrouter-models.json")
            raise OSError("open weights down")

        with self.assertLogs("newsletter_brief.model_mania", level="WARNING"):
            releases = fetch_model_releases(
                enabled=True,
                huggingface=True,
                now=NOW,
                get=get,
            )
        self.assertEqual([OPENROUTER_URL, HF_URL], calls)
        self.assertTrue(all(url.startswith("https://") for url in calls))
        self.assertEqual(6, len(releases))
        self.assertFalse(fetch_model_releases(enabled=False, get=get))

    def test_notes_need_a_provided_source_and_an_attribution(self) -> None:
        releases = releases_from_openrouter(
            _load("openrouter-models.json"),
            now=NOW,
            window_hours=60,
            limit=6,
        )
        allowed = note_source_allowlist(releases)
        self.assertIn(LMARENA_URL, allowed)
        self.assertIn(ARTIFICIAL_ANALYSIS_URL, allowed)
        kept = accept_model_note(
            "North Lab says it beats Cedar on a long note.",
            LMARENA_URL,
            allowed,
        )
        self.assertEqual("North Lab says it beats Cedar on a long note.", kept)
        self.assertEqual("", accept_model_note("It beats Cedar on every test.", LMARENA_URL, allowed))
        self.assertEqual(
            "",
            accept_model_note(
                "North Lab says it is careful.",
                "https://invented.example/note",
                allowed,
            ),
        )
        self.assertEqual(
            "",
            accept_model_note("Listed on OpenRouter yesterday.", LMARENA_URL, allowed),
        )
        self.assertEqual("", accept_model_note("A short note.", "", allowed))
        bound = bind_notes(
            releases,
            (
                ModelNote("example-lab/cedar-large", kept, LMARENA_URL),
                ModelNote("example-lab/pine-mid", "It beats Cedar.", LMARENA_URL),
                ModelNote("not-a-model", kept, LMARENA_URL),
            ),
        )
        self.assertEqual(kept, bound[0].note)
        self.assertEqual(LMARENA_URL, bound[0].note_source)
        self.assertEqual("", bound[1].note)

    def test_variants_count_once_and_leave_room_for_open_weights(self) -> None:
        def get(url: str) -> bytes:
            if url == OPENROUTER_URL:
                return _load("openrouter-variants.json")
            if url == HF_URL:
                return _load("huggingface-models.json")
            raise OSError(url)

        releases = fetch_model_releases(
            enabled=True,
            huggingface=True,
            now=NOW,
            window_hours=60,
            max_models=6,
            get=get,
        )
        self.assertEqual(
            [
                "example-lab/cedar-large",
                "example-lab/pine-mid",
                "example-lab/birch",
                "example-lab/maple",
                "example-lab/spruce-open",
            ],
            [item.model_id for item in releases],
        )
        self.assertEqual("Cedar Large", releases[0].name)
        self.assertEqual("$3.00", releases[0].input_per_million)
        self.assertEqual("$15.00", releases[0].output_per_million)
        self.assertEqual("Maple", releases[3].name)
        self.assertEqual("$0", releases[3].input_per_million)
        self.assertNotIn("Voice", [item.name for item in releases])

    def test_a_note_cannot_cite_another_models_page(self) -> None:
        releases = releases_from_openrouter(
            _load("openrouter-models.json"),
            now=NOW,
            window_hours=60,
            limit=6,
        )
        cedar_page = "https://huggingface.co/example-lab/cedar-large"
        pine_page = "https://huggingface.co/example-lab/pine-mid"
        pine = next(item for item in releases if item.model_id == "example-lab/pine-mid")
        self.assertIn(cedar_page, note_source_allowlist(releases))
        self.assertNotIn(cedar_page, note_sources_for(pine))
        self.assertIn(pine_page, note_sources_for(pine))
        bound = bind_notes(
            releases,
            (
                ModelNote("example-lab/pine-mid", "North Lab says it beats Cedar.", cedar_page),
                ModelNote("example-lab/cedar-large", "North Lab says it beats Pine.", cedar_page),
                ModelNote(
                    "example-lab/alder",
                    "North Lab says see https://huggingface.co/example-lab/cedar-large.",
                    LMARENA_URL,
                ),
            ),
        )
        by_id = {item.model_id: item for item in bound}
        self.assertEqual("", by_id["example-lab/pine-mid"].note)
        self.assertEqual(cedar_page, by_id["example-lab/cedar-large"].note_source)
        self.assertEqual("North Lab says it beats Pine.", by_id["example-lab/cedar-large"].note)
        self.assertEqual("", by_id["example-lab/alder"].note)
        kept = bind_notes(
            releases,
            (ModelNote("example-lab/pine-mid", "A mid-size text model.", pine_page),),
        )
        pine_kept = next(item for item in kept if item.model_id == "example-lab/pine-mid")
        self.assertEqual("A mid-size text model.", pine_kept.note)
        self.assertEqual(pine_page, pine_kept.note_source)

    def test_rendered_block_uses_catalog_facts_and_hides_plumbing(self) -> None:
        releases = releases_from_openrouter(
            _load("openrouter-models.json"),
            now=NOW,
            window_hours=60,
            limit=1,
        )
        bound = bind_notes(
            releases,
            (ModelNote("example-lab/cedar-large", "North Lab says it beats Pine.", LMARENA_URL),),
        )
        story = Story(
            title="A placeholder headline for the fixture",
            summary="Nothing here is a live price.",
            why_it_matters="The block is the thing under test.",
            key_fact="One fixture model",
            source_label="Example Notes",
            source_url="https://example-notes.example/story",
        )
        brief = Brief(
            synthetic=False,
            title="Your Morning Brief",
            edition="Wednesday",
            edition_date=date(2026, 11, 18),
            read_time_minutes=2,
            opening_note="One line.",
            top_lines=("One fixture model", "A second line", "A third line"),
            lead_story=story,
            sections=(Section(name="AI", stories=(story,)),),
            public_demo=False,
            model_releases=bound,
        )
        html = render_html(brief)
        email = render_email(brief)
        self.assertIn("Model Mania", html)
        self.assertIn("Model Mania", email)
        self.assertIn("model-mania.png", email)
        self.assertNotIn("cid:", email)
        self.assertIn("1 model", email)
        self.assertNotIn("Quick hits", email)
        for rendered in (html, email):
            self.assertIn("Cedar Large", rendered)
            self.assertIn("Example Lab", rendered)
            self.assertIn("128,000 tokens", rendered)
            self.assertIn("$3.00", rendered)
            self.assertIn("$15.00", rendered)
            self.assertIn("North Lab says it beats Pine.", rendered)
            self.assertIn(LMARENA_URL, rendered)
            self.assertIn(ARTIFICIAL_ANALYSIS_URL, rendered)
            self.assertNotIn("openrouter", rendered.casefold())
            self.assertNotIn("Listed on", rendered)

    def test_unfinished_blurbs_keep_only_complete_sentences(self) -> None:
        from newsletter_brief.model_mania import _safe_blurb

        multi = (
            "Cedar is a text model for long notes. "
            "It offers a 1M-token context window..."
        )
        self.assertEqual("Cedar is a text model for long notes.", _safe_blurb(multi))
        unicode_multi = (
            "Cedar is a text model for long notes. "
            "It offers a 1M-token context window…"
        )
        self.assertEqual("Cedar is a text model for long notes.", _safe_blurb(unicode_multi))
        single = "It offers a 1M-token context window..."
        kept = _safe_blurb(single)
        self.assertEqual("It offers a 1M-token context window.", kept)
        self.assertFalse(kept.endswith("..."))
        self.assertFalse(kept.endswith("…"))
        complete = "Cedar is a text model for long notes."
        self.assertEqual(complete, _safe_blurb(complete))

        created = 1794999600
        payload = json.dumps(
            {
                "data": [
                    {
                        "id": "example-lab/cedar-cut",
                        "name": "Cedar Cut",
                        "created": created,
                        "context_length": 1000000,
                        "description": multi,
                        "architecture": {
                            "modality": "text->text",
                            "output_modalities": ["text"],
                        },
                        "pricing": {"prompt": "0.000001", "completion": "0.000002"},
                    }
                ]
            }
        ).encode()
        parsed = releases_from_openrouter(payload, now=NOW, window_hours=60, limit=1)
        self.assertEqual("Cedar is a text model for long notes.", parsed[0].blurb)

    def test_a_repeated_leading_sentence_is_shown_once(self) -> None:
        duplicated = (
            "Astra answers in one pass. Astra answers in one pass. "
            "It keeps a second fact. It keeps a second fact."
        )
        payload = json.dumps(
            {
                "data": [
                    {
                        "id": "example-lab/astra",
                        "name": "GPT-6.3 Astra",
                        "created": 1794999600,
                        "context_length": 128000,
                        "description": duplicated,
                        "architecture": {
                            "modality": "text->text",
                            "output_modalities": ["text"],
                        },
                        "pricing": {"prompt": "0.000002", "completion": "0.000008"},
                    }
                ]
            }
        ).encode()
        parsed = releases_from_openrouter(payload, now=NOW, window_hours=60, limit=6)
        self.assertEqual(
            ["GPT-6.3 Astra"],
            [item.name for item in parsed],
        )
        self.assertEqual(
            "Astra answers in one pass. It keeps a second fact.",
            parsed[0].blurb,
        )
        release = ModelRelease(
            model_id="example-lab/astra",
            name="GPT-6.3 Astra",
            maker="Example Lab",
            context_length=128000,
            input_per_million="$2.00",
            output_per_million="$8.00",
            source_urls=("https://huggingface.co/example-lab/astra",),
            blurb=duplicated,
            note="Astra answers in one pass. Astra answers in one pass.",
            note_source="https://huggingface.co/example-lab/astra",
        )
        story = Story(
            title="A placeholder headline for the fixture",
            summary="Nothing here is a live price.",
            why_it_matters="The block is the thing under test.",
            key_fact="One fixture model",
            source_label="Example Notes",
            source_url="https://example-notes.example/story",
        )
        brief = Brief(
            synthetic=False,
            title="Your Morning Brief",
            edition="Wednesday",
            edition_date=date(2026, 11, 18),
            read_time_minutes=2,
            opening_note="One line.",
            top_lines=("One fixture model", "A second line", "A third line"),
            lead_story=story,
            sections=(Section(name="AI", stories=(story,)),),
            public_demo=False,
            model_releases=(release,),
        )
        html = render_html(brief)
        email = render_email(brief)
        start = html.index('id="models"')
        block = html[start : html.index("</section>", start)]
        self.assertEqual(1, block.count("Astra answers in one pass"))
        self.assertEqual(1, block.count("It keeps a second fact"))
        self.assertNotIn("Astra answers in one pass. Astra answers in one pass", block)
        self.assertEqual(1, email.count("Astra answers in one pass"))
        self.assertNotIn("Astra answers in one pass. Astra answers in one pass", email)


class NoteSchemaTests(unittest.TestCase):
    def test_many_sections_parse_and_a_bad_note_url_does_not_fail_the_brief(self) -> None:
        payload = _edition_payload(
            [{"model_id": "example-lab/cedar-large", "note": "A sentence.", "source_url": "not a url"}]
        )
        sections = []
        story = _story()
        for name in (
            "AI",
            "Tech & SaaS",
            "Fintech",
            "VC & Funds",
            "Markets & Big Tech",
            "Politics",
            "Weekend",
            "Read Longer",
        ):
            sections.append({"name": name, "stories": [story]})
        payload["sections"] = sections
        brief = parse_edition(payload, expect_notes=True)
        self.assertEqual(8, len(brief.sections))
        self.assertEqual("Read Longer", brief.sections[-1].name)
        self.assertEqual("", brief.model_notes[0].source_url)
        too_many = dict(payload)
        too_many["sections"] = sections + [{"name": f"Extra {index}", "stories": [story]} for index in range(5)]
        with self.assertRaisesRegex(SchemaError, "at most 12"):
            parse_edition(too_many, expect_notes=True)

    def test_synthesis_drops_unsourced_notes_and_keeps_an_attributed_one(self) -> None:
        releases = releases_from_openrouter(
            _load("openrouter-models.json"),
            now=NOW,
            window_hours=60,
            limit=1,
        )
        payload = _edition_payload(
            [
                {
                    "model_id": "example-lab/cedar-large",
                    "note": "North Lab says it beats Pine.",
                    "source_url": LMARENA_URL,
                },
                {
                    "model_id": "example-lab/cedar-large",
                    "note": "It beats Pine.",
                    "source_url": LMARENA_URL,
                },
                {
                    "model_id": "example-lab/missing",
                    "note": "North Lab says it beats Pine.",
                    "source_url": ARTIFICIAL_ANALYSIS_URL,
                },
            ]
        )

        class Completions:
            def __init__(self) -> None:
                self.request = None

            def create(self, **kwargs: object) -> dict[str, object]:
                self.request = kwargs
                return {"choices": [{"message": {"content": json.dumps(payload)}}]}

        completions = Completions()
        feed = NewsletterFeed(
            synthetic=False,
            edition_date=date(2026, 11, 18),
            items=(
                NewsletterItem(
                    item_id="m1",
                    publication="Harbor Daily",
                    topic="Library",
                    title="Library budget vote",
                    excerpt="The council votes on Thursday.",
                    source_url="https://harbor-daily.example/library-vote",
                ),
            ),
        )
        brief = live_edition_synthesis(
            feed,
            api_key="test-key",
            model="mock-model",
            base_url="https://api.openai.com/v1",
            title="Your Morning Brief",
            client=SimpleNamespace(chat=SimpleNamespace(completions=completions)),
            model_catalog=releases,
        )
        self.assertEqual(1, len(brief.model_notes))
        self.assertEqual("North Lab says it beats Pine.", brief.model_notes[0].text)
        self.assertEqual(LMARENA_URL, brief.model_notes[0].source_url)
        assert completions.request is not None
        self.assertIn("model_notes", completions.request["response_format"]["json_schema"]["schema"]["properties"])
        self.assertIn("North Lab says it beats", completions.request["messages"][0]["content"])
        sent = json.loads(completions.request["messages"][1]["content"])
        self.assertEqual("", sent["model_catalog"][0]["description"])
        self.assertNotIn("openrouter", json.dumps(sent).casefold())

    def test_synthesis_drops_a_note_that_cites_another_model(self) -> None:
        releases = releases_from_openrouter(
            _load("openrouter-variants.json"),
            now=NOW,
            window_hours=60,
            limit=6,
        )
        self.assertGreaterEqual(len(releases), 2)
        cedar_page = "https://huggingface.co/example-lab/cedar-large"
        payload = _edition_payload(
            [
                {
                    "model_id": "example-lab/pine-mid",
                    "note": "North Lab says it beats Cedar.",
                    "source_url": cedar_page,
                },
                {
                    "model_id": "example-lab/cedar-large",
                    "note": "North Lab says it beats Pine.",
                    "source_url": cedar_page,
                },
            ]
        )

        class Completions:
            def create(self, **kwargs: object) -> dict[str, object]:
                return {"choices": [{"message": {"content": json.dumps(payload)}}]}

        feed = NewsletterFeed(
            synthetic=False,
            edition_date=date(2026, 11, 18),
            items=(
                NewsletterItem(
                    item_id="m1",
                    publication="Harbor Daily",
                    topic="Library",
                    title="Library budget vote",
                    excerpt="The council votes on Thursday.",
                    source_url="https://harbor-daily.example/library-vote",
                ),
            ),
        )
        brief = live_edition_synthesis(
            feed,
            api_key="test-key",
            model="mock-model",
            base_url="https://api.openai.com/v1",
            title="Your Morning Brief",
            client=SimpleNamespace(chat=SimpleNamespace(completions=Completions())),
            model_catalog=releases,
        )
        notes = {note.model_id: note for note in brief.model_notes}
        self.assertNotIn("example-lab/pine-mid", notes)
        self.assertEqual("North Lab says it beats Pine.", notes["example-lab/cedar-large"].text)
        self.assertEqual(cedar_page, notes["example-lab/cedar-large"].source_url)


if __name__ == "__main__":
    unittest.main()
