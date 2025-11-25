from datetime import datetime
from typing import Dict, List, Optional

from pydantic import BaseModel, Field, HttpUrl, conint


class Odds(BaseModel):
    american: Optional[int] = Field(None, description="American-style odds such as -110 or +150.")
    decimal: Optional[float] = Field(None, description="Decimal odds converted from the provided value.")
    implied_probability: Optional[float] = Field(
        None, description="Implied win probability as a float between 0 and 1."
    )


class NormalizedLine(BaseModel):
    label: str = Field(..., description="Team or market label close to the odds.")
    market: str = Field(..., description="Market guess (e.g., moneyline).")
    odds: Odds
    context: Optional[str] = Field(None, description="Small snippet from the source HTML around the odds.")


class OddsResponse(BaseModel):
    url: HttpUrl
    scraped_at: datetime
    lines: List[NormalizedLine]


class OddsRequest(BaseModel):
    url: HttpUrl
    wait_ms: conint(ge=0, le=15000) = Field(2000, description="Extra wait after load (ms).")
    wait_for_selector: Optional[str] = Field(
        None, description="Optional CSS selector to wait for (helps with lazy content)."
    )
    wait_for_selector_timeout_ms: conint(ge=1000, le=30000) = Field(
        8000, description="Timeout for the wait_for_selector step (ms)."
    )
    navigation_timeout_ms: conint(ge=1000, le=30000) = Field(
        15000, description="Timeout for initial navigation (ms)."
    )
    user_agent: Optional[str] = Field(
        None,
        description="Optional user agent override to reduce trivial bot/geo blocks.",
    )
    extra_headers: Optional[Dict[str, str]] = Field(
        None, description="Optional additional HTTP headers to send with the request."
    )
