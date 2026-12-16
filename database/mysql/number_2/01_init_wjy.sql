-- Independent teaching schema only. Run ../01_schema.sql and
-- ../number_1/01_init_data_tzt.sql first. Never mix with API auto-seeding.
SET NAMES utf8mb4;
START TRANSACTION;
SET @fresh = (SELECT COUNT(*) FROM devices)=0 AND (SELECT COUNT(*) FROM metrics)=0 AND (SELECT COUNT(*) FROM labs WHERE lab_code IN ('A101','A102','B201'))=3;
INSERT INTO metrics(metric_id,metric_code,metric_name,unit)
SELECT 1,'temperature','温度','°C' WHERE @fresh UNION ALL SELECT 2,'humidity','相对湿度','%' WHERE @fresh;
INSERT INTO devices(device_id,lab_id,device_name,enabled)
SELECT x.code,l.lab_id,x.title,1 FROM (
 SELECT 'D001' code,'A101' room,'前排测点' title UNION ALL
 SELECT 'D002','A101','中区测点' UNION ALL SELECT 'D003','A101','后排测点' UNION ALL
 SELECT 'D004','A102','前排测点' UNION ALL SELECT 'D005','A102','中区测点' UNION ALL
 SELECT 'D006','B201','后排测点'
) x JOIN labs l ON l.lab_code=x.room WHERE @fresh;
INSERT INTO monitoring_tasks(device_id,metric_id)
SELECT d.device_id,m.metric_id FROM devices d CROSS JOIN metrics m WHERE @fresh
ORDER BY d.device_id,m.metric_id;
COMMIT;
SELECT COUNT(DISTINCT device_id) devices,COUNT(DISTINCT metric_id) metrics,
 COUNT(*) tasks,COUNT(last_ms) processed FROM monitoring_tasks;
