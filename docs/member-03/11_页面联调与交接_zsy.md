# 报警页面与接口联调

## 启动与复现

本次使用 Python 3.12.4、Node.js 24.15.0、Chrome。在仓库根目录使用独立 Python 环境，运行以下命令。临时服务会生成两组账号，关闭后不保留处置数据。账号密码和令牌不写入文档或截图。

```powershell
python -m pip install -r src/backend/requirements.txt "httpx==0.28.1"
python -X utf8 -m src.backend.review_tzt
```

另开终端，从仓库根目录启动网页。

```powershell
cd src/frontend
npm ci
npm run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

访问 http://127.0.0.1:5173，点击右上角“演示模式”，服务地址填 http://127.0.0.1:8011 ，选择个人账号，使用临时服务显示的用户名和密码。保留原有令牌接入方式。生产构建命令为 npm run build。本次截图使用构建后的预览页面与临时 SQLite 服务。

## 从报警回查读数

|页面与操作|接口|核对结果|
|---|---|---|
|登录、退出|POST /api/auth/login、POST /api/auth/logout|管理员、教师分别登录和退出，均返回 200。会话只保存在本页内存。|
|总览与设备|GET /api/state|沿用已有设备列表与房间筛选。页面使用 A101 等业务编号，数据库关联使用整数主键。|
|报警事件 → 查询区间|GET /api/statistics/alarms|全授权范围排行保留零次设备。下方明细按当前房间展示，不随排行窗口过滤。|
|采样记录 → 查询区间|GET /api/monitoring/history|选择 D001，查回 7 组温湿度。区间图使用当前上限，详情图使用事件快照。|
|报警事件 → 查看详情|POST /api/events/2/confirm、POST /api/events/2/close|管理员接手已恢复的 B，填写备注关闭，两次操作均为 200。教师重新登录可见备注，无处置输入框。|

查询统一用北京时间 2026-12-14 10:00 至 10:07，不含右端。D001 三个超限点形成两次事件。第二次从 31.4 ℃ 开始，32.1 ℃ 是后续读数。确认和关闭以服务端实际操作时间为准。这里使用预置事件，不能据此证明 IoTDB 自动报警链路。

![报警排行](evidence/01_报警排行_zsy.png)
![区间温湿度](evidence/02_历史曲线_zsy.png)
![管理员确认前](evidence/03_确认前_zsy.png)
![教师查看关闭结果](evidence/04_教师复核_zsy.png)

## 全局图核对与交接

对照 [全局图](../number_1/11_global_er_tzt.png) 与 [局部图](04_报警模块ER图_zsy.png)，每个任务可有零或一条规则，规则对应零至多个事件。confirmed_by、closed_by 分别指向 users.user_id，均允许为空，两个操作者可以不同。全局图合并绘制两条用户联系，建议在报警实体补列 measured_value 和 threshold_at_event，以体现首次触发值及历史上限。

下一轮由 2 号提供干净测点与七点重放，1 号核对 MySQL 事务和接口，3 号对照页面。保留同一时段的两库原始输出与页面，另测时序库不可用、重试及恢复。
