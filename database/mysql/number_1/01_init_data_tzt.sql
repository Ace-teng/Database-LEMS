-- 1 号独立 SQL 演示库。先执行 ../01_schema.sql，使用空库，勿与后端种子混用。
-- 同一演示库再次运行不覆盖已有账号、不重新授予撤回的权限。
SET NAMES utf8mb4;
START TRANSACTION;
SET @fresh = (SELECT COUNT(*) FROM users) = 0 AND (SELECT COUNT(*) FROM labs) = 0;
INSERT INTO users(user_id,username,user_role)
SELECT id,uname,role_name FROM (
  SELECT 1 id, '管理员' uname, 'admin' role_name UNION ALL
  SELECT 2,'教师','teacher' UNION ALL
  SELECT 3,'实验员林','admin' UNION ALL
  SELECT 4,'新教师陈','teacher'
) AS seed WHERE @fresh;
INSERT INTO labs(lab_id,lab_code,lab_name,building)
SELECT id,code,labname,location FROM (
  SELECT 1 id,'A101' code,'计算机实验室' labname,'实验楼 A 栋 · 1 层' location UNION ALL
  SELECT 2,'A102','网络实验室','实验楼 A 栋 · 1 层' UNION ALL
  SELECT 3,'B201','电子实验室','实验楼 B 栋 · 2 层' UNION ALL
  SELECT 4,'B202','备用实验室','实验楼 B 栋 · 2 层'
) AS seed WHERE @fresh;
INSERT INTO user_labs(user_id,lab_id)
SELECT uid,lid FROM (
  SELECT 1 uid,1 lid UNION ALL SELECT 1,2 UNION ALL SELECT 1,3
  UNION ALL SELECT 2,1 UNION ALL SELECT 3,1
) AS seed WHERE @fresh;
COMMIT;
SELECT VERSION() AS mysql_version,@fresh AS initialized,
  (SELECT COUNT(*) FROM users) AS users_count,
  (SELECT COUNT(*) FROM labs) AS labs_count,
  (SELECT COUNT(*) FROM user_labs) AS grants_count;
