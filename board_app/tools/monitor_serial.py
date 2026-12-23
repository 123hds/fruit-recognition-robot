"""Windows/PC 串口监视器：显示果宝上报的水果名称。

用法：
    python tools/monitor_serial.py COM7
    python tools/monitor_serial.py /dev/ttyUSB1 --baud 115200
"""

from __future__ import annotations

import argparse
import json


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("port")
    ap.add_argument("--baud", type=int, default=115200)
    args = ap.parse_args()
    try:
        import serial
    except ImportError:
        raise SystemExit("请先安装：python -m pip install pyserial")

    with serial.Serial(args.port, args.baud, timeout=1) as ser:
        print("监听 %s @ %d；Ctrl+C 退出" % (args.port, args.baud))
        buffer = bytearray()
        while True:
            data = ser.read(256)
            if not data:
                continue
            buffer.extend(data)
            while b"\n" in buffer:
                raw, _, rest = buffer.partition(b"\n")
                buffer = bytearray(rest)
                line = raw.decode("utf-8", errors="replace").strip()
                if not line:
                    continue
                prefix = "GUOBAO_FRUIT "
                if line.startswith(prefix):
                    try:
                        item = json.loads(line[len(prefix):])
                        print("检测到 {name}，置信度 {confidence:.1%}，来源 {backend}".format(**item))
                    except Exception:
                        print(line)
                else:
                    print(line)


if __name__ == "__main__":
    raise SystemExit(main())

