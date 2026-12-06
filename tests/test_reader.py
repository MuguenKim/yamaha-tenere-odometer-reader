import unittest

from reader.decode import decode
from reader.bluetooth import authentication
from reader.stream import OdometerStream


class ReaderTests(unittest.TestCase):
    def test_authentication_frame(self):
        frame = authentication('a' * 32, '1' * 14, '2' * 6)
        self.assertEqual(len(frame), 60)
        self.assertEqual(sum(frame) % 256, 0)
        self.assertEqual(frame[:5], bytes.fromhex('aa017f0035'))

    def test_fragmented_odometer_and_corrupt_frame(self):
        payload = bytes.fromhex('55020001020000004804') + (123456).to_bytes(4, 'big') + b'\x00'
        frame = payload + bytes([-sum(payload) % 256])
        stream = OdometerStream()
        self.assertEqual(stream.feed(frame[:8]), [])
        self.assertEqual(stream.feed(frame[8:]), [12345.6])
        broken = frame[:-1] + bytes([frame[-1] ^ 1])
        with self.assertRaises(ValueError):
            decode(broken)


if __name__ == '__main__':
    unittest.main()
