import unittest
from importlib.util import find_spec

from guobao_eyes.camera import DemoSources
from guobao_eyes.config import DetectorConfig
from guobao_eyes.detector import FruitDetector
from guobao_eyes.fruitdb import FruitDatabase


@unittest.skipUnless(find_spec("cv2") and find_spec("numpy"),
                     "Windows 验证机未安装 OpenCV；板端安装后自动运行")
class HeuristicDemoTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.detector = FruitDetector(
            DetectorConfig(backend="heuristic", confidence=0.30,
                           suspect_confidence=0.25, min_box_ratio=0.005),
            FruitDatabase(), verbose=False,
        )

    def test_demo_frames_are_detected(self):
        source = DemoSources(400)
        seen = set()
        for _ in range(60):
            expected, frame = source.read()
            dets = self.detector.detect(frame)
            if dets:
                seen.add(dets[0].class_key)
            self.assertTrue(dets, "未检测到合成目标 %s" % expected)
        self.assertIn("orange", seen)
        self.assertIn("green_apple", seen)
        self.assertIn("pineapple", seen)


if __name__ == "__main__":
    unittest.main()

