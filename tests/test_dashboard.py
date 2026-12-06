import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from dashboard.captures import TelemetryStream
from dashboard.server import sensor_sample
from tenere_odo import find_ccu


def packet(odometer):
    sensor = bytes(19)
    body = bytes.fromhex('5502000113') + sensor + bytes.fromhex('004804')
    body += odometer.to_bytes(4, 'big') + bytes(1)
    return body + bytes([-sum(body) % 256])


class DashboardTests(unittest.TestCase):
    def test_stream_emits_each_sample_once_across_fragment_boundaries(self):
        first, second = packet(100), packet(200)
        damaged = first[:-1] + bytes([first[-1] ^ 1])
        stream = TelemetryStream()
        self.assertEqual(stream.feed(damaged + first[:3]), [])
        frames = stream.feed(first[3:] + second)
        self.assertEqual([sensor_sample(groups)['odometer'] for _, groups in frames], [10, 20])
        self.assertEqual(stream.feed(b''), [])


class DiscoveryTests(unittest.IsolatedAsyncioTestCase):
    @patch('tenere_odo.BleakScanner.discover', new_callable=AsyncMock)
    async def test_discovers_only_the_labelled_ccu(self, discover):
        bike = SimpleNamespace(name=None)
        discover.return_value = {
            'other': (SimpleNamespace(name=None), SimpleNamespace(local_name='YSCCU_other')),
            'target': (bike, SimpleNamespace(local_name='YSCCU_' + '1' * 14)),
        }
        target, decoded = await find_ccu('1' * 24)
        self.assertIs(target, bike)
        self.assertEqual(decoded, '1' * 24)
