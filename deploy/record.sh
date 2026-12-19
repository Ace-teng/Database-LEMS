#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
sh deploy/credentials.sh
export WEB_PORT=5174 API_PORT=8001 VIEW_PORT=8013
docker compose -p lems-record "$@"
