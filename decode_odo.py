"""Decode a complete Yamaha ICE message supplied as hexadecimal bytes."""
import argparse


def decode(frame):
    if len(frame) < 4 or frame[0] != 0x55 or sum(frame) % 256:
        raise ValueError("Invalid message type or checksum")
    offset = 2
    mileage = None
    for _ in range(frame[1]):
        if offset + 3 > len(frame) - 2:
            raise ValueError("Incomplete group header")
        identifier = int.from_bytes(frame[offset:offset + 2], "big")
        length = frame[offset + 2]
        offset += 3
        if offset + length > len(frame) - 2:
            raise ValueError("Incomplete group data")
        if identifier == 0x48:
            if length < 4:
                raise ValueError("Incomplete odometer")
            mileage = int.from_bytes(frame[offset:offset + 4], "big") / 10
        offset += length
    if offset != len(frame) - 2 or mileage is None:
        raise ValueError("Malformed message or odometer not present")
    return mileage


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("hex_message", help="Complete 0x55 message in hex")
    args = parser.parse_args()
    print(f"{decode(bytes.fromhex(args.hex_message)):,.1f} km")
