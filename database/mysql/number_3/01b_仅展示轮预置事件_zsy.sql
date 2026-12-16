-- 仅在空事件的独立 SQL 展示库执行。模拟器生成轮禁止使用。
START TRANSACTION;
SET @rule=(SELECT r.rule_id FROM alarm_rules r JOIN monitoring_tasks t ON r.task_id=t.task_id
 JOIN metrics m ON m.metric_id=t.metric_id WHERE t.device_id='D001' AND m.metric_code='temperature');
SET @empty_events=(SELECT COUNT(*) FROM alarm_events)=0;
INSERT INTO alarm_events(rule_id,triggered_at,measured_value,threshold_at_event,
 recovered_at,confirmed_by,confirmed_at,closed_by,closed_at,handling_note)
SELECT @rule,1797213660000,31.2,30,1797213720000,1,1797213660000,1,1797213720000,'现场已复核' WHERE @empty_events
UNION ALL SELECT @rule,1797213780000,31.4,30,1797213900000,NULL,NULL,NULL,NULL,'' WHERE @empty_events;
COMMIT;
