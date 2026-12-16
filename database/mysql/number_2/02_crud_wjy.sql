-- Temporary example in the independent teaching schema. No historical samples.
START TRANSACTION;
INSERT INTO devices SELECT 'WJYTEST',lab_id,'临时测点',1 FROM labs WHERE lab_code='A101';
INSERT INTO metrics VALUES(901,'light','光照度','lx');
INSERT INTO monitoring_tasks(device_id,metric_id) VALUES('WJYTEST',901);
SELECT device_id,metric_code,interval_s FROM monitoring_tasks JOIN metrics USING(metric_id)
WHERE device_id='WJYTEST';
UPDATE devices SET device_name='窗边临时测点' WHERE device_id='WJYTEST';
UPDATE metrics SET metric_name='照度' WHERE metric_id=901;
UPDATE monitoring_tasks SET interval_s=120 WHERE device_id='WJYTEST' AND metric_id=901;
SELECT d.device_name,m.metric_name,t.interval_s FROM monitoring_tasks t
JOIN devices d USING(device_id) JOIN metrics m USING(metric_id) WHERE d.device_id='WJYTEST';
DELETE FROM monitoring_tasks WHERE device_id='WJYTEST' AND metric_id=901;
DELETE FROM metrics WHERE metric_id=901;
DELETE FROM devices WHERE device_id='WJYTEST';
SELECT COUNT(*) AS remaining FROM devices WHERE device_id='WJYTEST';
ROLLBACK;
