"""Try the password API on a disposable local database, ignoring deployment settings."""

import os
import secrets
import tempfile
from pathlib import Path

import uvicorn


def run():
    with tempfile.TemporaryDirectory(prefix="lems-review-") as folder:
        os.environ.update(
            LEMS_DB="sqlite",
            LEMS_SQLITE=str(Path(folder) / "review.sqlite3"),
            IOTDB_URL="",
            LEMS_SEED="1",
            LEMS_AUTO_INIT="1",
            LEMS_ADMIN_TOKEN="",
            LEMS_TEACHER_TOKEN="",
        )
        from . import storage
        from .bootstrap import provision
        from .accounts import hasher

        storage.initialize(True)
        owner, teacher = secrets.token_urlsafe(18), secrets.token_urlsafe(18)
        provision("管理员", owner)
        with storage.transaction(True) as db:
            db.run(
                "INSERT INTO auth_credentials(user_id,password_hash) VALUES(2,?)", hasher.hash(teacher)
            )
        print("本地审阅  http://127.0.0.1:8011/docs   Ctrl+C 退出并清理临时库")
        print(f"管理员  {owner}\n教师    {teacher}", flush=True)
        uvicorn.run("src.backend.main:app", host="127.0.0.1", port=8011)


if __name__ == "__main__":
    run()
