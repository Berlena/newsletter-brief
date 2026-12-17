"""Market figures from free, keyless sources. The model never supplies these numbers."""

from __future__ import annotations

import json
import math
import re
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone

from newsletter_brief.models import Figure

ECB_DAILY_URL = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml"
ECB_INFO_URL = (
    "https://www.ecb.europa.eu/stats/policy_and_exchange_rates/"
    "euro_reference_exchange_rates/html/index.en.html"
)
COINGECKO_URL = (
    "https://api.coingecko.com/api/v3/simple/price"
    "?ids=bitcoin,ethereum&vs_currencies=usd&include_last_updated_at=true"
    "&include_24hr_change=true"
)
ECB_HIST_URL = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist-90d.xml"
COINGECKO_INFO = {
    "btc-usd": "https://www.coingecko.com/en/coins/bitcoin",
    "eth-usd": "https://www.coingecko.com/en/coins/ethereum",
}
CRYPTO_IDS = {
    "btc-usd": ("bitcoin", "Bitcoin"),
    "eth-usd": ("ethereum", "Ether"),
}
ECB_NS = {"e": "http://www.ecb.int/vocabulary/2002-08-01/eurofxref"}
UNAVAILABLE = "unavailable"
SUPPORTED_FIGURE_RE = re.compile(
    r"eur-[a-z]{3}|btc-usd|eth-usd|spx|ndx|dji|dax|stoxx50|gold"
)
# Keyless Yahoo chart symbols. A failed symbol is left out of the email.
QUOTE_IDS = {
    "spx": ("^GSPC", "S&P 500", "Index"),
    "ndx": ("^NDX", "Nasdaq 100", "Index"),
    "dji": ("^DJI", "Dow Jones", "Index"),
    "dax": ("^GDAXI", "DAX", "Index"),
    "stoxx50": ("^STOXX50E", "Euro Stoxx 50", "Index"),
    "gold": ("GC=F", "Gold", "Commodity"),
}
YAHOO_CHART = "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?range=1d&interval=1d"
YAHOO_INFO = "https://finance.yahoo.com/quote/{symbol}"
YAHOO_SOURCE = "Yahoo Finance"
_DECIMAL = re.compile(r"^\d+(?:\.\d+)?$")

Getter = Callable[[str], bytes]


class FigureDataError(ValueError):
    """Raised when a source answered with something we will not treat as a number."""


@dataclass(frozen=True, slots=True)
class _EcbRates:
    day: str
    rates: dict[str, str]


def _unavailable(figure_id: str, label: str, source_name: str, source_url: str) -> Figure:
    return Figure(
        figure_id=figure_id,
        label=label,
        value=UNAVAILABLE,
        source_name=source_name,
        source_url=source_url,
        as_of="",
        available=False,
    )


def _http_get(url: str) -> bytes:
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "newsletter-brief",
            "Accept": "application/xml, application/json;q=0.9, */*;q=0.1",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=8) as response:
            status = getattr(response, "status", 200)
            if status != 200:
                raise OSError(f"HTTP {status}")
            return response.read(1_000_000)
    except urllib.error.URLError as exc:
        raise OSError(str(exc.reason)) from None


def parse_ecb_daily(payload: bytes) -> _EcbRates:
    try:
        root = ET.fromstring(payload)
    except ET.ParseError as exc:
        raise FigureDataError("ECB response was not XML") from exc
    day_node = None
    for node in root.findall(".//e:Cube", ECB_NS):
        if node.get("time"):
            day_node = node
            break
    if day_node is None:
        raise FigureDataError("ECB response had no rate date")
    day = day_node.get("time") or ""
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", day):
        raise FigureDataError("ECB rate date was not usable")
    rates: dict[str, str] = {}
    for node in day_node.findall("e:Cube", ECB_NS):
        currency = node.get("currency") or ""
        rate = node.get("rate") or ""
        if re.fullmatch(r"[A-Z]{3}", currency) and _DECIMAL.fullmatch(rate):
            rates[currency] = rate
    if not rates:
        raise FigureDataError("ECB response had no rates")
    return _EcbRates(day=day, rates=rates)


def _format_usd(value: object) -> str:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise FigureDataError("crypto price was not a number")
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        raise FigureDataError("crypto price was not a number")
    if value < 0:
        raise FigureDataError("crypto price was negative")
    if float(value).is_integer():
        return f"{int(value):,}"
    return f"{float(value):,.2f}"


def format_percent(pct: float) -> str:
    """Signed day change such as +0.10% or -0.25%. Empty when the number is unusable."""

    if isinstance(pct, bool) or not isinstance(pct, (int, float)):
        return ""
    number = float(pct)
    if not math.isfinite(number):
        return ""
    sign = "+" if number > 0 else ""
    return f"{sign}{number:.2f}%"


def format_day_change(current: float, previous: float) -> str:
    if (
        isinstance(current, bool)
        or isinstance(previous, bool)
        or not isinstance(current, (int, float))
        or not isinstance(previous, (int, float))
    ):
        return ""
    if not math.isfinite(current) or not math.isfinite(previous) or previous == 0:
        return ""
    return format_percent((float(current) - float(previous)) / float(previous) * 100)


def parse_ecb_changes(payload: bytes) -> tuple[str, dict[str, str]]:
    """Latest ECB day and the change versus the day before it. Empty when two days are missing."""

    try:
        root = ET.fromstring(payload)
    except ET.ParseError as exc:
        raise FigureDataError("ECB history was not XML") from exc
    dated: list[tuple[str, ET.Element]] = []
    for node in root.findall(".//e:Cube", ECB_NS):
        day = node.get("time") or ""
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", day):
            dated.append((day, node))
    if len(dated) < 2:
        return "", {}
    dated.sort(key=lambda item: item[0])
    previous_day, previous = dated[-2]
    latest_day, latest = dated[-1]
    del previous_day

    def rates(node: ET.Element) -> dict[str, float]:
        found: dict[str, float] = {}
        for cube in node.findall("e:Cube", ECB_NS):
            currency = cube.get("currency") or ""
            rate = cube.get("rate") or ""
            if re.fullmatch(r"[A-Z]{3}", currency) and _DECIMAL.fullmatch(rate):
                found[currency] = float(rate)
        return found

    before = rates(previous)
    current = rates(latest)
    changes: dict[str, str] = {}
    for currency, rate in current.items():
        earlier = before.get(currency)
        if earlier is None:
            continue
        text = format_day_change(rate, earlier)
        if text:
            changes[currency] = text
    return latest_day, changes


def parse_coingecko(payload: bytes) -> dict[str, tuple[str, str, str]]:
    try:
        raw = json.loads(payload)
    except json.JSONDecodeError as exc:
        raise FigureDataError("CoinGecko response was not JSON") from exc
    if not isinstance(raw, dict):
        raise FigureDataError("CoinGecko response was not an object")
    parsed: dict[str, tuple[str, str, str]] = {}
    for figure_id, (coin_id, _label) in CRYPTO_IDS.items():
        coin = raw.get(coin_id)
        if not isinstance(coin, dict) or "usd" not in coin or "last_updated_at" not in coin:
            continue
        stamp = coin.get("last_updated_at")
        if isinstance(stamp, bool) or not isinstance(stamp, int) or stamp <= 0:
            continue
        try:
            value = _format_usd(coin.get("usd"))
            as_of = datetime.fromtimestamp(stamp, timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        except (FigureDataError, OverflowError, OSError, ValueError):
            continue
        change = format_percent(coin.get("usd_24h_change")) if "usd_24h_change" in coin else ""
        parsed[figure_id] = (value, as_of, change)
    if not parsed:
        raise FigureDataError("CoinGecko response had no usable prices")
    return parsed


def _label_for(figure_id: str) -> tuple[str, str, str]:
    if figure_id in CRYPTO_IDS:
        return CRYPTO_IDS[figure_id][1], "CoinGecko", COINGECKO_INFO[figure_id]
    if figure_id in QUOTE_IDS:
        symbol, label, _kind = QUOTE_IDS[figure_id]
        quoted = urllib.request.quote(symbol, safe="")
        return label, YAHOO_SOURCE, YAHOO_INFO.format(symbol=quoted)
    currency = figure_id.split("-", 1)[1].upper()
    return f"EUR to {currency}", "ECB reference rate", ECB_INFO_URL


def parse_yahoo_chart(payload: bytes) -> tuple[str, str, str]:
    """Return the printed price, a UTC timestamp, and the day change when the previous close is present."""

    try:
        raw = json.loads(payload.decode("utf-8"))
        meta = raw["chart"]["result"][0]["meta"]
        price = meta["regularMarketPrice"]
    except (UnicodeDecodeError, json.JSONDecodeError, KeyError, IndexError, TypeError) as exc:
        raise FigureDataError("quote response had no price") from exc
    if isinstance(price, bool) or not isinstance(price, (int, float)):
        raise FigureDataError("quote response had no price")
    number = float(price)
    if not math.isfinite(number) or number <= 0:
        raise FigureDataError("quote response had no price")
    stamp = meta.get("regularMarketTime")
    as_of = ""
    if isinstance(stamp, (int, float)) and not isinstance(stamp, bool) and stamp > 0:
        as_of = datetime.fromtimestamp(int(stamp), timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    previous = meta.get("previousClose", meta.get("chartPreviousClose"))
    change = ""
    if isinstance(previous, (int, float)) and not isinstance(previous, bool):
        change = format_day_change(number, float(previous))
    return f"{number:,.2f}", as_of, change


def quote_kind(figure_id: str) -> str:
    if figure_id in QUOTE_IDS:
        return QUOTE_IDS[figure_id][2]
    if figure_id in CRYPTO_IDS:
        return "Crypto"
    if figure_id.startswith("eur-"):
        return "FX"
    return ""


def fetch_figures(ids: tuple[str, ...] | list[str], *, get: Getter | None = None) -> tuple[Figure, ...]:
    """Fetch each configured figure. A failed fetch becomes 'unavailable'."""

    getter = get or _http_get
    ecb_ids = [figure_id for figure_id in ids if figure_id.startswith("eur-")]
    crypto_ids = [figure_id for figure_id in ids if figure_id in CRYPTO_IDS]
    quote_ids = [figure_id for figure_id in ids if figure_id in QUOTE_IDS]
    ecb: _EcbRates | None = None
    if ecb_ids:
        try:
            ecb = parse_ecb_daily(getter(ECB_DAILY_URL))
        except (OSError, FigureDataError, ET.ParseError):
            ecb = None
    crypto: dict[str, tuple[str, str, str]] | None = None
    if crypto_ids:
        try:
            crypto = parse_coingecko(getter(COINGECKO_URL))
        except (OSError, FigureDataError):
            crypto = None
    fx_changes: dict[str, str] = {}
    if ecb is not None:
        try:
            latest_day, fx_changes = parse_ecb_changes(getter(ECB_HIST_URL))
            if latest_day != ecb.day:
                fx_changes = {}
        except (OSError, FigureDataError, ET.ParseError):
            fx_changes = {}
    quotes: dict[str, tuple[str, str, str]] = {}
    for figure_id in quote_ids:
        symbol = QUOTE_IDS[figure_id][0]
        url = YAHOO_CHART.format(symbol=urllib.request.quote(symbol, safe=""))
        try:
            quotes[figure_id] = parse_yahoo_chart(getter(url))
        except (OSError, FigureDataError):
            continue

    figures: list[Figure] = []
    for figure_id in ids:
        label, source_name, source_url = _label_for(figure_id)
        if figure_id.startswith("eur-"):
            currency = figure_id.split("-", 1)[1].upper()
            if ecb is None or currency not in ecb.rates:
                figures.append(_unavailable(figure_id, label, source_name, source_url))
                continue
            figures.append(
                Figure(
                    figure_id=figure_id,
                    label=label,
                    value=ecb.rates[currency],
                    source_name=source_name,
                    source_url=source_url,
                    as_of=ecb.day,
                    available=True,
                    change=fx_changes.get(currency, ""),
                )
            )
            continue
        if figure_id in CRYPTO_IDS:
            found = None if crypto is None else crypto.get(figure_id)
            if found is None:
                figures.append(_unavailable(figure_id, label, source_name, source_url))
                continue
            value, as_of, change = found
            figures.append(
                Figure(
                    figure_id=figure_id,
                    label=label,
                    value=value,
                    source_name=source_name,
                    source_url=source_url,
                    as_of=as_of,
                    available=True,
                    change=change,
                )
            )
            continue
        if figure_id in QUOTE_IDS:
            found = quotes.get(figure_id)
            if found is None:
                figures.append(_unavailable(figure_id, label, source_name, source_url))
                continue
            value, as_of, change = found
            figures.append(
                Figure(
                    figure_id=figure_id,
                    label=label,
                    value=value,
                    source_name=source_name,
                    source_url=source_url,
                    as_of=as_of,
                    available=True,
                    change=change,
                )
            )
            continue
        figures.append(_unavailable(figure_id, figure_id, "unknown", ""))
    return tuple(figures)
