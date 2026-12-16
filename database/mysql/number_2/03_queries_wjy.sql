-- Q1: authorized teacher's active channels. In API use authenticated user ID.
SET @uid=2;
SELECT l.lab_code,d.device_id,m.metric_code,m.unit,t.interval_s
FROM user_labs ul JOIN labs l USING(lab_id) JOIN devices d USING(lab_id)
JOIN monitoring_tasks t USING(device_id) JOIN metrics m USING(metric_id)
WHERE ul.user_id=@uid AND d.enabled=1 AND t.enabled=1
ORDER BY d.device_id,m.metric_code;

-- Q2: audit all rooms as the lab inventory manager. Preserve empty rooms.
SELECT l.lab_code,COUNT(DISTINCT d.device_id) AS enabled_devices,
 COUNT(t.task_id) AS enabled_tasks,
 SUM(CASE WHEN t.task_id IS NOT NULL THEN 86400.0/t.interval_s ELSE 0 END) AS values_per_day
FROM labs l LEFT JOIN devices d ON d.lab_id=l.lab_id AND d.enabled=1
LEFT JOIN monitoring_tasks t ON t.device_id=d.device_id AND t.enabled=1
GROUP BY l.lab_id,l.lab_code ORDER BY l.lab_code;

-- Q3: simulate a disabled humidity channel and an unconfigured device.
START TRANSACTION;
UPDATE monitoring_tasks SET enabled=0 WHERE device_id='D001' AND metric_id=2;
INSERT INTO devices SELECT 'WJYTEST',lab_id,'待配置测点',1 FROM labs WHERE lab_code='A101';
SELECT d.device_id,m.metric_code AS missing_metric
FROM devices d CROSS JOIN metrics m
WHERE d.enabled=1 AND m.metric_code IN ('temperature','humidity')
AND NOT EXISTS (SELECT 1 FROM monitoring_tasks t
 WHERE t.device_id=d.device_id AND t.metric_id=m.metric_id AND t.enabled=1)
ORDER BY d.device_id,m.metric_code;
ROLLBACK;
