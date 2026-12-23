"""中文水果名称播报。

比赛环境优先使用预录 WAV，声音稳定、不依赖网络；WAV 缺失时再用
espeak-ng 生成。播放放在后台线程，避免阻塞 2 核 Zynq 的取流与推理。
"""

from __future__ import annotations

import shutil
import subprocess
import threading
from pathlib import Path
import re
from typing import Optional

from .config import AnnouncerConfig


class Announcer:
    def __init__(self, cfg: AnnouncerConfig, verbose: bool = True) -> None:
        self.cfg = cfg
        self.verbose = verbose
        self._lock = threading.Lock()
        self._thread: Optional[threading.Thread] = None
        self._last_command: list[str] | None = None
        self._resolved_device: Optional[str] = None
        self._card_index: Optional[int] = None

    def announce(self, text: str, wav_file: str | Path | None = None) -> None:
        if not self.cfg.enabled:
            return
        with self._lock:
            # 新目标优先；前一条播报较慢时直接放弃旧任务，避免排队滞后。
            if self._thread and self._thread.is_alive():
                if self.verbose:
                    print("[voice] 上一条仍在播放，本次等待；目标=%s" % text)
            self._thread = threading.Thread(
                target=self._run, args=(text, Path(wav_file) if wav_file else None),
                daemon=True,
            )
            self._thread.start()

    def _run(self, text: str, wav_file: Path | None) -> None:
        try:
            if wav_file is not None and wav_file.is_file():
                command = self._audio_play_command(wav_file)
            else:
                command = self._tts_command(text)
            if command is None:
                if self.verbose:
                    print("[voice] 无可用播放器，仅文本播报：%s" % text)
                return
            self._last_command = command
            subprocess.run(command, stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL, check=False, timeout=8)
            if self.verbose:
                print("[voice] %s" % text)
        except Exception as exc:  # noqa: BLE001
            if self.verbose:
                print("[voice] 播报失败：%s" % exc)

    def _audio_play_command(self, wav_file: Path) -> list[str] | None:
        if shutil.which("aplay"):
            device = self._resolve_audio_device()
            self._prepare_card()
            return ["aplay", "-q", "-D", device, str(wav_file)]
        if shutil.which("paplay"):
            return ["paplay", str(wav_file)]
        if shutil.which("ffplay"):
            return ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet", str(wav_file)]
        return None

    def _resolve_audio_device(self) -> str:
        """把 auto 解析成 USB 声卡的 plughw:<card>,0。

        /proc/asound/cards 示例：
          1 [Device         ]: USB-Audio - USB PnP Sound Device
        """
        if self.cfg.audio_device.lower() != "auto":
            return self.cfg.audio_device
        if self._resolved_device:
            return self._resolved_device
        cards = Path("/proc/asound/cards")
        if cards.is_file():
            text = cards.read_text(encoding="utf-8", errors="replace")
            current_index = None
            for line in text.splitlines():
                match = re.match(r"\s*(\d+)\s+\[[^\]]+\]:\s*(.*)", line)
                if match:
                    current_index = int(match.group(1))
                    description = match.group(2).lower()
                    if any(token in description for token in
                           ("usb-audio", "usb audio", "usb pnp", "uac")):
                        self._card_index = current_index
                        self._resolved_device = "plughw:%d,0" % current_index
                        if self.verbose:
                            print("[voice] 自动选中 USB 声卡 card %d：%s"
                                  % (current_index, line.strip()))
                        return self._resolved_device
        self._resolved_device = "default"
        if self.verbose:
            print("[voice] 未发现 USB-Audio，使用 ALSA default")
        return self._resolved_device

    def _prepare_card(self) -> None:
        """部分廉价 USB 声卡默认静音，尝试把常见 PCM/Speaker 控件打开。"""
        if self._card_index is None or not shutil.which("amixer"):
            return
        for control in ("PCM", "Speaker", "Master"):
            try:
                subprocess.run(
                    ["amixer", "-c", str(self._card_index), "sset",
                     control, "90%", "unmute"],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    check=False, timeout=2,
                )
            except Exception:
                pass

    def _tts_command(self, text: str) -> list[str] | None:
        if shutil.which("espeak-ng"):
            return ["espeak-ng", "-v", self.cfg.espeak_voice, "-s", "145", text]
        if shutil.which("espeak"):
            return ["espeak", "-v", self.cfg.espeak_voice, "-s", "145", text]
        return None

    def wait(self, timeout_s: float = 8.0) -> None:
        if self._thread is not None:
            self._thread.join(timeout=timeout_s)

