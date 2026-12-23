#!/usr/bin/env bash
# 只读硬件自检：不会格式化 SD 卡、不会擦除 FPGA。
set -u

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
echo "=== 系统 ==="
uname -a || true
cat /proc/device-tree/model 2>/dev/null | tr '\0' '\n' || true
echo

echo "=== FPGA / LED ==="
ls -l /sys/class/leds 2>/dev/null || true
echo

echo "=== USB 设备 ==="
lsusb 2>/dev/null || true
echo

echo "=== 视频设备 ==="
if command -v v4l2-ctl >/dev/null 2>&1; then
  v4l2-ctl --list-devices || true
  if [[ -e /dev/video0 ]]; then
    echo "--- /dev/video0 格式 ---"
    v4l2-ctl -d /dev/video0 --list-formats-ext || true
  fi
else
  ls -l /dev/video* 2>/dev/null || echo "没有 /dev/video*"
fi
echo

echo "=== 音频设备 ==="
if command -v aplay >/dev/null 2>&1; then
  aplay -l || true
else
  echo "未安装 alsa-utils"
fi
echo

echo "=== 串口 ==="
ls -l /dev/ttyUSB* /dev/ttyS* /dev/ttyPS* 2>/dev/null || true
echo

echo "=== Python 依赖 ==="
python3 - <<'PY'
mods = ["cv2", "numpy", "serial", "onnxruntime"]
for name in mods:
    try:
        mod = __import__(name)
        print("OK   %-12s %s" % (name, getattr(mod, "__version__", "")))
    except Exception as exc:
        print("MISS %-12s %s" % (name, exc))
PY
echo

echo "=== 模型与语音 ==="
ls -lh "${APP_DIR}/models" 2>/dev/null || true
ls -lh "${APP_DIR}/assets/voices"/*.wav 2>/dev/null || true

