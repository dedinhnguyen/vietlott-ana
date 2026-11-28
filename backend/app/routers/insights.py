from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..database import get_db
from ..games import GameConfig, get_game
from ..schemas import PredictIn
from ..services import repository as repo
from ..services.analytics import compute_analytics
from ..services.prediction import PredictionError, generate

router = APIRouter(prefix="/{game}", tags=["insights"])

Game = Annotated[GameConfig, Depends(get_game)]
Db = Annotated[Session, Depends(get_db)]


@router.get("/analytics")
def analytics(game: Game, db: Db, window: int = Query(0, ge=0, description="N kỳ gần nhất, 0 = toàn bộ")):
    return compute_analytics(game, repo.load_frame(db, game), window)


@router.post("/predict")
def predict(game: Game, db: Db, body: PredictIn):
    try:
        return generate(game, repo.load_frame(db, game), body.mode, body.count, body.window, body.seed)
    except PredictionError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
