from fastapi import FastAPI

from app.api.odds import router as odds_router


def create_app() -> FastAPI:
    app = FastAPI(title="Sportsbook Odds Normalizer", version="0.1.0")
    app.include_router(odds_router)
    return app


app = create_app()
