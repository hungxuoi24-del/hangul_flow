"""API Nhiệm vụ — danh sách hằng ngày, cập nhật trạng thái. Theo tài khoản đăng nhập."""
from __future__ import annotations

import datetime as dt

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user
from app.models import Task, TaskStatus
from app.auth_models import User
from app.schemas import TaskOut, TaskStatusUpdate

router = APIRouter(prefix="/api/v1/tasks", tags=["tasks"])


@router.get("", response_model=list[TaskOut])
def list_tasks(
    date: dt.date | None = Query(default=None, description="Lọc theo ngày đến hạn"),
    status: str | None = Query(default=None, pattern="^(pending|in_progress|done|skipped)$"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    query = db.query(Task).filter(Task.user_id == user.id)
    if date:
        query = query.filter(Task.due_date == date)
    if status:
        query = query.filter(Task.status == TaskStatus(status))
    return query.order_by(Task.due_date, Task.created_at).all()


@router.get("/{task_id}", response_model=TaskOut)
def get_task(task_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    task = db.get(Task, task_id)
    if not task or task.user_id != user.id:
        raise HTTPException(status_code=404, detail="Không tìm thấy nhiệm vụ.")
    return task


@router.patch("/{task_id}/status", response_model=TaskOut)
def update_task_status(task_id: str, payload: TaskStatusUpdate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    task = db.get(Task, task_id)
    if not task or task.user_id != user.id:
        raise HTTPException(status_code=404, detail="Không tìm thấy nhiệm vụ.")
    task.status = TaskStatus(payload.status)
    if payload.status == "done":
        task.completed_at = dt.datetime.now(dt.UTC)
    if payload.result is not None:
        task.result = payload.result
    db.commit()
    db.refresh(task)
    return task
