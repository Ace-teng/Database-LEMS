-- D002, Beijing time 2026-12-15 [01:30, 02:00)
SELECT temperature, humidity FROM root.campus.D002
WHERE time >= 1797269400000 AND time < 1797271200000 ORDER BY TIME ASC;
SELECT COUNT(temperature), MIN_VALUE(temperature), MAX_VALUE(temperature), AVG(temperature)
FROM root.campus.D002 WHERE time >= 1797269400000 AND time < 1797271200000;
