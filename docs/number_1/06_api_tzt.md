# 06　公共接口与联调约定

LEMS · 1 号 tzt · 2026 年 12 月 15 日 · 本地审阅版

[启动审阅环境](00_review_tzt.md) · [账号与实验室](../../src/backend/accounts.py) · [监测与报警](../../src/backend/main.py) · [验证记录](10_verification_tzt.md)

## 1. 先统一五个约定

| 对接点 | 约定 |
|---|---|
| 房间标识 | 数据库主键是整数 `lab_id`。目录接口 `GET /api/labs` 返回 `id: 1, code: "A101"`。监测接口沿用 `labs[].id: "A101"`、`devices[].lab: "A101"` |
| 上报入口 | 2 号模拟器和 3 号联网网页共用 `POST /api/samples`。不在客户端保存数据库凭据 |
| 温湿度 | 一次上报一对读数，设备关联两个监测任务，当前共用采样时刻和处理进度。仅温度参与报警 |
| 温度上限 | 设备的 `limit` 来自 `alarm_rules.upper_limit`。事件的 `limit` 来自触发时的 `threshold_at_event` |
| 时间 | Unix 毫秒，北京时间展示。区间按 `[start,end)` 过滤。当前状态接口每台最多返回最近 3000 组，更早的数据用独立历史接口查询 |

## 2. 登录与身份

除登录外都带 `Authorization: Bearer <token>`。请求和响应使用 JSON。在 Swagger 中只需向 **Authorize** 粘贴 token 值。示例中的尖括号内容应替换为实际值。

```http
POST /api/auth/login
Content-Type: application/json

{"username":"管理员","password":"<本次启动显示的密码>"}
```

成功返回 `token`、`id`、`username`、`role`、`canManage` 和 `expires`。个人会话有效期 8 小时。角色取 `admin` 或 `teacher`。登录响应和令牌请勿放进截图或仓库。

| 方法和路径 | 用途 |
|---|---|
| `POST /api/auth/login` | 提交用户名和密码，获取会话 |
| `GET /api/auth/me` | 查询当前身份，返回上述字段中的身份信息，不含令牌 |
| `POST /api/auth/password` | 提交 `current`、`replacement`。改密后全部会话失效 |
| `POST /api/auth/logout` | 撤销当前个人会话，返回 `{"ok":true}` |

**持久化模式**　在配置好数据库的仓库根目录执行 `python -m src.backend.bootstrap`，按提示设置首位目录管理员。空的演示库可先设置 `LEMS_SEED=1` 加载样例，默认管理员名为「管理员」。已有用户时必须选择其中的管理员。完成后用 `python -m src.backend.dev` 启动。已有教师可通过 `PATCH /api/users/2` 设置首个密码。个人账号启用后旧演示令牌失效。

## 3. 用户、实验室和授权

目录管理要求 `role=admin` 且 `canManage=true`。仅首位目录管理员默认具备该权限。普通管理员只负责获授权房间的业务。下表除查询房间外均需目录权限。路径中的 `target` 是整数用户编号，`lid` 是整数实验室编号。

| 方法和路径 | 请求或返回 |
|---|---|
| `GET /api/users` | 用户列表，含编号、用户名、角色、启用状态和目录权限。未开通凭据时 active 为 0 |
| `POST /api/users` | `username`、`password`、`role`，默认教师。新密码 12–128 字符。201 返回 `id` |
| `PATCH /api/users/{target}` | 至少提供用户名、密码、角色或 `active` 之一。更新后该用户须重新登录 |
| `DELETE /api/users/{target}` | 先撤销全部授权。有处置历史的账号只能停用，目录管理员受保护 |
| `GET /api/labs` | 目录管理员查看全部房间资料，其他用户仅看已授权房间。返回 `id,code,name,building` |
| `POST /api/labs` | 如 `{"code":"C305","name":"信号实验室","building":"C栋三层"}`，201 返回 `id,code` |
| `PATCH /api/labs/{lid}` | 同时提交 `name,building`，不改编码 |
| `DELETE /api/labs/{lid}` | 房间没有设备和授权时允许删除 |
| `GET /api/grants` | 授权列表，每条含 `user_id,lab_id` |
| `PUT /api/users/{target}/labs/{lid}` | 授予房间访问权，无请求体。重复调用只保留一条 |
| `DELETE /api/users/{target}/labs/{lid}` | 撤销房间授权，下次业务查询生效 |
| `GET /api/directory/report` | `rooms` 含房间编码、授权人数和管理员数，`unassigned` 列出未授权用户。按授权行计数，包含停用账号 |

## 4. 设备、采样与报警

`GET /api/state` 对已登录用户开放，结果均按授权过滤。以下写操作要求有目标房间权限的管理员。

| 方法和路径 | 请求或返回 |
|---|---|
| `GET /api/state` | 返回下表所列集合、中文 `role` 和 `curveError`。时序读取失败时曲线为空，房间与报警仍可查询 |
| `POST /api/devices` | 如 `{"id":"D090","name":"北窗","lab":"A101","limit":30,"enabled":true}`。201 返回设备编号 |
| `PATCH /api/devices/{code}` | 提交完整设备字段，编号和房间不可变。存在未恢复事件时不能停用或改上限 |
| `DELETE /api/devices/{code}` | 无采样进度且无报警历史时可删除 |
| `POST /api/samples` | 一次提交一对读数。首次成功返回 `{"duplicate":false}`，原样重试返回 true |
| `POST /api/events/{eid}/confirm` | 无请求体。仅一次接手成功，竞争失败返回 409 |
| `POST /api/events/{eid}/close` | 已确认且已恢复后提交 `{"note":"现场复核完毕"}`。可由另一位获授权管理员关闭 |

| 状态集合 | 字段 |
|---|---|
| labs | `id, name, building` |
| devices | `id, name, lab, enabled, limit, rule_id, rule_on, last_ms` |
| points | `device, t, temp, hum` |
| events | `id, device, t, value, limit, recovered, confirmed, confirmedBy, closed, closedBy, note` |

### 单独查询与统计

| GET 路径 | 参数及返回 |
|---|---|
| `/api/devices` | 无参数。返回授权设备，每行含 `device_id,device_name,enabled,lab_id,lab_code` |
| `/api/monitoring/history` | `device_id,start_ms,end_ms`。返回按时间升序的 points 数组，超过 3000 组请缩小范围 |
| `/api/statistics/alarms` | `start_ms,end_ms`。按触发时间统计，返回 `lab_code,device_id,alarm_count`，按次数降序、编号升序排列，保留零次设备 |

例如，教师查询默认样例的 10:00–10:07，接口仅返回 A101 的三台设备。

```http
GET /api/statistics/alarms?start_ms=1797213600000&end_ms=1797214020000
```

```json
[
  {"lab_code":"A101","device_id":"D001","alarm_count":2},
  {"lab_code":"A101","device_id":"D002","alarm_count":0},
  {"lab_code":"A101","device_id":"D003","alarm_count":0}
]
```

**联调示例**　先按上表示例登记 D090，再按顺序向采样接口分别提交以下两行。温度范围 −50 至 120 °C，湿度范围 0 至 100%。时间最多领先服务器 60 秒。

```jsonl
{"device":"D090","t":1797213600000,"temp":31.2,"hum":65}
{"device":"D090","t":1797213660000,"temp":30.0,"hum":64}
```

第一行触发事件，第二行回到上限即恢复。查询状态取得实际事件编号，确认后再关闭。操作人由服务端从登录会话取得。重试保留设备、原时刻和原读数，禁止改值重发或插入更早的新点。

**错误处理**　401 重新登录，403 检查角色与授权，404 检查资源编号和可见范围，409 刷新后核对当前状态，422 按 `detail` 或 `fields` 修正请求，503 检查时序服务后原样重试。跨库中断后的自动回补尚待联调。
