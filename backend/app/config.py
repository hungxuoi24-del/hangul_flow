"""Cấu hình ứng dụng — đọc từ biến môi trường."""
from pathlib import Path

from pydantic_settings import BaseSettings

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    app_name: str = "HANGUL FLOW API"
    # Production: đặt DATABASE_URL (PostgreSQL), ví dụ postgresql://user:pass@host/db
    database_url: str = f"sqlite:///{(BACKEND_DIR / 'hangul_flow.db').as_posix()}"
    # CORS: các domain frontend được phép gọi — khai báo bằng CORS_ORIGINS="url1,url2"
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173", "http://localhost:4173"]

    # Bảo mật cookie phiên: bật khi chạy HTTPS (production)
    secure_cookies: bool = False

    # AI (Google Gemini — tùy chọn). Khi thiếu khóa, chức năng AI báo chưa kích hoạt
    # và hệ thống dùng phương án dự phòng không AI (quiz/task generator nội bộ).
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    ai_max_chars: int = 60000

    model_config = {"env_file": str(BACKEND_DIR / ".env"), "extra": "ignore"}


settings = Settings()
