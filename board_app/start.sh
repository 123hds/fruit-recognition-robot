#!/bin/sh
# 无串口依赖的直接启动脚本。
# 用法：sh start.sh [相机编号]；不写编号时默认使用 0。
set -eu

APP_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
SOURCE="${1:-0}"

cd "${APP_DIR}"
exec python3 -m guobao_eyes.app \
  --source "${SOURCE}" \
  --backend heuristic \
  --port none

