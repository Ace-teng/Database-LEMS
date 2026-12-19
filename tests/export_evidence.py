"""Export the fixed simulation day only, without users, session data or free text."""
import csv
import sys
from datetime import datetime, timedelta, timezone
from io import StringIO
from zipfile import ZipFile, ZIP_DEFLATED

from deploy.day import START, COUNTS, points
from src.backend.storage import transaction, series

def stamp(ms):
    return datetime.fromtimestamp(ms / 1000, timezone(timedelta(hours=8))).isoformat()

def export():
    readings, events, summary = [], [], []
    end = START + 86400000
    with transaction() as db:
        for i, expected in enumerate(COUNTS, 1):
            code = f'D{i:03}'
            rows = series(db, code, window=(START, end))
            assert rows == list(points(i)), code
            alarms = db.all("""SELECT triggered_at, recovered_at, measured_value, threshold_at_event
                FROM alarm_events JOIN alarm_rules USING(rule_id)
                JOIN monitoring_tasks USING(task_id)
                WHERE device_id=? AND triggered_at>=? AND triggered_at<? ORDER BY triggered_at""",
                code, START, end)
            intervals = []
            for r in rows:
                readings.append((code, r['t'], stamp(r['t']), r['temp'], r['hum']))
                if r['temp'] > 30:
                    if not intervals or intervals[-1][1]:
                        intervals.append([r['t'], None, r['temp'], 30])
                elif intervals and intervals[-1][1] is None:
                    intervals[-1][1] = r['t']
            assert len(alarms) == len(intervals) == expected
            for e, interval in zip(alarms, intervals):
                actual = [e[k] for k in ('triggered_at','recovered_at','measured_value','threshold_at_event')]
                assert interval == actual
                events.append((code, stamp(actual[0]), stamp(actual[1]), *actual))
            summary.append((code,len(rows),sum(r['temp']>30 for r in rows),len(alarms)))
    with ZipFile(sys.stdout.buffer,'w',ZIP_DEFLATED) as out:
        for name, header, values in [
            ('readings','device_id,time_ms,beijing_time,temperature,humidity',readings),
            ('events','device_id,trigger_time,recovery_time,triggered_at,recovered_at,measured_value,threshold_at_event',events),
            ('summary','device_id,paired_readings,over_limit_points,events',summary)]:
            buf=StringIO()
            writer=csv.writer(buf,lineterminator='\n')
            writer.writerow(header.split(','))
            writer.writerows(values)
            out.writestr(name+'.csv',buf.getvalue())

if __name__ == '__main__':
    export()
