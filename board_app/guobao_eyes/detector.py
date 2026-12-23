"""水果检测：优先 ONNX，缺少模型时使用 HSV/形状后端。

ONNX 类别约定
-------------
默认使用公开数据集 lightly-ai/dataset_fruits_detection 的类别顺序：
    apple, banana, grape, orange, pineapple, watermelon

若替换为自己的模型，必须同步修改 ``config.json`` 的 ``class_names``。
类别顺序错了会直接导致水果名称错报。

内置启发式后端的定位
--------------------
它用于比赛现场快速联调和模型缺失兜底，主要针对三种高饱和、颜色差异明显的
目标。正式验收应使用在真实照片上训练/微调过的 ONNX 模型。
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path
from typing import List, Sequence, Tuple

from .config import DetectorConfig, resolve_path
from .fruitdb import FruitDatabase


@dataclass
class Detection:
    class_key: str
    display_name: str
    confidence: float
    box: Tuple[float, float, float, float]  # x, y, w, h（原图像素）
    backend: str = ""
    harvest_hint: str = ""

    def as_dict(self) -> dict:
        return {
            "class_key": self.class_key,
            "name": self.display_name,
            "confidence": round(float(self.confidence), 4),
            "box": [round(float(v), 1) for v in self.box],
            "backend": self.backend,
        }


class FruitDetector:
    def __init__(self, cfg: DetectorConfig, db: FruitDatabase,
                 verbose: bool = True) -> None:
        self.cfg = cfg
        self.db = db
        self.verbose = verbose
        self.backend = "heuristic"
        self._session = None
        self._np = None
        self._cv2 = None
        self._input_name = ""
        self._model_path = resolve_path(cfg.model_path)
        self._load_backend(cfg.backend)

    def _load_backend(self, requested: str) -> None:
        requested = (requested or "auto").lower()
        if requested == "heuristic":
            self.backend = "heuristic"
            return
        model_exists = self._model_path.is_file()
        if requested in ("auto", "onnx") and model_exists:
            try:
                import cv2
                import numpy as np
                import onnxruntime as ort

                options = ort.SessionOptions()
                options.intra_op_num_threads = 2
                self._session = ort.InferenceSession(
                    str(self._model_path), sess_options=options,
                    providers=["CPUExecutionProvider"],
                )
                self._input_name = self._session.get_inputs()[0].name
                self._np = np
                self._cv2 = cv2
                self.backend = "onnx"
            except Exception as exc:  # noqa: BLE001
                if requested == "onnx":
                    raise RuntimeError("ONNX 模型加载失败: %s" % exc) from exc
                if self.verbose:
                    print("[detector] ONNX 不可用（%s），回退到 heuristic" % exc)
        elif requested == "onnx":
            raise FileNotFoundError(
                "找不到模型 %s；请先运行 tools/export_onnx.py 或改用 heuristic"
                % self._model_path
            )
        else:
            self.backend = "heuristic"
        if self.verbose:
            print("[detector] 后端=%s 模型=%s 阈值=%.2f"
                  % (self.backend, self._model_path if self.backend == "onnx" else "-",
                     self.cfg.confidence))

    def detect(self, frame) -> List[Detection]:
        if frame is None:
            return []
        if self.backend == "onnx":
            return self._detect_onnx(frame)
        return self._detect_heuristic(frame)

    # ------------------------------------------------------------------ ONNX
    def _detect_onnx(self, frame_bgr) -> List[Detection]:
        np, cv2 = self._np, self._cv2
        size = int(self.cfg.input_size)
        h0, w0 = frame_bgr.shape[:2]
        scale = min(size / w0, size / h0)
        new_w, new_h = int(round(w0 * scale)), int(round(h0 * scale))
        resized = cv2.resize(frame_bgr, (new_w, new_h), interpolation=cv2.INTER_LINEAR)
        canvas = np.full((size, size, 3), 114, dtype=np.uint8)
        pad_x, pad_y = (size - new_w) // 2, (size - new_h) // 2
        canvas[pad_y:pad_y + new_h, pad_x:pad_x + new_w] = resized
        blob = canvas[:, :, ::-1].transpose(2, 0, 1)[None].astype(np.float32) / 255.0

        output = self._session.run(None, {self._input_name: blob})[0]
        if output.ndim != 3:
            raise RuntimeError("不支持的 ONNX 输出形状: %s" % (output.shape,))
        # Ultralytics 常见输出为 [1, 4+nc, N]；兼容 [1, N, 4+nc]。
        pred = output[0]
        if pred.shape[0] < pred.shape[1] and pred.shape[0] <= 4 + len(self.cfg.class_names):
            pred = pred.T

        boxes, scores, class_ids = [], [], []
        for row in pred:
            cx, cy, bw, bh = [float(v) for v in row[:4]]
            cls_scores = row[4:4 + len(self.cfg.class_names)]
            if cls_scores.size == 0:
                continue
            class_id = int(np.argmax(cls_scores))
            conf = float(cls_scores[class_id])
            if conf < self.cfg.suspect_confidence:
                continue
            x = (cx - bw / 2.0 - pad_x) / scale
            y = (cy - bh / 2.0 - pad_y) / scale
            w, h = bw / scale, bh / scale
            if w <= 0 or h <= 0:
                continue
            boxes.append([x, y, w, h])
            scores.append(conf)
            class_ids.append(class_id)

        keep = self._nms_numpy(boxes, scores, class_ids, self.cfg.nms_iou)
        detections: List[Detection] = []
        for idx in keep:
            x, y, w, h = boxes[idx]
            if w * h < self.cfg.min_box_ratio * w0 * h0:
                continue
            model_class = self.cfg.class_names[class_ids[idx]].lower()
            key = model_class
            # 公开数据集只有 Apple 一个大类，用框内绿色占比细分青苹果。
            if model_class == "apple":
                green_ratio = self._green_ratio(frame_bgr, (x, y, w, h))
                if green_ratio >= 0.34:
                    key = "green_apple"
            info = self.db.get(key)
            detections.append(Detection(
                class_key=key,
                display_name=info.display_name,
                confidence=scores[idx],
                box=(x, y, w, h),
                backend="onnx",
                harvest_hint="",
            ))
        return self._sort_unique(detections)

    def _green_ratio(self, frame_bgr, box: Sequence[float]) -> float:
        cv2, np = self._cv2, self._np
        h0, w0 = frame_bgr.shape[:2]
        x, y, w, h = [int(round(v)) for v in box]
        x1, y1 = max(0, x), max(0, y)
        x2, y2 = min(w0, x + w), min(h0, y + h)
        crop = frame_bgr[y1:y2, x1:x2]
        if crop.size == 0:
            return 0.0
        hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
        green = cv2.inRange(hsv, np.array([30, 50, 35]), np.array([95, 255, 255]))
        body = cv2.inRange(hsv, np.array([0, 25, 20]), np.array([179, 255, 255]))
        body_px = int(np.count_nonzero(body))
        return float(np.count_nonzero(green)) / max(1, body_px)

    @staticmethod
    def _nms_numpy(boxes, scores, class_ids, iou_thr: float) -> List[int]:
        if not boxes:
            return []
        import numpy as np

        arr = np.asarray(boxes, dtype=np.float32)
        score_arr = np.asarray(scores, dtype=np.float32)
        class_arr = np.asarray(class_ids, dtype=np.int32)
        order = np.argsort(score_arr)[::-1]
        keep: List[int] = []
        while order.size:
            i = int(order[0])
            keep.append(i)
            rest = order[1:]
            if not rest.size:
                break
            same = class_arr[rest] == class_arr[i]
            xx1 = np.maximum(arr[i, 0], arr[rest, 0])
            yy1 = np.maximum(arr[i, 1], arr[rest, 1])
            xx2 = np.minimum(arr[i, 0] + arr[i, 2], arr[rest, 0] + arr[rest, 2])
            yy2 = np.minimum(arr[i, 1] + arr[i, 3], arr[rest, 1] + arr[rest, 3])
            inter = np.maximum(0.0, xx2 - xx1) * np.maximum(0.0, yy2 - yy1)
            union = arr[i, 2] * arr[i, 3] + arr[rest, 2] * arr[rest, 3] - inter
            iou_arr = inter / np.maximum(1e-6, union)
            order = rest[~((iou_arr > iou_thr) & same)]
        return keep

    # ------------------------------------------------------------- Heuristic
    def _detect_heuristic(self, frame_bgr) -> List[Detection]:
        import cv2
        import numpy as np

        hsv = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2HSV)
        masks = {
            "pineapple": cv2.inRange(hsv, np.array([12, 70, 65]), np.array([42, 255, 255])),
            "green_apple": cv2.inRange(hsv, np.array([30, 55, 35]), np.array([95, 255, 255])),
            "orange": cv2.inRange(hsv, np.array([3, 105, 70]), np.array([24, 255, 255])),
        }
        kernel = np.ones((7, 7), np.uint8)
        detections: List[Detection] = []
        frame_area = float(frame_bgr.shape[0] * frame_bgr.shape[1])
        gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)

        for key, mask in masks.items():
            mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel, iterations=2)
            mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel, iterations=1)
            contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            for contour in contours:
                area = float(cv2.contourArea(contour))
                if area < self.cfg.min_box_ratio * frame_area or area > 0.45 * frame_area:
                    continue
                x, y, w, h = cv2.boundingRect(contour)
                if min(w, h) < 35:
                    continue
                perimeter = float(cv2.arcLength(contour, True))
                if perimeter <= 1.0:
                    continue
                circularity = 4.0 * math.pi * area / (perimeter * perimeter)
                aspect = w / max(1.0, float(h))
                if key in ("green_apple", "orange"):
                    if circularity < 0.52 or not (0.65 <= aspect <= 1.45):
                        continue
                else:
                    if not (0.45 <= aspect <= 1.35):
                        continue

                crop_gray = gray[y:y + h, x:x + w]
                if crop_gray.size == 0:
                    continue
                edges = cv2.Canny(crop_gray, 60, 140)
                texture = float(np.count_nonzero(edges)) / max(1.0, crop_gray.size)
                if key == "pineapple" and texture < 0.045:
                    continue
                if key in ("green_apple", "orange") and texture > 0.28:
                    continue

                # 启发式分数不是校准概率，仅用于跟踪和阈值过滤。
                area_term = min(1.0, area / (0.12 * frame_area))
                shape_term = min(1.0, circularity / 0.9)
                texture_term = min(1.0, texture / 0.12) if key == "pineapple" else 0.75
                confidence = max(0.30, min(0.92,
                    0.32 * area_term + 0.30 * shape_term + 0.38 * texture_term))
                if confidence < self.cfg.suspect_confidence:
                    continue
                info = self.db.get(key)
                detections.append(Detection(
                    class_key=key,
                    display_name=info.display_name,
                    confidence=confidence,
                    box=(float(x), float(y), float(w), float(h)),
                    backend="heuristic",
                ))

        # 橙色/黄色掩膜有重叠。按类别和 IOU 去重，并保留得分较高者。
        detections.sort(key=lambda d: -d.confidence)
        result: List[Detection] = []
        for det in detections:
            if any(det.class_key == kept.class_key and
                   self._iou(det.box, kept.box) >= 0.35 for kept in result):
                continue
            result.append(det)
        return self._sort_unique(result)

    @staticmethod
    def _iou(a: Sequence[float], b: Sequence[float]) -> float:
        ax, ay, aw, ah = a
        bx, by, bw, bh = b
        x1, y1 = max(ax, bx), max(ay, by)
        x2, y2 = min(ax + aw, bx + bw), min(ay + ah, by + bh)
        inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
        union = aw * ah + bw * bh - inter
        return inter / union if union > 0 else 0.0

    def _sort_unique(self, detections: List[Detection]) -> List[Detection]:
        detections.sort(key=lambda d: -d.confidence)
        result: List[Detection] = []
        for det in detections:
            if any(self._iou(det.box, old.box) >= 0.55 for old in result):
                continue
            result.append(det)
        return result


def draw_annotations(frame, detections: List[Detection]):
    """在 OpenCV 画面上画框；返回新画面，不修改原输入。"""
    import cv2

    canvas = frame.copy()
    colors = {
        "pineapple": (0, 190, 255),
        "green_apple": (40, 220, 40),
        "orange": (0, 120, 255),
        "apple": (30, 30, 220),
        "banana": (0, 220, 250),
        "grape": (180, 80, 210),
        "watermelon": (40, 180, 80),
    }
    for det in detections:
        x, y, w, h = [int(round(v)) for v in det.box]
        color = colors.get(det.class_key, (255, 255, 255))
        cv2.rectangle(canvas, (x, y), (x + w, y + h), color, 3)
        label = "%s %.0f%%" % (det.display_name, det.confidence * 100.0)
        (tw, th), baseline = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.8, 2)
        top = max(0, y - th - baseline - 8)
        cv2.rectangle(canvas, (x, top), (x + tw + 10, y), color, -1)
        cv2.putText(canvas, label, (x + 5, y - baseline - 3),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 0), 2, cv2.LINE_AA)
    return canvas

