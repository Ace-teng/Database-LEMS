# 10　用户与实验室模块验证记录

LEMS · 1 号 tzt · 2026 年 12 月 15 日

| 验证范围 | 实测结论 | 证据 |
|---|---|---|
| MySQL 8.4.13 独立 SQL 演示库 | 5 项查询符合样例预期，8 项非法操作均被拒绝 | [原始输出](evidence/01_mysql_tzt.txt) · [结果截图](evidence/04_mysql_results_tzt.png) |
| FastAPI + SQLite | 13 项测试全部通过 | [测试输出](evidence/02_sqlite_tests_tzt.txt) |
| FastAPI + MySQL 8.4.13 | 同一套 13 项测试全部通过 | [测试输出](evidence/03_mysql_tests_tzt.txt) |

两种后端测试都把温湿度写入关系库的 `samples` 表。本轮没有连接 IoTDB，不能据此判定双库联调完成。截图按 MySQL 客户端 `-H` 的真实表格输出节选排版，完整结果与执行计划见原始输出。

## 1. 独立 SQL 演示

在仓库根目录启动 MySQL 8.4 客户端，使用可建库、建表、创建和执行存储过程的本地测试账号。下列命令只在新建空库执行。若库名已存在，请另选新库名。不要与后端使用同一库。

```sql
CREATE DATABASE lems_sql CHARACTER SET utf8mb4;
USE lems_sql;
SOURCE database/mysql/01_schema.sql
SOURCE database/mysql/number_1/01_init_data_tzt.sql
SOURCE database/mysql/number_1/02_crud_tzt.sql
SOURCE database/mysql/number_1/03_queries_tzt.sql
SOURCE database/mysql/number_1/04_constraints_test_tzt.sql
SOURCE database/mysql/number_1/01_init_data_tzt.sql
```

| 脚本 | 如何核对 |
|---|---|
| [01 初始化](../../database/mysql/number_1/01_init_data_tzt.sql) | 4 名用户、4 间实验室、5 条授权。重复运行 `initialized=0`，三项数量保持不变 |
| [02 增删改查](../../database/mysql/number_1/02_crud_tzt.sql) | 新增用户和 T901，修改名称，改授 A102，清除测试记录。剩余 0 条测试用户记录，最后回滚 |
| [03 业务查询](../../database/mysql/number_1/03_queries_tzt.sql) | 见下表。附带的授权查询执行计划中，两表均用主键，访问类型依次为 ref、eq_ref。小样本不作性能结论 |
| [04 完整性](../../database/mysql/number_1/04_constraints_test_tzt.sql) | 重复用户名、非法角色、重复房号、空房名、重复授权、无效房间、无效用户、删除被引用房间。核对对应错误码，结果 8/8 PASS |

| 查询 | 核对结果 |
|---|---|
| Q1　教师可进入哪里 | 仅 A101 |
| Q2　授权人数 / 管理员数 | A101 为 3 / 2，A102 和 B201 均为 1 / 1，B202 为 0 / 0 |
| Q3　未分配房间的用户 | 4 号用户「新教师陈」 |
| Q4　缺少管理员的房间 | B202 备用实验室 |
| Q5　同室管理员配对 | A101 的管理员和实验员林，只有一组 |

## 2. 后端回归

从仓库根目录使用 Python 3.11+ 和已安装 [开发依赖](../../src/backend/requirements-dev.txt) 的环境。下列第一条使用独立的临时 SQLite 文件。第二条只在已配置的 MySQL 测试实例上执行，需配置 `MYSQL_USER`、`MYSQL_PASSWORD` 和主机端口或 `MYSQL_UNIX_SOCKET`。测试账号要有新建、删除测试库的权限。

```bash
LEMS_TEST_MYSQL=0 python -m unittest discover -s tests -v
LEMS_TEST_MYSQL=1 python -m unittest discover -s tests -v
```

[隔离逻辑](../../tests/db_case_tzt.py) 每个用例生成独立的 `lems_test_*` 库，结束时仅删除该用例创建的库。两组测试都强制关闭 IoTDB。记录保留用例名与运行结果，省略本机路径和 TestClient 的 httpx 兼容性弃用提示。

| 测试 | 已验证的具体行为 |
|---|---|
| [账号与权限 6 项](../../tests/test_accounts_tzt.py) | 登录、退出与过期，账号更名和停用，修改密码及输入校验，房间增删改查与重复授权，跨房间拒绝，两个不同管理员竞争接手 |
| [监测业务 7 项](../../tests/test_api.py) | 教师范围，同一账号并发接手，设备历史与上限快照，七点采样和原样重试，指标缺失时回滚设备登记，授权设备与区间曲线，按触发时间统计报警 |

**双管理员复核**　两名管理员均获 A101 授权，同时提交事件 2 的确认请求。一次返回 200，一次返回 409。未抢到确认权的另一人随后关闭已恢复事件，查询返回两位不同的实际操作人。撤权后仍不能删除历史处置人。

**单独启动服务复核**　临时 SQLite 审阅服务和 MySQL 服务均通过 HTTP 登录、身份查询、授权统计、状态读取与退出检查。默认样例为 2 名用户、3 个房间、4 条授权，管理员读到 366 组采样。退出后再访问身份接口返回 401。

**网页实测**　在本地启动原有 Vue 页面和 FastAPI，连接隔离的 MySQL 样例库。管理员在页面接手并关闭 AL-0002，另一浏览器会话使用教师令牌登录后可见同一事件、处理人和备注。[查看教师端截图](evidence/05_teacher_view_tzt.png)。

## 3. 联调时再验

- 与 2 号在真实 IoTDB 上核对 D001 两条序列、毫秒时刻、重复写入及跨库中断恢复。
- 与 3 号在联网网页复核教师只读、撤权刷新和两名不同管理员交接，保留最终页面截图或视频。
