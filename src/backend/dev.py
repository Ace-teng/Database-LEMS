"""Launch a local-only API with fresh credentials. No tokens are saved."""

import os
import secrets
import uvicorn

if __name__ == "__main__":
    from . import storage

    storage.initialize(os.getenv("LEMS_SEED", "0" if storage.MYSQL or storage.IOT else "1") == "1")
    # Don't seed a second time in the ASGI lifespan.
    os.environ["LEMS_AUTO_INIT"] = "0"
    with storage.transaction() as db:
        personal = db.one("SELECT 1 FROM auth_credentials LIMIT 1")
    if personal:
        print("已启用个人账号，请在 /docs 调用 POST /api/auth/login 登录。", flush=True)
    else:
        for role, name in (("ADMIN", "管理员"), ("TEACHER", "教师")):
            token = secrets.token_urlsafe(32)
            os.environ[f"LEMS_{role}_TOKEN"] = token
            print(f"{name}临时令牌  {token}", flush=True)
    uvicorn.run("src.backend.main:app", host="127.0.0.1", port=8000)
