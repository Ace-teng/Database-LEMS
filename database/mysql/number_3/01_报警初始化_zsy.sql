-- 同一演示库先执行统一建表、1 号初始化、2 号 01_init_wjy.sql。仅补缺失的温度规则。
-- 不写设备、指标、任务、历史事件或进度，不覆盖已修改的阈值。脚本按顺序单进程执行。
START TRANSACTION;
INSERT INTO alarm_rules(task_id,upper_limit)
SELECT t.task_id,30 FROM monitoring_tasks t
JOIN metrics m ON m.metric_id=t.metric_id
LEFT JOIN alarm_rules r ON r.task_id=t.task_id
WHERE m.metric_code='temperature' AND r.rule_id IS NULL
  AND t.device_id IN ('D001','D002','D003','D004','D005','D006');
COMMIT;
-- 2 号标准数据应返回六行。少于六行先检查前置脚本。
SELECT t.device_id,r.rule_id,r.upper_limit FROM monitoring_tasks t
JOIN metrics m ON m.metric_id=t.metric_id JOIN alarm_rules r ON r.task_id=t.task_id
WHERE m.metric_code='temperature' AND t.device_id IN ('D001','D002','D003','D004','D005','D006')
ORDER BY t.device_id;
