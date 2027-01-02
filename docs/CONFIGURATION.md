# Configuration

This is the long version of the setup notes. The short path is in the [README](../README.md). Copy `config.example.toml` to `config.toml` and edit the copy. `config.toml` is gitignored.

Do not put a password or an API key in the config file. If you do, the run stops.

## Mailbox

The connection uses IMAP over TLS and checks the server certificate. It opens the folder read-only and does not mark mail as read, move it, or delete it.

Set the host, the address you log in with, the folder (usually `INBOX`), and the sender list. A domain keeps every address at that domain. A full address keeps only that one. Mail from anyone else is not opened. By default only unread mail in that window is fetched. Set `unread_only` to false if you also want mail you have already opened.

`hours` is how far back to read. The default is 24. The maximum is 168.

Make an app password at your mail provider. This is not your normal password.

Gmail. Turn on 2-step verification, then create an app password:
[Google's app password page](https://support.google.com/accounts/answer/185833).
Turn IMAP on:
[Gmail IMAP settings](https://support.google.com/mail/answer/7126229).
Host `imap.gmail.com`, port 993. If you also want the brief emailed back to you, SMTP is `smtp.gmail.com`, port 587.

Outlook. An app password, when the account still offers one, is under the Microsoft account security page:
[Microsoft's app password page](https://support.microsoft.com/en-us/accounts-billing/manage/how-to-get-and-use-app-passwords).
Host `outlook.office365.com`, port 993. Many Outlook and Microsoft 365 accounts no longer accept this kind of login. If the run says the login failed, this program cannot use that account.

iCloud. Create an app-specific password:
[Apple's app-specific password page](https://support.apple.com/en-us/102654).
Host `imap.mail.me.com`, port 993. The login is the full iCloud address.
SMTP is `smtp.mail.me.com`, port 587.

Fastmail. Settings, Privacy and Security, app passwords:
[Fastmail's app password page](https://www.fastmail.help/hc/en-us/articles/360058752854-App-passwords).
Host `imap.fastmail.com`, port 993. SMTP is `smtp.fastmail.com`, port 587.

There is no Microsoft or Google sign-in flow. Accounts that have dropped app passwords cannot be used here.

To try the page before connecting a mailbox, save a few newsletters as `.eml` files in a folder and add `--eml-dir` with that folder. You still need a model unless the folder has no matching mail.

## Model provider

You need three settings: where to send the request, which model, and a key if that provider asks for one. The default, if you set only the model and the key, is OpenAI.

OpenAI:

```bash
export LLM_BASE_URL="https://api.openai.com/v1"
export LLM_MODEL="a-model-on-your-account-that-can-return-json"
export LLM_API_KEY="your-key"
```

[OpenAI's data guide](https://developers.openai.com/api/docs/guides/your-data).

Mistral, as one EU-hosted API. This is an example of the settings, not a statement of their terms:

```bash
export LLM_BASE_URL="https://api.mistral.ai/v1"
export LLM_MODEL="a-model-name-from-your-mistral-account"
export LLM_API_KEY="your-key"
```

[Mistral's docs](https://docs.mistral.ai/). Check Mistral's data and training terms yourself. This page does not describe them.

Ollama on your own computer. No key. The model name is whatever you have already downloaded. LM Studio is the same idea with its own port, often `http://127.0.0.1:1234/v1`.

```bash
export LLM_BASE_URL="http://127.0.0.1:11434/v1"
export LLM_MODEL="the-model-you-downloaded"
```

[Ollama's OpenAI-compatible API](https://docs.ollama.com/api/openai-compatibility).
[LM Studio's compatible endpoint](https://lmstudio.ai/docs/developer/openai-compat).

`LLM_BASE_URL` and `LLM_MODEL` may also be written under `[llm]` in `config.toml`. The environment wins. The key stays out of the file.

Older names `OPENAI_API_KEY` and `OPENAI_MODEL` still work when the `LLM_` ones are unset.

Optional two-step mode: set `LLM_SMALL_MODEL`, or `small_model` under `[llm]`. That model reads each item and returns a few facts plus a relevance score. Items under `relevance_min` (default 40) are dropped. The main model then writes the brief. Both calls use the same base URL and the same key. Leave the small model unset and there is only one call. If the small model's answer is malformed, or it scores every item below the line, the run keeps the original items and still writes the brief.

When the provider returns token counts, the run prints a line such as `tokens: 1200 in, 400 out; estimated cost $0.0011`. Set your own prices per million tokens under `[llm]`. They are not a quote.

```toml
[llm]
input_per_million = 0.40
output_per_million = 1.60
```

If the model answer is cut off or does not match the schema, the run tries once more and then stops. It does not write a partial page.

## Secrets and the keychain

The mailbox password, the model key, and the optional Resend key are read from the environment or the keychain. They are not written into the config file, the HTML, or the log.

On a Mac you can put a secret in the keychain instead of the environment. It will ask you to type it, so it does not land in shell history:

```bash
security add-generic-password -s newsletter-brief -a llm -U
security add-generic-password -s newsletter-brief -a mailbox -U
security add-generic-password -s newsletter-brief -a resend-api-key -U
```

On Linux, if `secret-tool` is installed:

```bash
secret-tool store --label "newsletter brief model" service newsletter-brief account llm
```

Or, for one run:

```bash
export LLM_API_KEY="your-key"
export NEWSLETTER_BRIEF_MAILBOX_PASSWORD="the-app-password"
export RESEND_API_KEY="your-resend-key"
```

`RESEND_API_KEY` is needed when `delivery.provider` is `"resend"` or `"resend_broadcast"`. Direct Resend sends can use a sending-only key. Broadcasts need a `full_access` key, because a sending-only key cannot create a broadcast.

## One Gmail label

Gmail shows a label as an IMAP folder. A nested label uses a slash, and a space in the name is fine. Point `folder` at that label and set folder mode. You do not list senders. Every message in the label is treated as a newsletter.

```toml
[mailbox]
folder = "Your Label"

[senders]
mode = "folder"
```

This mode is refused when the folder is `INBOX`, in any capitalization, so a typo cannot send the whole inbox to a model. `INBOX/Newsletters` is a different folder and is allowed.

Everything in that label is sent to the configured model provider, up to the size cap. Use a label that contains only newsletters.

To see the sender domains in the folder without calling a model:

```bash
python -m newsletter_brief senders --config config.toml --hours 720
```

The command prints domains and counts only. It does not print subjects or bodies. Paste the domains into `senders.allow` if you would rather keep the allow list. `--hours 720` looks back about 30 days. The default is the window in the config.

## Several folders

`[[sections]]` reads more than one label. Each entry has a name, a folder, a window in hours, and an optional day filter: `weekday`, `sat`, `sun`, or `weekend`. A missing filter means every day. The single-folder settings are used when this list is absent.

```toml
[[sections]]
name = "AI"
folder = "Newsletters/AI"
hours = 24
days = "weekday"

[[sections]]
name = "Tech & SaaS"
folder = "Newsletters/Tech"
hours = 24
days = "weekday"

[[sections]]
name = "Fintech"
folder = "Newsletters/Fintech"
hours = 24
days = "weekday"

[[sections]]
name = "VC & Funds"
folder = "Newsletters/VC"
hours = 24
days = "weekday"

[[sections]]
name = "Markets & Big Tech"
folder = "Newsletters/Markets"
hours = 24
days = "weekday"

[[sections]]
name = "Politics"
folder = "Newsletters/Politics"
hours = 24
days = "weekday"

[[sections]]
name = "Weekend"
folder = "Newsletters/Weekend"
hours = 48
days = "sat"

[[sections]]
name = "Read Longer"
folder = "Newsletters/Read Longer"
hours = 72
days = "sun"
```

With the days above, Monday to Friday opens the six weekday folders. Saturday opens Weekend, and that folder looks back 48 hours. Sunday opens Read Longer, and that folder looks back 72 hours. A folder with no day filter opens every day. `weekend` means Saturday and Sunday. The day is the computer's local day. Section names can be anything. They are shown in this order. The pill colors repeat if you add more.

## RSS and Atom feeds

Optional. Feed items from the last N hours join the same pipeline as mail, including the link check. Tracking parameters are removed. Only `https` URLs are fetched, with a timeout and a size cap. `max_entries` is how many recent entries to keep from each feed. A source can name a section. The same link in mail and in a feed is kept once, and the mail copy wins.

```toml
[feeds]
hours = 24
max_entries = 8
urls = ["https://harbor-daily.example/feed.xml"]

[[feeds.sources]]
url = "https://canopy-notes.example/feed.xml"
section = "AI"
max_entries = 5
```

Feed text is sent to the configured model provider, the same way newsletter text is. The offline demo does not fetch feeds.

## Articles, context, edition, and memory

Fetching the page behind a link is off unless you turn it on. It is https only, capped, and uses the same tracking cleanup, timeout, and size limit.

```toml
[articles]
enabled = false
max_articles = 4
```

Before any model call, plain code drops duplicate links and near-duplicate headlines, cuts unsubscribe and view-in-browser footers before it trims the text, and keeps at most `limits.max_items_per_section` items in each section (the default is 8). The log line is `items before prefilter` and `after`.

The brief asks the model for N short facts (default 5), one lead story, and story cards per section up to `edition.max_cards` (default 4). Each headline is a plain sentence that says who did what, in about 15 words. Each card adds one "why it matters" line, and can include a short reactions line from that source. A card may also include one `context` line of about 25 words: who a lesser-known company or person is, or one useful comparison that is not already in the newsletter text. That line is left empty unless it comes from a fetched article, another item in the same edition, or an optional Wikipedia summary. The page shows the source as a small link. Wikipedia lookups are off unless you set `context.lookup` to true. They are https only, time out, and stop after a few calls. Every link still has to be one of the input links.

```toml
[edition]
facts = 5
max_cards = 4

[context]
lookup = false
max_lookups = 4
timeout_seconds = 8
```

Topics under `[interests]` are optional. They only steer the "why this matters" box. They are not treated as facts.

A small JSON file remembers recent headlines, links, and Message-IDs so the next run can skip them. Message-IDs matter when `unread_only` is false, because those letters stay unread and would otherwise be summarized again. The headline window defaults to two days. Message-IDs are kept for 21 days. The file is `output/state.json`, which is gitignored. `--force` reads the mail again even when those ids are already stored. If a later run finds nothing new, it leaves the existing `brief.html` in place instead of replacing it with an empty page. Delete the state file if you want those items back.

```toml
[memory]
path = "output/state.json"
days = 2
```

German items stay in German.

## Optional extras

Luma invites in the mailbox become Berlin tickets. The box is left out when there are none, and a macro date such as a Fed meeting is not a ticket. The example config turns `[luma]` on, with `berlin_only` true.

```toml
[luma]
enabled = true
berlin_only = true
```

`[pulse]` fetches Hacker News and Reddit into a compact strip. It is off until `enabled` is true. If one of those sites is down, that source is skipped and the brief still writes. Each row links to the discussion page (HN item or Reddit comments), not the outbound article. Titles stay verbatim and never go through the model. `min_score` drops quieter Reddit posts; when it is above zero and Reddit JSON is blocked, the RSS fallback is skipped because RSS has no scores.

Hacker News uses Algolia first and falls back to the public Firebase feed when Algolia is empty or unreachable. Reddit from cloud hosts (including GitHub Actions) usually needs a free script-app OAuth pair in `REDDIT_CLIENT_ID` and `REDDIT_CLIENT_SECRET`; without those, anonymous JSON/RSS is tried and often blocked. Status lines print to stderr so CI logs show how many threads landed.

```toml
[pulse]
enabled = true
hn = true
hn_limit = 3
subreddits = ["LocalLLaMA", "MachineLearning"]
per_subreddit = 2
min_score = 25
timeout_seconds = 8
```

Model Mania is off unless `model_mania.enabled` is true. It lists models added to a public catalog in the last `window_hours` (default 60), at most six. Name, maker, context length and price per million tokens come from that catalog. A `:batch` or `:free` id is the same model, not a second row, so it does not use up the six slots. Models whose output is audio or image are left out. An optional open-weight list fills any slots that are left, with a minimum like count and a maximum age. The summary may add one sentence per model, and only when that sentence cites a link for that model, or LMArena, or Artificial Analysis. A link that belongs to a different model is dropped. A comparison has to say who claims it. The block does not quote scores. A failed fetch is a log warning and no block.

```toml
[model_mania]
enabled = false
window_hours = 60
max_models = 6
huggingface = false
huggingface_min_likes = 100
huggingface_max_age_hours = 168
```

## Figures

The numbers are not written by the model. Code fetches them from free public sources. No key.

- `eur-xxx` uses the ECB euro reference rates
- gold and the listed indexes (`spx`, `ndx`, `dji`, `dax`, `stoxx50`) use Yahoo Finance chart quotes
- `btc-usd` and `eth-usd` use CoinGecko

A failed quote is marked `unavailable` on the page. The email leaves that row out. The model is not asked to fill a gap.

```toml
[figures]
show = ["eur-usd", "eur-gbp", "gold", "spx", "ndx", "dji", "dax", "stoxx50", "btc-usd", "eth-usd"]
```

## Limits

Text sent to the model is capped unless you turn a limit off. The defaults, used when `[limits]` omits a key, are 48 messages, 20,000 characters each, and 120,000 characters in total. Set `max_messages`, `max_chars_per_message`, or `max_total_chars` to 0 to disable that limit. The example config sets all three to 0. With `max_total_chars = 0`, stories are not dropped for the text cap and the run does not log that the cap was reached. While a cap is on, the trim keeps one item from each section before it fills the rest. Negative numbers are rejected. `max_items_per_section` stays a count from 1 to 40.

Links have to be https. Tracking parameters are removed. A known redirect is followed only with one short request, and only when that is cheap. If it is not, the original link is kept.

Before the model call, input URLs are swapped for short ids such as `u1`. After the model returns, those ids are swapped back. The link check then compares every URL in the output with the links from that day's inputs.

## Email delivery

Leave `delivery.enabled` false if you only want the HTML file.

When enabled, the default provider is SMTP. Set the SMTP host, and the program uses the same mailbox login and the same app password. Gmail uses `smtp.gmail.com` on port 587. The From line uses the brief title, or `delivery.sender_name` when that is set, so the inbox shows a name instead of the raw address. The subject is a short preview of the headlines. Add addresses under `delivery.bcc` when you want someone else to receive it without seeing the other addresses.

```toml
[delivery]
enabled = true
smtp_host = "smtp.gmail.com"
smtp_port = 587
to = "you@example.com"
# sender_name = "the gist"
# bcc = ["partner@example.com"]
```

You can set `delivery.provider` to `"resend"` instead. Then set `delivery.from_email` to an address on a domain verified in Resend, such as `brief@example.com`, and put the API key in `RESEND_API_KEY` or the keychain account `resend-api-key`. SMTP host and port can stay at their defaults. The code posts to `https://api.resend.com/emails`.

```toml
[delivery]
enabled = true
provider = "resend"
from_email = "brief@example.com"
sender_name = "the gist"
to = "you@example.com"
```

You can set `delivery.provider` to `"resend_broadcast"` to send one Resend Broadcast to a segment. Set `delivery.from_email` and `delivery.segment_id`. The segment id is not a secret; a placeholder looks like `00000000-0000-4000-8000-000000000000`. `to` and `bcc` are ignored, because Resend delivers the broadcast to every contact in that segment. The HTML and plain-text parts include Resend's unsubscribe placeholder, which Resend fills in for each contact. The local `output/brief.html` file, SMTP mail, and direct `"resend"` mail do not include that placeholder. Broadcasts need a `full_access` `RESEND_API_KEY` (or the keychain account `resend-api-key`). A sending-only key is refused. The code posts to `https://api.resend.com/broadcasts` with `"send": true`.

```toml
[delivery]
enabled = true
provider = "resend_broadcast"
from_email = "brief@example.com"
segment_id = "00000000-0000-4000-8000-000000000000"
sender_name = "the gist"
```

The emailed HTML is kept under 85 KB. Icons and the animated mascots (`gist-mascot-blink.gif` and `gist-mascot-waving.gif`) load from `docs/assets/email/` on GitHub Pages, or from `delivery.asset_base_url` if you set that. The message carries no image attachments.

The run records the local date after a successful send. If the job starts again the same day, it stops before reading mail or calling a model and prints `Already sent today`. `--force` runs anyway. `--no-send` writes the file and does not record the send.

## Run it every morning

On your own computer, use the computer's local clock, not a UTC hour, so 08:00 stays 08:00 when the clocks change. A cron line:

```text
0 8 * * * cd /REPLACE/WITH/newsletter-brief && .venv/bin/python -m newsletter_brief run --config /REPLACE/WITH/newsletter-brief/config.toml
```

On a Mac, a launchd agent runs in your login session, where the keychain is available. Copy `schedule/com.newsletter-brief.plist.example` to `~/Library/LaunchAgents/com.newsletter-brief.plist`, replace the paths, then load it with `launchctl load` on that file. `StartCalendarInterval` at hour 8 and minute 0 is also local time.

GitHub Actions schedules use UTC, which drifts across the clock change.

There is a GitHub Actions template at `schedule/github-actions.example.yml`. It is not in `.github/workflows`, and the job is switched off, so nothing in this public repo runs it. If you copy it into a private repository, turn the job on, and add a schedule, your newsletter text passes through GitHub's runners and then to your model provider. Keep that repository private. Do not put the password or the key in the file. Put `config.toml` in the `NEWSLETTER_BRIEF_CONFIG` secret, and put the mailbox password, model key, and optional Resend key in repository secrets.

## What leaves the machine

- The newsletter text that passed the sender list and the size cap is sent to whichever model provider you configure, along with the topics you wrote in the config. If you want that text to stay on your machine, use a local model. If you want EU hosting, pick an EU provider and check its data and training terms yourself.
- Requests for the figures you asked for go to the ECB, to Yahoo Finance for gold and the indexes, and to CoinGecko. Those requests do not include newsletter text.
- If you turn on Model Mania, one request goes to the public model catalog, and, if you ask for it, one request goes to the public open-weight list. Those requests do not include newsletter text.
- If you turn on email delivery, the finished page goes through SMTP, through Resend to `delivery.to`, or through a Resend Broadcast to `delivery.segment_id`, depending on `delivery.provider`.
- If you turn on the GitHub Actions template, the same text also passes through GitHub's runners. It does not run unless you copy it and enable it.

For OpenAI only, the request also asks that provider not to store the response. Other providers do not get that flag, because it is not theirs. What they store is in their own terms.

Nothing else is sent. The program does not mark, move, or delete mail.

## Cost

This is an estimate, not a quote, and it only applies if you use a priced API.

Assumption: one run a day, at the default text cap of about 120,000 characters of newsletter text in (roughly 30,000 tokens) and about 1,500 tokens of brief out. Set `limits.max_total_chars` to 0 when you want the whole window sent instead. At a small-model list price around $0.40 per million input tokens and $1.60 per million output tokens, that is roughly two US cents a day at the default cap. Those were public rates in the gpt-4.1-mini class in 2025. A larger priced model can be several cents. A local model has no API fee. Your provider's prices change, and your newsletters may be shorter than the cap. Check the prices on the account you actually use.

A run that stops before the model call, including a morning with no matching mail, does not call the provider.
