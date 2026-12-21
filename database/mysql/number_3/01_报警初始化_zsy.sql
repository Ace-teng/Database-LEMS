-- 在设备、指标和监测任务初始化后执行，仅补齐缺失的温度规则。
-- 串行执行，保留已有阈值。
START TRANSACTION;
INSERT INTO alarm_rules(task_id,upper_limit)
SELECT t.task_id,30 FROM monitoring_tasks t
JOIN metrics m ON m.metric_id=t.metric_id
LEFT JOIN alarm_rules r ON r.task_id=t.task_id
WHERE m.metric_code='temperature' AND r.rule_id IS NULL
  AND t.device_id IN ('D001','D002','D003','D004','D005','D006');
COMMIT;
-- 标准初始化应返回六行。
SELECT t.device_id,r.rule_id,r.upper_limit FROM monitoring_tasks t
JOIN metrics m ON m.metric_id=t.metric_id JOIN alarm_rules r ON r.task_id=t.task_id
WHERE m.metric_code='temperature' AND t.device_id IN ('D001','D002','D003','D004','D005','D006')
ORDER BY t.device_id;
