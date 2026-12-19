"""Load a seven-minute example once, exclusively through authenticated API calls."""
import json
import os
from urllib.request import Request, urlopen

from database.iotdb.sensor_simulator_wjy import samples

def call(path, body=None, token=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    data = json.dumps(body).encode() if body is not None else None
    request = Request("http://127.0.0.1:8000/api/" + path, data, headers)
    with urlopen(request, timeout=30) as response:
        return json.load(response)


def replay(token):
    state = call("state", token=token)
    device = next(d for d in state["devices"] if d["id"] == "D001")
    if device["last_ms"] is not None or any(e["device"] == "D001" for e in state["events"]):
        raise SystemExit("D001 已有数据，跳过演示导入。")
    if device["limit"] != 30 or not device["enabled"] or not device["rule_on"]:
        raise SystemExit("D001 与默认的演示配置不一致。")
    for i, point in enumerate(samples(), 1):
        call("samples", point, token)
        if i == 2:
            events = call("state", token=token)["events"]
            event = next(e for e in events if e["device"] == "D001" and e["t"] == point["t"])
            path = "events/" + str(event["id"])
            call(path + "/confirm", {}, token)
        if i == 3:
            call(path + "/close", {"note": "课程演示自动生成：温度已恢复至上限。"}, token)
    result = call("state", token=token)
    points = [p for p in result["points"] if p["device"] == "D001"]
    events = [e for e in result["events"] if e["device"] == "D001"]
    if points != samples() or len(events) != 2 or sum(not e["confirmed"] for e in events) != 1:
        raise SystemExit("演示数据核验失败，请检查数据库。")
    print("D001 已验证 7 组采样、2 次报警、1 次待确认。")


if __name__ == "__main__":
    token = call("auth/login", {"username": "管理员", "password": os.environ["LEMS_OWNER_PASSWORD"]})["token"]
    try:
        replay(token)
    finally:
        call("auth/logout", {}, token)
