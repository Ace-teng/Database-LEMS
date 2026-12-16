# 三人初始化顺序与双库页面验收

2026-12-16 · Windows · MySQL 8.0.43 · IoTDB 1.3.7 单机树模型（SimpleConsensus，REST V2）· Java 17 · FastAPI · Chrome

## 1　从空库运行

在同一个全新实验库按下列顺序执行。2 号脚本和模拟器取自 446e7ef，合并前可从下列固定链接获取。保留模拟器相对于 database/sample.json 的目录结构。

1. [公共表](../../database/mysql/01_schema.sql) 和 [1 号用户、房间与授权](../../database/mysql/number_1/01_init_data_tzt.sql)。
2. [2 号设备、指标和任务](https://github.com/Ace-teng/Database-LEMS/blob/446e7ef7c1d5662e8efab3804ab2c76e6238cf5c/database/mysql/number_2/01_init_wjy.sql)。全组只在此处写入这批基础数据。
3. [3 号温度规则](../../database/mysql/number_3/01_报警初始化_zsy.sql)。按设备编号和 temperature 查任务，只给 D001 至 D006 补缺失规则。若未返回六行，先查前置数据。现有规则不覆盖，重放前确认上限均为 30，任务及设备已启用。

实测将任务自增起点设为 41、规则起点设为 71，重复执行第 2、3 步两次，仍为 6 台设备、2 项指标、12 条任务、6 条规则、0 条事件。独立展示库另测重复预置、回滚、9 个约束反例和索引脚本，均符合预期。

|用途|完成上述步骤后|
|---|---|
|独立 SQL 展示|仅在隔离库执行 [01b 预置事件](../../database/mysql/number_3/01b_仅展示轮预置事件_zsy.sql)，再按 [实验说明](03_SQL与索引验证_zsy.md) 验证。|
|双库生成|跳过 01b、反例和索引实验。使用无历史、无进度的设备和空 IoTDB 测点，LEMS_SEED=0。不要提前导入七点。|

## 2　D001 生成轮

参照 [2 号启动说明](https://github.com/Ace-teng/Database-LEMS/blob/446e7ef7c1d5662e8efab3804ab2c76e6238cf5c/docs/member-02/06_双库联调_wjy.md) 配置数据库连接。此次直接使用已建立规则的 D001，不再调用新增设备。后端端口 8011，前端 5173。空认证表下模拟器和页面使用同一临时管理员令牌。已启用账号时，用登录会话令牌替代演示令牌。令牌不写入项目文件。每轮使用独立工作目录保存发送进度。

在仓库根目录安装后端依赖，运行以下命令。另开终端进入 src/frontend，依次执行 npm ci 和 npm run dev -- --host 127.0.0.1 --port 5173 --strictPort。打开 http://127.0.0.1:5173，点“演示模式”，连接 http://127.0.0.1:8011 。在仓库根目录另开终端运行 [模拟器](https://github.com/Ace-teng/Database-LEMS/blob/446e7ef7c1d5662e8efab3804ab2c76e6238cf5c/database/iotdb/sensor_simulator_wjy.py)。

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

## 3　页面核对

|页面|接口|核对内容|
|---|---|---|
|总览、设备|GET /api/state|只列授权房间，事件 value 和 limit 对应首次读数与阈值快照|
|报警事件|GET /api/statistics/alarms|排行覆盖全部授权房间，明细按当前房间筛选|
|采样记录|GET /api/monitoring/history|曲线与表格共用测点和区间，CSV 导出表格筛选结果。曲线参考线使用当前上限，事件详情使用触发时快照|
|事件详情|POST /api/events/{eid}/confirm 和 /close|管理员确认后填写备注关闭，教师可查看结果|

![关闭 B 前的授权范围排行](evidence/08_双库报警排行_zsy.png)
![D001 七组温湿度](evidence/09_双库历史曲线_zsy.png)

## 4　D002 重启与未关闭对照组

在 D001 两次均关闭后，将相同样例重放到 D002。首点通过接口提交，第二点单独调用存储层 write_points 写入 IoTDB。核实 MySQL 仍停在首点后强制结束 Uvicorn，再启动并原样补发第二点。第一次补发补建 A，再发返回 duplicate=true，仍只有一条事件。确认 A 但保留未关闭状态，发完余下五点后，A 和 B 均已恢复，未关闭 2、待确认 1、未恢复 0。该实验构造了两库进度不一致的状态，仅重启应用进程，未模拟数据库宕机或在途事务中断。

[双库执行记录](evidence/10_双库实测_zsy.txt) 包含初始化计数、两库查询结果、任务进度和重启后的待办统计。

## 5　账号权限复测

可单独运行 python -X utf8 -m src.backend.review_tzt 启动临时 SQLite 服务，与上述双库服务分开运行。用其临时账号登录，管理员处置后退出，教师重新登录，只能读到获授权房间的记录。以下为该轮截图。

[报警排行](evidence/01_报警排行_zsy.png) · [历史曲线](evidence/02_历史曲线_zsy.png) · [管理员确认前](evidence/03_确认前_zsy.png) · [教师复核](evidence/04_教师复核_zsy.png)

## 6　合并前复测

以主线 138058f、2 号 446e7ef 和本模块组成临时测试版本。SQLite 与 MySQL 各运行 19 项测试，均通过。双库环境下，D001 七分钟区间导出 7 条记录，切换到尚未重放的 D002 后无数据。撤销当前账号的全部房间授权，刷新后退出连接，返回演示模式。正式合并后仍需用最终版本复测。
