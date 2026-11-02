from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from native_ewb_codec import encode_dcl, explode, pack, read_native
from native_ewb import battery_ground, inspect, patch_value
from native_ewb_library import ROOT


class CodecTests(unittest.TestCase):
    def test_reference_dcl_vector(self):
        self.assertEqual(explode(bytes.fromhex('00 04 82 24 25 8f 80 7f')), b'AIAIAIAIAIAIA')

    def test_boundary_round_trips(self):
        for size in (0, 1, 255, 1023, 1024, 1025, 4096):
            with self.subTest(size=size):
                data = bytes((index * 37) % 256 for index in range(size))
                self.assertEqual(explode(encode_dcl(data)), data)

    def test_wrong_line_wrapping_is_rejected(self):
        header = (ROOT / 'templates/header.txt').read_bytes()
        data = bytes(range(256)) * 5
        valid = pack(header, data)
        body = b''.join(valid[len(header):].split())
        bad = header + b'\n'.join(body[i:i+66] for i in range(0, len(body), 66))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'bad.ewb'
            path.write_bytes(bad)
            with self.assertRaises(ValueError):
                read_native(path)
            path.write_bytes(valid)
            self.assertEqual(read_native(path), data)

    def test_corrupt_crc_truncation_and_legacy_header(self):
        header = (ROOT / 'templates/header.txt').read_bytes()
        good = pack(header, b'Project_5_1\r\n{}\r\n')
        bad_crc = good[:-1] + (b'1' if good[-1:] != b'1' else b'2')
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'invalid.ewb'
            for bad in (bad_crc, good[:-4], b'EWB Circuit File\r\n/4.83AAAA'):
                with self.subTest(data=bad[-16:]):
                    path.write_bytes(bad)
                    with self.assertRaises(ValueError):
                        read_native(path)

    def test_battery_ground_and_numeric_patch_preserve_wires(self):
        with tempfile.TemporaryDirectory() as directory:
            original = Path(directory)/'battery.ewb'
            changed = Path(directory)/'changed.ewb'
            battery_ground(original, '12')
            first = inspect(original)
            self.assertEqual(len(first['elements']), 2)
            self.assertEqual(first['wires'][0]['from_ref'], '0')
            self.assertEqual(first['wires'][0]['to_ref'], 'V1')
            self.assertEqual(first['wires'][0]['to_pin'], 1)
            patch_value(original, changed, 'V1', 'battery', '9', 'V')
            second = inspect(changed)
            self.assertEqual(first['wires'], second['wires'])
            self.assertEqual(second['elements'][0]['values'][0], '9')
            self.assertEqual(inspect(original)['elements'][0]['values'][0], '12')
            with self.assertRaises(FileExistsError):
                patch_value(original, original, 'V1', 'battery', '5', 'V')

    def test_patch_rejects_wrong_type_and_unknown_unit(self):
        with tempfile.TemporaryDirectory() as directory:
            original = Path(directory)/'battery.ewb'
            battery_ground(original, '12')
            for kind, unit in [('resistor', 'ohm'), ('battery', 'kV')]:
                with self.subTest(kind=kind), self.assertRaises(ValueError):
                    patch_value(original, Path(directory)/'out.ewb', 'V1', kind, '1', unit)


if __name__ == '__main__':
    unittest.main()
