"""Read a Yamaha CCU odometer using its 24-digit QR code."""
import argparse
import asyncio
import getpass
import secrets
import sys

from bleak import BleakScanner
from bleak.exc import BleakError
from reader.bluetooth import authentication, read, read_bike
from reader.decode import format_power_on_time

ORDER = (7, 14, 20, 0, 12, 17, 6, 22, 2, 13, 10, 1, 16, 19, 8, 21, 23, 5, 15, 3, 9, 18, 4, 11)


def valid_code(value):
    return len(value) == 24 and value.isascii() and value.isdigit()


def read_photo(path):
    try:
        from PIL import Image
        import zxingcpp
    except ImportError:
        raise RuntimeError('Photo input needs the optional packages in reader/requirements-photo.txt. See README.') from None
    try:
        with Image.open(path, formats=('PNG', 'JPEG')) as photo:
            symbols = zxingcpp.read_barcodes(photo.convert('L'), formats=zxingcpp.BarcodeFormat.QRCode)
    except (OSError, Image.DecompressionBombError):
        raise ValueError('Could not open the photo. Choose a readable JPEG or PNG.') from None
    codes = {symbol.text for symbol in symbols if valid_code(symbol.text)}
    if len(codes) != 1:
        raise ValueError('Use a clear photo showing one complete CCU QR code, or enter its digits.')
    return codes.pop()


async def main(photo=None):
    qr = read_photo(photo) if photo else getpass.getpass('Enter the 24 digits from the CCU QR code: ').strip()
    reading = await read_bike_code(qr)
    if reading.power_on_seconds is not None:
        print(f'ECU power-on time: {format_power_on_time(reading.power_on_seconds)}', flush=True)
    return reading.mileage


async def find_ccu(qr):
    if not valid_code(qr):
        raise ValueError('The QR code must contain 24 digits.')
    decoded = ''.join(qr[i] for i in ORDER)
    print('Looking for your motorcycle…', flush=True)
    matches = await BleakScanner.discover(timeout=12, return_adv=True)
    target = next((device for device, advertisement in matches.values()
                   if (advertisement.local_name or device.name or '') == 'YSCCU_' + decoded[:14]), None)
    if target is None:
        raise RuntimeError('CCU not found. Check the ignition, distance and QR code.')
    return target, decoded


async def read_code(qr):
    target, frame = await prepare_read(qr)
    return await read(target, frame, 30)


async def read_bike_code(qr):
    target, frame = await prepare_read(qr)
    return await read_bike(target, frame, 30)


async def prepare_read(qr):
    target, decoded = await find_ccu(qr)
    token = secrets.token_hex(16)
    print('Registering this reader may replace an existing pairing.', flush=True)
    return target, authentication(token, decoded[:14], decoded[14:20])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--photo", metavar="FILE", help="Read the QR from a local JPEG or PNG")
    args = parser.parse_args()
    try:
        asyncio.run(main(args.photo))
    except (ValueError, RuntimeError, BleakError, OSError) as error:
        print(str(error) or "Bluetooth operation timed out. Check the ignition and try again.", file=sys.stderr)
        sys.exit(1)
