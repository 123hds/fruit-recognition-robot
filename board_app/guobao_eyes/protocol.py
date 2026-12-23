"""果宝串口协议。

兼容上一版：
    AA 55 | VER | TYPE | SEQ | LEN(2) | PAYLOAD | CRC16-MODBUS

新版增加 TYPE=0x09 的“水果名称”帧。旧主控收到不认识的 0x09 时可以忽略；
新版上位机则可直接显示 UTF-8 名称。
"""

from __future__ import annotations

import struct
from dataclasses import dataclass

SOF = b"\xAA\x55"
VER = 0x01
T_FRUIT = 0x01
T_FRUIT_NAME = 0x09


def crc16_modbus(data: bytes) -> int:
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = ((crc >> 1) ^ 0xA001) if (crc & 1) else (crc >> 1)
    return crc & 0xFFFF


def build_frame(msg_type: int, seq: int, payload: bytes = b"") -> bytes:
    body = struct.pack("<BBBH", VER, msg_type & 0xFF, seq & 0xFF, len(payload)) + payload
    return SOF + body + struct.pack("<H", crc16_modbus(body))


def payload_fruit_legacy(fruit_cls: int, confidence: float, box,
                         timestamp: int) -> bytes:
    """兼容旧协议 0x01；方位/距离暂填 0，由底盘/云台模块后续补充。"""
    x, y, w, h = [max(0, min(65535, int(v))) for v in box]
    return struct.pack(
        "<BBBHHHHhhHBI",
        fruit_cls & 0xFF,
        max(0, min(100, int(round(confidence * 100)))),
        0x03,
        x, y, w, h,
        0, 0, 0, 0,
        timestamp & 0xFFFFFFFF,
    )


def payload_fruit_name(name: str, confidence: float, timestamp: int) -> bytes:
    encoded = name.encode("utf-8")
    if len(encoded) > 64:
        encoded = encoded[:64]
    return struct.pack(
        "<BBI",
        max(0, min(100, int(round(confidence * 100)))),
        len(encoded),
        timestamp & 0xFFFFFFFF,
    ) + encoded


@dataclass
class Frame:
    msg_type: int
    seq: int
    payload: bytes

    def to_bytes(self) -> bytes:
        return build_frame(self.msg_type, self.seq, self.payload)


def hexdump(data: bytes) -> str:
    return " ".join("%02X" % b for b in data)

