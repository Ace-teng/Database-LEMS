-- 仅用于全新独立实验库。依次执行统一建表、1 号初始化、本文件。
START TRANSACTION;
INSERT INTO devices VALUES ('D001',1,'温湿度一号',1),('D002',1,'对照设备',1),('D003',1,'备用设备',1);
INSERT INTO metrics VALUES (1,'temperature','温度','℃'),(2,'humidity','湿度','%');
INSERT INTO monitoring_tasks(task_id,device_id,metric_id) VALUES
 (1,'D001',1),(2,'D001',2),(3,'D002',1);
INSERT INTO alarm_rules(rule_id,task_id,upper_limit) VALUES (1,1,30);
INSERT INTO alarm_events(event_id,rule_id,triggered_at,measured_value,threshold_at_event,
 recovered_at,confirmed_by,confirmed_at,closed_by,closed_at,handling_note) VALUES
 (1,1,1797213660000,31.2,30,1797213720000,1,1797213660000,1,1797213720000,'现场已复核'),
 (2,1,1797213780000,31.4,30,1797213900000,NULL,NULL,NULL,NULL,'');
COMMIT;
