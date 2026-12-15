"""Alarm regression cases using the shared temporary database fixture."""
import sqlite3
import unittest

from src.backend import storage
if __package__:
    from . import test_api
else:
    import test_api


class AlarmTests(unittest.TestCase):
    setUp = test_api.ApiTests.setUp
    state = test_api.ApiTests.state

    def test_constraints(self):
        with sqlite3.connect(storage.SQLITE) as db:
            self.addCleanup(db.close)
            db.execute("PRAGMA foreign_keys=ON")
            for sql, reason in [
                ("INSERT INTO alarm_rules(task_id,upper_limit) SELECT task_id,30 FROM alarm_rules", "UNIQUE"),
                ("UPDATE alarm_events SET triggered_at=(SELECT triggered_at FROM alarm_events WHERE event_id=1) WHERE event_id=2", "UNIQUE"),
                ("UPDATE alarm_events SET rule_id=-1", "FOREIGN KEY"),
                ("UPDATE alarm_events SET measured_value=threshold_at_event", "CHECK"),
                ("UPDATE alarm_events SET recovered_at=triggered_at-1", "CHECK"),
                ("UPDATE alarm_events SET confirmed_by=1 WHERE event_id=2", "CHECK"),
                ("UPDATE alarm_events SET closed_by=1 WHERE event_id=2", "CHECK"),
                ("UPDATE alarm_events SET handling_note=' ' WHERE event_id=1", "CHECK"),
                ("UPDATE alarm_events SET recovered_at=NULL WHERE event_id=1", "CHECK"),
            ]:
                with self.subTest(sql=sql), self.assertRaisesRegex(sqlite3.IntegrityError, reason):
                    db.execute(sql)

    def test_snapshot_and_counts(self):
        def counts():
            events = self.state()["events"]
            return tuple(sum(e[k] is None for e in events)
                         for k in ("closed", "confirmed", "recovered"))

        b = self.state()["events"][1]
        self.assertEqual((b["device"], b["value"], b["limit"]), ("D001", 31.4, 30))
        self.assertIsNone(b["confirmedBy"])
        self.assertEqual(counts(), (1, 1, 0))
        self.api.post("/api/events/2/confirm").raise_for_status()
        self.assertEqual(counts(), (1, 0, 0))
        self.api.post("/api/events/2/close", json={"note": "checked"}).raise_for_status()
        self.assertEqual(counts(), (0, 0, 0))
        b = self.api.get("/api/state", headers=self.teacher).json()["events"][1]
        self.assertEqual((b["confirmedBy"], b["closedBy"], b["note"]), ("管理员", "管理员", "checked"))

    def test_revocation(self):
        with sqlite3.connect(storage.SQLITE) as db:
            self.addCleanup(db.close)
            db.execute("DELETE FROM user_labs WHERE user_id=1 AND lab_id=(SELECT lab_id FROM labs WHERE lab_code='A101')")
        self.assertFalse(any(e["device"] == "D001" for e in self.state()["events"]))
        self.assertEqual(self.api.post("/api/events/2/confirm").status_code, 404)
        self.assertIsNone(db.execute("SELECT confirmed_by FROM alarm_events WHERE event_id=2").fetchone()[0])

    def test_authorized_queries(self):
        from pathlib import Path
        folder = Path(__file__).resolve().parents[1] / "docs" / "member-03"

        def query(name, *args):
            sql = (folder / (name + ".sql")).read_text(encoding="utf-8")
            return db.execute(sql, args).fetchall()

        with sqlite3.connect(storage.SQLITE) as db:
            self.addCleanup(db.close)
            self.assertEqual(query("07_分设备报警统计_zsy", 2, 1797213660000, 1797213780000),
                             [("D001", 1), ("D002", 0), ("D003", 0)])
            self.assertEqual([row[0] for row in query("08_未关闭报警查询_zsy", 2)], [2])
            rows = query("09_报警处置历史_zsy", 2, "D001")
            self.assertEqual([row[4:6] for row in rows], [("管理员", "管理员"), (None, None)])
            db.execute("DELETE FROM user_labs WHERE user_id=2")
            self.assertEqual(query("09_报警处置历史_zsy", 2, "D001"), [])
            self.assertEqual(query("08_未关闭报警查询_zsy", 2), [])
            self.assertEqual(query("07_分设备报警统计_zsy", 2, 0, 1797214000000), [])
