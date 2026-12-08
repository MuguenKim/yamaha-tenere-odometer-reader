"""Connect to a Yamaha CCU and listen for an odometer reading."""
import argparse
import asyncio
import getpass
from dataclasses import dataclass

from bleak import BleakClient
from reader.decode import ecu_power_on_seconds
from reader.stream import OdometerStream, TelemetryStream

RX = "6e400002-b5a3-f393-e0a9-e50e24dcca9e"
TX = "6e400003-b5a3-f393-e0a9-e50e24dcca9e"
ACK = bytes.fromhex("5a017f0101010023")


@dataclass(frozen=True)
class BikeReading:
    mileage: float
    power_on_seconds: int | None


def authentication(token, ccu_id=None, passkey=None):
    initial = ccu_id is not None
    fields = (ccu_id, passkey, token) if initial else ("0" * 14, "0" * 6, token)
    for field, length in zip(fields, (14, 6, 32)):
        if field is None or len(field) != length or any(not 32 <= ord(c) <= 126 for c in field):
            raise ValueError(f"Authentication field must contain {length} printable ASCII characters")
    body = bytes.fromhex("aa017f0035") + "".join(fields).encode("ascii")
    body += bytes((int(initial), 0))
    return body + bytes((-sum(body) & 255,))


async def send_authentication(client, frame):
    characteristic = client.services.get_characteristic(RX)
    if characteristic is None:
        raise RuntimeError("CCU write characteristic was not discovered")
    chunk_size = characteristic.max_write_without_response_size
    for offset in range(0, len(frame), chunk_size):
        await client.write_gatt_char(characteristic, frame[offset:offset + chunk_size], response=False)


async def read(identifier, frame, timeout):
    return (await read_bike(identifier, frame, timeout, power_on_grace=0)).mileage


async def read_bike(identifier, frame, timeout, *, power_on_grace=2):
    data = bytearray()
    stream = OdometerStream()
    telemetry = TelemetryStream()
    found = asyncio.Event()
    found_power_on = asyncio.Event()
    mileage_result = None
    power_on_seconds = None
    acknowledged = False

    def receive(_, chunk):
        nonlocal acknowledged, mileage_result, power_on_seconds
        if not acknowledged:
            data.extend(chunk)
            acknowledged = ACK in data
            del data[:-(len(ACK) - 1)]
            if acknowledged:
                print("Authentication acknowledged", flush=True)
        if power_on_grace and not found_power_on.is_set():
            for kind, groups in telemetry.feed(chunk):
                if kind == 0x5B:
                    power_on_seconds = ecu_power_on_seconds(groups)
                    if power_on_seconds is not None:
                        found_power_on.set()
                        break
        if not found.is_set():
            readings = stream.feed(chunk)
            if readings:
                mileage_result = readings[0]
                print(f"Odometer: {mileage_result:,.1f} km", flush=True)
                found.set()

    async with BleakClient(identifier, timeout=30, pair=True) as client:
        await client.start_notify(TX, receive)
        print("Connected. Sending session authentication.", flush=True)
        await send_authentication(client, frame)
        try:
            await asyncio.wait_for(found.wait(), timeout)
        except asyncio.TimeoutError:
            raise RuntimeError("No odometer received. Authentication " + ("was acknowledged." if acknowledged else "was not acknowledged."))
        else:
            if power_on_grace and not found_power_on.is_set():
                try:
                    await asyncio.wait_for(found_power_on.wait(), power_on_grace)
                except asyncio.TimeoutError:
                    pass
        finally:
            if client.is_connected:
                await client.stop_notify(TX)

    return BikeReading(mileage_result, power_on_seconds)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("identifier", help="macOS Bluetooth peripheral UUID")
    parser.add_argument("--initial-pair", action="store_true", help="Register this client with the CCU")
    parser.add_argument("--timeout", type=float, default=30)
    args = parser.parse_args()
    token = getpass.getpass("Client token (32 characters): ")
    ccu_id = input("CCU ID (14 characters): ") if args.initial_pair else None
    passkey = getpass.getpass("CCU passkey (6 characters): ") if args.initial_pair else None
    asyncio.run(read(args.identifier, authentication(token, ccu_id, passkey), args.timeout))
