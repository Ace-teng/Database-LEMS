# 报警模块数据库设计

## 局部 E-R 图与关系转换

依据[统一 MySQL 模式](../../database/mysql/01_schema.sql)。任务和用户是外部实体，分别由 2 号、1 号维护。

```mermaid
erDiagram
  monitoring_tasks ||--o| alarm_rules : configures
  alarm_rules ||--o{ alarm_events : triggers
  users |o--o{ alarm_events : confirms
  users |o--o{ alarm_events : closes
```

按课件第 6 章转换。任务与规则的一对一联系由规则侧非空唯一外键实现，允许任务暂时无规则。一对多联系将规则键放到事件侧，每条事件必须归属一条规则。确认和关闭各用一个可空用户外键，分别标识操作者。

## 数据字典

时间字段均为 Unix 毫秒，页面以北京时间显示。

### alarm_rules

|字段|定义|允许空值|含义|
|---|---|---|---|
|rule_id|INTEGER PRIMARY KEY AUTO_INCREMENT|否|规则编号|
|task_id|INTEGER NOT NULL UNIQUE|否|监测任务|
|upper_limit|DOUBLE NOT NULL|否|当前上限|
|enabled|INTEGER NOT NULL DEFAULT 1 CHECK (enabled IN (0,1))|否|启用标志|

### alarm_events

|字段|定义|允许空值|含义|
|---|---|---|---|
|event_id|INTEGER PRIMARY KEY AUTO_INCREMENT|否|事件编号|
|rule_id|INTEGER NOT NULL|否|所属规则|
|triggered_at|BIGINT NOT NULL|否|首次超限时刻|
|measured_value|DOUBLE NOT NULL|否|首次触发读数|
|threshold_at_event|DOUBLE NOT NULL|否|触发时上限|
|recovered_at|BIGINT|是|首次恢复时刻|
|confirmed_by|INTEGER|是|确认用户|
|confirmed_at|BIGINT|是|确认时刻|
|closed_by|INTEGER|是|关闭用户|
|closed_at|BIGINT|是|关闭时刻|
|handling_note|VARCHAR(500) NOT NULL DEFAULT ''|否|处置备注|

规则的 task_id 引用 monitoring_tasks.task_id，事件的 rule_id 引用 alarm_rules.rule_id。事件的 (rule_id, triggered_at) 唯一。首次超限读数必须严格高于触发时上限，调限不能覆盖历史快照。

## 规范化分析

按课件 DB_Ch6-1，字段均为单值，满足第一范式。事件的触发值、阈值与处置事实依赖完整的规则与时刻组合，单一时刻可能有多个规则触发，同一规则也可多次触发，故不存在非主属性对该组合键的部分依赖。规则候选键均为单列，两表满足第二范式。任务属性及人员名称留在原表，避免非主属性之间的传递依赖，满足第三范式。

规则的两个候选键各自决定其余属性。事件编号或规则与触发时刻组合决定整条事件，规则编号单独无法决定历史阈值。按当前业务依赖，两表非平凡函数依赖的决定因素均为超键，满足 BCNF。设备、实验室和用户名称经连接获取，避免重复维护。

服务端按用户授权实验室限定查询与操作，角色权限待 1 号核定。关闭须已确认、已恢复、备注去空白后非空，关闭时间不早于两者。现有唯一键仅防同规则同毫秒重复，需后端按任务串行复查未恢复事件。未恢复时禁止调限或停用，暂停采集排空积压后须再次检查。

## 查询与物理设计

按课件第 3 章连接和聚合、第 4 章查询优化、第 6 章物理设计。[按设备统计新发事件](event_counts.sql) 先连接 user_labs 限定授权范围，再把时间条件放在外连接中保留零报警设备。详见 [查询实测](06_alarm_validation.md)。

另两项查询为跨窗口待办明细和按规则回查触发与恢复历史。待办按 closed_at IS NULL，待确认和未恢复分别判断 confirmed_at、recovered_at 为空，三项可重叠。历史查询先用已有唯一索引 (rule_id, triggered_at)。在隔离 MySQL 测试库对按规则筛未关闭并按触发时间排序的查询，比较添加 (rule_id, closed_at, triggered_at) 前后 EXPLAIN 的 key、rows、Extra 及实际耗时，记录数据量和未关闭比例，再决定是否保留。


恢复和确认时间不能早于触发。确认人和关闭人均引用 users.user_id。每个任务最多一条规则，每条规则可无事件。上述约束不保证同一规则同时最多存在一条未恢复事件，需由写入事务保证。
