#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
export PATH="/Applications/Docker.app/Contents/Resources/bin:$PATH"
docker compose up -d --no-deps viewer
curl -fsS --retry 8 --retry-connrefused --retry-delay 1 http://127.0.0.1:8012/ -o /dev/null
open http://127.0.0.1:8012/
