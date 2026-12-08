"""Parse Yamaha CCU messages from a Bluetooth notification stream."""
from reader.decode import decode


class OdometerStream:
    def __init__(self):
        self.buffer = bytearray()

    def feed(self, chunk):
        self.buffer.extend(chunk)
        readings = []
        while len(self.buffer) >= 2:
            if self.buffer[0] != 0x55 or self.buffer[1] != 2:
                del self.buffer[0]
                continue
            offset = 2
            incomplete = False
            for expected_id in (1, 0x48):
                if len(self.buffer) < offset + 3:
                    incomplete = True
                    break
                if int.from_bytes(self.buffer[offset:offset + 2], "big") != expected_id:
                    break
                length = self.buffer[offset + 2]
                if expected_id == 0x48 and length != 4:
                    break
                offset += 3 + length
                if len(self.buffer) < offset + 2:
                    incomplete = True
                    break
            else:
                frame = bytes(self.buffer[:offset + 2])
                try:
                    readings.append(decode(frame))
                except ValueError:
                    del self.buffer[0]
                else:
                    del self.buffer[:offset + 2]
                continue
            if incomplete:
                break
            del self.buffer[0]
        return readings


class TelemetryStream:
    """Parse complete messages and retain a possible partial header or payload."""

    COMMON_GROUP_LENGTHS = {0xF190: 17, 0xF194: 4, 0xF197: 4, 0xF1A1: 4,
                            0xF1A2: 2, 0xF421: 2, 0xF44D: 2, 0xF701: 4}

    def __init__(self):
        self.buffer = bytearray()

    def feed(self, chunk):
        data = self.buffer
        data.extend(chunk)
        position = 0
        partial = None
        result = []
        while position < len(data):
            if data[position] not in (0x55, 0x56, 0x59, 0x5A, 0x5B):
                position += 1
                continue
            offset = position + 2
            groups = {}
            if position + 1 < len(data) and data[position + 1] > 20:
                position += 1
                continue
            if position + 1 < len(data):
                for _ in range(data[position + 1]):
                    if offset + 3 > len(data):
                        offset = len(data)
                        break
                    key = int.from_bytes(data[offset:offset + 2], 'big')
                    length = data[offset + 2]
                    offset += 3
                    groups[key] = bytes(data[offset:offset + length])
                    offset += length
            end = offset + 2
            if end > len(data):
                if data[position] == 0x5B and position + 5 <= len(data):
                    first_group = int.from_bytes(data[position + 2:position + 4], 'big')
                    if self.COMMON_GROUP_LENGTHS.get(first_group) == data[position + 4]:
                        # A known common-record header can have header-like bytes in its payload.
                        partial = position
                        break
                if partial is None:
                    partial = position
            elif sum(data[position:end]) % 256 == 0:
                result.append((data[position], groups))
                position = end
                partial = None
                continue
            position += 1
        del data[:partial if partial is not None else position]
        return result
