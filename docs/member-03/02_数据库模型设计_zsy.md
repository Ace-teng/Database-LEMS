# 报警规则与事件

[需求分析](01_需求分析_zsy.md) 中的 A01 管理当前规则，A02 至 A05 记录每次异常和处置。规则可以先于事件存在，一条规则可以先后触发多次报警。A06 和 A07 通过任务、设备和房间授权查询事件。

![局部 E-R 图及关系模式](02_报警模块ER图_zsy.png)

[可编辑图](02_报警模块ER图_zsy.drawio) · [公共建表脚本](../../database/mysql/01_schema.sql)

## 1　从联系到外键

|联系|参与约束|关系模式|
|---|---|---|
|监测任务配置规则|任务可暂不设规则，每条规则只属于一个任务|alarm_rules.task_id 非空且唯一，引用 monitoring_tasks.task_id|
|规则触发事件|一条规则可以从未触发，也可以先后触发多次|alarm_events.rule_id 非空，引用 alarm_rules.rule_id。规则与触发时刻组合唯一|
|用户确认、关闭事件|每个操作至多一人，允许不同人分别处理多条事件|confirmed_by 和 closed_by 各自引用 users.user_id，与对应时间同时为空或同时有值|

“触发”是一对多联系，事件侧的规则外键已经能确定所属规则，无需再建一张联系表。确认和关闭是用户参与的两种不同联系，每条事件最多各有一名操作人。两个外键均可为空，查询时分别连接用户表。

## 2　数据字典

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

触发值必须严格高于触发时上限。恢复和确认时间不得早于触发时间，关闭时间不得早于恢复和确认时间。关闭时备注去除空格后不能为空。

### 写入和访问约束

- **首次触发**　同一规则在同一毫秒只能生成一条事件。不同毫秒的连续越限仍可能通过唯一性检查，因此 [上报接口](../../src/backend/main.py) 在 MySQL 事务中锁定设备关联记录，再查该规则有无未恢复事件。
- **确认与关闭**　服务端根据登录身份填写操作人。确认只更新尚未确认的记录，关闭只更新已确认、已恢复且未关闭的记录。重复请求不能覆盖首次操作。
- **访问范围**　沿事件、规则、监测任务、设备找到实验室，再用 user_labs 核对登录用户。只有具备管理员角色和房间授权的用户才能处置。

对应的外键、唯一性和检查约束见 [SQL 验证](03_SQL与索引验证_zsy.md)。

## 3　规范化分析

设未分解的关系 U(R,T,L,S,E,H,X) 每行记录一次事件及规则的当前配置。若 D001 的上限从 30 调到 32，所有明细都要更新当前上限，但两次触发快照必须保留 30。分开存储后只改一条规则，尚未触发的配置也可以独立保存。

记 R 为 rule_id，T 为 task_id，L 为当前上限，S 为规则启用标志，E 为 event_id，H 为 triggered_at，X 为其余事件属性（含触发值、快照、恢复时间和处置记录）。以下讨论固定数据库状态，处置字段允许尚未填写，均不作为决定因素。

|决定因素|函数依赖|依据|
|---|---|---|
|R|R → T,L,S|规则主键|
|T|T → R|任务引用非空且唯一|
|E|E → R,H,X|事件主键|
|R,H|RH → E|同一规则同一毫秒至多触发一次|

E 的闭包先得到 R,H,X，再由 R 推出 T,L,S。RH 和 TH 也都能推出 E 及其余属性。R 或 T 单独不能决定事件，H 单独不能确定规则。因此 U 的候选键为 E、RH、TH。所有列均为单值，但 L、S 对组合键 RH 只依赖 R，违反第二范式。历史快照不依赖 R 单列，因为不同次触发之间可以调限。

### 无损连接与保持依赖

分解为规则表 P(R,T,L,S) 与事件表 Q(E,R,H,X)。P ∩ Q = {R}，且 R → P。按二元分解的无损连接判据，对任一满足上述依赖的 U，πP(U) ⋈ πQ(U) = U。每条事件只匹配一行规则，因此重连不会多出伪元组。独立建表后可额外保存尚无事件的规则，展示全部规则时从规则侧左连接事件表。

前两条依赖在 P 内验证，后两条在 Q 内验证，原依赖集均可局部检查。P 的候选键为 R 和 T，Q 的候选键为 E 和 RH。按已列依赖，两表的非平凡依赖均由超键决定，满足 BCNF，也满足第三范式。
