"""Deterministic HTML for the brief page. The email has its own table layout."""

from __future__ import annotations

from datetime import date
from html import escape
from urllib.parse import urlsplit

from newsletter_brief.figures import quote_kind
from newsletter_brief.models import Brief, Figure, LumaEvent, ModelRelease, PulseItem, Section, Story
from newsletter_brief.presentation import (
    DEFAULT_SUBTITLE,
    card_copy,
    dedupe_sentences,
    emphasize,
    market_source_line,
    repeats_stated_fact,
    section_anchor,
)

_EXAMPLE_PULSE = (
    PulseItem(
        source="Hacker News",
        title="Ask HN: what did you automate this year that actually stuck?",
        url="https://news.ycombinator.com/item?id=1",
        points=412,
        comments=238,
    ),
    PulseItem(
        source="Hacker News",
        title="A small SQLite trick that cut overnight jobs in half",
        url="https://news.ycombinator.com/item?id=2",
        points=186,
        comments=54,
    ),
    PulseItem(
        source="Hacker News",
        title="Show HN: a tiny dashboard for local model evals",
        url="https://news.ycombinator.com/item?id=3",
        points=97,
        comments=31,
    ),
    PulseItem(
        source="r/LocalLLaMA",
        title="Which 7B model is still worth running on a 16GB laptop?",
        url="https://www.reddit.com/r/LocalLLaMA/comments/example/laptop/",
        points=220,
        comments=84,
    ),
    PulseItem(
        source="r/MachineLearning",
        title="Paper discussion: cheaper long-context without a bigger window",
        url="https://www.reddit.com/r/MachineLearning/comments/example/context/",
        points=140,
        comments=42,
    ),
)

_EXAMPLE_FIGURES = (
    Figure(
        figure_id="eur-usd",
        label="EUR to USD",
        value="1.00",
        source_name="Example",
        source_url="",
        as_of="example",
        available=True,
        change="+0.10%",
    ),
    Figure(
        figure_id="eur-gbp",
        label="EUR to GBP",
        value="0.80",
        source_name="Example",
        source_url="",
        as_of="example",
        available=True,
        change="-0.10%",
    ),
    Figure(
        figure_id="btc-usd",
        label="Bitcoin",
        value="10,000",
        source_name="Example",
        source_url="",
        as_of="example",
        available=True,
        change="+0.20%",
    ),
    Figure(
        figure_id="eth-usd",
        label="Ether",
        value="1,000",
        source_name="Example",
        source_url="",
        as_of="example",
        available=True,
        change="-0.20%",
    ),
    Figure(
        figure_id="gold",
        label="Gold",
        value="100.00",
        source_name="Example",
        source_url="",
        as_of="example",
        available=True,
        change="+0.10%",
    ),
    Figure(
        figure_id="spx",
        label="S&P 500",
        value="100.00",
        source_name="Example",
        source_url="",
        as_of="example",
        available=True,
        change="-0.10%",
    ),
    Figure(
        figure_id="ndx",
        label="Nasdaq 100",
        value="100.00",
        source_name="Example",
        source_url="",
        as_of="example",
        available=True,
        change="+0.10%",
    ),
    Figure(
        figure_id="dji",
        label="Dow Jones",
        value="100.00",
        source_name="Example",
        source_url="",
        as_of="example",
        available=True,
        change="-0.10%",
    ),
    Figure(
        figure_id="dax",
        label="DAX",
        value="100.00",
        source_name="Example",
        source_url="",
        as_of="example",
        available=True,
        change="+0.10%",
    ),
    Figure(
        figure_id="stoxx50",
        label="Euro Stoxx 50",
        value="100.00",
        source_name="Example",
        source_url="",
        as_of="example",
        available=True,
        change="-0.10%",
    ),
)

_THEMES = {
    "ai": "ai",
    "fintech": "fin",
    "finance": "fin",
    "finance operations": "fin",
    "vc": "vc",
    "vc & funds": "vc",
    "markets": "mkt",
    "markets & big tech": "mkt",
    "models": "mod",
    "model mania": "mod",
    "politics": "pulse",
    "operations": "ai",
    "responsible technology": "fin",
    "read longer": "vc",
    "weekend": "ber",
    "tech": "ai",
    "tech & saas": "ai",
    "climate": "fin",
    "local life": "vc",
}
_CYCLE = ("ai", "fin", "vc", "big", "mkt", "mod", "pulse", "ber")
_HINTS = (
    ("fintech", "fin"),
    ("finance", "fin"),
    ("market", "mkt"),
    ("model", "mod"),
    ("berlin", "ber"),
    ("politic", "pulse"),
    ("weekend", "ber"),
    ("climate", "fin"),
    (" vc", "vc"),
    ("fund", "vc"),
    ("tech", "ai"),
    ("ai", "ai"),
)

_MASCOT = """<svg class="gm" viewBox="0 0 64 64" aria-hidden="true" focusable="false">
    <circle class="gm-head" cx="32" cy="34" r="25"/>
    <path class="gm-arm" d="M6.5 28.5C4.6 27.6 3.4 28.4 3 30.4"/>
    <path class="gm-arm" d="M57.5 28.5c1.9-.9 3.1-.1 3.5 1.9"/>
    <circle class="gm-lens" cx="19.6" cy="31.5" r="12.4"/>
    <circle class="gm-lens" cx="44.4" cy="31.5" r="12.4"/>
    <circle class="gm-frame" cx="19.6" cy="31.5" r="12.4"/>
    <circle class="gm-frame" cx="44.4" cy="31.5" r="12.4"/>
    <path class="gm-frame" d="M32 29.6c-1.4-1.6-2.6-1.6-4 0"/>
    <g class="gm-glance"><g class="gm-blink">
      <ellipse class="gm-pupil" cx="20.4" cy="32.2" rx="3.7" ry="4.3"/>
      <ellipse class="gm-pupil" cx="45.2" cy="32.2" rx="3.7" ry="4.3"/>
      <circle class="gm-glint" cx="21.8" cy="30.4" r="1.35"/>
      <circle class="gm-glint" cx="46.6" cy="30.4" r="1.35"/>
    </g></g>
    <ellipse class="gm-cheek" cx="11.6" cy="44.6" rx="3.1" ry="1.9"/>
    <ellipse class="gm-cheek" cx="52.4" cy="44.6" rx="3.1" ry="1.9"/>
    <path class="gm-mouth" d="M28.6 49.4c1 1.5 2.2 2.2 3.4 2.2s2.4-.7 3.4-2.2"/>
  </svg>"""

_CHEVRON = (
    '<svg class="chev" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
    'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<path d="M6 9.5l6 6 6-6"/></svg>'
)
_INFO = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" '
    'stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/>'
    '<path d="M12 11v5M12 7.8v.2"/></svg>'
)
_PIN = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" '
    'stroke-linecap="round" stroke-linejoin="round"><path d="M12 21s6-5.2 6-10a6 6 0 1 0-12 0c0 4.8 6 10 6 10z"/>'
    '<circle cx="12" cy="11" r="1.6"/></svg>'
)
_ARROW = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" '
    'stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h14M13 6l6 6-6 6"/></svg>'
)

_ICONS = {
    "top": (
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" '
        'stroke-linecap="round" stroke-linejoin="round"><path d="M4 6.5h2M4 12h2M4 17.5h2"/>'
        '<path d="M10 6.5h10M10 12h10M10 17.5h7"/></svg>'
    ),
    "big": (
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" '
        'stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8"/>'
        '<circle cx="12" cy="12" r="3.2"/><path d="M12 2v2.5M12 19.5V22M2 12h2.5M19.5 12H22"/></svg>'
    ),
    "ai": (
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" '
        'stroke-linecap="round" stroke-linejoin="round"><rect x="6" y="6" width="12" height="12" rx="3"/>'
        '<path d="M9.5 3v3M14.5 3v3M9.5 18v3M14.5 18v3M3 9.5h3M3 14.5h3M18 9.5h3M18 14.5h3"/>'
        '<path d="M12 9.3l.8 1.9 1.9.8-1.9.8-.8 1.9-.8-1.9-1.9-.8 1.9-.8z"/></svg>'
    ),
    "fin": (
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" '
        'stroke-linecap="round" stroke-linejoin="round"><ellipse cx="12" cy="6.5" rx="7" ry="2.8"/>'
        '<path d="M5 6.5v5c0 1.5 3.1 2.8 7 2.8s7-1.3 7-2.8v-5"/>'
        '<path d="M5 11.5v5c0 1.5 3.1 2.8 7 2.8s7-1.3 7-2.8v-5"/></svg>'
    ),
    "vc": (
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" '
        'stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M12 3c3.2 2.2 4.8 5.4 4.8 9.2L14.6 15H9.4l-2.2-2.8C7.2 8.4 8.8 5.2 12 3z"/>'
        '<circle cx="12" cy="9.5" r="1.6"/><path d="M9.4 15l-2 3.5 3-1M14.6 15l2 3.5-3-1M12 17.5V21"/></svg>'
    ),
    "mkt": (
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" '
        'stroke-linecap="round" stroke-linejoin="round"><path d="M3 16.5l4.5-5 3.5 3 4-6 2.5 2.5L21 6"/>'
        '<path d="M17.5 6H21v3.5"/></svg>'
    ),
    "mod": (
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" '
        'stroke-linecap="round" stroke-linejoin="round"><path d="M12 3l8 4.3v9.4L12 21l-8-4.3V7.3z"/>'
        '<path d="M4 7.3l8 4.3 8-4.3M12 11.6V21"/></svg>'
    ),
    "pulse": (
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" '
        'stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M12 3.5c.6 3.2-.9 4.6-2.4 6.2C8 11.4 6.5 13 6.5 15.6a5.5 5.5 0 0 0 11 0c0-2-.9-3.4-2-4.6-.3 1.2-1 2-2 2.4.6-3.4-.2-6.8-1.5-9.9z"/></svg>'
    ),
    "ber": (
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" '
        'stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M4 7.5A1.5 1.5 0 0 1 5.5 6h13A1.5 1.5 0 0 1 20 7.5V10a2 2 0 0 0 0 4v2.5a1.5 1.5 0 0 1-1.5 1.5h-13A1.5 1.5 0 0 1 4 16.5V14a2 2 0 0 0 0-4z"/>'
        '<path d="M14.5 6v2M14.5 11v2M14.5 16v2"/></svg>'
    ),
}

_CSS = """
@font-face {
  font-family: "Lena Air";
  src: url("https://lenaschaefer.me/fonts/LenaAirStudy-Regular.ttf") format("truetype");
  font-weight: 400;
  font-display: swap;
}
@font-face {
  font-family: "Lena Air";
  src: url("https://lenaschaefer.me/fonts/LenaAirStudy-Medium.ttf") format("truetype");
  font-weight: 500;
  font-display: swap;
}
@font-face {
  font-family: "Lena Air";
  src: url("https://lenaschaefer.me/fonts/LenaAirStudy-Semibold.ttf") format("truetype");
  font-weight: 600;
  font-display: swap;
}
@property --active-accent { syntax: "<color>"; inherits: true; initial-value: #7c93c3; }
@property --active-soft { syntax: "<color>"; inherits: true; initial-value: #eef2fa; }
:root {
  color-scheme: light;
  --bg: #f7f8fa; --surface: #ffffff; --ink: #232730; --ink2: #555c6b; --ink3: #6f7685;
  --line: #eaecef; --line2: #f0f1f4; --hover: #f3f4f7;
  --top: #7c93c3; --top-s: #eef2fa;
  --big: #7c93c3; --ai: #9b8ec7; --fin: #6ea68e; --vc: #d49a6a;
  --mkt: #5b9ea5; --mod: #7781c6; --pulse: #d97a68; --ber: #cd7590;
  --big-s: #eef2fa; --ai-s: #f3f0fa; --fin-s: #edf6f1; --vc-s: #fbf3ec;
  --mkt-s: #ddeaf0; --mod-s: #e3e5f6; --pulse-s: #f9e4e0; --ber-s: #f7e3e8;
  --active-accent: var(--big); --active-soft: var(--big-s);
  --shadow: 0 1px 2px rgba(17, 24, 39, .04), 0 1px 1px rgba(17, 24, 39, .02);
  --shadow-lift: 0 8px 20px -10px rgba(17, 24, 39, .18), 0 2px 4px rgba(17, 24, 39, .04);
  --navbg: rgba(255, 255, 255, .86);
  --mono: ui-monospace, SFMono-Regular, "SF Mono", Menlo, Consolas, "DejaVu Sans Mono", monospace;
}
html[data-theme="dark"] {
  color-scheme: dark;
  --bg: #0e1117; --surface: #161a22; --ink: #eef0f4; --ink2: #b6bdca; --ink3: #8d95a4;
  --line: #262c38; --line2: #1e2330; --hover: #1c212c;
  --top: #9fb1d6; --top-s: #1d2433;
  --big: #9fb1d6; --ai: #b6abdb; --fin: #93c3ad; --vc: #e3b58e;
  --mkt: #8fc0c4; --mod: #a6addd; --pulse: #e6a698; --ber: #e0a3b4;
  --big-s: #1d2433; --ai-s: #24213a; --fin-s: #1a2a25; --vc-s: #2c241d;
  --mkt-s: #1a282b; --mod-s: #20233a; --pulse-s: #2e2222; --ber-s: #2c2026;
  --shadow: 0 1px 2px rgba(0, 0, 0, .3);
  --shadow-lift: 0 10px 24px -12px rgba(0, 0, 0, .6);
  --navbg: rgba(21, 25, 34, .86);
}
@media (prefers-color-scheme: dark) {
  html:not([data-theme="light"]) {
    color-scheme: dark;
    --bg: #0e1117; --surface: #161a22; --ink: #eef0f4; --ink2: #b6bdca; --ink3: #8d95a4;
    --line: #262c38; --line2: #1e2330; --hover: #1c212c;
    --top: #9fb1d6; --top-s: #1d2433;
    --big: #9fb1d6; --ai: #b6abdb; --fin: #93c3ad; --vc: #e3b58e;
    --mkt: #8fc0c4; --mod: #a6addd; --pulse: #e6a698; --ber: #e0a3b4;
    --big-s: #1d2433; --ai-s: #24213a; --fin-s: #1a2a25; --vc-s: #2c241d;
    --mkt-s: #1a282b; --mod-s: #20233a; --pulse-s: #2e2222; --ber-s: #2c2026;
    --shadow: 0 1px 2px rgba(0, 0, 0, .3);
    --shadow-lift: 0 10px 24px -12px rgba(0, 0, 0, .6);
    --navbg: rgba(21, 25, 34, .86);
  }
}
* { box-sizing: border-box; }
html { scroll-behavior: smooth; scroll-padding-top: 76px; }
body {
  margin: 0;
  background: var(--bg);
  color: var(--ink);
  font-family: "Lena Air", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
  font-size: 18px;
  font-weight: 400;
  line-height: 1.6;
  -webkit-font-smoothing: antialiased;
  font-variant-numeric: tabular-nums;
}
b, strong { font-weight: 500; }
a { color: inherit; }
button { font: inherit; color: inherit; background: none; border: 0; padding: 0; cursor: pointer; }
.mono { font-family: var(--mono); font-variant-numeric: tabular-nums; }
:focus-visible { outline: 2px solid var(--big); outline-offset: 2px; border-radius: 6px; }
.skip-link {
  position: absolute; left: 16px; top: -4rem; z-index: 5;
  background: var(--ink); color: var(--bg); padding: 0.55rem 0.8rem;
}
.skip-link:focus { top: 12px; }
.wrap { max-width: 1080px; margin: 0 auto; padding: 0 24px; }
.mast { padding: 34px 0 26px; display: flex; align-items: flex-end; justify-content: space-between; gap: 24px; }
.eyebrow {
  font-family: var(--mono); font-size: 11.5px; letter-spacing: .14em; text-transform: uppercase;
  color: var(--ink2); margin: 0 0 14px; display: flex; gap: 10px; flex-wrap: wrap; align-items: center;
}
.eyebrow i { font-style: normal; color: var(--ink3); opacity: .6; }
.brand { display: flex; align-items: center; gap: 14px; }
.mascot { width: 66px; height: 66px; flex: none; display: block; }
.gm { width: 100%; height: 100%; display: block; overflow: visible; }
.gm-head { fill: #fffdfb; stroke: #e3e5ea; stroke-width: 1.2; }
.nav-mascot .gm-head { stroke: #bfc5d0; stroke-width: 1.7; }
html[data-theme="dark"] .nav-mascot .gm-head { stroke: #4a5366; }
.gm-lens { fill: var(--active-soft); fill-opacity: .95; transition: fill .7s ease; }
.gm-frame, .gm-arm { fill: none; stroke: var(--active-accent); stroke-width: 3; stroke-linecap: round; transition: stroke .7s ease; }
.gm-arm { stroke-width: 2.6; }
.gm-pupil { fill: #232730; }
.gm-glint { fill: #fff; }
.gm-cheek { fill: var(--active-accent); fill-opacity: .28; transition: fill .7s ease; }
.gm-mouth { fill: none; stroke: #232730; stroke-width: 2; stroke-linecap: round; }
.gm-glance { animation: gm-glance 7.2s ease-in-out infinite; }
.gm-blink { transform-box: fill-box; transform-origin: center; animation: gm-blink 4.6s ease-in-out infinite; }
.gm:hover .gm-blink, .mascot:hover .gm-blink, .nav-mascot:hover .gm-blink { animation: gm-blinkfast .55s ease-in-out; }
.brand:hover .gm-blink { animation: gm-blinkfast .55s ease-in-out; }
@keyframes gm-glance {
  0%, 16% { transform: translate(0, 0); }
  24%, 40% { transform: translate(2.6px, 0); }
  48%, 64% { transform: translate(-1.9px, -2px); }
  72%, 100% { transform: translate(0, 0); }
}
@keyframes gm-blink { 0%, 90%, 100% { transform: scaleY(1); } 93%, 95% { transform: scaleY(.08); } }
@keyframes gm-blinkfast {
  0%, 100% { transform: scaleY(1); } 25%, 40% { transform: scaleY(.08); }
  65%, 78% { transform: scaleY(.08); } 50% { transform: scaleY(1); }
}
html[data-theme="dark"] .gm-head { fill: #1d2230; stroke: #2f3646; }
html[data-theme="dark"] .gm-pupil { fill: #0f1218; }
html[data-theme="dark"] .gm-mouth { stroke: #e6e9ef; }
html[data-theme="dark"] .gm-glint { fill: #f4f6fa; }
.wordmark { font-size: 64px; line-height: .98; font-weight: 500; letter-spacing: -.04em; margin: 0; }
.tagline { margin: 10px 0 0 80px; color: var(--ink2); font-size: 17px; }
.mast-right { display: flex; flex-direction: column; align-items: flex-end; gap: 12px; padding-bottom: 4px; }
.pill-curated {
  display: inline-flex; align-items: center; gap: 8px; font-size: 13.5px; color: var(--ink2);
  background: var(--surface); border: 1px solid var(--line); border-radius: 999px;
  padding: 6px 12px 6px 6px; box-shadow: var(--shadow);
}
.pill-curated .avs { display: inline-flex; }
.pill-curated .avs span {
  width: 20px; height: 20px; border-radius: 50%; border: 2px solid var(--surface); margin-left: -6px; display: inline-block;
}
.pill-curated .avs span:first-child { margin-left: 0; background: var(--big); }
.pill-curated .avs span:nth-child(2) { background: var(--vc); }
.pill-curated .avs span:nth-child(3) { background: var(--ber); }
.tools { display: flex; gap: 8px; align-items: center; }
.pillbtn {
  display: inline-flex; align-items: center; gap: 7px; height: 34px; padding: 0 14px 0 11px;
  border-radius: 999px; border: 1px solid var(--line); background: var(--surface); color: var(--ink2);
  font-size: 14px; box-shadow: var(--shadow); transition: color .2s, border-color .2s, background .2s;
}
.pillbtn:hover { color: var(--ink); border-color: color-mix(in srgb, var(--ink3) 40%, var(--line)); }
.pillbtn svg { width: 15px; height: 15px; }
.pillbtn .xc { display: none; }
.pillbtn.all .xa { display: none; }
.pillbtn.all .xc { display: block; }
.iconbtn {
  width: 34px; height: 34px; border-radius: 50%; border: 1px solid var(--line); background: var(--surface);
  display: grid; place-items: center; color: var(--ink2); box-shadow: var(--shadow); transition: transform .2s, color .2s;
}
.iconbtn:hover { color: var(--ink); transform: rotate(-12deg); }
.iconbtn svg { width: 16px; height: 16px; }
html[data-theme="light"] .i-sun { display: none; }
html[data-theme="dark"] .i-moon { display: none; }
.nav {
  position: sticky; top: 0; z-index: 50; background: var(--navbg);
  backdrop-filter: saturate(1.4) blur(14px); -webkit-backdrop-filter: saturate(1.4) blur(14px);
  border-top: 1px solid var(--line); border-bottom: 1px solid var(--line);
}
.nav-in { max-width: 1080px; margin: 0 auto; padding: 0 24px; display: flex; align-items: center; gap: 14px; height: 54px; }
.nav-mascot { width: 34px; height: 34px; flex: none; display: block; margin-right: -4px; }
.nav-brand {
  display: flex; align-items: center; gap: 7px; font-weight: 500; font-size: 15px; letter-spacing: -.02em;
  opacity: 0; transform: translateX(-6px); transition: opacity .25s, transform .25s; width: 0; overflow: hidden; white-space: nowrap;
}
.nav.scrolled .nav-brand { opacity: 1; transform: none; width: auto; margin-right: 4px; }
.tabs { position: relative; display: flex; gap: 2px; overflow-x: auto; scrollbar-width: none; flex: 1; padding: 6px 0; }
.tabs::-webkit-scrollbar { display: none; }
.tab {
  position: relative; z-index: 1; display: inline-flex; align-items: center; gap: 7px; white-space: nowrap;
  font-size: 15px; color: var(--ink2); padding: 6px 12px; border-radius: 999px; transition: color .25s; text-decoration: none;
}
.tab:hover { color: var(--ink); }
.tab .dot { width: 8px; height: 8px; border-radius: 50%; background: var(--c); transition: transform .25s; }
.tab[aria-current="true"] { color: var(--ink); font-weight: 500; }
.tab[aria-current="true"] .dot { transform: scale(1.25); }
.hl {
  position: absolute; top: 6px; bottom: 6px; left: 0; border-radius: 999px; background: var(--hls, var(--big-s));
  box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--hlc, var(--big)) 35%, transparent);
  transition: transform .45s cubic-bezier(.2, .8, .2, 1), width .45s cubic-bezier(.2, .8, .2, 1), background .35s, box-shadow .35s;
  pointer-events: none; opacity: 0;
}
.hl.on { opacity: 1; }
.prog { position: absolute; left: 0; right: 0; bottom: -1px; height: 2px; background: transparent; }
.prog span {
  display: block; height: 100%; width: 100%; transform-origin: 0 50%; transform: scaleX(0);
  background: var(--pc, var(--big)); transition: background .35s;
}
.nav-read { font-family: var(--mono); font-size: 11.5px; color: var(--ink3); white-space: nowrap; }
main { padding-bottom: 40px; }
section { scroll-margin-top: 76px; }
.sec-head { display: flex; align-items: center; gap: 10px; margin: 0 0 12px; flex-wrap: wrap; }
.sec-head h2 { font-size: 22px; font-weight: 500; letter-spacing: -.02em; margin: 0; white-space: nowrap; }
.sec-ico {
  width: 32px; height: 32px; border-radius: 10px; display: grid; place-items: center;
  background: var(--cs, var(--big-s)); color: color-mix(in srgb, var(--c) 62%, var(--ink)); flex: none;
}
.sec-ico svg { width: 17px; height: 17px; }
.count { font-family: var(--mono); font-size: 11px; color: var(--ink3); margin-left: 2px; }
.tag {
  font-family: var(--mono); font-size: 10.5px; letter-spacing: .06em; text-transform: uppercase;
  color: var(--ink); background: var(--cs, var(--big-s)); border-radius: 6px; padding: 2px 7px; white-space: nowrap;
}
.tag.neutral { --cs: var(--hover); color: var(--ink2); }
.sec-head .right { margin-left: auto; display: flex; gap: 8px; align-items: center; }
.top3 { padding: 36px 0 8px; }
.top3-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; }
.t3 {
  position: relative; background: var(--surface); border: 1px solid var(--line); border-radius: 16px;
  padding: 20px 20px 18px; box-shadow: var(--shadow); transition: transform .2s, box-shadow .2s; overflow: hidden;
}
.t3:hover { transform: translateY(-2px); box-shadow: var(--shadow-lift); }
.t3 .n {
  display: inline-grid; place-items: center; width: 26px; height: 26px; border-radius: 8px;
  background: var(--big-s); color: var(--ink); font-weight: 500; font-size: 13.5px; margin-bottom: 12px;
}
.t3 h3 { font-size: 19px; line-height: 1.32; font-weight: 500; letter-spacing: -.02em; margin: 0; }
.read { max-width: 720px; margin: 0 auto; }
.block { padding: 20px 0 0; }
.quiet-note { margin: 28px 0 8px; color: var(--ink2); font-size: 17px; }
.big {
  background: var(--surface); border: 1px solid var(--line); border-radius: 18px;
  padding: 26px 28px 24px; box-shadow: var(--shadow); position: relative; overflow: hidden;
}
.big h3 { font-size: 31px; line-height: 1.2; letter-spacing: -.025em; font-weight: 500; margin: 4px 0 12px; }
.big p { margin: 0 0 12px; font-size: 17.5px; line-height: 1.6; color: var(--ink); max-width: 66ch; }
.chips { display: flex; flex-wrap: wrap; gap: 8px; margin: 16px 0 4px; }
.chip {
  display: inline-flex; align-items: center; gap: 8px; border: 1px solid var(--line);
  border-radius: 10px; padding: 7px 11px; font-size: 14px; background: var(--bg);
}
.chip b { font-weight: 500; }
.context {
  margin-top: 14px; display: flex; gap: 10px; align-items: flex-start; font-size: 14.5px; line-height: 1.55;
  color: var(--ink2); background: var(--cs, var(--big-s)); border-radius: 10px; padding: 9px 12px;
}
.context svg { width: 15px; height: 15px; flex: none; margin-top: 3px; color: var(--c, var(--big)); }
.meta { display: flex; align-items: center; gap: 12px; margin-top: 9px; font-family: var(--mono); font-size: 11.5px; color: var(--ink3); }
.meta a, .src-link {
  position: relative; z-index: 1; text-decoration: none; color: var(--ink2);
  border-bottom: 1px solid var(--line); cursor: pointer;
}
.meta a:hover, .src-link:hover { color: var(--ink); border-color: var(--ink3); }
.stories { background: var(--surface); border: 1px solid var(--line); border-radius: 18px; box-shadow: var(--shadow); overflow: hidden; }
.story { position: relative; padding: 16px 22px 15px; transition: background .2s; cursor: pointer; }
.st-row { display: flex; align-items: flex-start; gap: 16px; justify-content: space-between; }
.st-btn { display: block; width: 100%; text-align: left; font: inherit; color: inherit; letter-spacing: inherit; cursor: pointer; border-radius: 4px; }
.chev { width: 18px; height: 18px; flex: none; margin-top: 5px; color: var(--ink3); transition: transform .3s cubic-bezier(.2, .8, .2, 1), color .2s; }
.story.open .chev { transform: rotate(180deg); color: color-mix(in srgb, var(--c) 60%, var(--ink)); }
.story:hover .chev { color: var(--ink2); }
.src-line { margin-top: 6px; }
.st-body { display: grid; grid-template-rows: 0fr; transition: grid-template-rows .32s cubic-bezier(.2, .8, .2, 1); }
.story.open .st-body { grid-template-rows: 1fr; }
.st-in { overflow: hidden; min-height: 0; opacity: 0; transition: opacity .25s ease; }
.story.open .st-in { opacity: 1; }
.st-in p { margin-top: 10px; }
.story + .story { border-top: 1px solid var(--line2); }
.story:hover { background: color-mix(in srgb, var(--c) 3.5%, var(--surface)); }
.story h3 { font-size: 19.5px; line-height: 1.34; font-weight: 500; letter-spacing: -.02em; margin: 0; }
.story p { margin: 0; color: var(--ink2); font-size: 17px; line-height: 1.6; max-width: 66ch; }
.bottom { padding: 56px 0 0; }
.grid2 { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; align-items: start; }
.col { display: flex; flex-direction: column; gap: 34px; }
.mod { background: var(--surface); border: 1px solid var(--line); border-radius: 18px; box-shadow: var(--shadow); overflow: hidden; }
.mod .sec-head { margin: 0; padding: 16px 18px 12px; }
.mod .sec-head h2 { font-size: 20px; }
table.mk { width: 100%; border-collapse: collapse; }
table.mk td { padding: 12px 18px; border-top: 1px solid var(--line2); font-size: 16px; }
table.mk td.lbl { color: var(--ink2); }
table.mk td.lbl small { font-family: var(--mono); font-size: 10.5px; color: var(--ink3); margin-left: 8px; letter-spacing: .04em; }
table.mk td.val { text-align: right; font-family: var(--mono); font-weight: 500; font-size: 15px; }
.note { padding: 10px 18px 14px; border-top: 1px solid var(--line2); font-size: 12.5px; color: var(--ink3); }
.mm { list-style: none; margin: 0; padding: 0; }
.mm li { padding: 13px 18px; border-top: 1px solid var(--line2); display: grid; gap: 4px 12px; }
.mm .nm { font-weight: 500; font-size: 16.5px; display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
.mm .ds { color: var(--ink2); font-size: 15.5px; line-height: 1.55; margin: 0; }
.mm .kind {
  font-family: var(--mono); font-size: 10.5px; letter-spacing: .05em; text-transform: uppercase;
  padding: 2px 7px; border-radius: 6px; color: var(--ink); background: var(--mod-s); font-weight: 400;
}
.pulse { list-style: none; margin: 0; padding: 0; }
.pulse li { border-top: 1px solid var(--line2); }
.pulse a { display: grid; grid-template-columns: 1fr auto; gap: 3px 14px; padding: 12px 18px; text-decoration: none; }
.pulse .src { font-family: var(--mono); font-size: 10.5px; letter-spacing: .06em; text-transform: uppercase; color: var(--ink3); grid-column: 1; }
.pulse .src b { color: var(--ink2); font-weight: 500; }
.pulse .ti { grid-column: 1; font-size: 16px; font-weight: 500; line-height: 1.4; }
.pulse .st { grid-column: 2; grid-row: 1 / 3; align-self: center; text-align: right; font-family: var(--mono); font-size: 12px; color: var(--ink2); white-space: nowrap; line-height: 1.5; }
.pulse .st .v { color: var(--ink); font-weight: 500; }
.pulse .st small { display: block; color: var(--ink3); font-size: 11px; }
.tickets { list-style: none; margin: 0; padding: 4px 14px 16px; display: flex; flex-direction: column; gap: 10px; }
.tk {
  display: grid; grid-template-columns: 62px 1fr 74px; background: var(--bg); border: 1px solid var(--line);
  border-radius: 14px; overflow: hidden; position: relative; text-decoration: none;
  transition: transform .22s, box-shadow .22s, border-color .22s;
}
html[data-theme="dark"] .tk { background: #11151d; }
.tk:hover { transform: translateY(-2px); box-shadow: var(--shadow-lift); border-color: color-mix(in srgb, var(--tc) 35%, var(--line)); }
.tk .d {
  display: flex; flex-direction: column; align-items: center; justify-content: center; padding: 12px 0;
  border-right: 1px dashed var(--line); background: color-mix(in srgb, var(--tcs, var(--ber-s)) 55%, transparent);
}
.tk .d b { font-size: 25px; font-weight: 500; line-height: 1; letter-spacing: -.02em; color: var(--ink); }
.tk .d span { font-family: var(--mono); font-size: 10.5px; letter-spacing: .1em; text-transform: uppercase; color: var(--ink3); margin-top: 4px; }
.tk .m { padding: 11px 14px; min-width: 0; }
.tk .cat { font-family: var(--mono); font-size: 10.5px; letter-spacing: .06em; text-transform: uppercase; color: var(--ink3); }
.tk h3 { font-size: 16.5px; font-weight: 500; margin: 2px 0 3px; line-height: 1.3; letter-spacing: -.005em; }
.tk .w { font-size: 13.5px; color: var(--ink2); display: flex; gap: 6px; align-items: center; flex-wrap: wrap; }
.tk .w svg { width: 13px; height: 13px; color: var(--ink3); }
.tk .stub {
  position: relative; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 2px;
  background: var(--tcs, var(--ber-s)); color: var(--ink);
  border-left: 1.5px dashed color-mix(in srgb, var(--tc) 55%, transparent);
  font-family: var(--mono); font-size: 10.5px; letter-spacing: .1em;
}
.tk .stub::before, .tk .stub::after {
  content: ""; position: absolute; left: -7px; width: 12px; height: 12px; border-radius: 50%;
  background: var(--surface); border: 1px solid var(--line);
}
.tk .stub::before { top: -7px; }
.tk .stub::after { bottom: -7px; }
.tk .stub svg { width: 16px; height: 16px; transition: transform .25s; }
.tk:hover .stub svg { transform: translateX(3px); }
footer { margin-top: 56px; border-top: 1px solid var(--line); padding: 26px 0 40px; }
.foot { display: flex; align-items: center; justify-content: space-between; gap: 16px; flex-wrap: wrap; color: var(--ink2); font-size: 14px; }
.foot .sig { display: flex; align-items: center; gap: 10px; }
.foot .sig .mascot { width: 32px; height: 32px; }
.foot b { color: var(--ink); font-weight: 500; }
.foot .mono { font-size: 11.5px; color: var(--ink3); }
@media (max-width: 860px) {
  .top3-grid, .grid2 { grid-template-columns: 1fr; }
  .mast { flex-direction: column; align-items: flex-start; gap: 18px; }
  .mast-right { align-items: flex-start; }
}
@media (max-width: 560px) {
  .wrap, .nav-in { padding-left: 16px; padding-right: 16px; }
  .mascot { width: 52px; height: 52px; }
  .wordmark { font-size: 50px; }
  .brand { gap: 10px; }
  .tagline { margin-left: 62px; font-size: 16px; }
  .nav-read, .nav-brand { display: none; }
  .nav-mascot { width: 30px; height: 30px; margin-right: -6px; }
  .big { padding: 22px 18px 20px; }
  .big h3 { font-size: 23px; }
  .story { padding: 15px 16px 14px; }
  .st-row { gap: 12px; }
  .tk { grid-template-columns: 54px 1fr 58px; }
}
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { animation: none !important; transition: none !important; }
  html { scroll-behavior: auto; }
}
"""

_SCRIPT = """
<script>
(function () {
  var root = document.documentElement;
  if (window.matchMedia && matchMedia("(prefers-color-scheme: dark)").matches && !root.dataset.theme) {
    root.dataset.theme = "dark";
  }
  var nav = document.getElementById("nav");
  var tabsEl = document.getElementById("tabs");
  var hl = document.getElementById("hl");
  var prog = document.getElementById("prog");
  var tabs = [].slice.call(document.querySelectorAll(".tab"));
  var secs = tabs.map(function (t) { return document.querySelector(t.dataset.t); });
  var current = -1, pinned = null, pinUntil = 0;
  function colorOf(node) { return getComputedStyle(node).getPropertyValue("--c").trim(); }
  function softOf(node) { return getComputedStyle(node).getPropertyValue("--cs").trim(); }
  function paint(node) {
    var color = colorOf(node);
    var soft = softOf(node);
    if (color) root.style.setProperty("--active-accent", color);
    if (soft) root.style.setProperty("--active-soft", soft);
    root.style.setProperty("--pc", color || "var(--big)");
  }
  function setActive(i) {
    if (i === current || !tabs[i]) return;
    current = i;
    tabs.forEach(function (t, k) { t.setAttribute("aria-current", k === i ? "true" : "false"); });
    var t = tabs[i];
    hl.style.width = t.offsetWidth + "px";
    hl.style.transform = "translateX(" + t.offsetLeft + "px)";
    hl.style.setProperty("--hlc", colorOf(t));
    hl.style.setProperty("--hls", softOf(t));
    paint(t);
    hl.classList.add("on");
    var left = t.offsetLeft, right = left + t.offsetWidth;
    if (left < tabsEl.scrollLeft + 8) tabsEl.scrollTo({ left: left - 16, behavior: "smooth" });
    else if (right > tabsEl.scrollLeft + tabsEl.clientWidth - 8) tabsEl.scrollTo({ left: right - tabsEl.clientWidth + 16, behavior: "smooth" });
  }
  function computeActive() {
    if (!secs.length) return 0;
    var line = nav.offsetHeight + 90;
    var y = window.scrollY;
    var atBottom = (window.innerHeight + y) >= (document.documentElement.scrollHeight - 4);
    if (pinned !== null && Date.now() < pinUntil) return pinned;
    pinned = null;
    if (atBottom) return secs.length - 1;
    var passed = [];
    secs.forEach(function (s, i) { if (s && s.getBoundingClientRect().top <= line) passed.push(i); });
    return passed.length ? passed[passed.length - 1] : 0;
  }
  function onScroll() {
    var y = window.scrollY;
    var max = document.documentElement.scrollHeight - window.innerHeight;
    var p = max > 0 ? Math.min(1, Math.max(0, y / max)) : 0;
    if (prog) prog.style.transform = "scaleX(" + p + ")";
    var read = document.getElementById("navread");
    if (read) read.textContent = Math.round(p * 100) + "% read";
    if (nav) nav.classList.toggle("scrolled", y > 120);
    if (tabs.length) setActive(computeActive());
  }
  tabs.forEach(function (t, i) {
    t.addEventListener("click", function (e) {
      e.preventDefault();
      var s = secs[i];
      if (!s) return;
      pinned = i; pinUntil = Date.now() + 900;
      setActive(i);
      var top = s.getBoundingClientRect().top + window.scrollY - nav.offsetHeight - 18;
      window.scrollTo({ top: Math.max(0, top), behavior: "smooth" });
      history.replaceState(null, "", t.getAttribute("href"));
    });
  });
  [].slice.call(document.querySelectorAll("#radar .mod")).forEach(function (mod) {
    mod.addEventListener("mouseenter", function () { paint(mod); });
    mod.addEventListener("mouseleave", function () { current = -1; onScroll(); });
  });
  var ticking = false;
  window.addEventListener("scroll", function () {
    if (!ticking) {
      ticking = true;
      requestAnimationFrame(function () { onScroll(); ticking = false; });
    }
  }, { passive: true });
  window.addEventListener("resize", function () { current = -1; onScroll(); });
  var themeBtn = document.getElementById("theme");
  if (themeBtn) themeBtn.addEventListener("click", function () {
    root.dataset.theme = root.dataset.theme === "dark" ? "light" : "dark";
    current = -1; onScroll();
  });
  var storyEls = [].slice.call(document.querySelectorAll(".story"));
  var xa = document.getElementById("expandAll");
  function setOpen(st, open) {
    st.classList.toggle("open", open);
    var btn = st.querySelector(".st-btn");
    if (btn) btn.setAttribute("aria-expanded", String(open));
    var body = st.querySelector(".st-body");
    if (!body) return;
    if (open) body.removeAttribute("inert"); else body.setAttribute("inert", "");
  }
  function syncAll() {
    if (!xa || !storyEls.length) return;
    var all = storyEls.every(function (st) { return st.classList.contains("open"); });
    xa.classList.toggle("all", all);
    xa.setAttribute("aria-pressed", String(all));
    var label = xa.querySelector(".xl");
    if (label) label.textContent = all ? "Collapse all" : "Expand all";
  }
  storyEls.forEach(function (st) {
    setOpen(st, st.classList.contains("open"));
    st.addEventListener("click", function (e) {
      if (e.target.closest("a")) return;
      if (window.getSelection && String(window.getSelection()).length > 0) return;
      setOpen(st, !st.classList.contains("open"));
      syncAll();
    });
  });
  if (xa) xa.addEventListener("click", function () {
    var all = storyEls.every(function (st) { return st.classList.contains("open"); });
    storyEls.forEach(function (st) { setOpen(st, !all); });
    syncAll();
  });
  syncAll();
  onScroll();
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(function () { current = -1; onScroll(); });
})();
</script>
"""


def _theme_for(name: str, index: int) -> str:
    key = " ".join(name.casefold().split())
    if key in _THEMES:
        return _THEMES[key]
    for hint, theme in _HINTS:
        if hint in key:
            return theme
    return _CYCLE[index % len(_CYCLE)]


def _mascot(class_name: str, label: str | None = None) -> str:
    if label:
        return (
            f'<span class="{class_name}" role="img" aria-label="{escape(label)}">{_MASCOT}</span>'
        )
    return f'<span class="{class_name}" aria-hidden="true">{_MASCOT}</span>'


def _icon(name: str) -> str:
    return f'<span class="sec-ico">{_ICONS.get(name, _ICONS["big"])}</span>'


def _edition_kind(day: date) -> str:
    if day.weekday() >= 5:
        return "Weekend edition"
    return "Morning edition"


def _date_bits(day: date) -> str:
    return f"{day:%A} {day.day} {day:%b} {day:%Y}"


def _quiet(brief: Brief) -> bool:
    return (
        not brief.public_demo
        and not brief.top_lines
        and not brief.sections
        and not brief.lead_story.source_url
    )


def _same(left: str, right: str) -> bool:
    return " ".join(left.casefold().split()) == " ".join(right.casefold().split())


def _lines(*parts: str) -> list[str]:
    chunks: list[str] = []
    for raw in parts:
        text = emphasize(raw)
        if not text:
            continue
        if any(_same(text, earlier) for earlier in chunks):
            continue
        chunks.append(text)
    return chunks


def _context_html(text: str, source: str, accent: str) -> str:
    shown = emphasize(text)
    if not shown:
        return ""
    link = ""
    if source:
        url = escape(source, quote=True)
        host = escape(urlsplit(source).hostname or "source")
        link = f' <a href="{url}" rel="noopener noreferrer">{host}</a>'
    return (
        f'<div class="context" style="--c:var(--{accent});--cs:var(--{accent}-s)">{_INFO}'
        f"<span>{shown}{link}</span></div>"
    )


def _source_link(label: str, url: str) -> str:
    if not url:
        return ""
    host = urlsplit(url).hostname or ""
    name = " ".join(label.split()) or host or "Source"
    return (
        f'<a class="src-link" href="{escape(url, quote=True)}" rel="noopener noreferrer">'
        f"{escape(f'via {name}')} ↗</a>"
    )


def _top_card(index: int, line: str) -> str:
    return (
        '<article class="t3">'
        f'<span class="n">{index}</span>'
        f"<h3>{emphasize(line)}</h3>"
        "</article>"
    )


def _big(brief: Brief) -> str:
    lead = brief.lead_story
    copy = card_copy(lead)
    paragraphs = _lines(copy.summary, copy.why_it_matters, copy.reactions)
    opening = emphasize(brief.opening_note)
    if opening and not any(_same(opening, item) for item in paragraphs):
        paragraphs.append(opening)
    why = emphasize(brief.why_this_matters)
    if why and not any(_same(why, item) for item in paragraphs):
        paragraphs.append(why)
    body = "".join(f"<p>{item}</p>" for item in paragraphs)
    fact = emphasize(copy.key_fact)
    chips = ""
    if fact and not any(_same(fact, item) for item in paragraphs):
        chips = f'<div class="chips"><span class="chip">{fact}</span></div>'
    context = _context_html(copy.context, lead.context_source, "big")
    source = _source_link(lead.source_label, lead.source_url)
    meta = f'<div class="meta">{source}</div>' if source else ""
    return (
        '<article class="big">'
        f"<h3>{emphasize(lead.title)}</h3>"
        f"{body}{chips}{context}{meta}"
        "</article>"
    )


def _story(story: Story, accent: str, number: int) -> str:
    copy = card_copy(story)
    paragraphs = _lines(copy.summary, copy.why_it_matters, copy.key_fact, copy.reactions)
    body = "".join(f"<p>{item}</p>" for item in paragraphs)
    body += _context_html(copy.context, story.context_source, accent)
    source = _source_link(story.source_label, story.source_url)
    source_row = f'<div class="meta src-line">{source}</div>' if source else ""
    return (
        '<article class="story">'
        '<div class="st-row">'
        f'<h3><button class="st-btn" type="button" aria-expanded="false" aria-controls="st{number}">'
        f"{emphasize(story.title)}</button></h3>"
        f"{_CHEVRON}</div>"
        f"{source_row}"
        f'<div class="st-body" id="st{number}"><div class="st-in">{body}</div></div>'
        "</article>"
    )


def _section(section: Section, index: int, anchor: str, numbers: list[int]) -> str:
    accent = _theme_for(section.name, index)
    cards = []
    for story in section.stories:
        numbers[0] += 1
        cards.append(_story(story, accent, numbers[0]))
    count = f'<span class="count">{len(section.stories)}</span>' if section.stories else ""
    return (
        f'<section class="block" id="{anchor}" style="--c:var(--{accent});--cs:var(--{accent}-s)">'
        f'<div class="sec-head" style="--c:var(--{accent})">{_icon(accent)}'
        f'<h2 id="h-{anchor}">{escape(section.name)}</h2>{count}'
        '<span class="right"><span class="tag">This edition</span></span></div>'
        f'<div class="stories">{"".join(cards)}</div>'
        "</section>"
    )


def _market_label(figure: Figure) -> tuple[str, str]:
    kind = quote_kind(figure.figure_id)
    if figure.figure_id.startswith("eur-") and "-" in figure.figure_id:
        return "EUR / " + figure.figure_id.split("-", 1)[1].upper(), kind.upper() or "FX"
    if figure.figure_id in {"btc-usd", "eth-usd"}:
        name = "Bitcoin" if figure.figure_id == "btc-usd" else "Ether"
        return name, "CRYPTO"
    return figure.label, kind.upper()


def _markets(figures: tuple[Figure, ...], note: str) -> str:
    if not figures:
        return ""
    rows = []
    for figure in figures:
        label, kind = _market_label(figure)
        small = f"<small>{escape(kind)}</small>" if kind else ""
        change = ""
        text = " ".join(figure.change.split())
        if text and "%" in text:
            if text.startswith("-"):
                color = "#b55252"
            elif text.startswith("+") and not text.startswith("+0.00"):
                color = "#3d7a62"
            else:
                color = "#6f7685"
            change = (
                f' <span style="color:{color};font-variant-numeric:tabular-nums;">'
                f"{escape(text)}</span>"
            )
        rows.append(
            "<tr>"
            f'<td class="lbl">{escape(label)}{small}</td>'
            f'<td class="val">{escape(figure.value)}{change}</td>'
            "</tr>"
        )
    pieces: list[str] = []
    if note.strip():
        pieces.append(note.strip())
    source_line = market_source_line(figures)
    if source_line:
        pieces.append(source_line)
    detail = escape(" ".join(pieces))
    note_html = f'<div class="note">{detail}</div>' if detail else ""
    return (
        '<section class="mod" id="figures" data-accent="mkt" '
        'style="--c:var(--mkt);--cs:var(--mkt-s)">'
        f'<div class="sec-head">{_icon("mkt")}<h2>Markets</h2>'
        '<span class="right"><span class="tag">Figures</span></span></div>'
        f'<table class="mk"><tbody>{"".join(rows)}</tbody></table>'
        f"{note_html}"
        "</section>"
    )


def _model_detail(release: ModelRelease) -> str:
    bits: list[str] = []
    if release.maker:
        bits.append(release.maker)
    if release.context_length:
        bits.append(f"{release.context_length:,} tokens")
    if release.input_per_million:
        bits.append(release.input_per_million)
    if release.output_per_million:
        bits.append(release.output_per_million)
    blurb = dedupe_sentences(release.blurb)
    note = dedupe_sentences(release.note)
    if blurb:
        bits.append(blurb)
    if note and not repeats_stated_fact(note, blurb):
        bits.append(note)
    return " · ".join(bits)


def _models(releases: tuple[ModelRelease, ...]) -> str:
    if not releases:
        return ""
    from newsletter_brief.model_mania import ARTIFICIAL_ANALYSIS_URL, LMARENA_URL

    rows = []
    for release in releases:
        kind = "Open weights" if release.open_weights else "API"
        rows.append(
            "<li>"
            f'<span class="nm">{escape(release.name)} <span class="kind">{escape(kind)}</span></span>'
            f'<p class="ds">{emphasize(_model_detail(release))}</p>'
            "</li>"
        )
    boards = (
        '<div class="note">Compare them on '
        f'<a href="{escape(LMARENA_URL, quote=True)}" rel="noopener noreferrer">LMArena</a>'
        " and "
        f'<a href="{escape(ARTIFICIAL_ANALYSIS_URL, quote=True)}" rel="noopener noreferrer">Artificial Analysis</a>.'
        "</div>"
    )
    return (
        '<section class="mod" id="models" data-accent="mod" style="--c:var(--mod);--cs:var(--mod-s)">'
        f'<div class="sec-head">{_icon("mod")}<h2>Model Mania</h2>'
        '<span class="right"><span class="tag">Releases</span></span></div>'
        f'<ul class="mm">{"".join(rows)}</ul>'
        f"{boards}"
        "</section>"
    )


def _compact(value: int) -> str:
    if value >= 1000:
        scaled = value / 1000
        text = f"{scaled:.1f}".rstrip("0").rstrip(".")
        return f"{text}k"
    return str(value)


def _pulse(items: tuple[PulseItem, ...]) -> str:
    if not items:
        return ""
    rows = []
    for item in items:
        source = item.source
        if source.casefold() == "hacker news":
            source_html = "<b>via Hacker News</b>"
        elif source:
            source_html = escape(f"via {source}")
        else:
            source_html = ""
        stats = ""
        if item.points or item.comments:
            comments = "comment" if item.comments == 1 else "comments"
            stats = (
                '<span class="st">'
                f'<span class="v">▲ {_compact(item.points)}</span>'
                f"<small>{_compact(item.comments)} {comments}</small>"
                "</span>"
            )
        rows.append(
            "<li><a "
            f'href="{escape(item.url, quote=True)}" rel="noopener noreferrer">'
            f'<span class="src">{source_html}</span>'
            f'<span class="ti">{escape(item.title)}</span>'
            f"{stats}</a></li>"
        )
    return (
        '<section class="mod" id="pulse" data-accent="pulse" style="--c:var(--pulse);--cs:var(--pulse-s)">'
        f'<div class="sec-head">{_icon("pulse")}<h2>HN &amp; Reddit</h2>'
        '<span class="right"><span class="tag">Threads</span></span></div>'
        f'<ul class="pulse">{"".join(rows)}</ul>'
        "</section>"
    )


def _luma(events: tuple[LumaEvent, ...]) -> str:
    if not events:
        return ""
    tickets = []
    for event in events:
        accent = event.accent if event.accent in _ICONS else "ber"
        tickets.append(
            f'<li><a class="tk" href="{escape(event.url, quote=True)}" rel="noopener noreferrer" '
            f'style="--tc:var(--{accent});--tcs:var(--{accent}-s)">'
            f'<span class="d"><b>{event.day}</b><span>{escape(event.month)}</span></span>'
            f'<span class="m"><span class="cat">{escape(event.category)}</span>'
            f"<h3>{escape(event.title)}</h3>"
            f'<span class="w">{_PIN}<span>{escape(event.when)}</span></span></span>'
            f'<span class="stub">RSVP{_ARROW}</span></a></li>'
        )
    count = f'<span class="count">{len(events)} events</span>'
    return (
        '<section class="mod" id="berlin" data-accent="ber" style="--c:var(--ber);--cs:var(--ber-s)">'
        f'<div class="sec-head">{_icon("ber")}<h2>Luma · Berlin</h2>{count}'
        '<span class="right"><span class="tag">Events</span></span></div>'
        f'<ul class="tickets">{"".join(tickets)}</ul>'
        "</section>"
    )


def _tab(href: str, label: str, accent: str) -> str:
    return (
        f'<a class="tab" href="#{href}" data-t="#{href}" '
        f'style="--c:var(--{accent});--cs:var(--{accent}-s)">'
        f'<span class="dot"></span>{escape(label)}</a>'
    )


def _tagline(subtitle: str) -> str:
    text = " ".join(subtitle.split())
    if not text:
        return ""
    return f'    <p class="tagline">{escape(text)}</p>\n'


def render_html(
    brief: Brief,
    *,
    audience: str = "curated for friends",
    subtitle: str = DEFAULT_SUBTITLE,
) -> str:
    """Render the public demo or a personal brief page."""

    demo = brief.public_demo
    quiet = _quiet(brief)
    figures = _EXAMPLE_FIGURES if demo else brief.figures
    figure_note = "Example figures for the preview, not live quotes." if demo else ""
    markets = _markets(figures, figure_note)
    models = _models(brief.model_releases)
    pulse = _pulse(_EXAMPLE_PULSE if demo else brief.pulse)
    luma = "" if demo else _luma(brief.luma_events)
    left = f"{markets}{models}"
    right = f"{pulse}{luma}"
    radar = ""
    if left or right:
        radar = (
            '<div class="bottom wrap" id="radar">'
            '<div class="grid2">'
            f'<div class="col">{left}</div>'
            f'<div class="col">{right}</div>'
            "</div></div>"
        )

    used = {"top3", "big", "radar", "figures", "models", "pulse", "berlin"}
    anchors = [
        section_anchor(section.name, index, used)
        for index, section in enumerate(brief.sections, start=1)
    ]
    numbers = [0]
    sections_html = "".join(
        _section(section, index, anchor, numbers)
        for index, (section, anchor) in enumerate(zip(brief.sections, anchors, strict=True))
    )
    tabs: list[str] = []
    if brief.top_lines and not quiet:
        tabs.append(_tab("top3", "30 seconds", "top"))
    if not quiet:
        tabs.append(_tab("big", "Big Story", "big"))
    for index, (section, anchor) in enumerate(zip(brief.sections, anchors, strict=True)):
        tabs.append(_tab(anchor, section.name, _theme_for(section.name, index)))
    if radar:
        tabs.append(_tab("radar", "Radar", "big"))

    top_html = ""
    if brief.top_lines and not quiet:
        cards = "".join(_top_card(index, line) for index, line in enumerate(brief.top_lines, start=1))
        top_html = (
            '<section class="top3 wrap" id="top3">'
            f'<div class="sec-head" style="--c:var(--big)">{_icon("top")}'
            "<h2>30 seconds</h2></div>"
            f'<div class="top3-grid">{cards}</div>'
            "</section>"
        )
    big_html = ""
    if not quiet:
        big_html = (
            '<section class="block" id="big" style="--c:var(--big);--cs:var(--big-s)">'
            f'<div class="sec-head" style="--c:var(--big)">{_icon("big")}'
            "<h2>Big Story</h2>"
            f'<span class="right"><span class="tag">{escape(brief.edition)}</span></span></div>'
            f"{_big(brief)}</section>"
        )
    note_html = ""
    if quiet:
        note_html = f'<p class="quiet-note wrap">{emphasize(brief.opening_note)}</p>'

    expand = ""
    if numbers[0]:
        expand = (
            '<button class="pillbtn" id="expandAll" type="button" aria-pressed="false" '
            'title="Expand or collapse all stories">'
            '<svg class="xa" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
            'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
            '<path d="M8 9.5l4-4 4 4M8 14.5l4 4 4-4"/></svg>'
            '<svg class="xc" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
            'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
            '<path d="M8 5.5l4 4 4-4M8 18.5l4-4 4 4"/></svg>'
            '<span class="xl">Expand all</span></button>'
        )

    day = brief.edition_date
    eyebrow = (
        f"<span>{escape(_date_bits(day))}</span><i>·</i>"
        f"<span>{escape(_edition_kind(day))}</span><i>·</i>"
        f"<span>{brief.read_time_minutes} min read</span>"
    )
    audience_html = escape(audience)
    if demo:
        title = "the gist · Synthetic demo"
        marker = ""
    else:
        title = f"the gist · {brief.title}"
        marker = ' data-brief="empty"' if quiet else ""
    empty_attr = marker
    tagline = _tagline(subtitle)
    return (
        "<!doctype html>\n"
        f'<html lang="en" data-theme="light"{empty_attr}>\n'
        "<head>\n"
        '  <meta charset="utf-8">\n'
        '  <meta name="viewport" content="width=device-width, initial-scale=1">\n'
        '  <meta name="color-scheme" content="light dark">\n'
        f"  <title>{escape(title)}</title>\n"
        f"  <style>{_CSS}</style>\n"
        "</head>\n"
        "<body>\n"
        '  <a class="skip-link" href="#top3">Skip to the brief</a>\n'
        '<header class="mast wrap">\n'
        "  <div>\n"
        f'    <p class="eyebrow">{eyebrow}</p>\n'
        '    <div class="brand">\n'
        f"      {_mascot('mascot', 'the gist mascot, a small round face with big round glasses')}\n"
        '      <h1 class="wordmark">the gist</h1>\n'
        "    </div>\n"
        f"{tagline}"
        "  </div>\n"
        '  <div class="mast-right">\n'
        f'    <span class="pill-curated"><span class="avs"><span></span><span></span><span></span></span>'
        f"{audience_html}</span>\n"
        '    <div class="tools">\n'
        f"      {expand}\n"
        '      <button class="iconbtn" id="theme" type="button" aria-label="Toggle dark mode" title="Light / dark">\n'
        '        <svg class="i-moon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" '
        'stroke-linecap="round" stroke-linejoin="round"><path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z"/></svg>\n'
        '        <svg class="i-sun" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" '
        'stroke-linecap="round"><circle cx="12" cy="12" r="4"/>'
        '<path d="M12 2.5v2M12 19.5v2M2.5 12h2M19.5 12h2M5.3 5.3l1.4 1.4M17.3 17.3l1.4 1.4M5.3 18.7l1.4-1.4M17.3 6.7l1.4-1.4"/></svg>\n'
        "      </button>\n"
        "    </div>\n"
        "  </div>\n"
        "</header>\n"
        '<nav class="nav" id="nav" aria-label="Sections">\n'
        '  <div class="nav-in">\n'
        f"    {_mascot('nav-mascot')}\n"
        '    <span class="nav-brand">the gist</span>\n'
        '    <div class="tabs" id="tabs">\n'
        '      <span class="hl" id="hl"></span>\n'
        f"      {''.join(tabs)}\n"
        "    </div>\n"
        '    <span class="nav-read" id="navread">0% read</span>\n'
        "  </div>\n"
        '  <div class="prog"><span id="prog"></span></div>\n'
        "</nav>\n"
        "<main>\n"
        f"{top_html}\n"
        f"{note_html}\n"
        '  <div class="read wrap">\n'
        f"{big_html}\n"
        f"{sections_html}\n"
        "  </div>\n"
        f"{radar}\n"
        "</main>\n"
        "<footer>\n"
        '  <div class="wrap foot">\n'
        "    <span class=\"sig\">"
        f"{_mascot('mascot')}"
        f"<span><b>the gist</b> · {audience_html}</span></span>\n"
        f'    <span class="mono">{escape(_date_bits(day))} · {escape(_edition_kind(day))}</span>\n'
        "  </div>\n"
        "</footer>\n"
        f"{_SCRIPT}\n"
        "</body>\n</html>\n"
    )
