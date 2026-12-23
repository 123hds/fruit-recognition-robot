"""USB 声卡与中文 WAV 播报自检。"""

from __future__ import annotations

import sys
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(APP_DIR))

from guobao_eyes.announcer import Announcer  # noqa: E402
from guobao_eyes.config import AppConfig  # noqa: E402
from guobao_eyes.fruitdb import FruitDatabase  # noqa: E402


def main() -> int:
    cfg = AppConfig.load(APP_DIR / "config.json")
    db = FruitDatabase()
    info = db.get("orange")
    announcer = Announcer(cfg.announcer, verbose=True)
    print("播放：%s" % info.voice_text)
    print("文件：%s" % info.voice_file)
    announcer.announce(info.voice_text, info.voice_file)
    announcer.wait(timeout_s=10)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

