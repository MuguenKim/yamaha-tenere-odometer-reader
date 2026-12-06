"""Serve live CCU telemetry and a saved capture summary on localhost."""
import json
import asyncio
import threading
import time
import getpass
import secrets
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .captures import TelemetryStream, frames
from bleak import BleakClient
from reader.bluetooth import TX, authentication, send_authentication
from reader.cli import find_ccu, valid_code

ROOT = Path(__file__).resolve().parent
LIVE = {'status': 'Connecting', 'metrics': {}, 'updated': None}
LOCK = threading.Lock()


def sensor_sample(groups):
    s = groups[1]
    return {'odometer': int.from_bytes(groups[0x48][:4], 'big') / 10,
            'rpm': int.from_bytes(s[:2], 'big'), 'speed': s[2],
            'coolant': s[14] - 30, 'intake': s[15] - 30,
            'throttle': s[8] * 125 / 256, 'battery': s[6] * 18.75 / 256}


async def live_connection(qr):
    token = secrets.token_hex(16)
    while True:
        try:
            with LOCK:
                LIVE.update(status='Connecting', metrics={}, updated=None)
            target, credentials = await find_ccu(qr)
            frame = authentication(token, credentials[:14], credentials[14:20])
            stream = TelemetryStream()
            async with BleakClient(target, timeout=30, pair=True) as client:
                def receive(_, chunk):
                    for kind, groups in stream.feed(chunk):
                        if kind != 0x55 or len(groups.get(1, b'')) < 19 or len(groups.get(0x48, b'')) < 4:
                            continue
                        sample = sensor_sample(groups)
                        with LOCK:
                            for name, value in sample.items():
                                if name == 'battery' and value == 0:
                                    LIVE['metrics'].pop(name, None)
                                    continue
                                old = LIVE['metrics'].get(name, {'min': value, 'max': value})
                                LIVE['metrics'][name] = {
                                    'latest': value,
                                    'min': min(old['min'], value),
                                    'max': max(old['max'], value),
                                }
                            LIVE.update(status='Live', updated=time.time())

                await client.start_notify(TX, receive)
                await send_authentication(client, frame)
                while client.is_connected:
                    await asyncio.sleep(1)
                with LOCK:
                    LIVE.update(status='Disconnected', updated=None)
        except Exception as error:
            with LOCK:
                LIVE.update(status=f'Connection unavailable: {error}', updated=None)
        await asyncio.sleep(4)


def capture_data():
    captures = sorted((ROOT.parent / 'captures').glob('ccu-*.jsonl'))
    if not captures:
        return {'error': 'No CCU capture found.'}
    path = captures[-1]
    with path.open() as source:
        records = [json.loads(line) for line in source if line.strip()]
    data = b''.join(bytes.fromhex(record['hex']) for record in records)
    series = {}
    counts = {}
    for kind, groups in frames(data):
        key = f'{kind:02X}'
        counts[key] = counts.get(key, 0) + 1
        sample = {}
        if kind == 0x55 and len(groups.get(1, b'')) >= 19 and len(groups.get(0x48, b'')) >= 4:
            sample = sensor_sample(groups)
        elif kind == 0x56 and len(groups.get(0x023E, b'')) >= 2:
            sample = {'injection': int.from_bytes(groups[0x023E][:2], 'big') / 100}
        for name, value in sample.items():
            series.setdefault(name, []).append(value)
    metrics = {name: {'latest': values[-1], 'min': min(values), 'max': max(values),
                      'samples': values} for name, values in series.items()}
    return {'file': path.name, 'start': records[0]['time'] if records else None,
            'end': records[-1]['time'] if records else None, 'notifications': len(records),
            'frames': counts, 'metrics': metrics}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == '/':
            body = (ROOT / 'index.html').read_bytes()
            content_type = 'text/html; charset=utf-8'
        elif self.path == '/api/capture':
            body = json.dumps(capture_data()).encode()
            content_type = 'application/json'
        elif self.path == '/api/live':
            with LOCK:
                body = json.dumps(LIVE).encode()
            content_type = 'application/json'
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == '__main__':
    qr = getpass.getpass('Enter the 24 digits from the CCU QR code: ').strip()
    if not valid_code(qr):
        raise SystemExit('The QR code must contain 24 digits.')
    print('Registration may replace an existing pairing.', flush=True)
    threading.Thread(target=lambda: asyncio.run(live_connection(qr)), daemon=True).start()
    print('Dashboard at http://127.0.0.1:8765', flush=True)
    ThreadingHTTPServer(('127.0.0.1', 8765), Handler).serve_forever()
