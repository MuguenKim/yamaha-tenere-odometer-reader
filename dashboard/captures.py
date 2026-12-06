"""Summarize Yamaha telemetry in a captured BLE notification JSONL file."""
import argparse
import collections
import json

FIELD_NAMES = ['engine_speed_high', 'engine_speed_low', 'vehicle_speed', 'injection_time',
               'ignition_timing', 'idle_control', 'battery_voltage', 'throttle_voltage',
               'relative_throttle', 'accelerator_voltage', 'relative_accelerator',
               'oxygen_bank1', 'oxygen_bank2', 'tilt_or_oil_pressure', 'coolant_temperature',
               'intake_temperature', 'intake_pressure_1', 'intake_pressure_2', 'atmospheric_pressure',
               'gear_or_neutral', 'riding_mode', 'switch_inputs', 'oxygen_feedback',
               'fuel_injection_fault_count', 'fault_code_high', 'fault_code_low', 'fuel_system_status',
               'engine_load', 'secondary_air', 'short_fuel_correction_bank1',
               'long_fuel_correction_bank1', 'short_fuel_correction_bank2', 'long_fuel_correction_bank2']


class TelemetryStream:
    """Parse complete messages and retain a possible partial header or payload."""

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


def frames(data):
    return iter(TelemetryStream().feed(data))


def main(path, show_raw=False):
    with open(path) as capture:
        data = b''.join(bytes.fromhex(json.loads(line)['hex']) for line in capture)
    counts = collections.Counter()
    values = collections.defaultdict(list)
    raw_fields = collections.defaultdict(list)
    identifiers = {}
    for kind, groups in frames(data):
        counts[kind] += 1
        if kind == 0x5B:
            identifiers = {f'{key:04X}': value.hex() for key, value in groups.items() if key != 0xF190}
        if kind == 0x56 and len(groups.get(0x023E, b'')) >= 2:
            values['injection_value_app_units'].append(int.from_bytes(groups[0x023E][:2], 'big') / 100)
        if kind != 0x55 or 1 not in groups or 0x48 not in groups:
            continue
        sensor = groups[1]
        if len(sensor) < 19 or len(groups[0x48]) < 4:
            continue
        for name, value in zip(FIELD_NAMES, sensor):
            raw_fields[name].append(value)
        for name, value in {
            'odometer_km': int.from_bytes(groups[0x48][:4], 'big') / 10,
            'engine_rpm': int.from_bytes(sensor[:2], 'big'),
            'speed_kmh': sensor[2],
            'coolant_c': sensor[14] - 30,
            'intake_air_c': sensor[15] - 30,
            'throttle_percent': sensor[8] * 125 / 256,
            'battery_v': sensor[6] * 18.75 / 256,
        }.items():
            values[name].append(value)
    print('Frames:', ', '.join(f'0x{k:02x}={v}' for k, v in sorted(counts.items())))
    for name, entries in values.items():
        print(f'{name}: {min(entries):.2f} to {max(entries):.2f}')
    if show_raw:
        print('\nRaw 0x0001 bytes (app labels, scaling unverified):')
        for name, entries in raw_fields.items():
            print(f'{name}: {min(entries)} to {max(entries)}')
        print('\nIdentification fields (hex; VIN omitted):')
        for key, value in sorted(identifiers.items()):
            print(f'{key}: {value}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('capture')
    parser.add_argument('--all', action='store_true', help='Include all labelled raw fields and identifiers')
    args = parser.parse_args()
    main(args.capture, args.all)
