# newsletter-brief

I subscribe to way too many newsletters and never have time to read them all. Most mornings I would either skim two or three and ignore the rest, or let them pile up until I gave up and marked everything read.

I built this to fix that for myself, learn how an LLM pipeline behaves when you run it every day, and have fun tinkering with email design. This repo is the public version with a fictional demo inbox so you can test it without connecting your own email, along with notes on the choices I made and what broke along the way.

[Live synthetic demo](https://berlena.github.io/newsletter-brief/) · [Configuration guide](docs/CONFIGURATION.md) · [Publication boundary](PUBLICATION_BOUNDARY.md) · MIT licensed

<p align="center"><img src="docs/email-preview.png" alt="the gist email preview" width="460"></p>

*(All publications, people, and links in the demo and screenshots are fictional.)*

## What it does

- Reads newsletters from your inbox over read-only IMAP (nothing gets marked read or moved) or from RSS feeds.
- Summarizes them into a single morning page and a compact email (`the gist`) using any OpenAI-compatible model endpoint.
- Fetches market and FX figures in Python so the model never guesses numbers.
- Sends the email via SMTP by default, including Gmail, through the Resend API if you want a custom sender domain, or as a Resend Broadcast to a segment.

## Why I set it up this way

- **Resend and Gmail SMTP:** SMTP is the default so you can try this with just an app password and no extra accounts. Emailing yourself from your own Gmail address makes Gmail and Apple Mail show the sender as "me", and sending to friends gets awkward. Optional Resend delivery lets it send from a custom domain with a proper display name. The code posts to Resend's public API. I still check their docs for region and account settings.
- **EU-hosted model (Mistral):** Any OpenAI-compatible endpoint works, including local models. I run mine on Mistral's API because it is EU-hosted. The newsletter text goes to whichever provider you configure, so check that provider's current data terms yourself.
- **Read-only IMAP:** The script opens folders read-only and never marks messages read, moves them, or deletes anything. If something breaks or I want to open an original issue, my inbox looks the same as before.
- **GitHub Actions instead of a local cron job:** Running this on a Mac with `launchd` or `cron` means you miss the brief whenever your laptop is asleep. I run mine from a tiny private repo with a scheduled GitHub Actions workflow every morning, which also keeps my personal `config.toml` and secrets separate from this public repo. The template in this repo is switched off. Copy it only into a private repo.
- **Market numbers from code:** FX rates, gold, indices, and crypto are fetched from free public endpoints (ECB, Yahoo Finance, CoinGecko) outside the LLM. If a fetch fails, the page prints "unavailable" and the email leaves that row out.

## What broke along the way

- **Hallucinated links:** Early versions produced summaries that looked fine on the surface but pointed to URLs that were never in my inbox. Now plain Python checks every URL in the model output against the actual links extracted from that day's emails and refuses to write the HTML if anything does not match.
- **Long tracking URLs:** Newsletter links are often long redirect URLs that bloat the prompt and get mangled by models. Replacing input URLs with short IDs before calling the model and swapping the real URLs back in afterward fixed that.
- **Email client quirks:** Apple Mail and Gmail are picky. Inline SVGs broke, MIME image attachments triggered paperclip icons, dark mode inverted colors weirdly, and Gmail clips emails over about 102 KB. Hosting small PNG icons and animated GIFs on GitHub Pages and keeping the HTML under 85 KB got it working on iPhone.

## Try the offline demo

No API key or mailbox needed:

```bash
python -m newsletter_brief demo --offline --output dist/index.html
```

Open `dist/index.html`. It should match `docs/index.html`.

To see the link check catch a hallucinated source on purpose:

```bash
python -m newsletter_brief demo --offline \
  --prepared-response demo/ungrounded_response.json \
  --output dist/ungrounded.html
```

That exits with an error and writes no HTML. CI runs this check on every push.

## Run it on your own inbox

Requires Python 3.12+.

1. Create a virtual environment and install the live dependencies:
   ```bash
   python -m venv .venv
   source .venv/bin/activate
   python -m pip install -e ".[live]"
   ```
2. Copy the example config (`config.toml` is gitignored):
   ```bash
   cp config.example.toml config.toml
   ```
3. Edit `config.toml` with your IMAP folder or Gmail labels, optional RSS feeds, and delivery settings (SMTP, Resend, or a Resend Broadcast).
4. Set your secrets as environment variables (`LLM_API_KEY`, `NEWSLETTER_BRIEF_MAILBOX_PASSWORD`, and `RESEND_API_KEY` if using Resend) or save them in your macOS Keychain under the service name `newsletter-brief`. Broadcasts need a `full_access` Resend key.
5. Run it:
   ```bash
   python -m newsletter_brief run --config config.toml
   ```

For multi-folder Gmail labels, Resend setup, optional extras (Luma events, Hacker News/Reddit, Model Mania), and running daily on GitHub Actions, see [docs/CONFIGURATION.md](docs/CONFIGURATION.md).

## Feedback

If you try it out or run into an email client quirk I missed, feel free to open an issue.

## License

MIT. See [LICENSE](LICENSE).
