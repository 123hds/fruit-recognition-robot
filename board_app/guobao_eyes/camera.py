"""HH-HD-V1 USB 相机采集。

HH-HD-V1 在 Linux 中表现为 UVC 设备。这里不逐帧打开/关闭 VideoCapture，
否则每次读取都会重新枚举 UVC 设备并造成百毫秒级延迟。

Zynq-7030 的 CPU 不适合直接解码 4K，因此默认让 UVC 输出 MJPG 1080P。
检测前再把画面缩放到 YOLO 输入尺寸。
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Optional

from .config import CameraConfig


class Camera:
    def __init__(self, cfg: CameraConfig, verbose: bool = True) -> None:
        self.cfg = cfg
        self.verbose = verbose
        self._cap = None
        self._last_open_failure = 0.0

    @property
    def online(self) -> bool:
        return self._cap is not None and self._cap.isOpened()

    def _source_value(self):
        source = str(self.cfg.source)
        if source.isdigit():
            return int(source)
        return str(Path(source))

    def open(self) -> bool:
        try:
            import cv2
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError("缺少 opencv-python-headless: %s" % exc) from exc

        now = time.monotonic()
        if now - self._last_open_failure < self.cfg.reconnect_s:
            return False
        cap = cv2.VideoCapture(self._source_value(), cv2.CAP_V4L2 if str(self.cfg.source).isdigit() else 0)
        if not cap.isOpened():
            self._last_open_failure = now
            cap.release()
            return False
        # UVC/MJPG 属性必须在读取第一帧前设置。
        cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*self.cfg.fourcc))
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.cfg.width)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.cfg.height)
        cap.set(cv2.CAP_PROP_FPS, self.cfg.fps)
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        self._cap = cap
        if self.verbose:
            actual = (int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
                      int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
                      cap.get(cv2.CAP_PROP_FPS))
            print("[camera] 已打开 %s，请求 %dx%d@%d，实际 %dx%d@%.1f"
                  % (self.cfg.source, self.cfg.width, self.cfg.height,
                     self.cfg.fps, actual[0], actual[1], actual[2]))
        return True

    def read(self):
        if not self.online and not self.open():
            return None
        ok, frame = self._cap.read()
        if not ok:
            if self.verbose:
                print("[camera] 读取失败，准备重连")
            self.close()
            return None
        return frame

    def close(self) -> None:
        if self._cap is not None:
            self._cap.release()
            self._cap = None

    def __enter__(self) -> "Camera":
        self.open()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()


class DemoSources:
    """无相机时循环生成三种带纹理的水果示意画面，用于烟测。"""

    KEYS = ("pineapple", "green_apple", "orange")

    def __init__(self, size: int = 640) -> None:
        self.size = size
        self.index = 0

    def read(self):
        import cv2
        import numpy as np

        key = self.KEYS[(self.index // 20) % len(self.KEYS)]
        self.index += 1
        image = np.full((self.size, self.size, 3), 235, dtype=np.uint8)
        if key == "orange":
            cv2.circle(image, (320, 320), 150, (0, 120, 255), -1)
            cv2.circle(image, (320, 320), 150, (0, 80, 190), 4)
        elif key == "green_apple":
            cv2.circle(image, (320, 320), 140, (55, 185, 65), -1)
            cv2.circle(image, (320, 320), 140, (30, 118, 35), 5)
            cv2.line(image, (320, 180), (320, 130), (45, 85, 30), 10)
        else:
            # 黄色椭圆 + 交叉网格模拟“果眼” + 顶部绿冠。
            cv2.ellipse(image, (320, 360), (120, 175), 0, 0, 360, (35, 175, 220), -1)
            for y in range(220, 530, 28):
                cv2.line(image, (210, y), (430, y + 12), (15, 120, 165), 3)
            for x in range(230, 420, 30):
                cv2.line(image, (x, 190), (x - 18, 530), (15, 120, 165), 3)
            pts = np.array([[260, 205], [285, 130], [315, 205], [345, 115],
                            [370, 205], [400, 150], [390, 225]], dtype=np.int32)
            cv2.fillPoly(image, [pts], (40, 150, 50))
        return key, image

