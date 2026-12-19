"""Deterministic one-day course dataset. Only runs against a fresh recording project."""
from concurrent.futures import ThreadPoolExecutor
from math import sin, pi
from datetime import datetime
import os
from deploy.replay import call

START = int(datetime.fromisoformat("2026-12-15T00:00:00+08:00").timestamp()*1000)
COUNTS = [0, 6, 4, 8, 2, 5]


def points(i):
    for m in range(1440):
        phase = 2*pi*m/1440
        temp = 24 + i*.35 - 1.7*sin(phase+1) + .5*sin(phase*41+i)
        hum = 60 + i + 4*sin(phase+1) + 1.2*sin(phase*53+i)
        if any(0 <= m-(90+j*170+i*4) < 4 for j in range(COUNTS[i-1])):
            temp = 31 + (m%4)*.5
        yield dict(device=f"D{i:03}", t=START+m*60000, temp=round(temp,1), hum=round(hum,1))


def run(token):
    state = call('state', token=token)
    devices = {d['id']: d for d in state['devices']}
    if state['storageMode'] != 'MySQL + IoTDB':
        raise SystemExit('Requires MySQL and IoTDB')
    if state['curveError']:
        raise SystemExit('IoTDB unavailable')
    def prepare(i):
        seq = list(points(i))
        code = seq[0]['device']
        d = devices[code]
        old = [p for p in state['points'] if p['device']==code]
        if (not d['enabled'] or not d['rule_on'] or d['limit']!=30 or
            old != seq[:len(old)] or d['last_ms'] != (old[-1]['t'] if old else None)):
            raise ValueError(code+' is not a fresh or matching dataset')
        return seq[len(old):]
    pending = {i:prepare(i) for i in range(1,7)}
    def load(i):
        code=f'D{i:03}'
        for p in pending[i]:
            call('samples', p, token)
        print(code, 'ready', flush=True)
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(load, range(1,7)))
    state = call('state', token=token)
    for i,n in enumerate(COUNTS,1):
        code=f'D{i:03}'
        assert [p for p in state['points'] if p['device']==code]==list(points(i))
        events=[e for e in state['events'] if e['device']==code]
        assert len(events)==n and all(e['recovered'] for e in events)
        for e in events[:-1]:
            path='events/'+str(e['id'])
            if not e['confirmed']:
                call(path+'/confirm', {}, token)
            if not e['closed']:
                call(path+'/close', {'note':'模拟演练：复核后续采样，温度已恢复。'}, token)
    print('Verified 8640 paired readings and 25 events')


if __name__=='__main__':
    token=call('auth/login',{'username':'管理员','password':os.environ['LEMS_OWNER_PASSWORD']})['token']
    try:
        run(token)
    finally:
        call('auth/logout',{},token)
