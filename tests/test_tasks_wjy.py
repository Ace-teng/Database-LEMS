import sqlite3
import tempfile
import unittest
from pathlib import Path

import pymysql

from database.iotdb.sensor_simulator_wjy import replay, samples
from src.backend import storage
from tests.db_case_tzt import DatabaseCase


class TaskConstraints(DatabaseCase):
    def test_rejected_writes(self):
        cases = [
            ("INSERT INTO monitoring_tasks(device_id,metric_id) VALUES('D001',1)", 1062),
            ("INSERT INTO metrics VALUES(901,'humidity','h','%')", 1062),
            ("INSERT INTO monitoring_tasks(device_id,metric_id) VALUES('UNKNOWN',1)", 1452),
            ("INSERT INTO monitoring_tasks(device_id,metric_id) VALUES('D001',901)", 1452),
            ("UPDATE monitoring_tasks SET interval_s=0 WHERE device_id='D001'", 3819),
            ("UPDATE devices SET enabled=2 WHERE device_id='D001'", 3819),
            ("UPDATE monitoring_tasks SET enabled=-1 WHERE device_id='D001'", 3819),
        ]
        for sql, code in cases:
            with self.subTest(statement=sql), storage.transaction(True) as db:
                with self.assertRaises((sqlite3.IntegrityError, pymysql.MySQLError)) as error:
                    db.run(sql)
                if storage.MYSQL:
                    self.assertEqual(error.exception.args[0], code)
        with storage.transaction() as db:
            self.assertEqual(db.one("SELECT COUNT(*) AS n FROM monitoring_tasks")["n"], 12)


class ReplayTests(unittest.TestCase):
    def test_lost_reply_and_restart(self):
        points = samples()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "q.json"
            sent = []

            def post(point):
                sent.append(point)
                if len(sent) == 2:
                    raise TimeoutError()
                return {"duplicate": len(sent) == 3}

            with self.assertRaises(TimeoutError):
                list(replay(points, post, path, "local"))
            with self.assertRaises(ValueError):
                list(replay(samples("D002"), post, path, "local"))
            self.assertEqual(list(replay(points, post, path, "local", 2)), [(2, True)])
            self.assertEqual(sent, [points[0], points[1], points[1]])
            self.assertEqual(len(list(replay(points, post, path, "local"))), 5)
            self.assertEqual(list(replay(points, post, path, "local")), [])
