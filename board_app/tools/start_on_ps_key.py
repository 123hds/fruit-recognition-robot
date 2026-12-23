#!/usr/bin/env python3
"""Use SW3/PS_KEY (PS_MIO47) to start and stop the fruit recognition app.

Place this file in:
    /mnt/guobao_boot/guobao_eyes_hh_hd_v1/tools/start_on_ps_key.py

Run as root:
    sudo python3 tools/start_on_ps_key.py

SW3 is active high on this board:
    pressed = 1
    released = 0
"""

from __future__ import annotations

import argparse
import glob
import os
import signal
import subprocess
import sys
import time
from pathlib import Path


APP_DIR = Path(__file__).resolve().parent.parent
DEFAULT_CHIP_DEVICE = "e0003100.gpio"
DEFAULT_MIO_OFFSET = 15  # PS_MIO47 - 32


class SysfsKey:
    def __init__(
        self,
        chip_device: str,
        line_offset: int,
        gpio_number: int | None = None,
    ) -> None:
        self.chip_device = chip_device
        self.line_offset = line_offset
        self.gpio_num = (
            gpio_number if gpio_number is not None
            else self._discover_gpio_number()
        )
        self.value_path = Path("/sys/class/gpio/gpio%d/value" % self.gpio_num)
        self.direction_path = Path("/sys/class/gpio/gpio%d/direction" % self.gpio_num)
        self._export()

    def _discover_gpio_number(self) -> int:
        device_dir = Path("/sys/bus/platform/devices") / self.chip_device
        chips = sorted(glob.glob(str(device_dir / "gpio" / "gpiochip*")))
        if not chips:
            raise RuntimeError(
                "找不到 GPIO 控制器 %s；请运行 ls -l /sys/bus/platform/devices/*.gpio"
                % device_dir
            )
        base_path = Path(chips[0]) / "base"
        base = int(base_path.read_text().strip())
        return base + self.line_offset

    def _export(self) -> None:
        export_path = Path("/sys/class/gpio/export")
        if not self.value_path.exists():
            export_path.write_text(str(self.gpio_num))
            for _ in range(20):
                if self.value_path.exists():
                    break
                time.sleep(0.05)
        if not self.value_path.exists():
            raise RuntimeError("GPIO%d 导出失败" % self.gpio_num)

    def configure_input(self) -> None:
        self.direction_path.write_text("in")
        edge_path = self.value_path.parent / "edge"
        if edge_path.exists():
            edge_path.write_text("none")

    def read(self) -> int:
        return int(self.value_path.read_text().strip())

    def release(self) -> None:
        unexport = Path("/sys/class/gpio/unexport")
        try:
            if self.value_path.parent.exists() and unexport.exists():
                unexport.write_text(str(self.gpio_num))
        except OSError:
            pass


class AppController:
    def __init__(self, source: str, backend: str) -> None:
        self.source = source
        self.backend = backend
        self.process: subprocess.Popen | None = None

    @property
    def running(self) -> bool:
        return self.process is not None and self.process.poll() is None

    def start(self) -> None:
        if self.process is not None:
            self.stop()
        command = [
            sys.executable,
            "-m",
            "guobao_eyes.app",
            "--source",
            self.source,
            "--backend",
            self.backend,
            "--port",
            "none",
        ]
        env = os.environ.copy()
        env["PYTHONUNBUFFERED"] = "1"
        print("[key] 启动摄像头、识别和声卡播报")
        self.process = subprocess.Popen(
            command,
            cwd=str(APP_DIR),
            env=env,
            start_new_session=True,
        )

    def stop(self) -> None:
        if self.process is None:
            return
        print("[key] 停止摄像头和声卡播报")
        proc = self.process
        self.process = None
        try:
            os.killpg(proc.pid, signal.SIGINT)
        except ProcessLookupError:
            pass
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(proc.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass

        # Stop a WAV that may still be playing when the application exits.
        subprocess.run(
            ["pkill", "-x", "aplay"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )

    def close(self) -> None:
        self.stop()


def main() -> int:
    parser = argparse.ArgumentParser(description="SW3/PS_KEY 启停水果识别")
    parser.add_argument("--source", default="0")
    parser.add_argument("--backend", choices=("heuristic", "onnx"), default="heuristic")
    parser.add_argument("--chip-device", default=DEFAULT_CHIP_DEVICE)
    parser.add_argument("--offset", type=int, default=DEFAULT_MIO_OFFSET)
    parser.add_argument(
        "--gpio-number",
        type=int,
        help="直接指定 Linux 全局 GPIO 编号；优先于控制器+偏移计算",
    )
    parser.add_argument("--debounce", type=float, default=0.05)
    args = parser.parse_args()

    if os.geteuid() != 0:
        print("请使用 sudo 运行")
        return 2

    key = SysfsKey(args.chip_device, args.offset, args.gpio_number)
    controller = AppController(args.source, args.backend)

    def shutdown(*_unused) -> None:
        controller.close()
        key.release()
        raise SystemExit(0)

    signal.signal(signal.SIGINT, shutdown)
    signal.signal(signal.SIGTERM, shutdown)

    key.configure_input()
    print("[key] PS_KEY/SW3: PS_MIO47, 按下=1，松开=0")

    # Do not toggle merely because the key is held while the controller starts.
    while key.read() == 1:
        time.sleep(0.05)

    pressed = False
    try:
        while True:
            value = key.read()
            if value == 1 and not pressed:
                time.sleep(args.debounce)
                if key.read() == 1:
                    pressed = True
                    if controller.running:
                        controller.stop()
                    else:
                        controller.start()
            elif value == 0 and pressed:
                time.sleep(args.debounce)
                if key.read() == 0:
                    pressed = False
            elif not controller.running and controller.process is not None:
                return_code = controller.process.returncode
                print("[key] 识别程序已退出，返回码=%s；再次按键可重试" % return_code)
                controller.process = None
            time.sleep(0.02)
    finally:
        controller.close()
        key.release()


if __name__ == "__main__":
    raise SystemExit(main())
