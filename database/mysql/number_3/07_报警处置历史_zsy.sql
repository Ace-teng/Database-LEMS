-- 参数顺序：用户编号、设备编号。
SELECT e.event_id, e.triggered_at, e.measured_value, e.threshold_at_event,
       a.username AS confirmed_by, b.username AS closed_by, e.handling_note,
       e.recovered_at, e.confirmed_at, e.closed_at
FROM alarm_events e
JOIN alarm_rules r ON r.rule_id=e.rule_id
JOIN monitoring_tasks t ON t.task_id=r.task_id
JOIN devices d ON d.device_id=t.device_id
JOIN user_labs ul ON ul.lab_id=d.lab_id AND ul.user_id=?
LEFT JOIN users a ON a.user_id=e.confirmed_by
LEFT JOIN users b ON b.user_id=e.closed_by
WHERE d.device_id=?
ORDER BY e.triggered_at, e.event_id;
