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

|关系|字段及含义|
|---|---|
|alarm_rules|rule_id 自增整数主键，task_id 整数候选键引用任务，upper_limit 双精度上限，enabled 整数 0/1|
|alarm_events|event_id 自增整数主键，rule_id 整数外键，triggered_at 触发毫秒，规则与触发时间组成备用键（rule_id, triggered_at）|
|触发快照|measured_value 与 threshold_at_event 均为双精度，前者必须大于后者。后续调限不能改写历史|
|处置|recovered_at、confirmed_at、closed_at 为可空 BIGINT 毫秒，triggered_at 同类型非空。confirmed_by、closed_by 为可空整数，分别与对应时间成对出现。handling_note 为非空 VARCHAR(500)，默认空串|

## 规范化分析

按课件 DB_Ch6-1，字段均为单值，满足第一范式。事件的触发值、阈值与处置事实依赖完整的规则与时刻组合，单一时刻可能有多个规则触发，同一规则也可多次触发，故不存在非主属性对该组合键的部分依赖。规则候选键均为单列，两表满足第二范式。任务属性及人员名称留在原表，避免非主属性之间的传递依赖，满足第三范式。

规则的两个候选键各自决定其余属性。事件编号或规则与触发时刻组合决定整条事件，规则编号单独无法决定历史阈值。按当前业务依赖，两表非平凡函数依赖的决定因素均为超键，满足 BCNF。设备、实验室和用户名称经连接获取，避免重复维护。

服务端按用户授权实验室限定查询与操作，角色权限待 1 号核定。关闭须已确认、已恢复、备注去空白后非空，关闭时间不早于两者。现有唯一键仅防同规则同毫秒重复，需后端按任务串行复查未恢复事件。未恢复时禁止调限或停用，暂停采集排空积压后须再次检查。

## 查询与物理设计

按课件第 3 章连接和聚合、第 4 章查询优化、第 6 章物理设计。以下为授权单实验室统计草案，参数依次为起止毫秒和实验室整数主键。时间过滤放在外连接条件中以保留零报警设备。

```sql
SELECT d.device_id, COUNT(e.event_id) AS new_events
FROM devices d
LEFT JOIN monitoring_tasks t ON t.device_id=d.device_id
LEFT JOIN alarm_rules r ON r.task_id=t.task_id
LEFT JOIN alarm_events e ON e.rule_id=r.rule_id
 AND e.triggered_at >= ? AND e.triggered_at < ?
WHERE d.lab_id=?
GROUP BY d.device_id;
```

另两项查询为跨窗口待办明细和按规则回查触发与恢复历史。待办按 closed_at IS NULL，待确认和未恢复分别判断 confirmed_at、recovered_at 为空，三项可重叠。历史查询先用已有唯一索引 (rule_id, triggered_at)。在隔离 MySQL 测试库对按规则筛未关闭并按触发时间排序的查询，比较添加 (rule_id, closed_at, triggered_at) 前后 EXPLAIN 的 key、rows、Extra 及实际耗时，记录数据量和未关闭比例，再决定是否保留。


补充约束说明：两表自增键及其他未标可空的字段均非空，规则启用默认值为 1。恢复和确认时间不能早于触发。确认人和关闭人均引用 users.user_id。每个任务最多一条规则，每条规则可无事件。上述约束不保证同一规则同时最多存在一条未恢复事件，需由写入事务保证。
