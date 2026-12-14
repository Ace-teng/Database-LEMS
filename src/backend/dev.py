"""Launch a local-only API with fresh credentials. No tokens are saved."""
import os
import secrets
import uvicorn

if __name__ == "__main__":
    for role, name in (("ADMIN", "管理员"), ("TEACHER", "教师")):
        token = secrets.token_urlsafe(32)
        os.environ[f"LEMS_{role}_TOKEN"] = token
        print(f"{name}临时令牌  {token}", flush=True)
    uvicorn.run("src.backend.main:app", host="127.0.0.1", port=8000)
