-- 应用调用时从登录会话获取用户编号，并绑定查询参数。
SET NAMES utf8mb4;
SET @uid=2;
-- 教师可访问的实验室，初始数据仅包含 A101。
SELECT u.username,l.lab_code,l.lab_name,l.building
FROM users u JOIN user_labs ul ON ul.user_id=u.user_id
JOIN labs l ON l.lab_id=ul.lab_id
WHERE u.user_id=@uid ORDER BY l.lab_code;
-- 统计授权人数和管理员人数，保留零授权实验室。
SELECT l.lab_code,COUNT(ul.user_id) AS people,
       SUM(CASE WHEN u.user_role='admin' THEN 1 ELSE 0 END) AS admins
FROM labs l LEFT JOIN user_labs ul ON l.lab_id=ul.lab_id
LEFT JOIN users u ON ul.user_id=u.user_id
GROUP BY l.lab_id,l.lab_code ORDER BY l.lab_code;
-- 未获授权的账号。
SELECT u.user_id,u.username FROM users u
WHERE NOT EXISTS (SELECT 1 FROM user_labs ul WHERE ul.user_id=u.user_id)
ORDER BY u.user_id;
-- 未分配管理员的实验室。
SELECT l.lab_code,l.lab_name FROM labs l
WHERE NOT EXISTS (
  SELECT 1 FROM user_labs ul JOIN users u ON u.user_id=ul.user_id
  WHERE ul.lab_id=l.lab_id AND u.user_role='admin'
) ORDER BY l.lab_code;
-- 同一实验室的管理员按编号配对，避免重复。
SELECT l.lab_code,a.username AS first_admin,b.username AS second_admin
FROM user_labs x JOIN user_labs y ON x.lab_id=y.lab_id AND x.user_id<y.user_id
JOIN users a ON a.user_id=x.user_id JOIN users b ON b.user_id=y.user_id
JOIN labs l ON l.lab_id=x.lab_id
WHERE a.user_role='admin' AND b.user_role='admin'
ORDER BY l.lab_code,x.user_id,y.user_id;
EXPLAIN SELECT l.lab_code FROM user_labs ul JOIN labs l ON l.lab_id=ul.lab_id
WHERE ul.user_id=@uid;
