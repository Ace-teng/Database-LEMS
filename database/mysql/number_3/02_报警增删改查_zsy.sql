-- 仅限独立实验库。只删除无事件的测试规则，处置演示结束后回滚。
START TRANSACTION;
INSERT INTO alarm_rules(task_id,upper_limit) VALUES(3,30);
SET @rid=LAST_INSERT_ID();
UPDATE alarm_rules SET upper_limit=32 WHERE rule_id=@rid;
SELECT task_id,upper_limit FROM alarm_rules WHERE rule_id=@rid;
DELETE FROM alarm_rules WHERE rule_id=@rid AND NOT EXISTS
 (SELECT 1 FROM alarm_events WHERE rule_id=@rid);
SELECT ROW_COUNT() AS removed;
UPDATE alarm_events SET confirmed_by=1,confirmed_at=1797214020000
 WHERE event_id=2 AND confirmed_at IS NULL;
UPDATE alarm_events SET closed_by=1,closed_at=1797214200000,handling_note='现场复核完成'
 WHERE event_id=2 AND confirmed_at IS NOT NULL AND recovered_at IS NOT NULL AND closed_at IS NULL;
SELECT event_id,confirmed_by,closed_by,handling_note FROM alarm_events WHERE event_id=2;
ROLLBACK;
