import os
import secrets
from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError

from .db import (
    Audit, Case, Login, Setting, Store, User, audit, iso, matches, now,
    password_hash, token_hash,
)
from .schemas import Activation, Credentials, ModelSelection, NewUser
from .security import production, strong_password

router = APIRouter()
bearer = HTTPBearer(auto_error=False)


def get_store(request: Request) -> Store:
    return request.app.state.store


Database = Annotated[Store, Depends(get_store)]
Token = Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]


def current(store: Database, auth: Token):
    if auth:
        with store.session() as db:
            user = db.scalar(
                select(User).join(Login).where(
                    Login.digest == token_hash(auth.credentials),
                    Login.expires_at > now(), User.active.is_(True)
                )
            )
            if user:
                return user
    raise HTTPException(401, "请重新登录", headers={"WWW-Authenticate": "Bearer"})


Actor = Annotated[User, Depends(current)]


def require_admin(user: Actor):
    if user.role != "admin":
        raise HTTPException(403, "仅管理员可操作")
    return user


Admin = Annotated[User, Depends(require_admin)]


def public(user):
    return {"id": user.id, "username": user.username, "role": user.role}


@router.post("/login")
def login(body: Credentials, store: Database, request: Request):
    if production():
        address = request.client.host if request.client else "unknown"
        request.app.state.login_throttle.acquire(address)
    with store.session.begin() as db:
        user = db.scalar(select(User).where(User.username == body.username).with_for_update())
        if user and matches(body.password, user.password) and user.active:
            token = secrets.token_urlsafe(32)
            lifetime = timedelta(hours=int(os.getenv("ARTERYLAB_TOKEN_HOURS", "12")))
            db.execute(delete(Login).where(Login.expires_at <= now()))
            db.add(Login(digest=token_hash(token), user_id=user.id, expires_at=now() + lifetime))
            audit(db, user.username, "login")
            return {"token": token, "user": public(user)}
        audit(db, body.username, "login.failed")
    raise HTTPException(401, "账号或密码错误，或账号已停用")


@router.get("/me")
def me(user: Actor):
    return public(user)


@router.post("/logout")
def logout(user: Actor, auth: Token, store: Database):
    with store.session.begin() as db:
        db.execute(delete(Login).where(Login.digest == token_hash(auth.credentials)))
        audit(db, user.username, "logout")
    return {"ok": True}


@router.get("/admin/users")
def users(admin: Admin, store: Database):
    with store.session() as db:
        return [dict(public(u), active=u.active) for u in db.scalars(select(User).order_by(User.id))]


@router.post("/admin/users")
def add_user(body: NewUser, admin: Admin, store: Database):
    if production() and not strong_password(body.password, body.username):
        raise HTTPException(422, "生产账号需至少20位、内容丰富且与用户名不同的独立密码")
    try:
        with store.session.begin() as db:
            user = User(username=body.username, role=body.role, password=password_hash(body.password))
            db.add(user)
            audit(db, admin.username, "user.create", body.username)
            db.flush()
            return dict(public(user), active=user.active)
    except IntegrityError:
        raise HTTPException(409, "用户名已存在") from None


@router.patch("/admin/users/{user_id}")
def activate(user_id: int, body: Activation, admin: Admin, store: Database):
    if user_id == admin.id and not body.active:
        raise HTTPException(409, "不能停用当前管理账号")
    with store.session.begin() as db:
        user = db.get(User, user_id, with_for_update=True)
        if not user:
            raise HTTPException(404, "用户不存在")
        user.active = body.active
        if not body.active:
            db.execute(delete(Login).where(Login.user_id == user_id))
        audit(db, admin.username, "user.enable" if body.active else "user.disable", user.username)
        return dict(public(user), active=user.active)


@router.get("/admin/models")
def models(admin: Admin, store: Database):
    with store.session() as db:
        active = db.get(Setting, "model").value
    return [{"name": name, "active": name == active} for name in sorted(store.models())]


@router.post("/admin/models")
def switch_model(body: ModelSelection, admin: Admin, store: Database):
    if body.name is not None and body.name not in store.models():
        raise HTTPException(400, "请选择权重目录内已有的 .pt 文件")
    with store.session.begin() as db:
        db.execute(update(Setting).where(Setting.key == "model").values(value=body.name))
        audit(db, admin.username, "model.select", body.name or "停用模型")
    return models(admin, store)


@router.get("/admin/logs")
def logs(admin: Admin, store: Database):
    with store.session() as db:
        return [dict(created_at=iso(log.created_at), username=log.username,
                     action=log.action, detail=log.detail)
                for log in db.scalars(select(Audit).order_by(Audit.id.desc()).limit(500))]


@router.get("/admin/stats")
def stats(admin: Admin, store: Database):
    with store.session() as db:
        counts = dict(db.execute(select(Case.status, func.count()).group_by(Case.status)).all())
        return {"cases": sum(counts.values()), "running": counts.get("running", 0)
                + counts.get("queued", 0), "failed": counts.get("failed", 0)}
