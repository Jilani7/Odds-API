from fastapi import APIRouter, HTTPException

from app.schemas import OddsRequest, OddsResponse
from app.services.odds import ScrapeError, ScrapeTimeout, scrape_odds


router = APIRouter()


@router.post("/odds", response_model=OddsResponse)
async def get_odds(payload: OddsRequest) -> OddsResponse:
    try:
        return await scrape_odds(payload)
    except ScrapeTimeout as exc:
        raise HTTPException(status_code=504, detail=str(exc)) from exc
    except ScrapeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
