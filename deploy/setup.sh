#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
sh deploy/credentials.sh
docker compose up -d --build --wait --wait-timeout 240
echo '网页 http://127.0.0.1:5173  服务地址 http://127.0.0.1:8000'
echo '首次登录的管理员和教师密码见本机 .env 文件中的 LEMS_OWNER_PASSWORD 和 LEMS_TEACHER_PASSWORD'
