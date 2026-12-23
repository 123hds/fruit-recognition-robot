"""果宝机器人视觉主程序。

典型运行：
    python3 -m guobao_eyes.app --source 0
    python3 -m guobao_eyes.app --source 0 --backend heuristic
    python3 -m guobao_eyes.app --source demo --once --disable-voice
"""

from __future__ import annotations

import argparse
import signal
import time
from pathlib import Path
from typing import List, Optional

from .announcer import Announcer
from .camera import Camera, DemoSources
from .config import AppConfig, ROOT, resolve_path
from .detector import FruitDetector, draw_annotations
from .fruitdb import FruitDatabase
from .tracker import FruitTracker, Track
from .uplink import Uplink


class FruitEyesApp:
    def __init__(self, cfg: AppConfig, source_override: Optional[str] = None,
                 verbose: bool = True, show: bool = False) -> None:
        self.cfg = cfg
        if source_override is not None:
            cfg.camera.source = source_override
        self.verbose = verbose
        self.show = show
        self.db = FruitDatabase()
        self.detector = FruitDetector(cfg.detector, self.db, verbose=verbose)
        self.tracker = FruitTracker(
            iou_threshold=cfg.tracking.iou_threshold,
            max_age_s=cfg.tracking.max_age_s,
            confirm_hits=cfg.tracking.confirm_hits,
            dedup_window_s=cfg.tracking.dedup_window_s,
            announce_once_per_track=cfg.tracking.announce_once_per_track,
        )
        self.announcer = Announcer(cfg.announcer, verbose=verbose)
        self.uplink = Uplink(cfg.protocol, verbose=verbose)
        self.camera = Camera(cfg.camera, verbose=verbose)
        self._last_global_report = -1e9
        self._frame_no = 0
        self._started = time.monotonic()
        self._reported_keys: set[str] = set()
        self._stopping = False

    def stop(self, *_args) -> None:
        self._stopping = True

    def run(self, once: bool = False) -> int:
        import cv2

        signal.signal(signal.SIGINT, self.stop)
        signal.signal(signal.SIGTERM, self.stop)
        self.uplink.open()
        demo = str(self.cfg.camera.source).lower() in ("demo", "synthetic")
        demo_source = DemoSources() if demo else None
        if not demo and not self.camera.open():
            print("[app] 无法打开相机 %s，请先运行 tools/check_hardware.sh"
                  % self.cfg.camera.source)
            return 2

        if self.verbose:
            print("[app] 目标水果：%s" % "、".join(self.db.target_names()))
            print("[app] 按 Ctrl+C 停止")

        last_fps_ts = time.monotonic()
        fps_frames = 0
        try:
            while not self._stopping:
                frame = None
                if demo_source is not None:
                    _, frame = demo_source.read()
                else:
                    frame = self.camera.read()
                if frame is None:
                    time.sleep(0.05)
                    continue

                self._frame_no += 1
                detections: List = []
                # 可降采样推理：相机 30 FPS，YOLO 可每 2 帧跑一次。
                if self._frame_no % max(1, self.cfg.runtime.inference_stride) == 0:
                    detections = self.detector.detect(frame)

                # 低置信度只显示、不播报，避免展台灯反光误触。
                confirmed = [d for d in detections
                             if d.confidence >= self.cfg.detector.confidence]
                now = time.monotonic()
                for track, should_report in self.tracker.update(confirmed, now):
                    if not should_report:
                        continue
                    if now - self._last_global_report < self.cfg.tracking.global_report_interval_s:
                        # 这一帧被全局播报节流拦下，撤销本航迹的“已播报”
                        # 标记；节流结束后仍会补报该水果。
                        if self.cfg.tracking.announce_once_per_track:
                            track.reported = False
                        continue
                    self._report(track, frame, now)
                    self._last_global_report = now
                    if once:
                        self._reported_keys.add(track.class_key)
                    if once and set(self.db.targets).issubset(self._reported_keys):
                        self._stopping = True

                if self.show or self.cfg.runtime.save_debug_dir:
                    annotated = draw_annotations(frame, detections)
                    if self.cfg.runtime.save_debug_dir and (
                            self._frame_no % max(1, self.cfg.runtime.debug_every_n) == 0):
                        out_dir = resolve_path(self.cfg.runtime.save_debug_dir)
                        out_dir.mkdir(parents=True, exist_ok=True)
                        path = out_dir / ("frame_%06d.jpg" % self._frame_no)
                        cv2.imwrite(str(path), annotated, [cv2.IMWRITE_JPEG_QUALITY, 85])
                    if self.show:
                        cv2.imshow("Guobao Eyes - HH-HD-V1", annotated)
                        if (cv2.waitKey(1) & 0xFF) in (27, ord("q")):
                            self._stopping = True

                fps_frames += 1
                if self.verbose and now - last_fps_ts >= 5.0:
                    fps = fps_frames / (now - last_fps_ts)
                    print("[app] %.1f FPS，可见目标 %d，跟踪中 %d"
                          % (fps, len(detections), len(self.tracker.tracks)))
                    last_fps_ts, fps_frames = now, 0
                if demo and self._frame_no % 20 == 0:
                    time.sleep(0.08)
        finally:
            self.camera.close()
            self.uplink.close()
            if self.show:
                cv2.destroyAllWindows()
            self.announcer.wait(timeout_s=3.0)
        return 0

    def _report(self, track: Track, frame, now: float) -> None:
        info = self.db.get(track.class_key)
        event = {
            "name": info.display_name,
            "class_key": info.key,
            "confidence": round(track.confidence, 4),
            "box": [round(v, 1) for v in track.box],
            "backend": self.detector.backend,
            "track_id": track.tid,
            "evidence": info.key in self.db.targets,
            "frame": self._frame_no,
            "uptime_s": round(now - self._started, 3),
        }
        self.uplink.report(event, info.legacy_class)
        self.announcer.announce(info.voice_text, info.voice_file)

        # 重要事件另存一张未缩放原图，便于赛后检查误报。
        if self.cfg.runtime.save_debug_dir:
            import cv2

            out_dir = resolve_path(self.cfg.runtime.save_debug_dir) / "events"
            out_dir.mkdir(parents=True, exist_ok=True)
            stamp = time.strftime("%Y%m%d_%H%M%S")
            cv2.imwrite(str(out_dir / ("%s_%s.jpg" % (stamp, info.key))), frame,
                        [cv2.IMWRITE_JPEG_QUALITY, 90])


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="果宝机器人 HH-HD-V1 水果识别与语音播报")
    ap.add_argument("--config", default=str(ROOT / "config.json"))
    ap.add_argument("--source", help="0 / /dev/video0 / 视频文件 / demo")
    ap.add_argument("--backend", choices=("auto", "onnx", "heuristic"),
                    help="覆盖配置中的检测后端")
    ap.add_argument("--port", help="覆盖串口，例如 /dev/ttyUSB1")
    ap.add_argument("--protocol", choices=("text", "binary", "both"),
                    help="串口输出格式")
    ap.add_argument("--show", action="store_true", help="显示 OpenCV 标注窗口")
    ap.add_argument("--once", action="store_true", help="三个目标各识别一次后退出")
    ap.add_argument("--disable-voice", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    return ap


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    cfg = AppConfig.load(Path(args.config))
    if args.backend:
        cfg.detector.backend = args.backend
    if args.port:
        cfg.protocol.port = args.port
    if args.protocol:
        cfg.protocol.format = args.protocol
    if args.disable_voice:
        cfg.announcer.enabled = False
    app = FruitEyesApp(cfg, source_override=args.source,
                       verbose=not args.quiet, show=args.show)
    return app.run(once=args.once)


if __name__ == "__main__":
    raise SystemExit(main())

