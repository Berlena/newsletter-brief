"""Build one brief from a mailbox or a folder of .eml files."""

from __future__ import annotations

import logging
import os
import sys
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from newsletter_brief.articles import fetch_articles
from newsletter_brief.config import AppConfig
from newsletter_brief.context_lookup import lookup_summaries, names_from_items
from newsletter_brief.feeds import FeedError, FeedRequest, read_feeds
from newsletter_brief.figures import fetch_figures
from newsletter_brief.inbox import (
    FolderRead,
    default_head,
    read_eml_directory,
    read_imap,
    trim_to_budget,
)
from newsletter_brief.luma import events_from_email, events_from_text
from newsletter_brief.mailer import (
    RESEND_UNSUBSCRIBE_URL,
    send_brief,
    send_brief_broadcast,
    send_brief_resend,
    subject_line,
)
from newsletter_brief.model_mania import bind_notes, fetch_model_releases
from newsletter_brief.models import Brief, LumaEvent, NewsletterFeed, NewsletterItem, Story
from newsletter_brief.pulse import fetch_pulse
from newsletter_brief.prefilter import dedupe_links, finish_prefilter
from newsletter_brief.provider import ProviderError, resolve_provider, resolve_small_model
from newsletter_brief.email_html import render_email
from newsletter_brief.renderer import render_html
from newsletter_brief.secrets import (
    MAILBOX_ACCOUNT,
    MAILBOX_ENV,
    REDDIT_CLIENT_ID_ENV,
    REDDIT_CLIENT_SECRET_ENV,
    RESEND_ACCOUNT,
    RESEND_ENV,
    read_secret,
    redact,
    require_secret,
)
from newsletter_brief.statefile import (
    StateError,
    drop_seen,
    load_memory,
    local_day,
    remember,
    save_memory,
)
from newsletter_brief.synthesis import (
    SynthesisError,
    Usage,
    distill_items,
    format_usage,
    live_edition_synthesis,
)

LOGGER = logging.getLogger("newsletter_brief")
TEXT_CAP_NOTICE = "Some stories were left out because the text cap was reached."


class RunError(RuntimeError):
    """Raised for a personal-run failure whose message has already been redacted."""


class AlreadySent(RunError):
    """Today's brief was already emailed. The run stops before any model call."""


def _quiet_brief(config: AppConfig, moment: datetime, figures: tuple[Any, ...]) -> Brief:
    """A real empty day. No placeholder story inside a section."""

    return Brief(
        synthetic=False,
        title=config.title,
        edition="Morning brief",
        edition_date=moment.date(),
        read_time_minutes=1,
        opening_note="Nothing new arrived in this window.",
        why_this_matters="",
        top_lines=(),
        lead_story=Story(
            title="Nothing new arrived in this window.",
            summary="The mailbox was read. There was nothing new to add.",
            why_it_matters="The mailbox was read.",
            key_fact="Mailbox was read",
            source_label="",
            source_url="",
        ),
        sections=(),
        figures=tuple(figures),
        public_demo=False,
    )


def _real_brief_on_disk(path: Path) -> bool:
    if not path.is_file():
        return False
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return False
    if "<html" not in text.casefold():
        return False
    return 'data-brief="empty"' not in text


def run_brief(
    config: AppConfig,
    *,
    eml_dir: Path | None = None,
    send: bool = True,
    client: Any | None = None,
    figure_get: Any | None = None,
    smtp_factory: Any | None = None,
    resend_opener: Any | None = None,
    now: datetime | None = None,
    connector: Any | None = None,
    keychain_runner: Any | None = None,
    force: bool = False,
    feed_get: Any | None = None,
    article_get: Any | None = None,
    context_get: Any | None = None,
    model_get: Any | None = None,
    pulse_get: Any | None = None,
) -> Path:
    secrets: list[str] = []
    try:
        return _run(
            config,
            secrets,
            eml_dir=eml_dir,
            send=send,
            client=client,
            figure_get=figure_get,
            smtp_factory=smtp_factory,
            resend_opener=resend_opener,
            now=now,
            connector=connector,
            keychain_runner=keychain_runner,
            force=force,
            feed_get=feed_get,
            article_get=article_get,
            context_get=context_get,
            model_get=model_get,
            pulse_get=pulse_get,
        )
    except AlreadySent:
        raise
    except Exception as exc:
        message = redact(str(exc), secrets)
        if type(exc) in {SynthesisError, RunError, ProviderError}:
            raise type(exc)(message) from None
        raise RunError(message) from None


def _run(
    config: AppConfig,
    secrets: list[str],
    *,
    eml_dir: Path | None,
    send: bool,
    client: Any | None,
    figure_get: Any | None,
    smtp_factory: Any | None,
    resend_opener: Any | None,
    now: datetime | None,
    connector: Any | None,
    keychain_runner: Any | None,
    force: bool,
    feed_get: Any | None,
    article_get: Any | None,
    context_get: Any | None,
    model_get: Any | None,
    pulse_get: Any | None,
) -> Path:
    def note(message: str) -> None:
        LOGGER.info(redact(message, secrets))

    moment = now or datetime.now(timezone.utc)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    edition_date = moment.date()
    today = local_day(moment)
    memory_path = config.memory.path if config.memory is not None else config.output_path.with_name("state.json")
    memory_days = config.memory.days if config.memory is not None else 2
    if send and config.delivery.enabled and not force:
        if load_memory(memory_path).already_sent(today):
            raise AlreadySent(
                f"Already sent today ({today.isoformat()}, local time). "
                "No mail was read and no model was called."
            )

    def _read_luma(raw: bytes) -> tuple[LumaEvent, ...]:
        return events_from_email(raw, berlin_only=config.luma.berlin_only)

    luma_parser = _read_luma if config.luma.enabled else None
    accept_all = config.sender_mode == "folder"
    folders = tuple(
        FolderRead(
            folder=section.folder,
            hours=section.hours,
            name=section.name,
            days=section.days,
            unread_only=config.mailbox.unread_only,
        )
        for section in config.sections
    )
    if eml_dir is not None:
        collected = read_eml_directory(
            eml_dir,
            allowlist=config.senders,
            hours=config.mailbox.hours,
            max_chars=config.max_chars_per_message,
            max_total_chars=config.max_total_chars,
            now=moment,
            head=default_head,
            accept_all=accept_all,
            luma_parser=luma_parser,
        )
    else:
        password = require_secret(MAILBOX_ENV, MAILBOX_ACCOUNT, runner=keychain_runner)
        secrets.append(password)
        collected = read_imap(
            host=config.mailbox.host,
            port=config.mailbox.port,
            user=config.mailbox.user,
            password=password,
            folder=config.mailbox.folder,
            hours=config.mailbox.hours,
            allowlist=config.senders,
            max_messages=config.max_messages,
            max_chars=config.max_chars_per_message,
            max_total_chars=config.max_total_chars,
            now=moment,
            connector=connector,
            head=default_head,
            accept_all=accept_all,
            unread_only=config.mailbox.unread_only,
            folders=folders or None,
            luma_parser=luma_parser,
        )
    feed_items: list[NewsletterItem] = []
    if config.feeds:
        try:
            feed_items = read_feeds(
                tuple(
                    FeedRequest(
                        url=source.url,
                        section=source.section,
                        hours=source.hours,
                        max_entries=source.max_entries,
                    )
                    for source in config.feeds
                ),
                max_chars=config.max_chars_per_message,
                now=moment,
                get=feed_get,
            )
        except FeedError as exc:
            raise RunError(str(exc)) from None
    raw_items = list(collected.items) + feed_items
    deduped = dedupe_links(raw_items)
    articles = config.articles
    if articles is not None and articles.enabled and deduped:
        deduped = fetch_articles(
            deduped,
            max_articles=articles.max_articles,
            timeout=articles.timeout_seconds,
            max_bytes=articles.max_bytes,
            max_chars=config.max_chars_per_message,
            get=article_get,
        )
    prepared = finish_prefilter(
        deduped,
        max_chars=config.max_chars_per_message,
        max_per_section=config.max_items_per_section,
    )
    try:
        memory = load_memory(memory_path)
    except StateError as exc:
        raise RunError(str(exc)) from None
    if force:
        note("force: including items already seen")
    else:
        prepared = drop_seen(prepared, memory, today=today, days=memory_days)
    trimmed_items, trimmed = _trim_total(prepared, config.max_total_chars)
    note(
        f"messages kept: {collected.kept_messages}; "
        f"stories: {len(collected.items)}; "
        f"skipped: {collected.skipped_senders}"
    )
    note(f"items before prefilter: {len(raw_items)}; after: {len(trimmed_items)}")
    numbered = tuple(
        replace(item, item_id=f"m{index}-l1")
        for index, item in enumerate(trimmed_items, start=1)
    )
    if not numbered and _real_brief_on_disk(config.output_path):
        note("no new items; left the existing brief in place")
        return config.output_path

    luma_events = _luma_events(config, collected.luma_events, raw_items)
    pulse = ()
    if config.pulse.enabled:
        for env_name in (REDDIT_CLIENT_ID_ENV, REDDIT_CLIENT_SECRET_ENV):
            value = os.environ.get(env_name, "").strip()
            if value:
                secrets.append(value)
        pulse, pulse_notes = fetch_pulse(
            hn=config.pulse.hn,
            hn_limit=config.pulse.hn_limit,
            subreddits=config.pulse.subreddits,
            per_subreddit=config.pulse.per_subreddit,
            min_score=config.pulse.min_score,
            timeout=config.pulse.timeout_seconds,
            get=pulse_get,
        )
        for line in pulse_notes:
            note(line)
            print(redact(line, secrets), file=sys.stderr)

    figures = fetch_figures(config.figures, get=figure_get) if config.figures else ()
    mania = config.model_mania
    releases = fetch_model_releases(
        enabled=mania.enabled,
        window_hours=mania.window_hours,
        max_models=mania.max_models,
        timeout_seconds=mania.timeout_seconds,
        max_bytes=mania.max_bytes,
        huggingface=mania.huggingface,
        huggingface_min_likes=mania.huggingface_min_likes,
        huggingface_max_age_hours=mania.huggingface_max_age_hours,
        now=moment,
        get=model_get,
    )
    if trimmed or collected.trimmed:
        note(TEXT_CAP_NOTICE)
        print(TEXT_CAP_NOTICE, file=sys.stderr)

    usage = Usage()
    called_model = False
    brief: Brief | None = None
    if not numbered:
        brief = None
    else:
        provider = resolve_provider(
            config_base_url=config.llm_base_url,
            config_model=config.llm_model,
            runner=keychain_runner,
        )
        if provider.api_key:
            secrets.append(provider.api_key)
        small = resolve_small_model(config.small_model)
        model_items = numbered
        if small:
            called_model = True
            model_items = distill_items(
                numbered,
                api_key=provider.api_key or "",
                model=small,
                base_url=provider.base_url,
                interests=config.topics,
                relevance_min=config.relevance_min,
                max_chars=config.max_chars_per_message,
                client=client,
                usage=usage,
            )
            note(f"items after the small model: {len(model_items)}")
        if not model_items:
            brief = None
        else:
            called_model = True
            feed = NewsletterFeed(
                synthetic=False,
                edition_date=edition_date,
                items=model_items,
            )
            context_sources = ()
            if config.context is not None and config.context.lookup:
                context_sources = tuple(
                    source.as_dict()
                    for source in lookup_summaries(
                        names_from_items(model_items),
                        timeout=config.context.timeout_seconds,
                        max_lookups=config.context.max_lookups,
                        get=context_get,
                    )
                )
            brief = live_edition_synthesis(
                feed,
                api_key=provider.api_key or "",
                model=provider.model,
                base_url=provider.base_url,
                title=config.title,
                interests=config.topics,
                client=client,
                fact_count=config.fact_count,
                max_cards=config.max_cards,
                usage=usage,
                context_sources=context_sources,
                model_catalog=releases,
            )
            brief = replace(
                brief,
                title=config.title,
                figures=figures,
                public_demo=False,
                model_releases=bind_notes(releases, brief.model_notes),
                model_notes=(),
            )

    if brief is None:
        if _real_brief_on_disk(config.output_path):
            note("no new items; left the existing brief in place")
            return config.output_path
        brief = replace(
            _quiet_brief(config, moment, figures),
            model_releases=releases,
        )
    brief = replace(brief, luma_events=luma_events, pulse=pulse)
    html = render_html(brief, audience=config.audience, subtitle=config.subtitle)
    config.output_path.parent.mkdir(parents=True, exist_ok=True)
    # Write only after the link check has passed. A failed check raises above.
    config.output_path.write_text(html, encoding="utf-8")
    note(f"wrote brief to {config.output_path}")
    if called_model:
        print(
            format_usage(
                usage,
                input_per_million=config.input_per_million,
                output_per_million=config.output_per_million,
            )
        )

    sent = False
    if send and config.delivery.enabled:
        subject = subject_line(brief, title=config.title)
        broadcast = config.delivery.provider == "resend_broadcast"
        html_email = render_email(
            brief,
            subtitle=config.subtitle,
            asset_base_url=config.delivery.asset_base_url,
            unsubscribe_url=RESEND_UNSUBSCRIBE_URL if broadcast else None,
            feedback_url=config.feedback_url,
        )
        sender_name = config.delivery.sender_name or config.title
        if broadcast:
            api_key = read_secret(RESEND_ENV, RESEND_ACCOUNT, runner=keychain_runner) or ""
            if api_key:
                secrets.append(api_key)
            send_brief_broadcast(
                api_key=api_key,
                from_email=config.delivery.from_email,
                segment_id=config.delivery.segment_id,
                sender_name=sender_name,
                subject=subject,
                html=html_email,
                name=f"the gist · {brief.edition_date.isoformat()}",
                opener=resend_opener,
            )
        elif config.delivery.provider == "resend":
            api_key = require_secret(RESEND_ENV, RESEND_ACCOUNT, runner=keychain_runner)
            secrets.append(api_key)
            send_brief_resend(
                api_key=api_key,
                from_email=config.delivery.from_email,
                recipient=config.delivery.to,
                sender_name=sender_name,
                subject=subject,
                html=html_email,
                bcc=config.delivery.bcc,
                opener=resend_opener,
            )
        else:
            password = require_secret(MAILBOX_ENV, MAILBOX_ACCOUNT, runner=keychain_runner)
            secrets.append(password)
            send_brief(
                host=config.delivery.smtp_host,
                port=config.delivery.smtp_port,
                user=config.mailbox.user,
                password=password,
                recipient=config.delivery.to,
                sender_name=sender_name,
                subject=subject,
                html=html_email,
                client_factory=smtp_factory,
                bcc=config.delivery.bcc,
            )
        sent = True
        note("sent the brief")
    if send:
        titles = [brief.lead_story.title]
        titles.extend(story.title for section in brief.sections for story in section.stories)
        remember(
            memory,
            list(numbered),
            titles,
            today=today,
            days=memory_days,
            sent=sent,
        )
        save_memory(memory_path, memory)
    return config.output_path


def _luma_events(
    config: AppConfig,
    from_mail: tuple[object, ...],
    items: list[NewsletterItem],
) -> tuple[LumaEvent, ...]:
    if not config.luma.enabled:
        return ()
    found: list[LumaEvent] = [event for event in from_mail if isinstance(event, LumaEvent)]
    for item in items:
        blob = f"{item.title}\n{item.excerpt}"
        lowered = blob.casefold()
        if "lu.ma" not in lowered and "luma.com" not in lowered:
            continue
        found.extend(
            events_from_text(
                blob,
                berlin_only=config.luma.berlin_only,
                fallback_title=item.title,
            )
        )
    seen: set[str] = set()
    kept: list[LumaEvent] = []
    for event in found:
        if event.url in seen:
            continue
        seen.add(event.url)
        kept.append(event)
    return tuple(kept)


def _trim_total(items: list[NewsletterItem], max_total_chars: int) -> tuple[list[NewsletterItem], bool]:
    """Drop stories that would pass the total text cap.

    ``max_total_chars`` of 0 keeps every story and does not report a trim.
    Otherwise the trim keeps one item from each section before it fills the rest.
    """

    return trim_to_budget(items, max_total_chars)
