"""Password login, short-lived bearer sessions and directory administration."""

import os
import secrets
import time
from hashlib import sha256
from typing import Literal

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator

from . import storage

router = APIRouter(prefix="/api", tags=["账号与实验室"])
bearer = HTTPBearer(auto_error=False)
hasher = PasswordHasher()
dummy = hasher.hash(secrets.token_urlsafe(32))
SESSION_MS = 8 * 60 * 60 * 1000


def now():
    return time.time_ns() // 1_000_000


def require(condition, reason, code=409):
    if not condition:
        raise HTTPException(code, reason)


def digest(token):
    return sha256(token.encode()).hexdigest()


def locked():
    return " FOR UPDATE" if storage.MYSQL else ""


def principal(auth: HTTPAuthorizationCredentials | None = Depends(bearer)):
    require(auth, "请先登录", 401)
    token = auth.credentials
    with storage.transaction() as db:
        result = db.one(
            """SELECT u.user_id,u.username,u.user_role,c.can_manage,s.expires_ms
                FROM auth_sessions s JOIN auth_credentials c ON c.user_id=s.user_id
                JOIN users u ON u.user_id=c.user_id
                WHERE s.token_hash=? AND s.expires_ms>? AND c.active=1""",
            digest(token),
            now(),
        )
        if result:
            return result
        # Legacy tokens cannot manage the directory or authenticate after bootstrap.
        if not db.one("SELECT 1 FROM auth_credentials LIMIT 1"):
            for env, uid, role in (
                ("LEMS_ADMIN_TOKEN", 1, "admin"),
                ("LEMS_TEACHER_TOKEN", 2, "teacher"),
            ):
                key = os.getenv(env)
                if key and secrets.compare_digest(key.encode(), token.encode()):
                    row = db.one(
                        """SELECT user_id,username,user_role,0 AS can_manage
                        FROM users WHERE user_id=? AND user_role=?""",
                        uid,
                        role,
                    )
                    if row:
                        return row
    raise HTTPException(401, "登录已失效或凭据错误")


def user(p=Depends(principal)):
    return p["user_id"]


def admin(p=Depends(principal)):
    require(p["user_role"] == "admin", "仅授权管理员可写入", 403)
    return p["user_id"]


def manager(p=Depends(principal)):
    require(p["can_manage"] and p["user_role"] == "admin", "需要目录管理权限", 403)
    return p["user_id"]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")

    @field_validator("username", "name", "building", "code", check_fields=False)
    @classmethod
    def not_blank(cls, value):
        if value is not None and not value.strip():
            raise ValueError("不能为空")
        return value.strip() if value else value


class Login(Input):
    username: str = Field(min_length=1, max_length=48)
    password: SecretStr = Field(min_length=1, max_length=128)


class NewUser(Login):
    password: SecretStr = Field(min_length=12, max_length=128)
    role: Literal["admin", "teacher"] = "teacher"


class UserEdit(Input):
    username: str | None = Field(default=None, min_length=1, max_length=48)
    role: Literal["admin", "teacher"] | None = None
    active: bool | None = None
    password: SecretStr | None = Field(default=None, min_length=12, max_length=128)


class Password(Input):
    current: SecretStr = Field(min_length=1, max_length=128)
    replacement: SecretStr = Field(min_length=12, max_length=128)


class LabEdit(Input):
    name: str = Field(min_length=1, max_length=60)
    building: str = Field(min_length=1, max_length=60)


class Lab(LabEdit):
    code: str = Field(min_length=1, max_length=20, pattern=r"^[A-Z][A-Z0-9_-]{0,19}$")


def matches(encoded, supplied):
    try:
        return hasher.verify(encoded, supplied.get_secret_value())
    except (VerificationError, ValueError):
        return False


def profile(p):
    return dict(
        id=p["user_id"],
        username=p["username"],
        role=p["user_role"],
        canManage=bool(p["can_manage"]),
        expires=p.get("expires_ms"),
    )


@router.post("/auth/login")
def login(body: Login, response: Response):
    with storage.transaction() as db:
        p = db.one(
            """SELECT u.user_id,username,user_role,password_hash,can_manage
            FROM users u JOIN auth_credentials c ON u.user_id=c.user_id
            WHERE username=? AND active=1""",
            body.username,
        )
    ok = matches(p["password_hash"] if p else dummy, body.password)
    require(p and ok, "用户名或密码错误", 401)
    key = secrets.token_urlsafe(32)
    expires = now() + SESSION_MS
    with storage.transaction(True) as db:
        record = db.one(
            "SELECT password_hash,active FROM auth_credentials WHERE user_id=?" + locked(), p["user_id"]
        )
        require(
            record and record["active"] and record["password_hash"] == p["password_hash"],
            "请重新登录",
            401,
        )
        db.run("DELETE FROM auth_sessions WHERE expires_ms<=?", now())
        db.run(
            "INSERT INTO auth_sessions(token_hash,user_id,expires_ms) VALUES(?,?,?)",
            digest(key),
            p["user_id"],
            expires,
        )
    response.headers["Cache-Control"] = "no-store"
    p["expires_ms"] = expires
    return dict(token=key, **profile(p))


@router.get("/auth/me")
def me(p=Depends(principal)):
    return profile(p)


@router.post("/auth/logout")
def logout(p=Depends(principal), auth=Depends(bearer)):
    require(p.get("expires_ms"), "演示密钥由启动器管理，重启开发服务可更换")
    with storage.transaction(True) as db:
        db.run("DELETE FROM auth_sessions WHERE token_hash=?", digest(auth.credentials))
    return {"ok": True}


@router.post("/auth/password")
def password(body: Password, uid=Depends(user)):
    with storage.transaction() as db:
        rec = db.one("SELECT password_hash FROM auth_credentials WHERE user_id=?", uid)
    require(rec and matches(rec["password_hash"], body.current), "当前密码不正确", 403)
    hashed = hasher.hash(body.replacement.get_secret_value())
    with storage.transaction(True) as db:
        require(
            db.run(
                "UPDATE auth_credentials SET password_hash=? WHERE user_id=? AND password_hash=?",
                hashed,
                uid,
                rec["password_hash"],
            ).rowcount
            == 1,
            "凭据已更新，请重新登录",
        )
        db.run("DELETE FROM auth_sessions WHERE user_id=?", uid)
    return {"ok": True}


@router.get("/users")
def list_users(uid=Depends(manager)):
    with storage.transaction() as db:
        return db.all("""SELECT u.user_id AS id,u.username,u.user_role AS role,
          COALESCE(c.active,0) AS active,COALESCE(c.can_manage,0) AS canManage
          FROM users u LEFT JOIN auth_credentials c ON c.user_id=u.user_id ORDER BY u.user_id""")


def next_id(db, table, key):
    # Called only with internal constants. Serialize allocations on the directory account.
    db.one("SELECT user_id FROM auth_credentials WHERE can_manage=1 ORDER BY user_id LIMIT 1" + locked())
    return db.one(f"SELECT COALESCE(MAX({key}),0)+1 AS n FROM {table}")["n"]


@router.post("/users", status_code=201)
def create_user(body: NewUser, uid=Depends(manager)):
    encoded = hasher.hash(body.password.get_secret_value())
    with storage.transaction(True) as db:
        target = next_id(db, "users", "user_id")
        db.run(
            "INSERT INTO users(user_id,username,user_role) VALUES(?,?,?)",
            target,
            body.username,
            body.role,
        )
        db.run("INSERT INTO auth_credentials(user_id,password_hash) VALUES(?,?)", target, encoded)
    return {"id": target}


def editable_user(db, target):
    rec = db.one("SELECT user_id FROM users WHERE user_id=?" + locked(), target)
    require(rec, "用户不存在", 404)
    c = db.one("SELECT can_manage FROM auth_credentials WHERE user_id=?" + locked(), target)
    require(not c or not c["can_manage"], "保护目录账号，请使用本人密码修改入口")
    return c


@router.patch("/users/{target}")
def edit_user(target: int, body: UserEdit, uid=Depends(manager)):
    require(any(v is not None for v in body.model_dump().values()), "至少提供一个修改字段", 422)
    hashed = hasher.hash(body.password.get_secret_value()) if body.password else None
    with storage.transaction(True) as db:
        c = editable_user(db, target)
        if body.username is not None:
            db.run("UPDATE users SET username=? WHERE user_id=?", body.username, target)
        if body.role:
            db.run("UPDATE users SET user_role=? WHERE user_id=?", body.role, target)
        if hashed:
            if c:
                db.run("UPDATE auth_credentials SET password_hash=? WHERE user_id=?", hashed, target)
            else:
                db.run("INSERT INTO auth_credentials(user_id,password_hash) VALUES(?,?)", target, hashed)
        if body.active is not None:
            require(c or hashed, "该账号尚未设置密码")
            db.run("UPDATE auth_credentials SET active=? WHERE user_id=?", int(body.active), target)
        db.run("DELETE FROM auth_sessions WHERE user_id=?", target)
    return {"id": target}


@router.delete("/users/{target}")
def delete_user(target: int, uid=Depends(manager)):
    with storage.transaction(True) as db:
        editable_user(db, target)
        require(not db.one("SELECT 1 FROM user_labs WHERE user_id=?", target), "请先撤销房间授权")
        require(
            not db.one("SELECT 1 FROM alarm_events WHERE confirmed_by=? OR closed_by=?", target, target),
            "历史处置人员仅可停用",
        )
        db.run("DELETE FROM users WHERE user_id=?", target)
    return {"id": target}


@router.get("/labs")
def list_labs(p=Depends(principal)):
    with storage.transaction() as db:
        sql = "SELECT l.lab_id AS id,l.lab_code AS code,l.lab_name AS name,l.building FROM labs l"
        if p["can_manage"] and p["user_role"] == "admin":
            return db.all(sql + " ORDER BY l.lab_code")
        return db.all(
            sql + " JOIN user_labs ul ON ul.lab_id=l.lab_id WHERE ul.user_id=? ORDER BY l.lab_code",
            p["user_id"],
        )


@router.post("/labs", status_code=201)
def create_lab(body: Lab, uid=Depends(manager)):
    with storage.transaction(True) as db:
        lid = next_id(db, "labs", "lab_id")
        db.run(
            "INSERT INTO labs(lab_id,lab_code,lab_name,building) VALUES(?,?,?,?)",
            lid,
            body.code,
            body.name,
            body.building,
        )
    return {"id": lid, "code": body.code}


@router.patch("/labs/{lid}")
def edit_lab(lid: int, body: LabEdit, uid=Depends(manager)):
    with storage.transaction(True) as db:
        require(db.one("SELECT 1 FROM labs WHERE lab_id=?" + locked(), lid), "实验室不存在", 404)
        db.run("UPDATE labs SET lab_name=?,building=? WHERE lab_id=?", body.name, body.building, lid)
    return {"id": lid}


@router.delete("/labs/{lid}")
def delete_lab(lid: int, uid=Depends(manager)):
    with storage.transaction(True) as db:
        require(db.one("SELECT 1 FROM labs WHERE lab_id=?" + locked(), lid), "实验室不存在", 404)
        require(not db.one("SELECT 1 FROM devices WHERE lab_id=?", lid), "请保留有设备的房间")
        require(not db.one("SELECT 1 FROM user_labs WHERE lab_id=?", lid), "请先解除房间授权")
        db.run("DELETE FROM labs WHERE lab_id=?", lid)
    return {"id": lid}


@router.get("/grants")
def list_grants(uid=Depends(manager)):
    with storage.transaction() as db:
        return db.all("SELECT user_id,lab_id FROM user_labs ORDER BY user_id,lab_id")


@router.put("/users/{target}/labs/{lid}")
def grant(target: int, lid: int, uid=Depends(manager)):
    with storage.transaction(True) as db:
        require(db.one("SELECT 1 FROM users WHERE user_id=?" + locked(), target), "用户不存在", 404)
        require(db.one("SELECT 1 FROM labs WHERE lab_id=?" + locked(), lid), "实验室不存在", 404)
        if not db.one("SELECT 1 FROM user_labs WHERE user_id=? AND lab_id=?", target, lid):
            db.run("INSERT INTO user_labs(user_id,lab_id) VALUES(?,?)", target, lid)
    return dict(user_id=target, lab_id=lid)


@router.delete("/users/{target}/labs/{lid}")
def revoke(target: int, lid: int, uid=Depends(manager)):
    with storage.transaction(True) as db:
        removed = db.run("DELETE FROM user_labs WHERE user_id=? AND lab_id=?", target, lid).rowcount
        require(removed, "未找到该授权", 404)
    return {"ok": True}


@router.get("/directory/report")
def directory_report(uid=Depends(manager)):
    """目录维护检查。只返回授权统计，不带跨房间的监测数据。"""
    with storage.transaction() as db:
        rooms = db.all("""SELECT l.lab_code AS code,COUNT(ul.user_id) AS people,
            SUM(CASE WHEN u.user_role='admin' THEN 1 ELSE 0 END) AS admins
            FROM labs l LEFT JOIN user_labs ul ON ul.lab_id=l.lab_id
            LEFT JOIN users u ON u.user_id=ul.user_id
            GROUP BY l.lab_id,l.lab_code ORDER BY l.lab_code""")
        unassigned = db.all("""SELECT u.user_id AS id,u.username FROM users u WHERE NOT EXISTS
              (SELECT 1 FROM user_labs ul WHERE ul.user_id=u.user_id) ORDER BY u.user_id""")
        return dict(rooms=rooms, unassigned=unassigned)
