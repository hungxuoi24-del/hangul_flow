"""API Đăng nhập / đăng xuất / thông tin tài khoản + quản trị tài khoản (admin).

- Không có đăng ký công khai: admin tạo tài khoản qua CLI hoặc endpoint admin.
- Giới hạn 5 lần sai liên tiếp → khóa 15 phút (chống dò mật khẩu).
- Đổi mật khẩu tự destroy mọi phiên cũ (trừ phiên hiện tại).
"""
from __future__ import annotations

import datetime as dt
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.auth_models import LOCKOUT_MINUTES, MAX_FAILED_LOGINS, User, UserSession
from app.database import get_db
from app.deps import (
    COOKIE_NAME,
    clear_session_cookie,
    create_session,
    destroy_session,
    get_admin_user,
    get_current_user,
    set_session_cookie,
)
from app.security import USERNAME_RE, hash_password, verify_password

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])
admin_router = APIRouter(prefix="/api/v1/admin/users", tags=["admin"])


class LoginIn(BaseModel):
    username: str = Field(min_length=1, max_length=60)
    password: str = Field(min_length=1, max_length=200)


class PasswordChangeIn(BaseModel):
    old_password: str = Field(min_length=1, max_length=200)
    new_password: str = Field(min_length=8, max_length=200)


class UserOut(BaseModel):
    id: str
    username: str
    display_name: str
    is_admin: bool
    is_active: bool


class MeOut(BaseModel):
    id: str
    username: str
    display_name: str
    is_admin: bool


class UserCreateIn(BaseModel):
    username: str = Field(pattern=USERNAME_RE)
    display_name: str = Field(default="", max_length=120)
    password: str = Field(min_length=8, max_length=200)
    is_admin: bool = False


class UserUpdateIn(BaseModel):
    is_active: bool | None = None
    new_password: str | None = Field(default=None, min_length=8, max_length=200)
    display_name: str | None = Field(default=None, max_length=120)


# ---------------------------------------------------------------------------
# Đăng nhập / đăng xuất / thông tin
# ---------------------------------------------------------------------------

@router.post("/login", response_model=MeOut)
def login(payload: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == payload.username).first()
    if user is None:
        # Thông báo chung — không tiết lộ username có tồn tại hay không
        raise HTTPException(status_code=401, detail="Tên đăng nhập hoặc mật khẩu không đúng.")

    if not user.is_active:
        raise HTTPException(status_code=403, detail="Tài khoản đã bị khóa. Liên hệ quản trị viên.")

    now = dt.datetime.now(dt.UTC)
    locked_until = user.locked_until.replace(tzinfo=dt.UTC) if user.locked_until and user.locked_until.tzinfo is None else user.locked_until
    if locked_until and locked_until > now:
        remaining = int((locked_until - now).total_seconds() // 60) + 1
        raise HTTPException(status_code=423, detail=f"Tài khoản tạm khóa do nhập sai nhiều lần. Thử lại sau {remaining} phút.")

    if not verify_password(payload.password, user.password_hash):
        user.failed_logins = (user.failed_logins or 0) + 1
        if user.failed_logins >= MAX_FAILED_LOGINS:
            user.locked_until = now + dt.timedelta(minutes=LOCKOUT_MINUTES)
            user.failed_logins = 0
        db.commit()
        raise HTTPException(status_code=401, detail="Tên đăng nhập hoặc mật khẩu không đúng.")

    # Đăng nhập thành công — reset bộ đếm
    user.failed_logins = 0
    user.locked_until = None
    db.commit()

    token = create_session(db, user)
    set_session_cookie(request, response, token)
    return MeOut(id=user.id, username=user.username, display_name=user.display_name, is_admin=user.is_admin)


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    token = request.cookies.get(COOKIE_NAME)
    destroy_session(db, token)
    clear_session_cookie(request, response)


@router.get("/me", response_model=MeOut)
def me(user: User = Depends(get_current_user)):
    return MeOut(id=user.id, username=user.username, display_name=user.display_name, is_admin=user.is_admin)


@router.patch("/password", response_model=MeOut)
def change_password(
    payload: PasswordChangeIn,
    request: Request,
    response: Response,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(payload.old_password, user.password_hash):
        raise HTTPException(status_code=400, detail="Mật khẩu hiện tại không đúng.")
    user.password_hash = hash_password(payload.new_password)
    # Hủy mọi phiên khác, giữ phiên hiện tại để người dùng không bị văng ra
    current_token = request.cookies.get(COOKIE_NAME)
    from app.security import hash_token

    if current_token:
        db.query(UserSession).filter(
            UserSession.user_id == user.id, UserSession.token_hash != hash_token(current_token)
        ).delete()
    db.commit()
    return MeOut(id=user.id, username=user.username, display_name=user.display_name, is_admin=user.is_admin)


# ---------------------------------------------------------------------------
# Quản trị tài khoản (chỉ admin)
# ---------------------------------------------------------------------------

@admin_router.get("", response_model=list[UserOut])
def list_users(admin: User = Depends(get_admin_user), db: Session = Depends(get_db)):
    users = db.query(User).order_by(User.created_at).all()
    return [
        UserOut(id=u.id, username=u.username, display_name=u.display_name, is_admin=u.is_admin, is_active=u.is_active)
        for u in users
    ]


# ---------------------------------------------------------------------------
# Theo dõi hoạt động thành viên (chỉ admin)
# ---------------------------------------------------------------------------

@admin_router.get("/activity")
def list_user_activity(admin: User = Depends(get_admin_user), db: Session = Depends(get_db)):
    """Tổng hợp hoạt động học của từng thành viên cho trang quản trị.

    Mỗi người dùng: số từ vựng/ngữ pháp, số lần luyện tập, tỉ lệ đúng,
    buổi học hôm nay (bước đang ở / đã xong), số nhiệm vụ hoàn thành,
    lần hoạt động cuối.
    """
    from datetime import timezone, timedelta

    from app.models import (
        GrammarPoint,
        PracticeLog,
        StudySession,
        Task,
        Vocabulary,
    )

    vn_tz = timezone(timedelta(hours=7))
    today = dt.datetime.now(vn_tz).date()

    users = db.query(User).order_by(User.created_at).all()
    result = []
    for u in users:
        vocab_count = db.query(Vocabulary).filter(Vocabulary.user_id == u.id).count()
        grammar_count = db.query(GrammarPoint).filter(GrammarPoint.user_id == u.id).count()
        practice_total = db.query(PracticeLog).filter(PracticeLog.user_id == u.id).count()
        practice_correct = (
            db.query(PracticeLog).filter(PracticeLog.user_id == u.id, PracticeLog.is_correct.is_(True)).count()
        )
        tasks_done = db.query(Task).filter(Task.user_id == u.id, Task.status == "done").count()
        tasks_total = db.query(Task).filter(Task.user_id == u.id).count()

        session_today = (
            db.query(StudySession)
            .filter(StudySession.user_id == u.id, StudySession.session_date == today)
            .first()
        )
        last_practice = (
            db.query(PracticeLog)
            .filter(PracticeLog.user_id == u.id)
            .order_by(PracticeLog.created_at.desc())
            .first()
        )
        last_active = last_practice.created_at if last_practice else None
        if last_active is not None:
            last_active_iso = last_active.replace(tzinfo=timezone.utc).astimezone(vn_tz).isoformat()
        else:
            last_active_iso = None

        result.append(
            {
                "id": u.id,
                "username": u.username,
                "display_name": u.display_name,
                "is_admin": u.is_admin,
                "is_active": u.is_active,
                "created_at": u.created_at.replace(tzinfo=timezone.utc).astimezone(vn_tz).isoformat(),
                "vocab_count": vocab_count,
                "grammar_count": grammar_count,
                "practice_total": practice_total,
                "practice_correct": practice_correct,
                "practice_accuracy": round(practice_correct / practice_total * 100) if practice_total else None,
                "tasks_done": tasks_done,
                "tasks_total": tasks_total,
                "today_step": session_today.current_step.value if session_today else None,
                "today_finished": session_today.finished if session_today else False,
                "last_active": last_active_iso,
            }
        )
    return result


@admin_router.post("", response_model=UserOut, status_code=201)
def create_user(payload: UserCreateIn, admin: User = Depends(get_admin_user), db: Session = Depends(get_db)):
    exists = db.query(User).filter(User.username == payload.username).first()
    if exists:
        raise HTTPException(status_code=409, detail="Tên đăng nhập đã tồn tại.")
    user = User(
        id=uuid.uuid4().hex,
        username=payload.username,
        display_name=payload.display_name or payload.username,
        password_hash=hash_password(payload.password),
        is_admin=payload.is_admin,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return UserOut(id=user.id, username=user.username, display_name=user.display_name, is_admin=user.is_admin, is_active=user.is_active)


@admin_router.patch("/{user_id}", response_model=UserOut)
def update_user(user_id: str, payload: UserUpdateIn, admin: User = Depends(get_admin_user), db: Session = Depends(get_db)):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Không tìm thấy tài khoản.")
    if user.id == admin.id and payload.is_active is False:
        raise HTTPException(status_code=400, detail="Không thể tự khóa tài khoản của chính mình.")
    if payload.is_active is not None:
        user.is_active = payload.is_active
        if not payload.is_active:
            # Khóa tài khoản → hủy mọi phiên đang hoạt động
            db.query(UserSession).filter(UserSession.user_id == user.id).delete()
    if payload.display_name is not None:
        user.display_name = payload.display_name
    if payload.new_password is not None:
        user.password_hash = hash_password(payload.new_password)
        user.failed_logins = 0
        user.locked_until = None
        db.query(UserSession).filter(UserSession.user_id == user.id).delete()
    db.commit()
    db.refresh(user)
    return UserOut(id=user.id, username=user.username, display_name=user.display_name, is_admin=user.is_admin, is_active=user.is_active)
