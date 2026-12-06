"""Find and decode odometer frames in a concatenated notification stream."""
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
