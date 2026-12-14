# 设备与监测任务｜概念结构、逻辑结构与存储设计

2 号模块 · 评审稿 v0.2 · 对应阶段 04–08
[需求与边界](01_需求分析_wjy.md) · [跨库映射与验收](03_联调与验收计划_wjy.md)

## 1　从业务事实识别对象

在 A101，D001 的温度和湿度可以同时产生读数。温度也可由 D002 采集。因此设备和指标之间是多对多联系。采样周期属于具体的设备与指标组合。把周期直接挂在设备上，无法表示同设备的两个指标按不同周期采样；挂在指标上，则强制所有设备采用同一周期。

一项采集配置还可以停用、恢复、保留处理进度，并被报警规则独立引用。将这一联系建模为**监测任务**，保留设备与指标组合的唯一性。实验室归属由设备确定，任务无需再保存实验室号。

### 局部概念图

左右边界实体 LAB、RULE 分别由 1 号、3 号维护。图中 PK 标识业务对象，具体存储类型见后文。每一端的小圆代表允许零次。

```mermaid
erDiagram
    LAB ||--o{ DEVICE : "固定安装"
    DEVICE ||--o{ TASK : "承担"
    METRIC ||--o{ TASK : "指定指标"
    TASK ||--o| RULE : "可配置"
    LAB {
        id lab_id PK
    }
    DEVICE {
        id device_id PK
        text device_name
        flag enabled
    }
    METRIC {
        id metric_id PK
        text metric_code UK
        text metric_name
        text unit
    }
    TASK {
        id task_id PK
        number interval_s
        flag enabled
        time last_ms
    }
    RULE {
        id rule_id PK
    }
```

| 联系 | 正反两个方向的验证 | 关系模式转换 |
|---|---|---|
| 实验室安装设备 | 允许空实验室。每台设备必须属于且只属于一个实验室 | devices 端增加非空 lab_id 外键 |
| 设备承担任务 | 刚登记的设备可无任务。每项任务只对应一台设备 | monitoring_tasks 端增加非空 device_id 外键 |
| 指标指定任务 | 指标可预先登记。每项任务必须测一种指标 | monitoring_tasks 端增加非空 metric_id 外键，设备号和指标号联合唯一 |
| 任务配置规则 | 湿度可没有规则。每条规则仅绑定一个任务，任务最多一条规则 | 3 号在 alarm_rules 设置非空、唯一的 task_id 外键 |

## 2　逻辑关系与数据字典

```text
devices(device_id, lab_id, device_name, enabled)
metrics(metric_id, metric_code, metric_name, unit)
monitoring_tasks(task_id, device_id, metric_id, interval_s, enabled, last_ms)
```

字段已按 [0685a62 的 DDL](../../database/mysql/01_schema.sql) 校对。表中业务限制仍需在应用与数据库分别验证。设备类型、安装日期出现在早期指南示例中，现有样例不提供，暂不作为必填项。

| 表与属性 | 建议 MySQL 类型 | 空值、键与值域 | 含义与来源 |
|---|---|---|---|
| devices.device_id | VARCHAR(32) | PK，非空 | 设备稳定编号，如 D001。接口允许英文字母开头，后接英文字母、数字或下划线 |
| devices.lab_id | INT | 非空 FK → labs | 1 号的实验室标识。样例 A101 若为业务码，导入时先查主键 |
| devices.device_name | VARCHAR(32) | 非空、非空白，可重名 | 管理员维护的展示名，如前排测点 |
| devices.enabled | INT | 非空，仅 0 或 1 | 设备总开关，在线与否另行计算 |
| metrics.metric_id | INT | PK，非空 | 内部编号 |
| metrics.metric_code | VARCHAR(32) | 非空 UNIQUE | temperature 或 humidity，建议小写字母开头，后接小写字母、数字或下划线 |
| metrics.metric_name | VARCHAR(32) | 非空、非空白 | 温度、相对湿度 |
| metrics.unit | VARCHAR(16) | 非空 | °C、%。历史数值不随展示名改变 |
| monitoring_tasks.task_id | INT | PK，非空 | 任务号，供规则引用。AUTO_INCREMENT，由数据库分配 |
| monitoring_tasks.device_id | VARCHAR(32) | 非空 FK → devices | 固定采样设备 |
| monitoring_tasks.metric_id | INT | 非空 FK → metrics | 任务测量对象 |
| monitoring_tasks.interval_s | INT | 非空，正整数，默认 60 | 预期采样周期，S01 为 60 秒 |
| monitoring_tasks.enabled | INT | 非空，仅 0 或 1 | 任务开关。即使任务开启，设备停用时也不接收新点 |
| monitoring_tasks.last_ms | BIGINT | 初始 NULL | 最近一次成功完成业务处理的采样时刻。Unix 毫秒，北京时间展示。当前按设备一起更新，目标按任务更新 |

**额外约束**　monitoring_tasks 上设置 UNIQUE(device_id, metric_id)。用户通过显示名检索，跨库引用只用稳定编码。无论规则存在与否，成功处理的采样都应推进任务进度。任务处理进度不等于最近一次收到网络请求的时间。

**删除与变更**　建议核心引用使用 RESTRICT，避免级联删除历史。MySQL 外键不能发现 IoTDB 历史点。首版建议禁止直接修改已注册设备号与路径编码。设备物理删除只开放给无关联、从未进入采集流程的测试设备，先阻止并发新建任务并核查历史，时序库不可读时拒绝删除。已有采样的任务仅停用，设备与指标不可改绑。

## 3　规范化推导

假设管理员用一张配置清单管理采集。以下只分析这张表的投影，不包含授权与事件。D 设备号，M 指标号，N 设备名，L 实验室号，B 实验室名，T 指标名，U 单位，P 周期，S 任务启用标志。

```text
R(D,M,N,L,B,T,U,P,S)
D  → N,L     固定设备只有一个当前名称与房间
L  → B       实验室编号决定房间名称
M  → T,U     指标决定其名称与标准单位
DM → P,S     一个设备指标组合对应一套任务配置
```

**候选键。** D⁺ = {D,N,L,B}，M⁺ = {M,T,U}，(DM)⁺ 覆盖全部九个属性。D、M 均未出现于依赖右侧，故在给定依赖下 DM 是唯一候选键。设备与指标名称可重复，不能根据样例中偶然的唯一性推断额外的键。

**异常。** 属性均取原子值，但 N、L 部分依赖 D，T、U 部分依赖 M，原表不满足 2NF。D → L → B 还构成传递依赖。给 D001 改名需要改温度和湿度两行，未配置任务的设备无法单独登记，删除最后一项任务可能丢失指标定义。

| 分解 | 取出的关系 | 余表 | 无损依据 |
|---|---|---|---|
| 1 | Lab(L,B) | R1(D,M,N,L,T,U,P,S) | 交集 L 决定 Lab |
| 2 | Device(D,N,L) | R2(D,M,T,U,P,S) | 交集 D 决定 Device |
| 3 | Metric(M,T,U) | Task(D,M,P,S) | 交集 M 决定 Metric |

每步二元分解的交集都决定一侧，故整体无损。四组原始依赖分别在单张表内可检查，依赖得到保持。上述投影中，非平凡函数依赖的决定因素均为超键，满足 BCNF。

**回到实际三张表。** 在仅有下列业务依赖及其推论时，三表也满足 BCNF。将来若允许设备调拨或同一组合并存多期任务，必须重新检查 D → L 和 DM 的唯一性。

| 实际关系 | 候选键 | 最小决定因素与其决定的事实 |
|---|---|---|
| devices | device_id | 设备号决定实验室、设备名和启用标志 |
| metrics | metric_id、metric_code 各自是键 | 任一键都决定另一键、名称和单位 |
| monitoring_tasks | task_id、(device_id, metric_id) | 两个键互相决定，分别决定周期、任务开关和处理进度 |

## 4　物理存储与时序模型

原型通过 IoTDB REST 访问树模型。[初始化脚本](../../database/iotdb/01_init.sql)创建 root.campus，写入时依赖自动建序列。部署时须核实 REST 开启、时间精度、自动建序列与 DOUBLE 类型。当前 series 读取最近最多 3000 个成对点或指定时刻；任一列缺失会过滤整行。下表的独立最新值与任意区间查询属于目标行为。

配置、外键与事务进度建议使用 MySQL InnoDB。按设备和指标解析任务时复用组合唯一索引。按实验室列设备先检查 lab_id 的现有外键索引，待实测执行计划后再决定是否追加联合索引。不要为了索引实验重复创建相同前缀。

采用指南中的 IoTDB 树模型。设备节点为 root.campus.D001，下挂 temperature 和 humidity。设备和指标编码由服务端从已授权的关系数据生成，避免把房间或展示名写进路径。设备 D001 在时刻 t 的温湿度是两个序列各一个值。

| 读写需求 | 建议设计 | 边界检查 |
|---|---|---|
| 按分钟追加 | 统一 Unix 毫秒，按原单位直接写入两个 DOUBLE 测点，与 storage.write_points 一致 | 原值 30.0 不超限、31.2 超限，禁止放大 10 倍 |
| 最近值 | 每项任务独立取最后一个有效点，返回值及原时间 | 湿度有新值不能让过期温度恢复在线 |
| 事件曲线 | 授权后按设备、指标和 [start,end) 范围读取，升序返回 | 返回已有点，不以 0 填缺测；读取失败另报错 |
| 历史保存 | 首版保留全部课程样例，不自动过期 | 设备停用后仍能打开历史曲线 |

存储估算按实际任务周期求和。连续运行、无缺测时，每天约产生 Σ(86400 / 任务周期秒数) 个指标值。以 6 台设备、每台 2 项、60 秒周期为例，每天 17,280 个值，7 天 120,960 个值。该估算不代表当前样例规模或压缩后磁盘占用。部署时记录 IoTDB 版本、时间精度、编码、压缩配置与实测空间。
