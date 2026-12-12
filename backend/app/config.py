"""Cấu hình ứng dụng — đọc từ biến môi trường."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    app_name: str = "HANGUL FLOW API"
    # Production: đặt DATABASE_URL (PostgreSQL), ví dụ postgresql://user:pass@host/db
    database_url: str = f"sqlite:///{(BACKEND_DIR / 'hangul_flow.db').as_posix()}"
    # CORS: một URL hoặc danh sách JSON, ví dụ CORS_ORIGINS=https://app.vercel.app
    cors_origins: Annotated[list[str], NoDecode] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
    ]

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: str | list[str]) -> list[str]:
        if isinstance(value, list):
            return value
        raw = value.strip()
        if not raw:
            return []
        if raw.startswith("["):
            parsed = json.loads(raw)
            if not isinstance(parsed, list) or not all(isinstance(item, str) for item in parsed):
                raise ValueError("CORS_ORIGINS phải là URL hoặc danh sách URL")
            return parsed
        return [origin.strip() for origin in raw.split(",") if origin.strip()]

    # Bảo mật cookie phiên: bật khi chạy HTTPS (production)
    secure_cookies: bool = False

    # AI (Google Gemini — tùy chọn). Khi thiếu khóa, chức năng AI báo chưa kích hoạt
    # và hệ thống dùng phương án dự phòng không AI (quiz/task generator nội bộ).
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    ai_max_chars: int = 60000

    model_config = {"env_file": str(BACKEND_DIR / ".env"), "extra": "ignore"}


settings = Settings()
