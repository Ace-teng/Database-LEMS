# 数据库脚本执行顺序

交付版按根目录 README.md 启动即可。以下顺序用于核对，不需重复手工执行。

| 顺序 | 脚本 | 作用 |
|---|---|---|
| 1 | mysql/01_schema.sql | 创建八张业务表和完整性约束 |
| 2 | mysql/number_1/01_init_data_tzt.sql | 用户、实验室及授权 |
| 3 | mysql/number_2/01_init_wjy.sql | 设备、指标、监测任务 |
| 4 | mysql/number_3/01_报警初始化_zsy.sql | 为温度任务创建规则 |
| 5 | mysql/number_1/05_auth_tzt.sql | 服务启动时创建身份认证辅助表 |
| 6 | iotdb/01_init.sql | 在空库建立 root.campus，deploy/start.py 已自动检查与创建 |
| 7 | deploy/day.py 或 deploy/replay.py（源码根目录下） | 分别用于全天实验或独立七点实验。写入接口同时推进任务、判定报警 |

IoTDB 树模型按 root.campus.设备编号.temperature 和 humidity 写入 DOUBLE，时间精度为毫秒。iotdb/02_s01_wjy.sql 用于独立时序库读写练习，不能再预写到 API 联调库。sensor_simulator_wjy.py 是支持保存进度的独立客户端。iotdb/03_history.sql 给出全天实验中 D002 的半小时查询。

用户、授权及监测任务的增删改查示例见 number_1、number_2 的 02 和 03 文件。报警模块的 05、06、07 分别为统计、未关闭事件和处置历史。按文件内说明选择参数和前提数据。独立预置事件 01b、修改数据的练习、约束反例及 04_索引对比_zsy.sql 仅供一次性实验库，禁止将整个目录批量导入。索引实验会生成一万条记录并执行 DDL。
