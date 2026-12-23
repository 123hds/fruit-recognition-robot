"""轻量 IOU 跟踪与播报去重。

同一水果连续出现时，只在“首次确认目标”与“离开后重新进入”时播报，
避免一个橙子在 30 FPS 画面中触发 30 次语音。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Sequence, Tuple

from .detector import Detection


def iou(a: Sequence[float], b: Sequence[float]) -> float:
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    x1, y1 = max(ax, bx), max(ay, by)
    x2, y2 = min(ax + aw, bx + bw), min(ay + ah, by + bh)
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    union = aw * ah + bw * bh - inter
    return inter / union if union > 0.0 else 0.0


@dataclass
class Track:
    tid: int
    class_key: str
    display_name: str
    box: Tuple[float, float, float, float]
    confidence: float
    hits: int = 1
    first_ts: float = 0.0
    last_ts: float = 0.0
    reported_ts: float = -1e9
    reported: bool = False

    def predict(self, now: float):
        return self.box


class FruitTracker:
    """IOU matching + hit confirmation + per-track cooldown."""

    def __init__(self, iou_threshold: float = 0.30, max_age_s: float = 2.0,
                 confirm_hits: int = 2, dedup_window_s: float = 4.0,
                 announce_once_per_track: bool = False) -> None:
        self.iou_threshold = iou_threshold
        self.max_age_s = max_age_s
        self.confirm_hits = max(1, confirm_hits)
        self.dedup_window_s = dedup_window_s
        self.announce_once_per_track = announce_once_per_track
        self.tracks: Dict[int, Track] = {}
        self._next_id = 1

    def update(self, detections: List[Detection], now: float) -> List[Tuple[Track, bool]]:
        output: List[Tuple[Track, bool]] = []
        unmatched = set(self.tracks)
        for det in detections:
            best_id, best_iou = None, 0.0
            for tid in list(unmatched):
                track = self.tracks[tid]
                if track.class_key != det.class_key:
                    continue
                score = iou(track.predict(now), det.box)
                if score > best_iou:
                    best_id, best_iou = tid, score
            if best_id is not None and best_iou >= self.iou_threshold:
                track = self.tracks[best_id]
                track.box = det.box
                track.confidence = det.confidence
                track.hits += 1
                track.last_ts = now
                unmatched.discard(best_id)
                output.append((track, self._should_report(track, now)))
            else:
                track = Track(
                    tid=self._next_id,
                    class_key=det.class_key,
                    display_name=det.display_name,
                    box=det.box,
                    confidence=det.confidence,
                    first_ts=now,
                    last_ts=now,
                )
                self.tracks[track.tid] = track
                self._next_id += 1
                output.append((track, self._should_report(track, now)))

        expired = [tid for tid, tr in self.tracks.items()
                   if now - tr.last_ts > self.max_age_s]
        for tid in expired:
            del self.tracks[tid]
        return output

    def _should_report(self, track: Track, now: float) -> bool:
        if track.hits < self.confirm_hits:
            return False
        if self.announce_once_per_track:
            if track.reported:
                return False
            track.reported = True
            track.reported_ts = now
            return True
        if now - track.reported_ts < self.dedup_window_s:
            return False
        track.reported_ts = now
        return True

