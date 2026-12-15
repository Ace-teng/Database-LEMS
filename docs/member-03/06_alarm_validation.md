# 报警独立验证记录

2026-12-15 在 Windows、Python 3.12.4、SQLite 3.45.3、FastAPI 0.168.1、httpx 0.28.1 下运行。沿用项目的临时 SQLite 库和 FastAPI TestClient，每项测试重新初始化，未连接生产库。共 8 项通过，其中 [成员三新增](../../tests/test_alarm_member03.py) 4 项，[原有测试](../../tests/test_api.py) 4 项。

## 新增测试实测结果

|用例|输入与结果|
|---|---|
|test_constraints|9 个非法写入全部被拒绝。重复任务规则、重复触发键各触发 UNIQUE，无效规则触发外键错误。触发值等于阈值、恢复早于触发、确认人或关闭人缺配套时间、已关闭却只有空格备注或缺少恢复时间均触发 CHECK。|
|test_snapshot_and_counts|真实接口响应字段为 value、limit，B 返回 31.4、30。按未关闭、未确认、未恢复排序，初始 (1,1,0)，管理员确认后 (1,0,0)，关闭后 (0,0,0)。教师重读可见两名操作人字段均为管理员，备注 checked。|
|test_revocation|临时撤销管理员的 A101 权限后，状态中没有 D001 事件。确认 B 返回 404，数据库确认人仍为空。|
|test_authorized_queries|下列三条查询均通过。撤销教师全部房间授权后，三条结果都为空。|

## 可复核的业务查询

参数按出现次序绑定，用户编号来自登录会话。脚本使用 SQLite 的问号占位符，接入 PyMySQL 时需按项目适配层转换。

|脚本|输入|实际输出|
|---|---|---|
|[分设备新发统计](event_counts.sql)|教师 2，左闭右开区间 [1797213660000, 1797213780000)|D001 为 1，D002 和 D003 各 0，右端的 B 不计入|
|[跨窗口待办](open_events.sql)|教师 2|只返回事件 2，即已恢复但未关闭的 B|
|[设备处置历史](event_history.sql)|教师 2，D001|A 的确认人与关闭人均为管理员，B 两列为空，记录仍保留|

原有测试同时覆盖无效令牌、教师拒写、并发确认、空白备注、调限后旧快照、设备增删和七点重放。重放在 Test01 进行，第一条事件确认后没有关闭，因此两个事件都未关闭。上表 D001 使用预置 A 已关闭的场景，待办数不同。

## 复现

在仓库根目录的独立 Python 环境执行：

```powershell
python -m pip install -r src/backend/requirements.txt "httpx==0.28.1"
python -X utf8 -m unittest discover -s tests -v
```

本机默认 GBK 读取 UTF-8 样例会失败，使用 -X utf8 可复现通过结果。当前 Starlette 对 httpx 测试客户端给出弃用提示。未测试正式 MySQL 约束、IoTDB 写入、页面与两库一致性或索引性能。
