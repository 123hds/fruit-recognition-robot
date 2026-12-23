#!/usr/bin/env bash
# 从 SD 卡 FAT 分区直接安装并运行果宝视觉程序。
#
# 使用前提（只需通过 PSUART 操作一次）：
#   sudo mkdir -p /mnt/guobao_boot
#   sudo mount /dev/mmcblk0p1 /mnt/guobao_boot
#   cd /mnt/guobao_boot/guobao_eyes_hh_hd_v1
#   chmod +x tools/*.sh
#   sudo ./tools/install_from_sd.sh
#
# 此脚本不会覆盖 BOOT.bin，也不会把 Python 应用加入 Vivado。
set -euo pipefail

if [[ "$(id -u)" -ne 0 ]]; then
  echo "请使用 sudo 运行：sudo ./tools/install_from_sd.sh"
  exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"

case "${APP_DIR}" in
  /mnt/guobao_boot/*) ;;
  *)
    echo "请先把 SD 卡第 1 分区挂载到 /mnt/guobao_boot，并从该目录运行本脚本。"
    echo "当前目录：${APP_DIR}"
    exit 1
    ;;
esac

if [[ ! -b /dev/mmcblk0p1 ]]; then
  echo "找不到 /dev/mmcblk0p1。请检查 SD 卡设备名。"
  exit 1
fi

echo "[1/6] 检查核心运行依赖"
missing=0
python3 - <<'PY' || missing=1
import sys
for name in ("cv2", "numpy"):
    try:
        __import__(name)
        print("OK", name)
    except Exception as exc:
        print("MISS", name, exc)
        raise SystemExit(1)
PY
for cmd in v4l2-ctl mountpoint findmnt; do
  if ! command -v "${cmd}" >/dev/null 2>&1; then
    echo "MISS 命令 ${cmd}"
    missing=1
  fi
done
if [[ "${missing}" -ne 0 ]]; then
  echo "缺少核心依赖，尝试使用 apt 安装；此步骤需要板端联网。"
  apt-get update
  DEBIAN_FRONTEND=noninteractive apt-get install -y \
    python3 python3-pip python3-numpy python3-opencv python3-serial \
    v4l-utils usbutils util-linux
else
  echo "OpenCV、NumPy 和 V4L2 已存在，跳过联网安装。"
fi

if ! command -v aplay >/dev/null 2>&1; then
  echo "提示：aplay 未安装，USB 声卡暂时不能播放；串口名称上报不受影响。"
fi
if ! command -v espeak-ng >/dev/null 2>&1; then
  echo "提示：espeak-ng 未安装；已随包提供固定 WAV，正常识别仍可播报。"
fi

echo "[2/6] 检查 ONNX Runtime（可选）"
if python3 -c "import onnxruntime" >/dev/null 2>&1; then
  echo "ONNX Runtime 已安装。"
elif [[ "${INSTALL_ONNX:-0}" == "1" ]]; then
  python3 -m pip install --no-cache-dir "onnxruntime>=1.13,<2" || {
    echo "ONNX Runtime 安装失败；可先使用 heuristic 后端。"
  }
else
  echo "未安装 ONNX Runtime；当前可不联网使用 heuristic 后端。"
  echo "以后需要 ONNX 模型时执行："
  echo "  sudo INSTALL_ONNX=1 ./tools/install_from_sd.sh"
fi

echo "[3/6] 创建运行目录"
mkdir -p /var/log/guobao "${APP_DIR}/models" "${APP_DIR}/assets/voices"
chmod +x "${APP_DIR}"/tools/*.sh

echo "[4/6] 生成固定中文语音"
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

echo "[5/6] 把日志固定写到 rootfs，避免频繁写 FAT"
python3 - "${APP_DIR}/config.json" <<'PY'
import json
import sys
from pathlib import Path
path = Path(sys.argv[1])
cfg = json.loads(path.read_text(encoding="utf-8"))
cfg.setdefault("protocol", {})["append_jsonl"] = "/var/log/guobao/events.jsonl"
path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
PY

echo "[6/6] 安装从 FAT 运行的开机服务"
sed \
  -e "s|@APP_DIR@|${APP_DIR}|g" \
  "${APP_DIR}/systemd/guobao-eyes-sd.service.in" \
  > /etc/systemd/system/guobao-eyes.service
systemctl daemon-reload
"${APP_DIR}/tools/check_hardware.sh" || true

cat <<EOF

安装完成。当前代码仍保存在 SD 卡 FAT 分区：
  ${APP_DIR}

手动测试：
  sudo systemctl stop guobao-eyes 2>/dev/null || true
  cd "${APP_DIR}"
  sudo python3 -m guobao_eyes.app --source 0 --backend heuristic --port none

启用开机自启（先在 FAT 根目录创建空文件 guobao_enable）：
  sudo touch /mnt/guobao_boot/guobao_enable
  sudo systemctl enable --now guobao-eyes
  journalctl -u guobao-eyes -f

以后更新程序时，只需在 Windows 中替换 FAT 分区内的
guobao_eyes_hh_hd_v1 目录，重启开发板即可。
EOF

