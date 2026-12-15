-- 在初始化完成的隔离库逐条执行，预期每条均被拒绝。不要用忽略错误模式执行其他脚本。
INSERT INTO alarm_rules(task_id,upper_limit) VALUES(1,32);
UPDATE alarm_events SET triggered_at=1797213660000 WHERE event_id=2;
UPDATE alarm_events SET rule_id=999 WHERE event_id=2;
UPDATE alarm_events SET measured_value=threshold_at_event WHERE event_id=2;
UPDATE alarm_events SET recovered_at=triggered_at-1 WHERE event_id=2;
UPDATE alarm_events SET confirmed_by=1 WHERE event_id=2;
UPDATE alarm_events SET closed_by=1 WHERE event_id=2;
UPDATE alarm_events SET handling_note=' ' WHERE event_id=1;
UPDATE alarm_events SET recovered_at=NULL WHERE event_id=1;
