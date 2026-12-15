-- 仅在 01 初始化的隔离演示库执行。全程在一个事务中演示，末尾回滚。
SET NAMES utf8mb4;
START TRANSACTION;
INSERT INTO users(user_id,username,user_role) VALUES (901,'联调教师','teacher');
INSERT INTO labs(lab_id,lab_code,lab_name,building) VALUES (901,'T901','测试室','测试楼');
INSERT INTO user_labs(user_id,lab_id) VALUES (901,901);
SELECT 'created' AS step,u.username,l.lab_code,l.lab_name
FROM user_labs ul JOIN users u USING(user_id) JOIN labs l USING(lab_id)
WHERE ul.user_id=901;
UPDATE users SET username='联调教师甲' WHERE user_id=901;
UPDATE labs SET lab_name='联调测试室' WHERE lab_id=901;
SELECT 'renamed' AS step,u.username,l.lab_code,l.lab_name
FROM user_labs ul JOIN users u USING(user_id) JOIN labs l USING(lab_id)
WHERE ul.user_id=901;
-- 调整授权用撤销和新增两步，放在同一事务内。
DELETE FROM user_labs WHERE user_id=901 AND lab_id=901;
INSERT INTO user_labs(user_id,lab_id) VALUES (901,2);
SELECT 'reassigned' AS step,u.username,l.lab_code,l.lab_name
FROM user_labs ul JOIN users u USING(user_id) JOIN labs l USING(lab_id)
WHERE ul.user_id=901;
DELETE FROM user_labs WHERE user_id=901 AND lab_id=2;
DELETE FROM labs WHERE lab_id=901;
DELETE FROM users WHERE user_id=901;
SELECT 'removed' AS step,COUNT(*) AS remaining FROM users WHERE user_id=901;
ROLLBACK;
