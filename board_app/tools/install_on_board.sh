#!/usr/bin/env bash
# 在果宝开发板的 Ubuntu 20.04 (aarch64) 上安装运行依赖。
# 不修改 project1 的 bitstream；只安装用户态程序。
set -euo pipefail

if [[ "$(id -u)" -ne 0 ]]; then
  echo "请使用 sudo 运行：sudo ./tools/install_on_board.sh"
  exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"

echo "[1/5] 安装系统依赖"
apt-get update
DEBIAN_FRONTEND=noninteractive apt-get install -y \
  python3 python3-pip python3-numpy python3-opencv python3-serial \
  v4l-utils usbutils alsa-utils espeak-ng ffmpeg curl git

echo "[2/5] 尝试安装 ONNX Runtime（失败时仍可用 heuristic）"
if ! python3 -c "import onnxruntime" >/dev/null 2>&1; then
  python3 -m pip install --no-cache-dir "onnxruntime>=1.13,<2" || {
    echo "提示：当前 Python/架构没有可用 ONNX Runtime wheel。"
    echo "     先使用 --backend heuristic；正式模型可改用已编译的 ORT 运行时。"
  }
fi

echo "[3/5] 检查目录并预生成固定语音"
mkdir -p "${APP_DIR}/models" "${APP_DIR}/runtime" "${APP_DIR}/assets/voices" /var/log/guobao
chmod +x "${APP_DIR}"/tools/*.sh
make_voice() {
  local file="$1"
  local text="$2"
  if [[ ! -s "${APP_DIR}/assets/voices/${file}" ]] && command -v espeak-ng >/dev/null 2>&1; then
    espeak-ng -v cmn -s 145 -w "${APP_DIR}/assets/voices/${file}" "${text}"
    echo "已生成 assets/voices/${file}"
  fi
}
make_voice detected_pineapple.wav "检测到菠萝"
make_voice detected_green_apple.wav "检测到青苹果"
make_voice detected_orange.wav "检测到橙子"

echo "[4/5] 安装开机自启服务（不立即启动）"
if [[ -d /etc/systemd/system ]]; then
  sed "s|@APP_DIR@|${APP_DIR}|g" \
    "${APP_DIR}/systemd/guobao-eyes.service.in" \
    > /etc/systemd/system/guobao-eyes.service
  systemctl daemon-reload
fi

echo "[5/5] 自检"
"${APP_DIR}/tools/check_hardware.sh" || true

cat <<EOF

安装完成。先手动运行：
  cd "${APP_DIR}"
  python3 -m guobao_eyes.app --source 0 --backend heuristic

启用开机自启：
  sudo systemctl enable --now guobao-eyes

查看日志：
  journalctl -u guobao-eyes -f
EOF

