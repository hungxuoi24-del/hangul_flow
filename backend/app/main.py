"""Điểm vào FastAPI — HANGUL FLOW API."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import settings
from app.database import Base, engine


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Đăng ký tất cả model (bao gồm users/sessions/study_sessions) rồi tạo bảng nếu chưa có (dev).
    # Triển khai production dùng Alembic migration.
    import app.auth_models  # noqa: F401
    import app.models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="HANGUL FLOW API",
    version="1.0.0",
    description="API gia sư tiếng Hàn cá nhân HANGUL FLOW",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(RequestValidationError)
async def validation_handler(request: Request, exc: RequestValidationError):
    """Trả lỗi xác thực bằng tiếng Việt, không lộ chi tiết nội bộ."""
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={"detail": "Dữ liệu gửi lên không hợp lệ. Vui lòng kiểm tra lại các trường nhập."},
    )


@app.exception_handler(Exception)
async def unhandled_handler(request: Request, exc: Exception):
    logging.getLogger("uvicorn.error").exception("Lỗi không xử lý được")
    return JSONResponse(
        status_code=500,
        content={"detail": "Đã xảy ra lỗi hệ thống. Vui lòng thử lại sau."},
    )


# Routers
from app.routers import (  # noqa: E402
    ai,
    auth,
    grammar,
    lessons,
    practice,
    progress,
    quiz,
    review,
    settings as settings_router,
    study,
    tasks,
    vocabularies,
)

app.include_router(auth.router)
app.include_router(auth.admin_router)
app.include_router(lessons.router)
app.include_router(vocabularies.router)
app.include_router(grammar.router)
app.include_router(tasks.router)
app.include_router(practice.router)
app.include_router(quiz.router)
app.include_router(review.router)
app.include_router(progress.router)
app.include_router(settings_router.router)
app.include_router(ai.router)
app.include_router(study.router)


@app.get("/api/v1/health", tags=["system"])
def health():
    return {"status": "ok", "app": "HANGUL FLOW"}
