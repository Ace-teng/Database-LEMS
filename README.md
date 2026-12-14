# LEMS · 校园实验室环境监测系统

[打开在线演示](https://ace-teng.github.io/Database-LEMS/) · [前端](src/frontend/) · [后端](src/backend/) · [建表脚本](database/mysql/01_schema.sql) · [课程开发指南](guides/development-guide.pdf)

第一版用于演示教学实验室换课时的异常复核。所有示例均为模拟数据，时间按北京时间显示。

## 先试一次报警处置

1. 打开 A101，选择 D001。10:06 温度为 26.0 °C，仍有 1 次待确认。点击最近报警中的 AL-0002。
2. 查看温度曲线。10:03 首次超限，10:04 的 32.1 °C 属于同一次事件，10:05 观测到恢复。
3. 确认接手，再次打开详情，填写备注后关闭。右上角管理员菜单可切换只读教师或重置演示。
4. 点击「模拟采样」，连续写入 31、32、30、31 °C。严格大于 30 °C 触发，等于上限即恢复。预期新增两次事件。每次模拟只更新所选设备，其他设备超过两个采样周期没有读数时标为缺测。

总览可点击示意图上的测点切换曲线。图中展示前三个测点，其余测点可通过趋势图上方的选择框访问。设备管理支持新增、编辑、停用和删除无历史设备。采样记录可以按时间筛选并导出 CSV。

## 选择数据来源

| 方式 | 入口 | 保存位置 |
|---|---|---|
| 在线演示 | 直接打开网页 | 当前浏览器的本地存储，组员间互不影响 |
| 数据库文件 | 管理员 → 数据库文件 → 下载模板 | 导入后读取到当前浏览器，不会上传给服务器 |
| 共享后端 | 点击右上角「演示模式」，填写受信任的服务地址和令牌 | FastAPI 连接的数据库，网页每 30 秒刷新，也可手动刷新 |

[GitHub Pages](https://docs.github.com/en/pages/getting-started-with-github-pages/what-is-github-pages) 仅发布静态前端。推送前端代码、模板表结构或 `database/sample.json` 到 main 会触发构建。已在浏览器中保存的演示修改可通过「重置演示」恢复为最新样例。仓库公开，请勿提交真实数据库、访问令牌或个人信息。

### 直接使用数据库文件

先下载 `lems-template.sqlite3`，在副本中编辑，完成后选取文件，核对数量并确认替换。替换前建议点「导出当前数据」。支持同结构的 SQLite 文件，最多 8 MB、100 个实验室、200 台设备、2 万组采样和 2000 条事件。上限也受浏览器可用存储空间限制。

- 文件包含八张业务表以及 `samples(device_id,t,temp,hum)`。时间为 Unix 毫秒，温度单位 °C，湿度单位 %。每台设备有温度和湿度两个任务，温度任务关联一条启用的上限规则。
- 导入读取已有设备、规则、采样和事件。手工插入历史采样不会自动补算报警。需要判断新报警时，用模拟采样或后端接口。若打算用同一文件启动后端，请保持任务的 `last_ms` 与最新采样时间一致。
- 文件导出用于交换演示数据，会重建演示用户、授权及任务编号。请保留原文件作为完整备份。浏览器不会执行任意 SQL、MySQL 转储或 IoTDB 数据目录。
- 页面角色切换仅用于演示界面。正式的账号权限由后端核验。

## 本地联调

在仓库根目录使用 Python 3.11+。下列命令适用于 macOS 或 Linux。Windows 可使用 `.venv\\Scripts\\python.exe` 运行同样的 Python 模块。

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r src/backend/requirements-dev.txt
python -m unittest discover -s tests -v
python -m src.backend.dev
```

这个启动器在本机生成两枚临时令牌，分别对应管理员和 A101 只读教师。终端会显示本次令牌，重启后失效。默认使用 `database/lems.sqlite3`，首次创建时加载示例。若要使用浏览器导出的文件，启动前把 `LEMS_SQLITE` 设置为文件副本的完整路径。

另开终端运行前端，建议用 Node.js 22.12+。

```bash
cd src/frontend
npm ci
npm run dev -- --host 127.0.0.1
```

打开 [本地页面](http://127.0.0.1:5173)，点击「演示模式」，服务地址填 `http://127.0.0.1:8000`，粘贴终端令牌。连接信息只保存在当前页面内存中。刷新网页需要重新连接。[接口文档](http://127.0.0.1:8000/docs) 可单独测试各接口。

## 让三个人连接同一个后端

在一台主机上运行一份 API。设置独立随机值 `LEMS_ADMIN_TOKEN` 和 `LEMS_TEACHER_TOKEN`，以 `python -m uvicorn src.backend.main:app --host 127.0.0.1 --port 8000` 启动。通过受控的 HTTPS 反向代理提供服务，三人在网页中填写同一个服务地址和相应令牌。不要在客户端存储数据库密码。默认允许本站和本地 5173 端口跨域，可用 `LEMS_ORIGINS` 自定义逗号分隔的来源列表。

这是两类固定演示账号，管理员为 user_id 1，教师为 2。后端根据 user_labs 授权过滤数据。多人共用同一管理令牌时，处置记录无法区分具体组员。

### 后续接入 MySQL 与 Apache IoTDB

当前已跑通 SQLite 本地联调。下面是双库适配入口，仍需在组内实际部署环境验证。建议使用独立空测试库，先备份已有数据。

1. 建立 MySQL 8 测试库，设置 `LEMS_DB=mysql`、`MYSQL_HOST`、`MYSQL_PORT`、`MYSQL_DATABASE`、`MYSQL_USER`、`MYSQL_PASSWORD`。服务启动时执行 [01_schema.sql](database/mysql/01_schema.sql)，需要建表权限。已有表不会自动迁移。
2. 使用 IoTDB 树模型、毫秒时间精度和 [REST V2](https://iotdb.apache.org/UserGuide/V1.3.x/API/RestServiceV2.html)。在空库中执行 [01_init.sql](database/iotdb/01_init.sql)，允许创建 DOUBLE 测点。配置 `IOTDB_URL`（例如 `http://127.0.0.1:18080`）、`IOTDB_USER`、`IOTDB_PASSWORD`。未配置 URL 时，采样保存在同一关系数据库的 samples 表中。
3. 第一次向空测试库写示例时设置 `LEMS_SEED=1`，之后关闭。已有用户时不会重复初始化。若由组员提供数据，请保证八张表、用户编号、温湿度任务和进度符合上述约定。D001 使用 `root.campus.D001.temperature` 与 `root.campus.D001.humidity`。
4. 接入后核对 A101 的 10:00–10:06 七个测点读数，确认有 3 个超限点、2 次事件和 1 次待确认。演示使用固定时间，连接后端后若时间已过，页面会提示历史读数过期，录入新采样后恢复在线。

接口按设备接收时间递增的成对温湿度采样。相同时间戳和内容的重试不会重复建事件。两库独立提交，暂未提供持久化重试队列、乱序补算和规则版本管理。若写入中断，先用原时间戳和原值重试，完成处理后再发下一点或修改阈值。每台设备最多读取最近 3000 组采样。
