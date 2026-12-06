"""Connect to a Yamaha CCU and listen for an odometer reading."""
import argparse
import asyncio
import getpass

from bleak import BleakClient
from reader.stream import OdometerStream

RX = "6e400002-b5a3-f393-e0a9-e50e24dcca9e"
TX = "6e400003-b5a3-f393-e0a9-e50e24dcca9e"
ACK = bytes.fromhex("5a017f0101010023")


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
    data = bytearray()
    stream = OdometerStream()
    found = asyncio.Event()
    mileage_result = None
    acknowledged = False

    def receive(_, chunk):
        nonlocal acknowledged, mileage_result
        if not acknowledged:
            data.extend(chunk)
            acknowledged = ACK in data
            del data[:-(len(ACK) - 1)]
            if acknowledged:
                print("Authentication acknowledged", flush=True)
        for mileage in stream.feed(chunk):
            print(f"Odometer: {mileage:,.1f} km", flush=True)
            mileage_result = mileage
            found.set()

    async with BleakClient(identifier, timeout=30, pair=True) as client:
        await client.start_notify(TX, receive)
        print("Connected. Sending session authentication.", flush=True)
        await send_authentication(client, frame)
        try:
            await asyncio.wait_for(found.wait(), timeout)
        except asyncio.TimeoutError:
            raise RuntimeError("No odometer received. Authentication " + ("was acknowledged." if acknowledged else "was not acknowledged."))
        finally:
            if client.is_connected:
                await client.stop_notify(TX)

    return mileage_result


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
