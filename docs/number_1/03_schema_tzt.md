# 03　关系模式与数据字典

LEMS · 1 号模块 · tzt · 2026 年 12 月 15 日

[局部 E-R 图](02_er_diagram_tzt.drawio) · [统一建表脚本](../../database/mysql/01_schema.sql) · [初始化逻辑](../../src/backend/storage.py)

## 1. 从局部 E-R 图转换到关系模式

同一位管理员可以管理多间实验室，A101 也可以同时向管理员和教师开放。因此「用户」与「实验室」之间的「获得访问授权」是多对多联系。用户和实验室均可先登记、后分配，双方最小参与次数均为 0。

| 概念对象 | 转换方式 | 约束依据 |
|---|---|---|
| 用户 | 实体转为 `users`，选取 `user_id` 作主键 | 用户名也唯一，允许通过稳定编号引用用户 |
| 实验室 | 实体转为 `labs`，选取 `lab_id` 作主键 | 业务编码 `lab_code` 唯一，名称与楼栋可以重复 |
| 获得访问授权 | 联系转为 `user_labs`，引入双方主键作为外键，二者共同构成主键 | 一个授权只对应一位用户和一间房间。同一组合不能重复出现 |

```text
users      (user_id, username, user_role)
labs       (lab_id, lab_code, lab_name, building)
user_labs  (user_id, lab_id)
```

角色由用户统一持有。当前只保存有效授权，联系没有额外属性。若要追踪授权有效期或允许同一用户在不同房间拥有不同角色，需要重新设计授权关系。

## 2. 字段字典

类型与 [DDL 前三张表](../../database/mysql/01_schema.sql#L1-L19) 一致。下列九个字段均不允许为空。PK 表示主键，UK 表示唯一约束，FK 表示外键。

### 2.1　用户 users

| 字段 | 类型 | 约束 | 来源与含义 | 示例 |
|---|---|---|---|---|
| `user_id` | INTEGER | PK | 创建时分配的内部标识，供授权和事件引用 | 2 |
| `username` | VARCHAR(48) | UK | 用户登记名称，查询时可作为处理人姓名显示 | 教师 |
| `user_role` | VARCHAR(12) | CHECK | 全局角色，仅允许 `admin` 或 `teacher` | teacher |

### 2.2　实验室 labs

| 字段 | 类型 | 约束 | 来源与含义 | 示例 |
|---|---|---|---|---|
| `lab_id` | INTEGER | PK | 创建时分配的内部标识，供授权与设备引用 | 1 |
| `lab_code` | VARCHAR(20) | UK | 项目内唯一业务编码，供前端选房及接口传参 | A101 |
| `lab_name` | VARCHAR(60) | 必填 | 房间展示名称，可重名 | 计算机实验室 |
| `building` | VARCHAR(60) | 必填 | 样例将楼栋与楼层作为一条位置说明展示 | 实验楼 A 栋 · 1 层 |

### 2.3　用户授权 user_labs

| 字段 | 类型 | 约束 | 含义 | 示例 |
|---|---|---|---|---|
| `user_id` | INTEGER | 联合 PK、FK → `users.user_id` | 获得权限的用户 | 2 |
| `lab_id` | INTEGER | 联合 PK、FK → `labs.lab_id` | 允许访问的房间 | 1 |

建表脚本未对 `user_id` 或 `lab_id` 声明 MySQL 自增。导入时应先确定编号，先写入用户和实验室，再写入授权和设备。这三张业务表的外键未设级联删除。移除访问权时只删除对应授权行。

## 3. 给设备与报警模块的映射

以下对应[默认样例](../../database/sample.json)和空库首次初始化后的编号。其他数据库需要按编码查主键，不能把样例编号写死在接口或模拟器中。

| lab_id | lab_code | lab_name | 设备 | 授权用户 |
|---:|---|---|---|---|
| 1 | A101 | 计算机实验室 | D001、D002、D003 | 管理员 1、教师 2 |
| 2 | A102 | 网络实验室 | D004、D005 | 管理员 1 |
| 3 | B201 | 电子实验室 | D006 | 管理员 1 |

- **2 号**　监测状态接口的 `labs[].id` 和 `devices[].lab` 均对应 `lab_code`。后端将 A101 解析为整数 1，再写入 `devices.lab_id`。一间实验室可以没有设备，每台设备必须归属一间实验室。参见[设备与任务局部模型](../member-02/02_数据库模型设计_wjy.md)。
- **3 号**　`alarm_events.confirmed_by` 与 `closed_by` 各自引用 `users.user_id`，初始均可为空。每位用户可确认或关闭多次不同事件，每次事件至多有一位确认人和一位关闭人。查询两次连接用户表时分别使用别名，并用左连接保留待处理事件。

## 4. 联调查询

**按教师编号查可见房间和设备。** 从授权表开始，保留已授权但暂时没有设备的实验室。示例中的 2 是测试用户编号，服务端实际使用经身份校验得到的参数。

```sql
SELECT l.lab_id, l.lab_code, l.lab_name, d.device_id
FROM user_labs AS ul
JOIN labs AS l ON l.lab_id = ul.lab_id
LEFT JOIN devices AS d ON d.lab_id = l.lab_id
WHERE ul.user_id = 2
ORDER BY l.lab_id, d.device_id;
```

默认数据应返回 A101 的三行设备记录。换成用户 1，应返回三个房间的六行记录。若统计每个房间的设备数量，应使用 `COUNT(d.device_id)`，使没有设备的房间计为 0。

**索引取舍**　按用户找实验室可利用联合主键 `(user_id, lab_id)` 的左侧字段。按业务编码找房间已有唯一约束。若频繁按房间反查用户，先检查 MySQL 已有的外键索引和执行计划，再决定是否增加索引。当前没有实测性能结论。

## 5. 物理设计和服务端辅助表

MySQL 演示库采用 utf8mb4。业务表使用整数用户与实验室主键，按业务编码查房间走唯一索引。授权表联合主键支持按用户查询和去重。[实测计划](evidence/01_mysql_tzt.txt)显示授权表按主键左侧字段访问，随后按实验室主键查房间。

[服务端认证脚本](../../database/mysql/number_1/05_auth_tzt.sql)单独创建两张辅助表，不改变八张业务表及浏览器导入模板。

| 表 | 字段与约束 | 用途 |
|---|---|---|
| auth_credentials | user_id 为主键并引用 users，password_hash 非空，can_manage 与 active 只能为 0 或 1 | 每名用户至多一份凭据，目录管理和账号启用分开控制 |
| auth_sessions | token_hash 为主键，user_id 引用 auth_credentials，expires_ms 为到期毫秒数 | 同一账号可建立多个会话。删除凭据时级联清理会话 |

仅用浏览器模板或脱敏样例交接。含凭据和会话的后端数据库不得作为网页模板分发。
