-- MySQL 8.4。独立演示库执行，需要创建例程权限。每个预期异常仅捕获指定错误码。
SET NAMES utf8mb4;
DELIMITER //
CREATE PROCEDURE lems_check_tzt()
BEGIN
  DECLARE passed INT DEFAULT 0;
  DECLARE EXIT HANDLER FOR SQLEXCEPTION BEGIN ROLLBACK; RESIGNAL; END;
  START TRANSACTION;
  BEGIN
    DECLARE CONTINUE HANDLER FOR 1062 SET passed=passed+1;
    INSERT INTO users VALUES(901,'教师','teacher');
  END;
  BEGIN
    DECLARE CONTINUE HANDLER FOR 3819 SET passed=passed+1;
    INSERT INTO users VALUES(902,'测试角色','guest');
  END;
  BEGIN
    DECLARE CONTINUE HANDLER FOR 1062 SET passed=passed+1;
    INSERT INTO labs VALUES(901,'A101','实验室','测试楼');
  END;
  BEGIN
    DECLARE CONTINUE HANDLER FOR 1048 SET passed=passed+1;
    INSERT INTO labs VALUES(902,'X902',NULL,'测试楼');
  END;
  BEGIN
    DECLARE CONTINUE HANDLER FOR 1062 SET passed=passed+1;
    INSERT INTO user_labs VALUES(2,1);
  END;
  BEGIN
    DECLARE CONTINUE HANDLER FOR 1452 SET passed=passed+1;
    INSERT INTO user_labs VALUES(2,9999);
  END;
  BEGIN
    DECLARE CONTINUE HANDLER FOR 1452 SET passed=passed+1;
    INSERT INTO user_labs VALUES(9999,1);
  END;
  BEGIN
    DECLARE CONTINUE HANDLER FOR 1451 SET passed=passed+1;
    DELETE FROM labs WHERE lab_id=1;
  END;
  ROLLBACK;
  IF passed<>8 THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Unexpected constraint result';
  END IF;
  SELECT passed AS rejected_as_expected,8 AS total,'PASS' AS result;
END//
DELIMITER ;
CALL lems_check_tzt();
DROP PROCEDURE lems_check_tzt;
