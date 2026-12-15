-- Parameters: authenticated user ID, inclusive start ms, exclusive end ms.
SELECT d.device_id, COUNT(e.event_id) AS new_events
FROM devices d
JOIN user_labs ul ON ul.lab_id=d.lab_id AND ul.user_id=?
LEFT JOIN monitoring_tasks t ON t.device_id=d.device_id
LEFT JOIN alarm_rules r ON r.task_id=t.task_id
LEFT JOIN alarm_events e ON e.rule_id=r.rule_id
 AND e.triggered_at>=? AND e.triggered_at<?
GROUP BY d.device_id
ORDER BY d.device_id;
