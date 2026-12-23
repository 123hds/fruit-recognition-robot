"""把训练后的 YOLOv8 权重导出为板端 ONNX。

示例：
    python tools/export_onnx.py --weights runs/detect/fruit6/weights/best.pt
"""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--weights", required=True)
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--opset", type=int, default=12)
    ap.add_argument("--output", default="models/fruit_yolov8n.onnx")
    args = ap.parse_args()

    weights = Path(args.weights).resolve()
    if not weights.is_file():
        raise SystemExit("找不到权重：%s" % weights)
    from ultralytics import YOLO  # noqa: PLC0415

    model = YOLO(str(weights))
    exported = Path(model.export(
        format="onnx",
        imgsz=args.imgsz,
        opset=args.opset,
        simplify=True,
        dynamic=False,
    ))
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(exported, output)
    print("已复制到：%s" % output.resolve())

    # 如果 PC 上安装了 onnxruntime，立刻检查模型能否创建会话。
    try:
        import onnxruntime as ort

        sess = ort.InferenceSession(str(output), providers=["CPUExecutionProvider"])
        print("ONNX Runtime 可加载，输入：")
        for item in sess.get_inputs():
            print(" ", item.name, item.shape, item.type)
        print("输出：")
        for item in sess.get_outputs():
            print(" ", item.name, item.shape, item.type)
    except Exception as exc:  # noqa: BLE001
        print("提示：本机未完成 ONNX 加载检查：%s" % exc)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

