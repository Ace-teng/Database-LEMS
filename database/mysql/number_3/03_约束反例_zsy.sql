SET @rule=(SELECT r.rule_id FROM alarm_rules r JOIN monitoring_tasks t ON r.task_id=t.task_id
 JOIN metrics m ON m.metric_id=t.metric_id WHERE t.device_id='D001' AND m.metric_code='temperature');
-- 在初始化完成的隔离库逐条执行，预期每条均被拒绝。不要用忽略错误模式执行其他脚本。
INSERT INTO alarm_rules(task_id,upper_limit) SELECT task_id,32 FROM alarm_rules WHERE rule_id=@rule;
UPDATE alarm_events SET triggered_at=1797213660000 WHERE rule_id=@rule AND triggered_at=1797213780000;
UPDATE alarm_events SET rule_id=-1 WHERE rule_id=@rule AND triggered_at=1797213780000;
UPDATE alarm_events SET measured_value=threshold_at_event WHERE rule_id=@rule AND triggered_at=1797213780000;
UPDATE alarm_events SET recovered_at=triggered_at-1 WHERE rule_id=@rule AND triggered_at=1797213780000;
UPDATE alarm_events SET confirmed_by=1 WHERE rule_id=@rule AND triggered_at=1797213780000;
UPDATE alarm_events SET closed_by=1 WHERE rule_id=@rule AND triggered_at=1797213780000;
UPDATE alarm_events SET handling_note=' ' WHERE rule_id=@rule AND triggered_at=1797213660000;
UPDATE alarm_events SET recovered_at=NULL WHERE rule_id=@rule AND triggered_at=1797213660000;
