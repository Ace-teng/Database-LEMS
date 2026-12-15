-- Parameter: authenticated user ID. Open work spans all time windows.
SELECT e.event_id, d.device_id, e.triggered_at, e.measured_value,
       e.threshold_at_event, e.recovered_at, a.username AS confirmed_by
FROM alarm_events e
JOIN alarm_rules r ON r.rule_id=e.rule_id
JOIN monitoring_tasks t ON t.task_id=r.task_id
JOIN devices d ON d.device_id=t.device_id
JOIN user_labs ul ON ul.lab_id=d.lab_id AND ul.user_id=?
LEFT JOIN users a ON a.user_id=e.confirmed_by
WHERE e.closed_at IS NULL
ORDER BY e.triggered_at, e.event_id;
