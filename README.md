# the gist · newsletter-brief

I subscribe to way too many newsletters and never have time to read them all. Most mornings I would skim two or three, then let the rest pile up until I marked everything read.

**the gist** is the newsletter for all your newsletters. It reads my inbox (and optional feeds), then sends one clean morning brief: a 30-second scan, one deeper story, a strip of market numbers, and a few extras when they are worth it.

[Live demo](https://berlena.github.io/newsletter-brief/) · [Sign up](https://lenaschaefer.me/gist) · [Configuration](docs/CONFIGURATION.md) · MIT

<p align="center"><img src="docs/email-preview.png" alt="the gist email preview" width="460"></p>

*(Demo stories, people, and links are fictional.)*

## Quick start

No mailbox or API key needed for the offline demo:

```bash
python -m newsletter_brief demo --offline --output dist/index.html
```

Open `dist/index.html`. It should match the [live demo](https://berlena.github.io/newsletter-brief/).

## What you get

- One HTML page and a compact email (`the gist`) from the newsletters you already get
- Read-only IMAP (nothing gets marked read or moved) or RSS feeds
- Market and FX figures fetched in Python, so the model never invents numbers
- Delivery over SMTP, Resend, or a Resend Broadcast to a segment

## Run it on your own inbox

Needs Python 3.12+.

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
3. Edit `config.toml` with your IMAP folder or Gmail labels, optional feeds, and delivery settings.
4. Set secrets as environment variables (`LLM_API_KEY`, `NEWSLETTER_BRIEF_MAILBOX_PASSWORD`, and `RESEND_API_KEY` if you use Resend) or save them in your macOS Keychain under the service name `newsletter-brief`.
5. Run it:
   ```bash
   python -m newsletter_brief run --config config.toml
   ```

For multi-folder labels, Resend, optional extras, and a daily GitHub Actions schedule, see [docs/CONFIGURATION.md](docs/CONFIGURATION.md).

## Catch a bad link on purpose

```bash
python -m newsletter_brief demo --offline \
  --prepared-response demo/ungrounded_response.json \
  --output dist/ungrounded.html
```

That exits with an error and writes no HTML. CI runs this check on every push.

## Feedback

If you try it or hit an email-client quirk I missed, open an issue. Friends can also [sign up for the live brief](https://lenaschaefer.me/gist).

## License

MIT. See [LICENSE](LICENSE).
