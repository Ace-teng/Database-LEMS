#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
export PATH="/Applications/Docker.app/Contents/Resources/bin:$PATH"
sh deploy/record.sh up -d --wait
sh deploy/record.sh up -d --no-deps viewer
open http://127.0.0.1:5174
open http://127.0.0.1:8013
