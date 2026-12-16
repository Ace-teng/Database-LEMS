# 00　1 号工作审阅清单

校园实验室环境监测系统 · tzt · 2026 年 12 月 15 日

建议先看[架构图](07_architecture_tzt.png)，再看[实测结果](10_verification_tzt.md)，查看[教师端实测截图](evidence/05_teacher_view_tzt.png)，最后核对[报告底稿](09_report_outline_tzt.md)。

| 独立任务 | 本次结果 | 审阅入口 |
|---|---|---|
| 1. 业务 SQL | 初始化、增删改查、5 项查询、8 项约束验证 | [脚本目录](../../database/mysql/number_1/) |
| 2. MySQL 实测 | 独立样例库已跑通，保留输出和截图 | [结果截图](evidence/04_mysql_results_tzt.png) · [原始输出](evidence/01_mysql_tzt.txt) |
| 3. 后端接口 | 用户、实验室、授权维护，设备、区间历史和报警排行 | [目录接口](../../src/backend/accounts.py) · [监测接口](../../src/backend/main.py) |
| 4. 登录和权限 | 个人会话、教师只读、房间隔离、管理员交接 | [权限矩阵](05_access_control_tzt.md) |
| 5. 对接文档 | 登录步骤、字段、请求与返回示例 | [公共接口](06_api_tzt.md) |
| 6. 回归测试 | SQLite 和 MySQL 各通过 13 项 | [验证记录与复现步骤](10_verification_tzt.md) |
| 7. 设计图 | 三张 PNG 均附可编辑的 draw.io 源文件 | [总体架构](07_architecture_tzt.png) · [数据流](08_data_flow_tzt.png) · [全局 E-R 草图](11_global_er_tzt.png) |
| 8. 总报告 | 对应开发指南的十章底稿，列明待合并材料 | [报告底稿](09_report_outline_tzt.md) |

## 本机试用

在仓库根目录运行下列命令。已有本地虚拟环境和依赖时，只需最后一行。

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r src/backend/requirements-dev.txt
.venv/bin/python -m src.backend.review_tzt
```

1. 打开 [本机接口页面](http://127.0.0.1:8011/docs)。展开 `POST /api/auth/login`，点击 **Try it out**。用户名填「管理员」，密码用终端显示的对应随机密码，点击 **Execute**。
2. 复制响应中的 `token` 值，点击页面上方 **Authorize**，粘贴后确认。执行 `GET /api/directory/report`，应看到三间实验室。
3. 在带有 `{eid}` 的两个接口中把事件编号填为 2。执行 `POST /api/events/2/confirm`，再执行 `POST /api/events/2/close`，请求体填 `{"note":"现场复核完毕"}`。
4. 调用 `POST /api/auth/logout`，在 **Authorize** 中清除旧令牌。改用教师登录并授权。`GET /api/state` 只返回 A101 范围的数据，事件 2 显示刚才的备注。教师再调用确认接口会得到 403。

按 **Ctrl+C** 正常退出后，临时 SQLite 库随之清理。此入口不连接已有数据库，不改线上页面。当前网页继续使用令牌连接，用户和房间维护可在接口页面试用。

## 需要确认的设计

- **权限边界**　首位目录管理员可以管账号和分配房间。普通管理员只能处理自己获授权房间的业务。两者查看监测数据都要有房间授权。
- **表结构**　保留八张业务表，另加两张仅服务端使用的[认证辅助表](../../database/mysql/number_1/05_auth_tzt.sql)。个人账号启用后，原演示令牌失效。
- **后续合并**　2 号核对设备与 IoTDB，3 号核对报警与页面。实际双库运行、跨库故障恢复、最终演示及全组报告仍需合并验证。

前期材料　[需求](01_requirements_tzt.md) · [局部 E-R](02_er_diagram_tzt.png) · [数据字典](03_schema_tzt.md) · [规范化](04_normalization_tzt.md)
