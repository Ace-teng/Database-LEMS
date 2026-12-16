"""Each test gets its own SQLite file or, by explicit opt-in, a newly created MySQL schema."""

import os
import secrets
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pymysql
from fastapi.testclient import TestClient

from src.backend import main, storage


class DatabaseCase(unittest.TestCase):
    def setUp(self):
        mysql = os.getenv("LEMS_TEST_MYSQL") == "1"
        self.keys = {
            "LEMS_ADMIN_TOKEN": secrets.token_hex(),
            "LEMS_TEACHER_TOKEN": secrets.token_hex(),
            "LEMS_SEED": "1",
            "LEMS_AUTO_INIT": "1",
        }
        if mysql:
            name = "lems_test_" + secrets.token_hex(8)
            conn = pymysql.connect(
                host=os.getenv("MYSQL_HOST", "127.0.0.1"),
                port=int(os.getenv("MYSQL_PORT", "3306")),
                unix_socket=os.getenv("MYSQL_UNIX_SOCKET"),
                user=os.environ["MYSQL_USER"],
                password=os.environ["MYSQL_PASSWORD"],
                autocommit=True,
            )
            self.addCleanup(conn.close)
            conn.cursor().execute(f"CREATE DATABASE `{name}` CHARACTER SET utf8mb4")
            self.addCleanup(conn.cursor().execute, f"DROP DATABASE `{name}`")
            self.keys["MYSQL_DATABASE"] = name
        else:
            tmp = self.enterContext(tempfile.TemporaryDirectory())
            self.enterContext(patch.object(storage, "SQLITE", str(Path(tmp) / "isolated.sqlite3")))
        self.enterContext(patch.dict(os.environ, self.keys))
        for mod in [main, storage]:
            self.enterContext(patch.multiple(mod, MYSQL=mysql, IOT=""))
        self.teacher = {"Authorization": "Bearer " + self.keys["LEMS_TEACHER_TOKEN"]}
        self.admin = {"Authorization": "Bearer " + self.keys["LEMS_ADMIN_TOKEN"]}
        self.api = self.enterContext(TestClient(main.app, headers=self.admin))
