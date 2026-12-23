#!/bin/sh
set -eu

if [ "$(id -u)" -ne 0 ]; then
    echo "请使用 sudo 运行：sudo sh tools/install_button_control.sh"
    exit 1
fi

SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
APP_DIR="$(CDPATH= cd -- "${SCRIPT_DIR}/.." && pwd)"
CONTROLLER="${APP_DIR}/tools/start_on_ps_key.py"
SERVICE_SRC="${APP_DIR}/systemd/guobao-button.service"
SERVICE_DST="/etc/systemd/system/guobao-button.service"

if [ ! -f "$CONTROLLER" ]; then
    echo "缺少 $CONTROLLER"
    exit 1
fi
if [ ! -f "$SERVICE_SRC" ]; then
    echo "缺少 $SERVICE_SRC"
    exit 1
fi

chmod 755 "$CONTROLLER"

systemctl disable --now guobao-eyes 2>/dev/null || true
pkill -f "python3 -m guobao_eyes.app" 2>/dev/null || true

cp "$SERVICE_SRC" "$SERVICE_DST"
systemctl daemon-reload
systemctl enable --now guobao-button.service

echo
echo "按键控制已安装并在后台运行。"
echo "第一次按 SW3：打开摄像头和识别。"
echo "第二次按 SW3：关闭摄像头和播报。"
echo "以后开机自动等待按键，不需要再打开 MobaXterm。"
