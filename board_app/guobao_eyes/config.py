"""配置读取与小工具。

配置路径、模型路径和语音路径都以项目根目录为基准，避免 systemd 启动时
工作目录不同导致“昨天能跑、今天找不到模型”。
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List


ROOT = Path(__file__).resolve().parent.parent


@dataclass
class CameraConfig:
    source: str = "0"
    width: int = 1920
    height: int = 1080
    fps: int = 30
    fourcc: str = "MJPG"
    reconnect_s: float = 2.0


@dataclass
class DetectorConfig:
    backend: str = "auto"
    model_path: str = "models/fruit_yolov8n.onnx"
    input_size: int = 640
    confidence: float = 0.60
    suspect_confidence: float = 0.35
    nms_iou: float = 0.45
    min_box_ratio: float = 0.01
    class_names: List[str] = field(default_factory=lambda: [
        "apple", "banana", "grape", "orange", "pineapple", "watermelon"
    ])


@dataclass
class TrackingConfig:
    iou_threshold: float = 0.30
    max_age_s: float = 2.0
    confirm_hits: int = 2
    dedup_window_s: float = 4.0
    announce_once_per_track: bool = True
    global_report_interval_s: float = 1.5


@dataclass
class AnnouncerConfig:
    enabled: bool = True
    engine: str = "auto"
    audio_device: str = "auto"
    espeak_voice: str = "cmn"
    repeat_seconds: float = 0.0


@dataclass
class ProtocolConfig:
    format: str = "text"
    port: str = "/dev/ttyPS0"
    baud: int = 115200
    append_jsonl: str = "/var/log/guobao/events.jsonl"


@dataclass
class RuntimeConfig:
    inference_stride: int = 2
    save_debug_dir: str = ""
    debug_every_n: int = 30


@dataclass
class AppConfig:
    camera: CameraConfig = field(default_factory=CameraConfig)
    detector: DetectorConfig = field(default_factory=DetectorConfig)
    tracking: TrackingConfig = field(default_factory=TrackingConfig)
    announcer: AnnouncerConfig = field(default_factory=AnnouncerConfig)
    protocol: ProtocolConfig = field(default_factory=ProtocolConfig)
    runtime: RuntimeConfig = field(default_factory=RuntimeConfig)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def load(cls, path: str | Path | None = None) -> "AppConfig":
        cfg = cls()
        if path is None:
            return cfg
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        for section_name, values in raw.items():
            target = getattr(cfg, section_name, None)
            if target is None or not isinstance(values, dict):
                continue
            for key, value in values.items():
                if hasattr(target, key):
                    setattr(target, key, value)
        return cfg


def resolve_path(path: str | Path) -> Path:
    """相对路径按项目根目录解析。"""
    p = Path(path)
    return p if p.is_absolute() else (ROOT / p)

