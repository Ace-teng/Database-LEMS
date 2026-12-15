import secrets
from concurrent.futures import ThreadPoolExecutor

from tests.db_case_tzt import DatabaseCase

from src.backend import bootstrap, storage


class AccountTests(DatabaseCase):
    def setUp(self):
        super().setUp()
        self.pw = secrets.token_urlsafe(25)
        bootstrap.provision("管理员", self.pw)
        self.owner = self.login("管理员")

    def login(self, name, pw=None):
        r = self.api.post("/api/auth/login", json=dict(username=name, password=pw or self.pw))
        self.assertEqual(r.status_code, 200, r.text[:30])
        return {"Authorization": "Bearer " + r.json()["token"]}

    def call(self, method, path, expected=200, auth=None, **body):
        r = self.api.request(method, "/api" + path, headers=auth or self.owner, json=body or None)
        self.assertEqual(r.status_code, expected, (method, path, r.text[:100]))
        return r.json()

    def account(self, name="张老师", role="teacher"):
        return self.call("POST", "/users", 201, username=name, password=self.pw, role=role)["id"]

    def test_login_expiry_and_logout(self):
        self.call("GET", "/state", 401, self.admin)
        self.call("POST", "/auth/login", 401, username="管理员", password="wrong")
        self.assertTrue(self.call("GET", "/auth/me")["canManage"])
        other = self.login("管理员")
        self.call("POST", "/auth/logout")
        self.call("GET", "/state", 401)
        with storage.transaction(True) as db:
            db.run("UPDATE auth_sessions SET expires_ms=0")
        self.call("GET", "/state", 401, other)
        with self.assertRaises(ValueError):
            bootstrap.provision("管理员", self.pw)

    def test_account_change_and_disable(self):
        i = self.account()
        self.call("POST", "/users", 409, username="张老师", password=self.pw, role="teacher")
        actor = self.login("张老师")
        self.call("GET", "/users", 403, actor)
        self.call("PATCH", f"/users/{i}", username="张教员", role="admin")
        self.call("GET", "/state", 401, actor)
        actor = self.login("张教员")
        self.assertEqual(self.call("GET", "/state", 200, actor)["role"], "管理员")
        self.call("PUT", f"/users/{i}/labs/2", 403, actor)
        self.call("PATCH", f"/users/{i}", active=False)
        self.call("GET", "/state", 401, actor)
        self.call("POST", "/auth/login", 401, username="张教员", password=self.pw)
        self.call("PATCH", "/users/1", 409, active=False)
        self.call("DELETE", f"/users/{i}")
        self.call("DELETE", f"/users/{i}", 404)

    def test_password_rotation_and_validation(self):
        self.call("PATCH", "/users/2", password=self.pw)
        t = self.login("教师")
        newpw = secrets.token_urlsafe(20)
        self.call("POST", "/auth/password", 403, t, current="wrong", replacement=newpw)
        self.call("POST", "/auth/password", 200, t, current=self.pw, replacement=newpw)
        self.call("GET", "/state", 401, t)
        self.call("POST", "/auth/login", 401, username="教师", password=self.pw)
        self.login("教师", newpw)
        result = self.call("POST", "/users", 422, username=" ", password="short")
        self.assertNotIn("short", str(result))
        self.assertNotIn("password_hash", str(self.call("GET", "/users")))

    def test_grant_revoke_and_room_crud(self):
        uid = self.account()
        teacher = self.login("张老师")
        lid = self.call("POST", "/labs", 201, code="C305", name="信号实验室", building="C栋")["id"]
        self.call("POST", "/labs", 409, code="C305", name="重复", building="C栋")
        self.call("PATCH", f"/labs/{lid}", name="通信实验室", building="C栋三层")
        report = self.call("GET", "/directory/report")
        self.assertEqual(report["rooms"][-1]["people"], 0)
        self.assertIn(uid, [u["id"] for u in report["unassigned"]])
        path = f"/users/{uid}/labs/{lid}"
        self.call("PUT", path)
        self.call("PUT", path)
        self.assertEqual(self.call("GET", "/grants").count(dict(user_id=uid, lab_id=lid)), 1)
        self.assertEqual(self.call("GET", "/labs", 200, teacher)[0]["name"], "通信实验室")
        self.call("DELETE", f"/labs/{lid}", 409)
        self.call("DELETE", f"/users/{uid}", 409)
        self.call("DELETE", path)
        self.assertEqual(self.call("GET", "/state", 200, teacher)["labs"], [])
        self.call("DELETE", f"/labs/{lid}")
        self.call("DELETE", "/labs/1", 409)
        self.call("PUT", f"/users/{uid}/labs/9999", 404)

    def test_cross_room_write_denied(self):
        i = self.account("第二管理员", "admin")
        actor = self.login("第二管理员")
        self.call("PUT", f"/users/{i}/labs/2")
        self.call("POST", "/devices", 403, actor, id="D099", name="测试", lab="A101", limit=30)
        self.call("POST", "/samples", 404, actor, device="D001", t=1797214020000, temp=32, hum=65)
        self.call("POST", "/events/2/confirm", 404, actor)
        self.call("DELETE", f"/users/{i}/labs/2")
        state = self.call("GET", "/state", 200, actor)
        for k in ("labs", "devices", "events", "points"):
            self.assertEqual(state[k], [])
        self.assertIsNone(self.call("GET", "/state")["events"][1]["confirmed"])

    def test_two_operators_one_confirmation(self):
        i = self.account("第二管理员", "admin")
        actor = self.login("第二管理员")
        self.call("PUT", f"/users/{i}/labs/1")
        with ThreadPoolExecutor(2) as pool:
            codes = list(
                pool.map(
                    lambda h: self.api.post("/api/events/2/confirm", headers=h).status_code,
                    [self.owner, actor],
                )
            )
        self.assertEqual(sorted(codes), [200, 409])
        auth = [self.owner, actor][codes.index(409)]
        self.call("POST", "/events/2/close", 200, auth, note="已核查")
        event = self.call("GET", "/state")["events"][-1]
        self.assertEqual({event["confirmedBy"], event["closedBy"]}, {"管理员", "第二管理员"})
        self.call("DELETE", f"/users/{i}/labs/1")
        self.call("DELETE", f"/users/{i}", 409)
