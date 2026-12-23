"""Linux 标准库串口封装。

板端镜像没有安装 pyserial 时使用。直接操作 /dev/ttyPS0 等字符设备，
因此不再依赖 apt/pip 下载。
"""

from __future__ import annotations

import os
import select
from typing import Optional


class NativePosixSerial:
    """只实现本项目需要的 open/write/flush/close。"""

    _BAUD = {
        9600: 0,
        19200: 1,
        38400: 2,
        57600: 3,
        115200: 4,
    }

    def __init__(self, port: str, baud: int = 115200, timeout: float = 0.0) -> None:
        self.port = port
        self.baud = baud
        self.timeout = timeout
        self._fd: Optional[int] = None
        self._old_attrs = None
        self._termios = None

    def open(self) -> bool:
        try:
            import termios
        except ImportError:
            return False
        self._termios = termios
        self._fd = os.open(self.port, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
        self._old_attrs = termios.tcgetattr(self._fd)
        attrs = termios.tcgetattr(self._fd)
        iflag, oflag, cflag, lflag, ispeed, ospeed, cc = attrs
        iflag &= ~(termios.IGNBRK | termios.BRKINT | termios.PARMRK |
                   termios.ISTRIP | termios.INLCR | termios.IGNCR |
                   termios.ICRNL | termios.IXON | termios.IXOFF | termios.IXANY)
        oflag &= ~termios.OPOST
        lflag &= ~(termios.ECHO | termios.ECHONL | termios.ICANON |
                   termios.ISIG | termios.IEXTEN)
        cflag &= ~(termios.CSIZE | termios.PARENB)
        if hasattr(termios, "CRTSCTS"):
            cflag &= ~termios.CRTSCTS
        cflag |= termios.CS8 | termios.CREAD | termios.CLOCAL
        speed = getattr(termios, "B%d" % self.baud, None)
        if speed is None:
            raise ValueError("不支持的串口波特率：%d" % self.baud)
        termios.tcsetattr(
            self._fd, termios.TCSANOW,
            [iflag, oflag, cflag, lflag, speed, speed, cc],
        )
        termios.tcflush(self._fd, termios.TCIOFLUSH)
        return True

    @property
    def is_open(self) -> bool:
        return self._fd is not None

    @property
    def in_waiting(self) -> int:
        if self._fd is None:
            return 0
        ready, _, _ = select.select([self._fd], [], [], 0)
        return 1 if ready else 0

    def write(self, data: bytes) -> int:
        if self._fd is None:
            return 0
        total = 0
        while total < len(data):
            _, writable, _ = select.select([], [self._fd], [], 1.0)
            if not writable:
                break
            total += os.write(self._fd, data[total:])
        return total

    def flush(self) -> None:
        if self._fd is not None and self._termios is not None:
            self._termios.tcdrain(self._fd)

    def read(self, size: int = 1) -> bytes:
        if self._fd is None:
            return b""
        try:
            return os.read(self._fd, size)
        except BlockingIOError:
            return b""

    def close(self) -> None:
        if self._fd is None:
            return
        try:
            if self._termios is not None and self._old_attrs is not None:
                self._termios.tcsetattr(
                    self._fd, self._termios.TCSANOW, self._old_attrs)
        finally:
            os.close(self._fd)
            self._fd = None

