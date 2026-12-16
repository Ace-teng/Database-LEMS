# 三人初始化顺序与双库页面验收

2026-12-16 · Windows · MySQL 8.0.43 · IoTDB 1.3.7 单机树模型（SimpleConsensus，REST V2）· Java 17 · FastAPI · Chrome

## 从空库运行

在同一个全新实验库按下列顺序执行。2 号脚本和模拟器取自 446e7ef，合并前可从下列固定链接获取。保留模拟器相对于 database/sample.json 的目录结构。

1. [公共表](../../database/mysql/01_schema.sql) 和 [1 号用户、房间与授权](../../database/mysql/number_1/01_init_data_tzt.sql)。
2. [2 号设备、指标和任务](https://github.com/Ace-teng/Database-LEMS/blob/446e7ef7c1d5662e8efab3804ab2c76e6238cf5c/database/mysql/number_2/01_init_wjy.sql)。全组只在此处写入这批基础数据。
3. [3 号温度规则](../../database/mysql/number_3/01_报警初始化_zsy.sql)。按设备编号和 temperature 查任务，只给 D001 至 D006 补缺失规则。若未返回六行，先查前置数据。现有规则不覆盖，重放前确认上限均为 30，任务及设备已启用。

实测将任务自增起点设为 41、规则起点设为 71，重复执行第 2、3 步两次，仍为 6 台设备、2 项指标、12 条任务、6 条规则、0 条事件。独立展示库另测重复预置、回滚、9 个约束反例和索引脚本，均符合预期。

|用途|完成上述步骤后|
|---|---|
|独立 SQL 展示|仅在隔离库执行 [01b 预置事件](../../database/mysql/number_3/01b_仅展示轮预置事件_zsy.sql)，再按 [实验说明](10_MySQL与索引实验_zsy.md) 验证。|
|双库生成|跳过 01b、反例和索引实验。使用无历史、无进度的设备和空 IoTDB 测点，LEMS_SEED=0。不要提前导入七点。|

## D001 生成轮

参照 [2 号启动说明](https://github.com/Ace-teng/Database-LEMS/blob/446e7ef7c1d5662e8efab3804ab2c76e6238cf5c/docs/member-02/06_双库联调_wjy.md) 配置数据库连接。此次直接使用已建立规则的 D001，不再调用新增设备。后端端口 8011，前端 5173。空认证表下模拟器和页面使用同一临时管理员令牌。已启用账号时，用登录会话令牌替代演示令牌。令牌不入库。每轮使用独立工作目录保存发送进度。

在仓库根目录启动后端，另开终端运行 [模拟器](https://github.com/Ace-teng/Database-LEMS/blob/446e7ef7c1d5662e8efab3804ab2c76e6238cf5c/database/iotdb/sensor_simulator_wjy.py)。页面步骤见 [前端运行说明](11_页面联调与交接_zsy.md)。

```powershell
python -X utf8 -m uvicorn src.backend.main:app --host 127.0.0.1 --port 8011
```

```powershell
$sim = 'database/iotdb/sensor_simulator_wjy.py'
python -X utf8 $sim --port 8011 --device D001 --send --until 2
# 管理员确认 A，记录实际事件编号
python -X utf8 $sim --port 8011 --device D001 --send --until 3
# A 恢复后填写备注关闭，再重启后端，保留两个数据库及模拟器进度
python -X utf8 $sim --port 8011 --device D001 --send
```

北京时间 12 月 14 日 [10:00,10:07)，IoTDB 的 7 组温湿度与历史接口、样例逐点一致。MySQL 两条任务进度都是 1797213960000。A 在 31.2 ℃ 触发，30.0 ℃ 恢复。B 在 31.4 ℃ 触发，32.1 ℃ 持续，29.5 ℃ 恢复。两条快照均为 30 ℃。网页排行显示 D001 两次，其他设备零次。在网页确认并关闭 B，MySQL 查回备注“已核对七点温度记录”，未关闭数归零。

![关闭 B 前的授权范围排行](evidence/08_双库报警排行_zsy.png)
![D001 七组温湿度](evidence/09_双库历史曲线_zsy.png)

## D002 重启与未关闭对照组

在 D001 两次均关闭后，将相同样例重放到 D002。首点通过接口提交，第二点单独调用存储层 write_points 写入 IoTDB。核实 MySQL 仍停在首点后强制结束 Uvicorn，再启动并原样补发第二点。第一次补发补建 A，再发返回 duplicate=true，仍只有一条事件。确认 A 但保留未关闭状态，发完余下五点后，A 和 B 均已恢复，未关闭 2、待确认 1、未恢复 0。该实验构造了两库进度不一致的状态，仅重启应用进程，未模拟数据库宕机或在途事务中断。

[执行记录](evidence/10_双库实测_zsy.txt) 中初始化计数依次为设备、指标、任务、规则、事件。历史响应后两行依次为事件（触发毫秒、首值、上限、恢复毫秒、是否待确认、是否未关闭）及任务进度。另附关闭后的事件编号、确认人、关闭人、备注和 IoTDB 原始查询。
