import asyncio
import unittest
from unittest.mock import AsyncMock, call, patch

from reader.decode import decode, ecu_power_on_seconds, format_power_on_time
from reader.bluetooth import BikeReading, authentication, read_bike
from reader.stream import OdometerStream, TelemetryStream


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

    def test_power_on_counter_requires_its_own_four_byte_group(self):
        self.assertEqual(ecu_power_on_seconds({0xF1A1: b'\x00\x00\x00\x00'}), 0)
        self.assertIsNone(ecu_power_on_seconds({0xF1A2: b'\x00\x00\x00\x01'}))
        self.assertIsNone(ecu_power_on_seconds({0xF1A1: b'\xff' * 4}))
        self.assertEqual(format_power_on_time(3720), '1 h 02 min')

    def test_fragmented_common_record_keeps_header_like_payload(self):
        prefix = bytes.fromhex('5b02 f19404 550000ab')
        suffix = bytes.fromhex('f1a104 00000e88 00')
        suffix += bytes([-sum(prefix + suffix) % 256])

        stream = TelemetryStream()
        self.assertEqual(stream.feed(prefix), [])
        self.assertEqual(stream.feed(suffix), [(0x5B, {0xF194: bytes.fromhex('550000ab'),
                                                      0xF1A1: (3720).to_bytes(4, 'big')})])


class BikeReadingTests(unittest.IsolatedAsyncioTestCase):
    async def test_reads_power_on_time_when_present_and_keeps_odometer_when_absent(self):
        distance = bytes.fromhex('55020001020000004804') + (123456).to_bytes(4, 'big') + b'\x00'
        common = bytes.fromhex('5b01f1a104') + (3720).to_bytes(4, 'big') + b'\x00'
        distance += bytes([-sum(distance) % 256])
        common += bytes([-sum(common) % 256])
        later_distance = bytes.fromhex('55020001020000004804') + (123457).to_bytes(4, 'big') + b'\x00'
        later_distance += bytes([-sum(later_distance) % 256])

        for initial, later, expected_seconds in ((common + distance, b'', 3720),
                                                  (distance + common[:4], common[4:] + later_distance, 3720),
                                                  (distance, later_distance, None)):
            with self.subTest(expected_seconds=expected_seconds):
                client = AsyncMock()
                client.is_connected = True

                async def send_notifications(*_):
                    callback = client.start_notify.await_args.args[1]
                    callback(None, initial)
                    if later:
                        asyncio.get_running_loop().call_later(0.01, callback, None, later)

                with patch('reader.bluetooth.BleakClient') as connect, \
                        patch('reader.bluetooth.send_authentication', side_effect=send_notifications), \
                        patch('reader.bluetooth.print') as output:
                    connect.return_value.__aenter__.return_value = client
                    reading = await read_bike('bike', b'auth', 1, power_on_grace=0.1)

                self.assertEqual(reading, BikeReading(12345.6, expected_seconds))
                self.assertEqual(output.call_args_list, [
                    call('Connected. Sending session authentication.', flush=True),
                    call('Odometer: 12,345.6 km', flush=True),
                ])


if __name__ == '__main__':
    unittest.main()
