-- 独立演示库。在后端调用时，用户编号取自登录身份，查询参数使用绑定变量。
SET NAMES utf8mb4;
SET @uid=2;
-- Q1 教师能进入哪些房间？预期仅 A101。
SELECT u.username,l.lab_code,l.lab_name,l.building
FROM users u JOIN user_labs ul ON ul.user_id=u.user_id
JOIN labs l ON l.lab_id=ul.lab_id
WHERE u.user_id=@uid ORDER BY l.lab_code;
-- Q2 各房间有多少人、多少管理员？保留零授权房间。
SELECT l.lab_code,COUNT(ul.user_id) AS people,
       SUM(CASE WHEN u.user_role='admin' THEN 1 ELSE 0 END) AS admins
FROM labs l LEFT JOIN user_labs ul ON l.lab_id=ul.lab_id
LEFT JOIN users u ON ul.user_id=u.user_id
GROUP BY l.lab_id,l.lab_code ORDER BY l.lab_code;
-- Q3 哪些账号尚未分配房间？
SELECT u.user_id,u.username FROM users u
WHERE NOT EXISTS (SELECT 1 FROM user_labs ul WHERE ul.user_id=u.user_id)
ORDER BY u.user_id;
-- Q4 哪些房间没有管理员可接手？教师不计入管理员人数。
SELECT l.lab_code,l.lab_name FROM labs l
WHERE NOT EXISTS (
  SELECT 1 FROM user_labs ul JOIN users u ON u.user_id=ul.user_id
  WHERE ul.lab_id=l.lab_id AND u.user_role='admin'
) ORDER BY l.lab_code;
-- Q5 哪些管理员可以共同复核同一间房？按编号消除重复配对。
SELECT l.lab_code,a.username AS first_admin,b.username AS second_admin
FROM user_labs x JOIN user_labs y ON x.lab_id=y.lab_id AND x.user_id<y.user_id
JOIN users a ON a.user_id=x.user_id JOIN users b ON b.user_id=y.user_id
JOIN labs l ON l.lab_id=x.lab_id
WHERE a.user_role='admin' AND b.user_role='admin'
ORDER BY l.lab_code,x.user_id,y.user_id;
EXPLAIN SELECT l.lab_code FROM user_labs ul JOIN labs l ON l.lab_id=ul.lab_id
WHERE ul.user_id=@uid;
