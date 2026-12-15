"""Local, interactive provisioning of the first directory administrator."""

import getpass
import os

from . import storage
from .accounts import hasher


def provision(username, password):
    if not username.strip() or len(username) > 48 or not 12 <= len(password) <= 128:
        raise ValueError("用户名须为 1–48 字符，密码须为 12–128 字符")
    encoded = hasher.hash(password)
    with storage.transaction(True) as db:
        if db.one("SELECT 1 FROM auth_credentials LIMIT 1"):
            raise ValueError("已有登录凭据，禁止重复初始化")
        record = db.one("SELECT user_id,user_role FROM users WHERE username=?", username)
        if not record:
            if db.one("SELECT 1 FROM users LIMIT 1"):
                raise ValueError("请选择已有的管理员用户名")
            db.run("INSERT INTO users(user_id,username,user_role) VALUES(1,?,'admin')", username)
            uid = 1
        elif record["user_role"] == "admin":
            uid = record["user_id"]
        else:
            raise ValueError("该用户不是管理员")
        db.run(
            "INSERT INTO auth_credentials(user_id,password_hash,can_manage) VALUES(?,?,1)", uid, encoded
        )
    return uid


if __name__ == "__main__":
    storage.initialize(os.getenv("LEMS_SEED", "0" if storage.MYSQL or storage.IOT else "1") == "1")
    name = input("首位目录管理员用户名（默认 管理员） ").strip() or "管理员"
    value = getpass.getpass("设置密码（12–128 字符） ")
    if value != getpass.getpass("确认密码 "):
        raise SystemExit("两次密码不一致")
    try:
        print("已开通目录管理账号", provision(name, value))
    except ValueError as exc:
        raise SystemExit(str(exc))
