# LEMS · 校园实验室环境监测系统

[全局测试材料与复核入口](docs/verification/) · [在线演示](https://ace-teng.github.io/Database-LEMS/) · [数据库脚本](database/) · [开发指南](guides/development-guide.pdf)

教师交接时，室温可能已经正常，但前一次超限仍待核查。系统按连续超限时段建立事件，分别保存首次观测到恢复、人工确认和关闭的时间。MySQL 管理授权、设备、任务、规则及事件，Apache IoTDB 保存温湿度。数据均来自模拟采样。

## 一、从空库复现全天双库实验

在含有 compose.yaml 的目录打开终端。已验证 macOS、Docker Desktop（Compose v2）、POSIX sh 和 OpenSSL。首次构建需联网。容器内为 Python 3.12、FastAPI、Node.js 22 构建的 Vue 3、Nginx、MySQL 8.0.43 及 Apache IoTDB 1.3.7。Python 依赖见 src/backend/requirements.txt，前端使用 src/frontend/package-lock.json 和 npm ci。无需在宿主机安装数据库。

```sh
sh deploy/record.sh up -d --build --wait
sh deploy/record.sh up -d --no-deps viewer
sh deploy/record.sh exec -T backend python -m deploy.day
sh deploy/record.sh exec -T backend python - < tests/verify_record.py
```

前两条命令建立独立项目 lems-record。第三条按模拟时间逐点上报 2026 年 12 月 15 日的温湿度，等待输出 Verified。脚本在固定数据集上支持按前缀重跑，已有额外现场采样时跳过第三条，只运行第四条核验。请在初次生成结束后再手动采样。完整初始化需要几分钟。七点样例与全天样例分库运行，不能叠加初始化。

1. 打开 http://127.0.0.1:5174 ，点右上角「演示模式」，地址为 http://127.0.0.1:8001 。选择个人账号。管理员和教师的用户名分别为“管理员”和“教师”。初始密码在本机自动生成的隐藏文件 .env 中，分别对应 LEMS_OWNER_PASSWORD 和 LEMS_TEACHER_PASSWORD。妥善保留该文件，不随源码分发。初始密码仅在首次建库时写入。
2. 登录后确认“已连接”和 MySQL + IoTDB。独立网页演示使用浏览器内置样例，不能作为双库验证。静态网站无法代替本机后端。
3. 在采样记录选 A101、D002，北京时间 2026-12-15 01:30 至 02:00，查询并导出 CSV。应有 30 行，01:38 触发，01:42 恢复。区间包含起点，不含终点。
4. 在报警事件查询 12 月 15 日零时至次日零时。D004、D002、D006、D003、D005、D001 依次为 8、6、5、4、2、0 次。当天总计 25 次。当天之后的新采样不影响这一统计。
5. 可选只读查看器 http://127.0.0.1:8013 可查看业务表、时序读数、温度聚合和 SQL。仅作本机课程核验，无登录隔离，任何本机用户均可读取业务数据。只用模拟资料，勿对外转发端口。教师权限仅在应用和业务 API 验证。查看器的时间筛选仅作用于 IoTDB。
6. 设备管理可添加、编辑和删除无历史设备。模拟采样可单次提交，也可选「开始连续演练」，按当前上限写入六组数据。停止后已写入的点保留。未恢复时不能停用或修改上限。确认与恢复均完成后填写处置备注方可关闭。

## 二、重启和排查

```sh
sh deploy/record.sh --profile viewer ps -a
sh deploy/record.sh logs --tail 40 backend
sh deploy/record.sh --profile viewer stop
sh deploy/record.sh up -d --wait
sh deploy/record.sh up -d --no-deps viewer
```

Mac 也可运行 sh deploy/record.command 打开已初始化环境。重启不会重复填充样例。不要使用 down -v 删除数据卷。若登录失败，核对端口组合和密码是否属于本数据卷。若页面显示历史读数过期，切换到指定日期查询或提交当前采样。MySQL 和 IoTDB 没有映射宿主机端口，IoTDB 使用镜像内部默认凭据，适用范围限本机实验。

## 三、独立的七组边界测试

七组边界实验使用另一项目 lems。在其空库依次执行以下命令，已有 D001 读数时不重复导入。

```sh
sh deploy/setup.sh
docker compose exec -T backend python -m deploy.replay
docker compose up -d --no-deps viewer
```

网页、接口、查看器分别为本机 5173、8000、8012 端口。查询 D001 在 2026-12-14 10:00 至 10:07 的数据。七组读数中三个点超限，生成两次事件，其中一次待确认。只需复验全天数据时可以省略整个第三节。

## 四、实现与测试入口

- [数据库执行顺序](database/README.md)及 [容器部署说明](deploy/README.md)。
- src/backend/main.py 实现采样、报警与区间查询。storage.py 负责双库访问，accounts.py 维护认证和授权。src/frontend/src 包含页面、曲线和 CSV 导出逻辑。
- 可选本机回归测试使用独立 Python 虚拟环境。在根目录执行 python -m pip install -r src/backend/requirements-dev.txt 和 python -m unittest discover -s tests。默认隔离 SQLite，不能替代上述双库验收。
- 系统支持按设备整体启停和有序成对采样，单次历史查询上限 3000 组。两库分别提交，失败后需先原样重发同一时间点，不承诺分布式原子性或完全自动恢复。

## 五、小组分工

田志腾负责用户、实验室、授权与设备设计，以及后端和部署整合。吴嘉莹负责监测任务、指标、时序建模和模拟采样。曾思瑶负责报警规则、事件、统计查询、索引对照及前端。各成员共同参与需求分析、整体建模与联调。
