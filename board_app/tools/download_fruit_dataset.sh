#!/usr/bin/env bash
# 下载公开水果检测数据集（CC0-1.0），供 PC 端训练。
set -euo pipefail

TARGET="${1:-dataset}"
if [[ -e "${TARGET}/.git" ]]; then
  echo "数据集已存在：${TARGET}"
  exit 0
fi
mkdir -p "$(dirname "${TARGET}")"
git clone --depth 1 \
  https://github.com/lightly-ai/dataset_fruits_detection.git "${TARGET}"

python3 - "${TARGET}/data.yaml" <<'PY'
from pathlib import Path
import sys
text = Path(sys.argv[1]).read_text(encoding="utf-8")
expected = ["Apple", "Banana", "Grape", "Orange", "Pineapple", "Watermelon"]
for name in expected:
    if ("- " + name) not in text:
        raise SystemExit("data.yaml 类别顺序变化，停止：缺少 %s" % name)
print("数据集类别顺序核对通过：", ", ".join(expected))
PY

