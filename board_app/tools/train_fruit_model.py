"""PC 端训练 YOLOv8n 水果检测模型。

示例：
    python tools/train_fruit_model.py \
        --data dataset/data.yaml --epochs 80 --batch 8 --device 0

脚本强制检查类别顺序。模型输出顺序与 config.json 不一致时必须停止。
"""

from __future__ import annotations

import argparse
from pathlib import Path


EXPECTED = ["Apple", "Banana", "Grape", "Orange", "Pineapple", "Watermelon"]


def verify_data_yaml(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    positions = []
    for name in EXPECTED:
        token = "- " + name
        pos = text.find(token)
        if pos < 0:
            raise SystemExit("data.yaml 缺少类别 %s" % name)
        positions.append(pos)
    if positions != sorted(positions):
        raise SystemExit("data.yaml 类别顺序不是 %s" % EXPECTED)
    if "nc: 6" not in text:
        raise SystemExit("data.yaml 的 nc 必须为 6")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--epochs", type=int, default=80)
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--device", default=None)
    ap.add_argument("--model", default="yolov8n.pt")
    ap.add_argument("--project", default="runs/detect")
    ap.add_argument("--name", default="fruit6")
    args = ap.parse_args()

    data_path = Path(args.data).resolve()
    verify_data_yaml(data_path)
    from ultralytics import YOLO  # noqa: PLC0415

    model = YOLO(args.model)
    kwargs = dict(
        data=str(data_path),
        epochs=args.epochs,
        imgsz=args.imgsz,
        batch=args.batch,
        project=args.project,
        name=args.name,
        pretrained=True,
        patience=20,
        cache=False,
        workers=4,
    )
    if args.device is not None:
        kwargs["device"] = args.device
    model.train(**kwargs)
    print("训练完成。最佳权重通常位于：%s/%s/weights/best.pt" % (args.project, args.name))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

