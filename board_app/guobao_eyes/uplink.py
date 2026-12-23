"""串口/JSONL 上报。

pyserial 未安装或串口被占用时不阻塞主流程：事件仍打印并写 JSONL，
方便无硬件开发机运行。
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Optional

from . import protocol as P
from .config import ProtocolConfig, resolve_path


class Uplink:
    def __init__(self, cfg: ProtocolConfig, verbose: bool = True) -> None:
        self.cfg = cfg
        self.verbose = verbose
        self._ser = None
        self._seq = 0
        self.jsonl_path = resolve_path(cfg.append_jsonl) if cfg.append_jsonl else None
        if self.jsonl_path is not None:
            self.jsonl_path.parent.mkdir(parents=True, exist_ok=True)

    def open(self) -> bool:
        if not self.cfg.port or self.cfg.port.lower() in ("none", "off", "false"):
            return False
        try:
            import serial  # type: ignore
            self._ser = serial.Serial(self.cfg.port, self.cfg.baud, timeout=0)
            if self.verbose:
                print("[uplink] 已打开 %s @ %d" % (self.cfg.port, self.cfg.baud))
            return True
        except Exception as exc:  # noqa: BLE001
            # 板端可能没有 pyserial；Linux 下改用 termios 标准库实现。
            try:
                from .native_serial import NativePosixSerial

                self._ser = NativePosixSerial(self.cfg.port, self.cfg.baud)
                self._ser.open()
                if self.verbose:
                    print("[uplink] pyserial 不可用，已用 Linux 原生串口打开 %s @ %d"
                          % (self.cfg.port, self.cfg.baud))
                return True
            except Exception as native_exc:  # noqa: BLE001
                if self.verbose:
                    print("[uplink] 串口不可用（pyserial=%s；native=%s），保留 JSONL 输出"
                          % (exc, native_exc))
                self._ser = None
                return False

    def report(self, event: dict, legacy_class: int) -> None:
        event = dict(event)
        event["ts"] = int(time.time())
        line = json.dumps(event, ensure_ascii=False, separators=(",", ":"))
        print("GUOBAO_FRUIT " + line, flush=True)
        if self.jsonl_path is not None:
            try:
                with self.jsonl_path.open("a", encoding="utf-8") as fh:
                    fh.write(line + "\n")
            except OSError as exc:
                # 日志目录权限错误不能影响识别、语音和串口上报。
                if self.verbose:
                    print("[uplink] JSONL 写入失败，已禁用文件日志：%s" % exc)
                self.jsonl_path = None

        fmt = self.cfg.format.lower()
        if fmt in ("text", "both"):
            self._write(("GUOBAO_FRUIT " + line + "\n").encode("utf-8"))
        if fmt in ("binary", "both"):
            self._write_binary(event, legacy_class)

    def _write_binary(self, event: dict, legacy_class: int) -> None:
        seq = self._seq
        self._seq = (self._seq + 1) & 0xFF
        ts = int(event["ts"])
        confidence = float(event["confidence"])
        payload1 = P.payload_fruit_legacy(legacy_class, confidence, event["box"], ts)
        self._write(P.build_frame(P.T_FRUIT, seq, payload1))
        payload9 = P.payload_fruit_name(str(event["name"]), confidence, ts)
        self._write(P.build_frame(P.T_FRUIT_NAME, seq, payload9))

    def _write(self, data: bytes) -> None:
        if self._ser is None:
            return
        try:
            self._ser.write(data)
            self._ser.flush()
        except Exception as exc:  # noqa: BLE001
            if self.verbose:
                print("[uplink] 写入失败：%s" % exc)

    def close(self) -> None:
        if self._ser is not None:
            self._ser.close()
            self._ser = None

