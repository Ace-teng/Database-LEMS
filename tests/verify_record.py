"""Verify the fixed day. Pipe to python - inside the recording backend."""
import os
from deploy.day import START, COUNTS, points
from deploy.replay import call
from src.backend.storage import rest, transaction


def verify():
    token = call('auth/login',dict(username='管理员',password=os.environ['LEMS_OWNER_PASSWORD']))['token']
    try:
        end = START+86400000
        q = f'start_ms={START}&end_ms={end}'
        rank = call('statistics/alarms?'+q,token=token)
        for i,expected in enumerate(COUNTS,1):
            code = f'D{i:03}'
            history = call('monitoring/history?device_id='+code+'&'+q,token=token)
            assert history == list(points(i)), code
            sql = f'SELECT count(temperature),count(humidity) FROM root.campus.{code} WHERE time>={START} AND time<{end}'
            counts = rest('query', {'sql':sql})['values']
            assert counts==[[1440],[1440]], counts
            with transaction() as db:
                events=db.all("""SELECT triggered_at,recovered_at FROM alarm_events
                    JOIN alarm_rules USING(rule_id) JOIN monitoring_tasks USING(task_id)
                    WHERE device_id=? AND triggered_at>=? AND triggered_at<? ORDER BY triggered_at""",code,START,end)
            assert len(events)==expected==next(r['alarm_count'] for r in rank if r['device_id']==code)
            assert all(e['recovered_at']-e['triggered_at']==240000 for e in events)
            print(code, '1440 paired samples,', expected, 'events')
    finally:
        call('auth/logout',{},token)


if __name__=='__main__':
    verify()
