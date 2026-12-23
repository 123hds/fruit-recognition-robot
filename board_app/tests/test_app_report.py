import json
import unittest
from pathlib import Path

from guobao_eyes.app import FruitEyesApp
from guobao_eyes.config import AppConfig
from guobao_eyes.tracker import Track


class AppReportTest(unittest.TestCase):
    def test_report_writes_chinese_json_line(self):
        log_path = Path(__file__).resolve().parent / "_test_events.jsonl"
        log_path.unlink(missing_ok=True)
        cfg = AppConfig()
        cfg.detector.backend = "heuristic"
        cfg.announcer.enabled = False
        cfg.protocol.port = "none"
        cfg.protocol.format = "text"
        cfg.protocol.append_jsonl = str(log_path)
        cfg.runtime.save_debug_dir = ""
        app = FruitEyesApp(cfg, verbose=False)
        track = Track(1, "orange", "橙子", (10, 20, 100, 90), 0.93)
        app._report(track, None, app._started + 0.5)
        app.uplink.close()
        item = json.loads(log_path.read_text(encoding="utf-8").strip())
        log_path.unlink(missing_ok=True)
        self.assertEqual(item["name"], "橙子")
        self.assertEqual(item["class_key"], "orange")


if __name__ == "__main__":
    unittest.main()

