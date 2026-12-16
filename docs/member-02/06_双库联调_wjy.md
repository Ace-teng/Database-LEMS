# 2 号 · 双库联调记录与复现步骤

2026-12-16 · 基于 main 的 138058f · Windows / Python 3.14 / MySQL 9.6.0 / IoTDB 1.3.7 树模型 / Java 21

**首轮结论**　FastAPI 从七组采样生成两条报警。IoTDB 保存温湿度，MySQL 保存任务进度和事件，按相同时间窗回查一致。已验证接口和命令行，页面与应用重启补发后续已在合并版复验，见[主线空库验收](07_主线空库验收_wjy.md)。

## 1　先选对初始化方式

- **独立 SQL 演示**　在空的 MySQL 实验库按顺序运行 database/mysql 下的 01_schema.sql、number_1/01_init_data_tzt.sql、number_2/01_init_wjy.sql、number_2/02_crud_wjy.sql、number_2/03_queries_wjy.sql。出错即停。后两份脚本含回滚示例，只在独立库运行。自增编号可能留空，不依赖连续性。
- **三人整合**　合并版按公共建表、1 号用户和授权、2 号设备和任务、3 号补充报警规则的顺序执行。3 号脚本按设备和指标关联现有任务。生成轮跳过预置历史事件，详细步骤见[主线空库验收](07_主线空库验收_wjy.md)。
- **接口生成轮**　使用单独 MySQL 库和独立 IoTDB 测试实例。先按上面的顺序只执行前 **3** 个 SQL 文件，再按下文通过 API 新增一个没有历史的新设备。不要在这个设备上预写 02_s01_wjy.sql，也不要开启自动样例填充。独立 SQL 的六台设备尚无报警规则，新设备由 API 同时创建两条任务和一条温度规则。

## 2　MySQL 观察结果

| 检查 | 实测结果 | 设计理由 |
|---|---|---|
| 初始化连续执行两次 | 每次均为 6 台、2 指标、12 个任务，已处理任务 0 | 已有设备或指标时跳过整批，不覆盖进度。缺房间时同样跳过，需核对计数 |
| 临时 CRUD | WJYTEST 的照度采集从 60 秒改为 120 秒，删除后设备剩 0 行 | 先删任务再删被引用记录，正式设备保留历史 |
| 教师 2 查询 | 仅 A101 的 6 个通道 | 授权表先限定实验室，实际 API 从身份取用户编号 |
| 日采集量估算 | A101、A102、B201、B202 分别为 8640、5760、2880、0 个指标值 | 左连接保留空房间，按任务周期估算。温湿度合报时两个值只占一组请求 |
| 缺配反查 | D001 湿度，WJYTEST 温度和湿度 | 从应有组合出发，NOT EXISTS 同时发现停用和未建任务 |

在仓库根目录安装后端和测试依赖后运行 `python -X utf8 -m unittest discover -s tests`。默认 SQLite，设置 LEMS_TEST_MYSQL=1 并提供测试库 MYSQL_HOST、MYSQL_PORT、MYSQL_USER、MYSQL_PASSWORD 后再跑一次，测试账号需能创建和删除专用随机库。两轮各 15 项通过。新增测试涵盖设备指标组合重复、指标编码重复、设备和指标外键缺失、零周期及两种非法启用值。MySQL 分别返回 1062、1452、3819。

## 3　从命令行分段复现

1. IoTDB 开启 REST，创建 root.campus，毫秒精度，允许自动建序列。先用测试账号确认 REST v2 可以查询 SHOW DATABASES。若收到 401，核对该实例实际生效的账号和口令。仅在本机隔离环境运行。
2. 设置 LEMS_DB=mysql、LEMS_SEED=0、LEMS_AUTO_INIT=1、上述 MYSQL_* 参数及 MYSQL_DATABASE、IOTDB_URL（含协议和端口，不加 /rest/v2）、IOTDB_USER、IOTDB_PASSWORD。本流程使用未初始化登录账号的空认证表。后端和模拟器使用相同的随机 LEMS_ADMIN_TOKEN，不写入仓库。已有登录账号时演示令牌失效，需将管理员登录返回的有效会话令牌提供给模拟器。运行 `python -X utf8 -m uvicorn src.backend.main:app --host 127.0.0.1 --port 8000`。
3. 在另一 PowerShell 窗口设置同一管理令牌，进入仓库根目录。把 WTEST01 换成未用过的编号。每次只开一个发送进程。

```powershell
$base = 'http://127.0.0.1:8000/api'
$headers = @{Authorization="Bearer $env:LEMS_ADMIN_TOKEN"}
$id = 'WTEST01'
$body = @{id=$id; lab='A101'; name='S01'; limit=30} | ConvertTo-Json
Invoke-RestMethod "$base/devices" -Method Post -Headers $headers -ContentType application/json -Body $body
$sim = 'database/iotdb/sensor_simulator_wjy.py'
python $sim --device $id --send --until 2
$event = (Invoke-RestMethod "$base/state" -Headers $headers).events | Where-Object device -eq $id
Invoke-RestMethod "$base/events/$($event.id)/confirm" -Headers $headers -Method Post
python $sim --device $id --send --until 3
Invoke-RestMethod "$base/events/$($event.id)/close" -Method Post -Headers $headers -ContentType application/json -Body '{"note":"Checked"}'
python $sim --device $id --send
$window = 'start_ms=1797213600000&end_ms=1797214020000'
Invoke-RestMethod "$base/monitoring/history?device_id=$id&$window" -Headers $headers
Invoke-RestMethod "$base/statistics/alarms?$window" -Headers $headers
```

去掉 --send 只预览。--until 是累计点数。当前目录下 .lems-s01-端口-设备.json 保存样例、地址和下次发送位置，不含令牌。超时或失败时停止，核对服务后在原目录重跑同一命令。409 先查冲突值，不能跳过。重复使用已完成的进度文件不会再发送。切换实验库时换设备编号和工作目录。

## 4　实测证据与限制

实测采用最小授权数据和新测点 W4fa4f942，调用后端 add_device 创建任务与规则。通过 FastAPI TestClient 连接真实双库，使用 D001 的原始时间和值。另启 Uvicorn 通过 HTTP 实际重发相同七点，分两次发送 2 + 5，均收到 duplicate，第三次启动发送 0 条。上节给出小组复现流程，使用 API 建设备替代测试夹具。

| 北京时间 12 月 14 日 | 观察结果 |
|---|---|
| 10:01 → 10:02 | A 在 31.2 ℃ 触发，30.0 ℃ 恢复，确认并备注关闭 |
| 10:03 → 10:05 | B 在 31.4 ℃ 触发，32.1 ℃ 未重复建事件，29.5 ℃ 恢复 |
| 10:06 | 两条规则快照均为 30 ℃，B 待确认、未关闭。历史逐点比对 7 组一致，统计 2 次，两任务 last_ms 均为 1797213960000 |

触发和恢复取样例时间，人工操作取服务器实时时间。不能用历史样例推导实际处置耗时或当前在线状态。

- **S07-A**　第 4 点提交后在客户端模拟超时，重新读取进度并重发，返回 duplicate=true。重试前后事件列表完全一致。同一末点改温度重发返回 409。
- **S07-B 部分验证**　第 2 点仅写 IoTDB 后通过接口发送原值，MySQL 补记 A。尚未强制中断后端并重启验证。合并版已补做应用进程重启复验，见[主线空库验收](07_主线空库验收_wjy.md)。单任务独立启停留待扩展。
- **下一轮**　首轮之后的页面、未关闭 A 的对照组和进程重启见[主线空库验收](07_主线空库验收_wjy.md)。组长负责最终部署与空库复现。上述 15 项自动测试不含真实 IoTDB，双库结果来自单独联调。
