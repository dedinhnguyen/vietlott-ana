from __future__ import annotations

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .database import Base, SessionLocal, engine
from .games import GAMES
from .routers import insights, results
from .seed import seed_if_empty
from .services.scheduler import start_scheduler, stop_scheduler


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    if os.getenv("AUTO_SEED", "1") == "1":
        with SessionLocal() as db:
            seed_if_empty(db)
    if os.getenv("ENABLE_SCHEDULER", "1") == "1":
        start_scheduler()
    try:
        yield
    finally:
        stop_scheduler()


app = FastAPI(
    title="Vietlott Analytics API",
    version="1.0.0",
    description="Lưu trữ, thống kê và gợi ý bộ số cho Mega 6/45 & Lotto 5/35. Chỉ mang tính tham khảo.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health", tags=["meta"])
def health():
    return {"status": "ok"}


@app.get("/api/games", tags=["meta"])
def games():
    return [g.to_dict() for g in GAMES.values()]


app.include_router(results.router, prefix="/api")
app.include_router(insights.router, prefix="/api")
