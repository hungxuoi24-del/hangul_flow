"""Thiết lập kết nối database và session."""
from collections.abc import Iterator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings

# SQLite cần check_same_thread=False vì FastAPI chạy sync handler trong threadpool
is_sqlite = settings.database_url.startswith("sqlite")
connect_args = {"check_same_thread": False} if is_sqlite else {}

# Neon có thể đóng kết nối idle. Pre-ping loại connection hỏng trước khi dùng,
# còn recycle tránh giữ connection quá lâu trong pool.
engine = create_engine(
    settings.database_url,
    connect_args=connect_args,
    pool_pre_ping=True,
    pool_recycle=300,
)

# Cho phép foreign key trên SQLite (mặc định tắt — bắt buộc để CASCADE hoạt động)
if settings.database_url.startswith("sqlite"):

    @event.listens_for(engine, "connect")
    def _fk_pragma(dbapi_connection, _record):  # noqa: ANN001
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db() -> Iterator[Session]:
    """Dependency FastAPI: mở session mới cho mỗi request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
