-- 仅限独立实验库。只删除无事件的测试规则，处置演示结束后回滚。
START TRANSACTION;
SET @rule=(SELECT r.rule_id FROM alarm_rules r JOIN monitoring_tasks t ON r.task_id=t.task_id
 JOIN metrics m ON m.metric_id=t.metric_id WHERE t.device_id='D001' AND m.metric_code='temperature');
-- 临时创建测试设备与温度任务，整笔回滚，不修改 2 号的正式设备。
INSERT INTO devices VALUES ('ZSYTEST',1,'临时测试',1);
INSERT INTO monitoring_tasks(device_id,metric_id)
 SELECT 'ZSYTEST',metric_id FROM metrics WHERE metric_code='temperature';
SET @task=(SELECT task_id FROM monitoring_tasks WHERE device_id='ZSYTEST');
INSERT INTO alarm_rules(task_id,upper_limit) VALUES(@task,30);
SET @rid=LAST_INSERT_ID();
UPDATE alarm_rules SET upper_limit=32 WHERE rule_id=@rid;
SELECT task_id,upper_limit FROM alarm_rules WHERE rule_id=@rid;
DELETE FROM alarm_rules WHERE rule_id=@rid AND NOT EXISTS
 (SELECT 1 FROM alarm_events WHERE rule_id=@rid);
SELECT ROW_COUNT() AS removed;
UPDATE alarm_events SET confirmed_by=1,confirmed_at=1797214020000
 WHERE rule_id=@rule AND triggered_at=1797213780000 AND confirmed_at IS NULL;
UPDATE alarm_events SET closed_by=1,closed_at=1797214200000,handling_note='现场复核完成'
 WHERE rule_id=@rule AND triggered_at=1797213780000 AND confirmed_at IS NOT NULL AND recovered_at IS NOT NULL AND closed_at IS NULL;
SELECT event_id,confirmed_by,closed_by,handling_note FROM alarm_events WHERE rule_id=@rule AND triggered_at=1797213780000;
ROLLBACK;
