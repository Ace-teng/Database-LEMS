"""LEMS v0.1. Run with uvicorn src.backend.main:app from repository root."""

import os
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from .accounts import admin, now, principal, require, user
from .accounts import router as accounts_router
from .storage import (
    DEVICE,
    IOT,
    MYSQL,
    add_device,
    initialize,
    series,
    transaction,
    write_points,
)


@asynccontextmanager
async def lifespan(app):
    if os.getenv("LEMS_ADMIN_TOKEN") and os.getenv("LEMS_ADMIN_TOKEN") == os.getenv("LEMS_TEACHER_TOKEN"):
        raise RuntimeError("Use distinct administrator and teacher tokens")
    initialize(os.getenv("LEMS_SEED", "0" if MYSQL or IOT else "1") == "1")
    yield


app = FastAPI(title="LEMS", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv(
        "LEMS_ORIGINS", "https://ace-teng.github.io,http://127.0.0.1:5173,http://localhost:5173"
    ).split(","),
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)


app.include_router(accounts_router)


@app.exception_handler(RequestValidationError)
async def invalid_input(request, exc):
    # Do not echo unvalidated passwords or auth headers in error payloads.
    fields = [str(err["loc"][-1]) for err in exc.errors() if err["loc"]]
    return JSONResponse(status_code=422, content={"detail": "参数格式不符合要求", "fields": fields})


class Device(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, allow_inf_nan=False)
    id: str = Field(pattern=DEVICE)
    name: str = Field(min_length=1, max_length=32)
    lab: str = Field(min_length=1, max_length=20)
    enabled: bool = True
    limit: float = Field(ge=-50, le=120)


class Sample(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    device: str = Field(pattern=DEVICE)
    t: int = Field(gt=0, lt=4102444800000)
    temp: float = Field(ge=-50, le=120)
    hum: float = Field(ge=0, le=100)


class Close(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    note: str = Field(min_length=1, max_length=500)


DEVICES = """
 SELECT d.device_id AS id,d.device_name AS name,d.enabled,l.lab_code AS lab,
        r.upper_limit AS limit_value,r.rule_id,t.last_ms,r.enabled AS rule_on
 FROM devices d JOIN labs l ON l.lab_id=d.lab_id
 JOIN user_labs ul ON ul.lab_id=l.lab_id
 JOIN monitoring_tasks t ON d.device_id=t.device_id
 JOIN metrics m ON t.metric_id=m.metric_id
 JOIN alarm_rules r ON r.task_id=t.task_id
 WHERE ul.user_id=? AND m.metric_code='temperature'"""


def lock_device(db, uid, code):
    d = db.one(DEVICES + " AND d.device_id=?" + (" FOR UPDATE" if MYSQL else ""), uid, code)
    require(d and d["id"] == code, "设备不可访问", 404)
    return d


def outstanding(db, rule):
    return db.one("SELECT event_id FROM alarm_events WHERE rule_id=? AND recovered_at IS NULL", rule)


@app.get("/api/state")
def state(p=Depends(principal)):
    uid = p["user_id"]
    with transaction() as db:
        labs = db.all(
            """SELECT lab_code AS id,lab_name AS name,building FROM labs
                       JOIN user_labs USING(lab_id) WHERE user_id=? ORDER BY lab_code""",
            uid,
        )
        devices = db.all(DEVICES + " ORDER BY d.device_id", uid)
        points = []
        curve_error = False
        for d in devices:
            d["enabled"] = bool(d["enabled"])
            d["limit"] = d.pop("limit_value")
            if d["last_ms"] is not None and not curve_error:
                try:
                    points.extend(series(db, d["id"]))
                except HTTPException as exc:
                    if exc.status_code != 503:
                        raise
                    curve_error = True
                    points.clear()
        events = db.all(
            """
          SELECT e.event_id AS id,t.device_id AS device,e.triggered_at AS t,
                 e.measured_value AS val,e.threshold_at_event AS threshold,
                 e.recovered_at AS recovered,e.confirmed_at AS confirmed,e.closed_at AS closed,
                 e.handling_note AS note,a.username AS confirmedBy,b.username AS closedBy
          FROM alarm_events e JOIN alarm_rules r ON r.rule_id=e.rule_id
          JOIN monitoring_tasks t ON t.task_id=r.task_id JOIN devices d ON t.device_id=d.device_id
          JOIN user_labs ul ON ul.lab_id=d.lab_id
          LEFT JOIN users a ON a.user_id=e.confirmed_by LEFT JOIN users b ON b.user_id=e.closed_by
          WHERE ul.user_id=? ORDER BY e.event_id""",
            uid,
        )
        for e in events:
            e["value"] = e.pop("val")
            e["limit"] = e.pop("threshold")
        return dict(
            labs=labs,
            devices=devices,
            points=points,
            events=events,
            curveError=curve_error,
            storageMode=("MySQL" if MYSQL else "SQLite") + (" + IoTDB" if IOT else ""),
            role="管理员" if p["user_role"] == "admin" else "教师",
        )


@app.post("/api/devices", status_code=201)
def create_device(body: Device, uid=Depends(admin)):
    with transaction(True) as db:
        lab = db.one(
            """SELECT lab_id FROM labs JOIN user_labs USING(lab_id)
                        WHERE user_id=? AND lab_code=?""",
            uid,
            body.lab,
        )
        require(lab, "无实验室权限", 403)
        require(not db.one("SELECT 1 FROM devices WHERE device_id=?", body.id), "设备编号已存在")
        add_device(db, body.id, lab["lab_id"], body.name, body.enabled, body.limit)
        return {"id": body.id}


@app.patch("/api/devices/{code}")
def edit_device(code: str, body: Device, uid=Depends(admin)):
    with transaction(True) as db:
        d = lock_device(db, uid, code)
        require(body.id == code and body.lab == d["lab"], "不允许改绑已有设备")
        if not body.enabled or d["limit_value"] != body.limit:
            require(not outstanding(db, d["rule_id"]), "超限未恢复，暂不能停用或修改上限")
        db.run(
            "UPDATE devices SET device_name=?,enabled=? WHERE device_id=?",
            body.name,
            int(body.enabled),
            code,
        )
        db.run("UPDATE alarm_rules SET upper_limit=? WHERE rule_id=?", body.limit, d["rule_id"])
        return {"id": code}


@app.delete("/api/devices/{code}")
def delete_device(code: str, uid=Depends(admin)):
    with transaction(True) as db:
        d = lock_device(db, uid, code)
        require(
            d["last_ms"] is None
            and not db.one("SELECT 1 FROM alarm_events WHERE rule_id=?", d["rule_id"]),
            "有历史的设备只能停用",
        )
        db.run("DELETE FROM alarm_rules WHERE rule_id=?", d["rule_id"])
        db.run("DELETE FROM monitoring_tasks WHERE device_id=?", code)
        db.run("DELETE FROM devices WHERE device_id=?", code)
        return {"id": code}


@app.post("/api/samples")
def ingest(body: Sample, uid=Depends(admin)):
    """One ordered paired sample per device. Retry with exactly the same timestamp and values."""
    require(body.t <= now() + 60000, "采样时间不能晚于服务器时间一分钟以上", 422)
    with transaction(True) as db:
        d = lock_device(db, uid, body.device)
        prior = series(db, body.device, body.t) if d["last_ms"] or IOT else []
        if prior:
            require(prior[0] == body.model_dump(), "同一时刻已有不同采样")
            if d["last_ms"] and d["last_ms"] >= body.t:
                return {"duplicate": True}
        require(d["enabled"], "设备已停用")
        require(not d["last_ms"] or d["last_ms"] < body.t, "暂不支持乱序补传")
        if not prior:
            write_points(db, [body.model_dump()])
        active = outstanding(db, d["rule_id"])
        if d["rule_on"] and body.temp > d["limit_value"] and not active:
            db.run(
                """INSERT INTO alarm_events(rule_id,triggered_at,measured_value,threshold_at_event)
                      VALUES(?,?,?,?)""",
                d["rule_id"],
                body.t,
                body.temp,
                d["limit_value"],
            )
        elif active and body.temp <= d["limit_value"]:
            db.run("UPDATE alarm_events SET recovered_at=? WHERE event_id=?", body.t, active["event_id"])
        db.run("UPDATE monitoring_tasks SET last_ms=? WHERE device_id=?", body.t, body.device)
        return {"duplicate": False}


def event_access(db, eid, uid):
    row = db.one(
        """SELECT e.* FROM alarm_events e JOIN alarm_rules r USING(rule_id)
                  JOIN monitoring_tasks t USING(task_id) JOIN devices d USING(device_id)
                  JOIN user_labs ul USING(lab_id) WHERE e.event_id=? AND ul.user_id=?"""
        + (" FOR UPDATE" if MYSQL else ""),
        eid,
        uid,
    )
    require(row, "找不到该事件", 404)
    return row


@app.post("/api/events/{eid}/confirm")
def confirm(eid: int, uid=Depends(admin)):
    with transaction(True) as db:
        event = event_access(db, eid, uid)
        changed = db.run(
            """UPDATE alarm_events SET confirmed_at=?,confirmed_by=?
                         WHERE event_id=? AND confirmed_at IS NULL""",
            max(now(), event["triggered_at"]),
            uid,
            eid,
        )
        require(changed.rowcount == 1, "此事件已有人接手，请刷新")
        return {"id": eid}


@app.post("/api/events/{eid}/close")
def close(eid: int, body: Close, uid=Depends(admin)):
    with transaction(True) as db:
        event = event_access(db, eid, uid)
        require(event["confirmed_at"] and event["recovered_at"], "事件尚未确认或尚未恢复")
        changed = db.run(
            """UPDATE alarm_events SET closed_at=?,closed_by=?,handling_note=?
                            WHERE event_id=? AND closed_at IS NULL AND recovered_at IS NOT NULL
                            AND confirmed_at IS NOT NULL""",
            max(now(), event["recovered_at"], event["confirmed_at"]),
            uid,
            body.note,
            eid,
        )
        require(changed.rowcount == 1, "此事件已关闭，请刷新")
        return {"id": eid}


@app.get("/api/devices")
def list_devices(uid=Depends(user)):
    with transaction() as db:
        return db.all(
            """
            SELECT d.device_id,d.device_name,d.enabled,l.lab_id,l.lab_code
            FROM devices d JOIN labs l ON l.lab_id=d.lab_id
            JOIN user_labs ul ON ul.lab_id=l.lab_id
            WHERE ul.user_id=? ORDER BY l.lab_code,d.device_id""",
            uid,
        )


def time_window(start_ms: int, end_ms: int):
    require(
        0 <= start_ms < end_ms <= 4102444800000,
        "时间范围应满足 0 ≤ start_ms < end_ms ≤ 4102444800000",
        422,
    )
    return start_ms, end_ms


@app.get("/api/monitoring/history")
def history(device_id: str, window=Depends(time_window), uid=Depends(user)):
    with transaction() as db:
        device = db.one(
            """SELECT d.device_id FROM devices d JOIN user_labs ul ON d.lab_id=ul.lab_id
                            WHERE d.device_id=? AND ul.user_id=?""",
            device_id,
            uid,
        )
        require(device and device["device_id"] == device_id, "设备不可访问", 404)
        points = series(db, device_id, window=window)
        require(len(points) <= 3000, "区间超过 3000 组，请缩短时间范围", 422)
        return points


@app.get("/api/statistics/alarms")
def alarm_counts(window=Depends(time_window), uid=Depends(user)):
    # Keep devices without alarms. Count each event only at its trigger time.
    with transaction() as db:
        return db.all(
            """
            SELECT l.lab_code,d.device_id,COUNT(e.event_id) AS alarm_count
            FROM devices d JOIN labs l ON d.lab_id=l.lab_id
            JOIN user_labs ul ON l.lab_id=ul.lab_id
            LEFT JOIN monitoring_tasks t ON t.device_id=d.device_id
            LEFT JOIN alarm_rules r ON r.task_id=t.task_id
            LEFT JOIN alarm_events e ON e.rule_id=r.rule_id
                 AND e.triggered_at>=? AND e.triggered_at<?
            WHERE ul.user_id=?
            GROUP BY l.lab_code,d.device_id
            ORDER BY alarm_count DESC,d.device_id""",
            *window,
            uid,
        )
