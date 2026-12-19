"""Initialize the isolated course deployment, preserving accounts and readings on restart."""
import os
import time

import uvicorn

from src.backend import storage
from src.backend.accounts import hasher
from src.backend.bootstrap import provision


def prepare():
    for attempt in range(30):
        try:
            result = storage.rest("query", {"sql": "SHOW DATABASES"})
            columns = result.get("values") or [[]]
            if "root.campus" not in columns[0]:
                storage.rest("nonQuery", {"sql": "CREATE DATABASE root.campus"})
            break
        except Exception:
            if attempt == 29:
                raise
            time.sleep(2)
    storage.initialize(False)
    with storage.transaction() as db:
        fresh = not db.one("SELECT 1 FROM auth_credentials LIMIT 1")
    if fresh:
        provision("管理员", os.environ["LEMS_OWNER_PASSWORD"])
        with storage.transaction(True) as db:
            db.run(
                "INSERT INTO auth_credentials(user_id,password_hash) "
                "SELECT user_id,? FROM users WHERE username='教师' AND user_role='teacher'",
                hasher.hash(os.environ["LEMS_TEACHER_PASSWORD"]),
            )


if __name__ == "__main__":
    prepare()
    os.environ["LEMS_AUTO_INIT"] = "0"
    uvicorn.run("src.backend.main:app", host="0.0.0.0", port=8000)
