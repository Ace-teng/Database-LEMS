# 独立七点实验的部署说明

复现全天数据与录屏请用 [项目运行说明](../README.md) 第一节。下文只适用于 lems 项目，使用另一组端口和数据卷。

打开 Docker Desktop，等左下角显示 Engine running。在项目根目录执行以下命令。首次构建需要联网，脚本使用 OpenSSL 生成本机密码。

```sh
sh deploy/setup.sh
```

## 连接双库

1. 打开 http://127.0.0.1:5173 ，点击右上角「演示模式」。
2. 服务地址填 `http://127.0.0.1:8000`，登录方式选「个人账号」。
3. 用户名填「管理员」或「教师」。在根目录的 `.env` 中分别查看 `LEMS_OWNER_PASSWORD` 或 `LEMS_TEACHER_PASSWORD` 等号右侧的初始密码。登录后确认页面显示「已连接」。

请保留本机的 `.env`，不要分享。账号仅在首次初始化时创建，编辑文件不会重置已有账号密码。数据库使用独立数据卷，不读取本机原有数据库。IoTDB 使用镜像默认凭据，仅供本地课程演示，两个数据库端口都没有映射到宿主机。

## 可选的示例采样

仅在 D001 无数据且保持初始配置时执行一次。

```sh
docker compose exec -T backend python -m deploy.replay
```

脚本通过后端提交模拟温湿度，并确认、关闭第一条报警。刷新页面，在「采样记录」与「报警事件」中核对 D001。北京时间 2026-12-14 10:00 至 10:07（不含结束时刻）应有 7 组采样、2 次报警，其中 1 次待确认。脚本结束后不会持续采样。

## 日常使用

- 查看状态用 `docker compose ps`。
- 暂停用 `docker compose stop`，恢复用 `docker compose up -d --wait`。
- 修改前后端代码后重新执行 `sh deploy/setup.sh`。MySQL 初始化脚本只在空数据卷上执行。
- 请勿执行 `docker compose down -v`，该命令会删除项目数据库卷。

## 录屏时查看双库（可选）

先启动 lems 主项目。Mac 上双击 deploy/viewer.command，或在项目根目录运行 `docker compose up -d --no-deps viewer`，打开 http://127.0.0.1:8012 。查看器复用本机 lems-backend 镜像，仅读取预设查询，不提供账号凭据或任意 SQL 执行功能。本机用户无需登录即可查看课程数据。录制结束可运行 `docker compose stop viewer`。

“双库对照”默认选择 D002，顶部显示所选测点最近一条报警。页面在前台每 3 秒查询一次。MySQL 表最多显示 100 行，IoTDB 按设备和时间区间过滤后每页显示 10 组。七组样例请选 D001。
