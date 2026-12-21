-- 仅在一次性实验库中执行一次。先运行 01b。本脚本新增一万条事件，建索引会隐式提交。
SET @rule=(SELECT r.rule_id FROM alarm_rules r JOIN monitoring_tasks t ON r.task_id=t.task_id
 JOIN metrics m ON m.metric_id=t.metric_id WHERE t.device_id='D001' AND m.metric_code='temperature');
INSERT INTO alarm_events(rule_id,triggered_at,measured_value,threshold_at_event,
 recovered_at,confirmed_by,confirmed_at,closed_by,closed_at,handling_note)
WITH RECURSIVE digit(n) AS (SELECT 0 UNION ALL SELECT n+1 FROM digit WHERE n<9),
ticks AS (SELECT 1700000000000+60000*(a.n+10*b.n+100*c.n+1000*d.n) AS t
 FROM digit a CROSS JOIN digit b CROSS JOIN digit c CROSS JOIN digit d)
SELECT @rule,t,31,30,t+1000,1,t+2000,1,t+3000,'历史测试' FROM ticks;
ANALYZE TABLE alarm_events;
SELECT COUNT(*),SUM(closed_at IS NULL) FROM alarm_events WHERE rule_id=@rule;
EXPLAIN ANALYZE SELECT event_id,triggered_at FROM alarm_events
 WHERE rule_id=@rule AND closed_at IS NULL ORDER BY triggered_at;
CREATE INDEX idx_rule_closed_time ON alarm_events(rule_id,closed_at,triggered_at);
ANALYZE TABLE alarm_events;
EXPLAIN ANALYZE SELECT event_id,triggered_at FROM alarm_events
 WHERE rule_id=@rule AND closed_at IS NULL ORDER BY triggered_at;
