# D001 温湿度读写验证记录

2 号模块 · 2026-12-15 · Windows 本地独立测试实例

**结论**　从项目样例提取 D001 的七组温湿度，在 Apache IoTDB 1.3.7 树模型中实际写入并通过 CLI 查回。时间、顺序和 14 个数值与样例一致。验证范围为 IoTDB 单机存储和读取。未经过网页、FastAPI、REST V2 或 MySQL，不能据此判定完整 S01 通过。

## 1　测试条件

| 项目 | 实际配置 |
|---|---|
| 软件 | JDK 21.0.10，Apache IoTDB 1.3.7，构建号 43db8fb |
| 安装包 | [Apache 官方发布目录](https://downloads.apache.org/iotdb/1.3.7/) 的 apache-iotdb-1.3.7-all-bin.zip，110706187 字节，与同目录 SHA-512 一致 |
| 拓扑 | 一个 ConfigNode、一个 DataNode，回环地址 127.0.0.1，CLI 端口 6667 |
| 采样窗口 | 北京时间 2026-12-14 [10:00,10:07)，毫秒 [1797213600000,1797214020000) |
| 样例来源 | [sample.json](../../database/sample.json) 中 D001 的最后 7 个时刻，未导入事件表 |

首次运行时默认共识目录出现不可写错误，重试仍未完成选主。另解压到空目录，在单节点、单副本条件下为 conf/iotdb-system.properties 设置以下三项再启动。不要在已有数据的实例上切换共识配置。此测试不覆盖多副本故障恢复。

```properties
config_node_consensus_protocol_class=org.apache.iotdb.consensus.simple.SimpleConsensus
schema_region_consensus_protocol_class=org.apache.iotdb.consensus.simple.SimpleConsensus
data_region_consensus_protocol_class=org.apache.iotdb.consensus.simple.SimpleConsensus
```

## 2　复核步骤

1. 在独立空实例中先启动 ConfigNode，待其就绪再启动 DataNode，使用 CLI 连接本机 6667。测试结束后关闭两个节点。避免向已导入示例的共享实例写入同一路径与时间戳。
2. 执行 [01_init.sql](../../database/iotdb/01_init.sql) 的建库语句。确认启用自动建序列，再按顺序执行 [02_s01_wjy.sql](../../database/iotdb/02_s01_wjy.sql) 的写入、窗口查询和元数据查询。该文件整理自实测语句，不含清库命令。
3. 核对返回行数、起止时间、温湿度列以及类型。下表保留实际返回顺序，日期和毫秒部分相同，故只显示时分。

| 北京时间 | temperature（°C） | humidity（%） |
|---|---:|---:|
| 10:00 | 25.1 | 65.2 |
| 10:01 | 31.2 | 65.0 |
| 10:02 | 30.0 | 65.1 |
| 10:03 | 31.4 | 64.8 |
| 10:04 | 32.1 | 64.2 |
| 10:05 | 29.5 | 64.7 |
| 10:06 | 26.0 | 65.1 |

实测 SHOW TIMESERIES 返回如下两条序列。编码和压缩为本次环境实际结果，未做不同编码间的性能比较。

| 路径 | 类型 | 编码 | 压缩 |
|---|---|---|---|
| root.campus.D001.temperature | DOUBLE | GORILLA | LZ4 |
| root.campus.D001.humidity | DOUBLE | GORILLA | LZ4 |

## 3　与下一轮联调的区别

按模拟上限 30.0 °C 手算，严格超限点为 10:01、10:03、10:04，形成两次事件。下一轮要用独立空环境，经 POST /api/samples 发送相同七包，核对 REST 曲线、MySQL 事件及任务进度。不要提前执行本次的 INSERT，否则会把重复点处理与首次生成混在一起。另需增加恰好 10:07 的测试点，独立证明上界被排除。
