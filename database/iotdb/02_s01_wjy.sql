-- IoTDB 1.3.7 tree model, milliseconds. Dedicated empty test instance only.
-- Run 01_init.sql first. Do not import into a shared or already seeded D001.
INSERT INTO root.campus.D001(time,temperature,humidity) VALUES (1797213600000,25.1,65.2),(1797213660000,31.2,65.0),(1797213720000,30.0,65.1),(1797213780000,31.4,64.8),(1797213840000,32.1,64.2),(1797213900000,29.5,64.7),(1797213960000,26.0,65.1);
SELECT temperature,humidity FROM root.campus.D001 WHERE time>=1797213600000 AND time<1797214020000;
SHOW TIMESERIES root.campus.D001.*;
