import struct
import unittest

from guobao_eyes import protocol as P


class ProtocolTest(unittest.TestCase):
    def test_crc_reference(self):
        self.assertEqual(P.crc16_modbus(b"123456789"), 0x4B37)

    def test_frame_header_and_length(self):
        frame = P.build_frame(P.T_FRUIT_NAME, 7, P.payload_fruit_name("橙子", 0.91, 123))
        self.assertEqual(frame[:2], b"\xAA\x55")
        self.assertEqual(frame[2], P.VER)
        self.assertEqual(frame[3], P.T_FRUIT_NAME)
        self.assertEqual(frame[4], 7)
        payload_len = struct.unpack_from("<H", frame, 5)[0]
        self.assertEqual(len(frame), 2 + 5 + payload_len + 2)

    def test_legacy_payload_is_22_bytes(self):
        payload = P.payload_fruit_legacy(1, 0.88, (10, 20, 30, 40), 123)
        self.assertEqual(len(payload), 22)


if __name__ == "__main__":
    unittest.main()

