"""Local recording aid. Only predefined queries, no arbitrary SQL or credentials in responses."""
import os
import re
from pathlib import Path
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from src.backend.storage import transaction, rest

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
tables = ('alarm_events', 'monitoring_tasks', 'alarm_rules', 'devices',
          'metrics', 'labs', 'users', 'user_labs')
port = os.getenv("VIEW_PORT", "8012")


@app.middleware("http")
async def local(request: Request, call_next):
    if request.headers.get('host') not in ('127.0.0.1:'+port, 'localhost:'+port):
        return JSONResponse({}, 403)
    response = await call_next(request)
    response.headers['Cache-Control'] = 'no-store'
    response.headers['X-Frame-Options'] = 'DENY'
    response.headers['Cross-Origin-Resource-Policy'] = 'same-origin'
    return response


@app.get('/')
def page():
    return HTMLResponse(Path('viewer.html').read_text())


@app.get('/data')
def read(request: Request, device: str = '', page: int = 0, start: int = 0, end: int = 0):
    if request.headers.get('X-Viewer') != 'lems':
        raise HTTPException(403)
    if not (0 <= page <= 10000 and 0 <= start < 10**15 and 0 <= end < 10**15) or (end and start >= end):
        raise HTTPException(422)
    if device and not re.fullmatch('[A-Za-z][A-Za-z0-9_]{0,31}', device):
        raise HTTPException(422)
    result = {}
    with transaction() as db:
        for table in tables:
            order = 'event_id DESC' if table == 'alarm_events' else '1, 2'
            where = ''
            if table == 'alarm_events' and device:
                where = (f" WHERE rule_id IN (SELECT rule_id FROM alarm_rules JOIN monitoring_tasks "
                         f"USING(task_id) WHERE device_id='{device}')")
            sql = f'SELECT * FROM {table}{where} ORDER BY {order} LIMIT 100'
            cur = db.run(sql)
            result[table] = dict(sql=sql, fields=[c[0] for c in cur.description], rows=cur.fetchall())
    path = 'root.campus.' + (device or '*')
    tail = f' FROM {path} WHERE time >= {start}' + (f' AND time < {end}' if end else '')
    sql = 'SELECT temperature, humidity' + tail + f' ORDER BY TIME DESC LIMIT 10 OFFSET {10*page} ALIGN BY DEVICE'
    data = rest('query', {'sql': sql})
    fields = ['Time', 'Device', 'temperature', 'humidity']
    rows = [dict(zip(fields, row)) for row in zip(data.get('timestamps') or [], *(data.get('values') or []))]
    result['iotdb'] = dict(sql=sql, fields=fields, rows=rows)
    if device:
        agg = 'SELECT count(temperature), min_value(temperature), max_value(temperature), avg(temperature)' + tail
        values = rest('query', {'sql': agg}).get('values') or []
        result['aggregate'] = dict(sql=agg, values=[v[0] for v in values if v])
    return result
