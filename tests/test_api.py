"""Regression tests with an isolated schema per case."""

from concurrent.futures import ThreadPoolExecutor

from tests.db_case_tzt import DatabaseCase

from src.backend import storage


class ApiTests(DatabaseCase):
    def state(self):
        return self.api.get("/api/state").json()

    def test_scope(self):
        self.assertEqual(
            self.api.get("/api/state", headers={"Authorization": "Bearer invalid"}).status_code, 401
        )
        data = self.api.get("/api/state", headers=self.teacher).json()
        self.assertEqual([l["id"] for l in data["labs"]], ["A101"])
        self.assertEqual({p["device"] for p in data["points"]}, {"D001", "D002", "D003"})
        self.assertEqual(self.api.post("/api/events/2/confirm", headers=self.teacher).status_code, 403)

    def test_confirm_once_and_close(self):
        url = "/api/events/2/"
        self.assertEqual(self.api.post(url + "close", json={"note": "checked"}).status_code, 409)
        with ThreadPoolExecutor(2) as pool:
            codes = list(pool.map(lambda _: self.api.post(url + "confirm").status_code, range(2)))
        self.assertEqual(sorted(codes), [200, 409])
        self.assertEqual(self.api.post(url + "close", json={"note": " "}).status_code, 422)
        self.assertEqual(self.api.post(url + "close", json={"note": "核查完毕"}).status_code, 200)
        storage.initialize(seed=True)
        self.assertEqual(self.state()["events"][-1]["note"], "核查完毕")

    def test_devices_and_snapshot(self):
        device = dict(id="D090", name="新测点", lab="A101", enabled=True, limit=30)
        self.assertEqual(self.api.post("/api/devices", json=device).status_code, 201)
        self.assertEqual(self.api.post("/api/devices", json=device).status_code, 409)
        self.assertEqual(self.api.delete("/api/devices/D090").status_code, 200)
        self.assertEqual(self.api.delete("/api/devices/D001").status_code, 409)
        existing = dict(device, id="D001", limit=28)
        self.assertEqual(self.api.patch("/api/devices/D001", json=existing).status_code, 200)
        self.assertEqual(self.state()["events"][1]["limit"], 30)

    def test_seven_samples(self):
        device = dict(id="Test01", name="S01", lab="A102", enabled=True, limit=30)
        self.api.post("/api/devices", json=device).raise_for_status()
        pts = [
            dict(device="Test01", t=1797213600000 + i * 60000, temp=v, hum=65)
            for i, v in enumerate([25.1, 31.2, 30, 31.4, 32.1, 29.5, 26])
        ]
        for i, p in enumerate(pts):
            self.api.post("/api/samples", json=p).raise_for_status()
            if i == 1:
                self.api.post("/api/events/3/confirm").raise_for_status()
                self.assertEqual(
                    self.api.post("/api/events/3/close", json={"note": "!"}).status_code, 409
                )
                self.assertEqual(
                    self.api.patch("/api/devices/Test01", json=dict(device, limit=31)).status_code, 409
                )
        for p in pts:
            self.assertTrue(self.api.post("/api/samples", json=p).json()["duplicate"])
        self.assertEqual(self.api.post("/api/samples", json=dict(pts[-1], temp=12)).status_code, 409)
        s = self.state()
        events = [e for e in s["events"] if e["device"] == "Test01"]
        self.assertEqual(len([p for p in s["points"] if p["device"] == "Test01"]), 7)
        self.assertEqual([e["recovered"] for e in events], [pts[2]["t"], pts[5]["t"]])
        self.assertEqual(sum(not e["confirmed"] for e in events), 1)
        self.assertTrue(all(not e["closed"] for e in events))

    def test_incomplete_metrics_roll_back(self):
        with storage.transaction(True) as db:
            db.run("UPDATE metrics SET metric_code='test_missing' WHERE metric_code='humidity'")
        device = dict(id="TestMissing", name="测试", lab="A101", limit=30)
        self.assertEqual(self.api.post("/api/devices", json=device).status_code, 409)
        with storage.transaction() as db:
            self.assertIsNone(db.one("SELECT 1 FROM devices WHERE device_id=?", device["id"]))

    def test_history_and_device_scope(self):
        device_list = self.api.get("/api/devices", headers=self.teacher).json()
        self.assertEqual([d["device_id"] for d in device_list], ["D001", "D002", "D003"])
        start = 1797213600000
        params = dict(device_id="D001", start_ms=start, end_ms=start + 7 * 60000)

        def history(**updates):
            return self.api.get("/api/monitoring/history", headers=self.teacher, params=params | updates)

        points = history().json()
        self.assertEqual([p["temp"] for p in points], [25.1, 31.2, 30, 31.4, 32.1, 29.5, 26])
        self.assertEqual(history(end_ms=start + 60000).json(), points[:1])
        self.assertEqual(history(end_ms=start).status_code, 422)
        self.assertEqual(history(device_id="D004").status_code, 404)

    def test_alarm_window(self):
        start = 1797213600000

        def counts(lo, hi):
            return self.api.get(
                "/api/statistics/alarms",
                headers=self.teacher,
                params=dict(start_ms=start + 60000 * lo, end_ms=start + 60000 * hi),
            ).json()

        self.assertEqual(
            [(d["device_id"], d["alarm_count"]) for d in counts(0, 7)],
            [("D001", 2), ("D002", 0), ("D003", 0)],
        )
        self.assertEqual(counts(1, 3)[0]["alarm_count"], 1)
        self.assertEqual(counts(4, 7)[0]["alarm_count"], 0)
