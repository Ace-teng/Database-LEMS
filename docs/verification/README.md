# 全局测试与数据核对

2026 年 12 月 19 日复核。使用合并两位成员更新后的主线及 Docker 录屏环境，重新读取固定模拟日的 MySQL 事件、IoTDB 时序数据与后端查询结果。截图与网页导出文件保留自 12 月 17 日，界面文字可能随版本更新。全部测量来自模拟器。

## 全天实验

北京时间 2026-12-15 00:00 至 12-16 00:00，不含终点。按每分钟一次、温湿度成对采集。每台设备各 1,440 组，共 8,640 组，即 17,280 个单项读数。所有设备的温度上限为 30 °C。每次连续超限四分钟，按首次超限计一次事件，首次回到上限或以下记录恢复。

| 设备 | 超限点数 | 独立事件 |
|---|---:|---:|
| D001 | 0 | 0 |
| D002 | 24 | 6 |
| D003 | 16 | 4 |
| D004 | 32 | 8 |
| D005 | 8 | 2 |
| D006 | 20 | 5 |
| 合计 | 100 | 25 |

- [分设备汇总](evidence/summary.csv) · [IoTDB 成对读数](evidence/readings.csv) · [MySQL 事件明细](evidence/events.csv) · [报警排行](evidence/02_ranking.png)
- [双库核验输出](evidence/dual_tests.txt)逐设备核对历史接口、原生时序计数、关系库事件与排行。导出时另由原始温度重建超限区间，逐条比较触发时间、恢复时间、触发值与阈值。
- [19 项自动化回归](evidence/sqlite_tests.txt)使用隔离 SQLite，和上面的真实双库核验分别记录。

## 一个可逐行复算的例子

A101 的 D002，12 月 15 日 01:30 至 02:00。对照 [原生查询](../../database/iotdb/03_history.sql)、[查询截图](evidence/07_iotdb.png)、[历史曲线](evidence/01_history.png) 与 [页面导出 CSV](evidence/history.csv)。按 time_ms 对齐后 30 组时间、温度、湿度全部相符。网页文件按时间降序，全天明细按设备及时间升序。

温度最低 22.5 °C，最高 32.5 °C，平均约 24.21 °C。01:38 触发值为 32.0 °C，01:42 观测到恢复。触发值与峰值不同。复核事件请用设备及触发时间，批量导入时多设备并发，事件自增编号可能不同。

## 易混淆的实验范围

| 资料 | 使用范围 |
|---|---|
| [七点边界与补发实验](../member-02/07_主线空库验收_wjy.md) | 12 月 14 日，七组采样、三点超限、两次报警。不同于全天实验。 |
| [事件关闭截图](evidence/05_event.png) | 12 月 17 日单独演练。不要计入 12 月 15 日的 25 次。 |
| [管理员](evidence/06_devices.png) · [教师](evidence/04_teacher.png) | 业务系统按角色和实验室授权。本机只读查看器不用于验证教师权限。 |
| [索引对照](../member-03/03_SQL与索引验证_zsy.md) | 独立测试库，10,002 行与 1 行是读取行数，两次均返回一行。联合索引未加入默认表结构。 |
| [双库查看器](evidence/03_databases.png) | 时间筛选只作用于下方 IoTDB，上方显示所选设备最新报警。 |

[系统架构图](figures/architecture.png) · [全局 E-R 图](figures/global_er.png) · [截图清单](evidence/)

## 复现方法

在仓库根目录按 [运行说明](../../README.md) 第一节完成建库和全天初始化。已经有该模拟日数据的环境只需运行以下两条命令，不需再次生成数据。第二条将三张 CSV 打包到本地临时目录。

```sh
sh deploy/record.sh exec -T backend python - < tests/verify_record.py
sh deploy/record.sh exec -T backend python - < tests/export_evidence.py > /tmp/lems-verification.zip
```

[数据生成逻辑](../../deploy/day.py) · [跨库核验](../../tests/verify_record.py) · [明细导出](../../tests/export_evidence.py)
