import asyncio
import re
from datetime import datetime, timezone
from typing import List, Optional, Tuple

from bs4 import BeautifulSoup
from playwright.async_api import Response
from playwright.async_api import TimeoutError as PlaywrightTimeoutError
from playwright.async_api import async_playwright

from app.schemas import NormalizedLine, Odds, OddsRequest, OddsResponse


AMERICAN_ODDS_RE = re.compile(r"([+-]\d{2,4})")
MAX_RETURNED_LINES = 200  # keep responses reasonably sized


class ScrapeError(Exception):
    """Base scrape error."""


class ScrapeTimeout(ScrapeError):
    """Raised when a scrape hits a timeout."""


DEFAULT_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/122.0.0.0 Safari/537.36"
)


def american_to_decimal(american: int) -> Optional[float]:
    if american == 0:
        return None
    if american > 0:
        return (american / 100) + 1
    return (100 / abs(american)) + 1


def american_to_implied_probability(american: int) -> Optional[float]:
    if american == 0:
        return None
    if american > 0:
        return 100 / (american + 100)
    return abs(american) / (abs(american) + 100)


def extract_label(node) -> Optional[str]:
    if not node:
        return None

    def clean_text(raw: str) -> str:
        return re.sub(r"\s+", " ", raw).strip()

    def has_letters(text: str) -> bool:
        return any(ch.isalpha() for ch in text)

    def search(nodes) -> Optional[str]:
        for n in nodes:
            if hasattr(n, "get_text"):
                text = clean_text(n.get_text(" ", strip=True))
            else:
                text = clean_text(str(n))
            if text and has_letters(text) and not AMERICAN_ODDS_RE.fullmatch(text):
                return text
        return None

    label = search(getattr(node, "previous_siblings", []) or [])
    if label:
        return label

    label = search(getattr(node, "next_siblings", []) or [])
    if label:
        return label

    if node.parent:
        label = search([node.parent])
        if label:
            return label

    label = search(node.parents or [])
    return label


def guess_market(label: Optional[str]) -> str:
    if not label:
        return "unknown"
    lowered = label.lower()
    if any(key in lowered for key in ["total", "over", "under", "o/u"]):
        return "total"
    if any(key in lowered for key in ["spread", "+", "-"]):
        return "spread"
    return "moneyline"


def parse_odds_from_html(html: str) -> List[NormalizedLine]:
    soup = BeautifulSoup(html, "html.parser")
    seen: set[Tuple[str, int]] = set()
    results: List[NormalizedLine] = []

    for node in soup.find_all(string=AMERICAN_ODDS_RE):
        # Ignore script/style content; those can be massive and not user-visible.
        parent_name = getattr(getattr(node, "parent", None), "name", "").lower()
        if parent_name in {"script", "style"}:
            continue

        text = str(node)
        for match in AMERICAN_ODDS_RE.finditer(text):
            american_val = int(match.group(1))
            # Filter out bad/placeholder odds (zero, extremely large values)
            if american_val == 0 or abs(american_val) > 10000:
                continue
            label = extract_label(node)
            market = guess_market(label)

            key = (label or "unknown", american_val)
            if key in seen:
                continue
            seen.add(key)

            decimal_odds = american_to_decimal(american_val)
            implied = american_to_implied_probability(american_val)
            if decimal_odds is None or implied is None:
                continue
            context_snippet = re.sub(r"\s+", " ", text).strip()

            results.append(
                NormalizedLine(
                    label=label or "unknown",
                    market=market,
                    odds=Odds(
                        american=american_val,
                        decimal=round(decimal_odds, 3),
                        implied_probability=round(implied, 4),
                    ),
                    context=context_snippet[:160],
                )
            )

        if len(results) >= MAX_RETURNED_LINES:
            break

    return results


async def fetch_page_html(payload: OddsRequest) -> str:
    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            context = await browser.new_context(user_agent=payload.user_agent or DEFAULT_UA)
            if payload.extra_headers:
                await context.set_extra_http_headers(payload.extra_headers)
            page = await context.new_page()

            try:
                response: Optional[Response] = await page.goto(
                    str(payload.url),
                    wait_until="domcontentloaded",
                    timeout=payload.navigation_timeout_ms,
                    referer=payload.extra_headers.get("referer") if payload.extra_headers else None,
                )
                if response and response.status >= 400:
                    raise ScrapeError(
                        f"Upstream responded with HTTP {response.status} for {payload.url}"
                    )
                if payload.wait_for_selector:
                    await page.wait_for_selector(
                        payload.wait_for_selector, timeout=payload.wait_for_selector_timeout_ms
                    )
                if payload.wait_ms:
                    await asyncio.sleep(payload.wait_ms / 1000)
                html = await page.content()
            finally:
                await browser.close()
    except PlaywrightTimeoutError as exc:
        raise ScrapeTimeout(f"Timeout while loading {payload.url}") from exc
    except Exception as exc:  # pragma: no cover - best-effort catch for runtime scrape issues
        raise ScrapeError(f"Failed to scrape {payload.url}") from exc

    return html


async def scrape_odds(payload: OddsRequest) -> OddsResponse:
    html = await fetch_page_html(payload)
    lines = parse_odds_from_html(html)
    return OddsResponse(url=payload.url, scraped_at=datetime.now(timezone.utc), lines=lines)
