# 模型目录

默认查找 `fruit_yolov8n.onnx`。

正式推荐流程：

```bash
../tools/download_fruit_dataset.sh ../dataset
python ../tools/train_fruit_model.py --data ../dataset/data.yaml --epochs 80
python ../tools/export_onnx.py --weights runs/detect/fruit6/weights/best.pt
```

模型类别顺序必须为：

```text
apple, banana, grape, orange, pineapple, watermelon
```

没有 ONNX 文件时，应用在 `--backend heuristic` 或 `auto` 下会自动使用
颜色/形状兜底后端。

