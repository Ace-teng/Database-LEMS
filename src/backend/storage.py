"""Relational storage and the paired temperature/humidity sample adapter."""
import base64
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import sqlite3
import urllib.request

from fastapi import HTTPException

DATA = Path(__file__).resolve().parents[2] / "database"
MYSQL = os.getenv("LEMS_DB", "sqlite") == "mysql"
SQLITE = os.getenv("LEMS_SQLITE", str(DATA / "lems.sqlite3"))
IOT = os.getenv("IOTDB_URL", "").rstrip("/")
DEVICE = r"^[A-Za-z][A-Za-z0-9_]{0,31}$"


class DB:
    def __init__(self, conn):
        self.conn = conn

    def run(self, sql, *args):
        cur = self.conn.cursor()
        cur.execute(sql.replace("?", "%s") if MYSQL else sql, args)
        return cur

    def all(self, sql, *args):
        return [dict(r) for r in self.run(sql, *args).fetchall()]

    def one(self, sql, *args):
        row = self.run(sql, *args).fetchone()
        return dict(row) if row else None


@contextmanager
def transaction(write=False):
    if MYSQL:
        import pymysql
        c = pymysql.connect(host=os.getenv("MYSQL_HOST", "127.0.0.1"),
                            port=int(os.getenv("MYSQL_PORT", "3306")),
                            user=os.environ["MYSQL_USER"], password=os.environ["MYSQL_PASSWORD"],
                            database=os.environ["MYSQL_DATABASE"], charset="utf8mb4",
                            cursorclass=pymysql.cursors.DictCursor, connect_timeout=5)
        # Each statement after locking a device must see the latest committed progress.
        c.cursor().execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
        c.begin()
    else:
        c = sqlite3.connect(SQLITE, timeout=10)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA foreign_keys=ON")
        c.execute("BEGIN IMMEDIATE" if write else "BEGIN")
    try:
        yield DB(c)
        c.commit()
    except Exception:
        c.rollback()
        raise
    finally:
        c.close()


def rest(endpoint, body):
    credentials = os.environ["IOTDB_USER"] + ":" + os.environ["IOTDB_PASSWORD"]
    req = urllib.request.Request(IOT + "/rest/v2/" + endpoint, json.dumps(body).encode(),
        headers={"Content-Type": "application/json",
                 "Authorization": "Basic " + base64.b64encode(credentials.encode()).decode()})
    try:
        with urllib.request.urlopen(req, timeout=8) as response:
            result = json.load(response)
        if result.get("code", 200) != 200:
            raise ValueError("IoTDB error")
        return result
    except (OSError, ValueError, TypeError) as exc:
        raise HTTPException(503, "IoTDB 暂不可用，请检查 REST 服务与数据库配置") from exc


def series(db, code, timestamp=None):
    """Fetch bounded history or look up one sample during retry."""
    if not re.fullmatch(DEVICE, code):
        raise HTTPException(422, "测点编号格式不符")
    if not IOT:
        sql = "SELECT device_id AS device,t,temp,hum FROM samples WHERE device_id=?"
        if timestamp is not None:
            return db.all(sql + " AND t=?", code, timestamp)
        return db.all(sql + " ORDER BY t DESC LIMIT 3000", code)[::-1]
    where = f" WHERE time={int(timestamp)}" if timestamp is not None else ""
    sql = f"SELECT temperature,humidity FROM root.campus.{code}{where} ORDER BY TIME DESC LIMIT 3000"
    result = rest("query", {"sql": sql, "row_limit": 3000})
    times = result.get("timestamps") or []
    values = result.get("values") or []
    if times and (len(values) != 2 or any(len(col) != len(times) for col in values)):
        raise HTTPException(503, "IoTDB 返回的测点列与预期不符")
    return [dict(device=code, t=int(t), temp=values[0][i], hum=values[1][i])
            for i, t in reversed(list(enumerate(times)))
            if values[0][i] is not None and values[1][i] is not None]


def write_points(db, points):
    if not points:
        return
    if not IOT:
        for p in points:
            db.run("INSERT INTO samples(device_id,t,temp,hum) VALUES(?,?,?,?)",
                   p["device"], p["t"], p["temp"], p["hum"])
        return
    n = len(points)
    rest("insertRecords", {
        "timestamps": [p["t"] for p in points],
        "devices": ["root.campus." + p["device"] for p in points],
        "measurements_list": [["temperature", "humidity"]] * n,
        "data_types_list": [["DOUBLE", "DOUBLE"]] * n,
        "values_list": [[p["temp"], p["hum"]] for p in points],
        "is_aligned": False,
    })


def add_device(db, device, lab, name, enabled, limit):
    db.run("INSERT INTO devices(device_id,lab_id,device_name,enabled) VALUES(?,?,?,?)",
           device, lab, name, int(enabled))
    for metric in db.all("SELECT * FROM metrics WHERE metric_code IN ('temperature','humidity')"):
        tid = db.run("INSERT INTO monitoring_tasks(device_id,metric_id) VALUES(?,?)",
                     device, metric["metric_id"]).lastrowid
        if metric["metric_code"] == "temperature":
            db.run("INSERT INTO alarm_rules(task_id,upper_limit) VALUES(?,?)", tid, limit)


def initialize(seed=False):
    """Create missing tables. A populated database is never reset on startup."""
    with transaction(True) as db:
        sql = (DATA / "mysql/01_schema.sql").read_text()
        if not MYSQL:
            sql = sql.replace(" AUTO_INCREMENT", " AUTOINCREMENT")
        for statement in sql.split(";"):
            if statement.strip():
                db.run(statement)
        if not IOT:
            db.run("""CREATE TABLE IF NOT EXISTS samples (
                device_id VARCHAR(32) NOT NULL, t BIGINT NOT NULL, temp DOUBLE NOT NULL,
                hum DOUBLE NOT NULL, PRIMARY KEY(device_id,t),
                FOREIGN KEY(device_id) REFERENCES devices(device_id))""")
        if not seed or db.one("SELECT user_id FROM users LIMIT 1"):
            return
        data = json.loads((DATA / "sample.json").read_text())
        db.run("INSERT INTO users VALUES(1,'管理员','admin'),(2,'教师','teacher')")
        db.run("INSERT INTO metrics VALUES(1,'temperature','温度','°C'),(2,'humidity','湿度','%')")
        labs = {}
        for i, lab in enumerate(data["labs"], 1):
            labs[lab["id"]] = i
            db.run("INSERT INTO labs VALUES(?,?,?,?)", i, lab["id"], lab["name"], lab["building"])
            db.run("INSERT INTO user_labs VALUES(1,?)", i)
        db.run("INSERT INTO user_labs VALUES(2,1)")
        for d in data["devices"]:
            add_device(db, d["id"], labs[d["lab"]], d["name"], d["enabled"], d["limit"])
            t = max((p["t"] for p in data["points"] if p["device"] == d["id"]), default=None)
            db.run("UPDATE monitoring_tasks SET last_ms=? WHERE device_id=?", t, d["id"])
        write_points(db, data["points"])
        for e in data["events"]:
            rule = db.one("""SELECT rule_id FROM alarm_rules JOIN monitoring_tasks USING(task_id)
                             WHERE device_id=?""", e["device"])["rule_id"]
            db.run("""INSERT INTO alarm_events(event_id,rule_id,triggered_at,measured_value,
                threshold_at_event,recovered_at,confirmed_by,confirmed_at,closed_by,closed_at,handling_note)
                VALUES(?,?,?,?,?,?,?,?,?,?,?)""", e["id"], rule, e["t"], e["value"], e["limit"],
                e["recovered"], 1 if e["confirmed"] else None, e["confirmed"],
                1 if e["closed"] else None, e["closed"], e["note"])
