#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
if [ ! -e .env ]; then
  umask 077
  (set -C
   for key in MYSQL_ROOT_PASSWORD MYSQL_PASSWORD LEMS_OWNER_PASSWORD LEMS_TEACHER_PASSWORD; do
     password=$(openssl rand -hex 12)
     printf '%s=%s\n' "$key" "$password"
   done > .env)
fi
