import unittest

from crc16_frame_debugger import build_frame, make_demo_stream, parse_sticky_stream


class TestCRC16FrameDebugger(unittest.TestCase):
    def test_multi_gen_sticky_and_corrupted_recovery(self):
        stream, _ = make_demo_stream()
        report = parse_sticky_stream(stream)
        self.assertEqual(report["valid_count"], 3)
        self.assertEqual([f["length"] for f in report["frames"]], [142, 154, 164])
        self.assertGreaterEqual(report["bad_crc_skips"], 1)
        self.assertEqual(report["trailing_incomplete_bytes"], 4)

    def test_single_clean_frame(self):
        frame = build_frame(b"\xAB" * 150)  # 2 header + 150 payload + 2 CRC = 154 bytes
        report = parse_sticky_stream(frame)
        self.assertEqual(report["valid_count"], 1)
        self.assertEqual(report["frames"][0]["length"], 154)
        self.assertEqual(report["dropped_noise_bytes"], 0)


if __name__ == "__main__":
    unittest.main()
