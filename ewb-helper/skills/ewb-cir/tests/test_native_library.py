import copy
from decimal import Decimal
import json
from pathlib import Path
import re
import tempfile
import unittest

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from native_ewb_library import ROOT, build_payload, generate


def fields(payload):
    text = payload.decode('cp1251')
    result = []
    for block in re.findall(r'^      Comp \r\n      \{.*?^      \}', text, re.M | re.S):
        def vector(key):
            match = re.search(key + r' [ri]:\d+ ([^\r\n]*)', block)
            return match[1].split()
        result.append((int(re.search(r'PartNum i (\d+)', block)[1]),
                       re.search(r'RefID A "([^"]*)"', block)[1],
                       vector('Value'), vector('ModelUnits')))
    return result


class LibraryTests(unittest.TestCase):
    def test_all_observed_sample_values_and_units(self):
        catalog = json.loads((ROOT / 'components.json').read_text(encoding='utf-8'))
        for entry in catalog['components']:
            if entry.get('generation_enabled') is False:
                with self.assertRaises(ValueError):
                    build_payload({'components': [{'kind': entry['kind'], 'ref': 'X1', 'unit': '', 'value': 0}]})
                continue
            if 'variants' in entry:
                continue
            inverse = {v: k for k, v in entry['units'].items()}
            for sample in entry['samples']:
                with self.subTest(sample=sample['file']):
                    kind = entry['kind']
                    component = {'kind': kind, 'ref': '0' if kind == 'ground' else 'X1',
                                 'unit': inverse[int(sample['unit_codes'][0])]}
                    if kind != 'ground':
                        component['value'] = sample['values'][0]
                    if kind in ('ac_voltage', 'ac_current'):
                        component['frequency_hz'] = sample['values'][1]
                    parts = fields(build_payload({'components': [component]}))
                    self.assertEqual(len(parts), 1)
                    part, ref, values, units = parts[0]
                    self.assertEqual(part, entry['part_number'])
                    self.assertEqual(Decimal(values[0]), Decimal(sample['values'][0]))
                    self.assertEqual(int(units[0]), int(sample['unit_codes'][0]))
                    if kind in ('ac_voltage', 'ac_current'):
                        self.assertEqual(values[1:3], sample['values'][1:3])

    def test_six_components_and_physical_values(self):
        scene = json.loads((ROOT / 'examples/components.json').read_text(encoding='utf-8'))
        parts = fields(build_payload(scene))
        self.assertEqual(len(parts), 6)
        resistor, capacitor = parts[3:5]
        self.assertEqual(Decimal(resistor[2][0]) * 1000, Decimal(1200))
        self.assertEqual(resistor[3][0], '1')
        self.assertEqual(Decimal(capacitor[2][0]) / 1000000, Decimal('0.000047'))
        self.assertEqual(capacitor[3][0], '2')

    def test_project_structure_and_round_trip(self):
        scene = json.loads((ROOT / 'examples/components.json').read_text(encoding='utf-8'))
        payload = build_payload(scene)
        self.assertEqual(payload.count(b'{'), payload.count(b'}'))
        self.assertNotIn(b'__COMPONENTS__', payload)
        with tempfile.TemporaryDirectory() as directory:
            output = generate(scene, Path(directory) / 'test.ewb')
            from native_ewb_codec import read_native
            self.assertEqual(read_native(output), payload)
            with self.assertRaises(FileExistsError):
                generate(scene, output)

    def test_unknown_units_and_invalid_values_rejected(self):
        valid = {'kind': 'resistor', 'ref': 'R1', 'value': 1, 'unit': 'kohm'}
        for update in [{'unit': 'uF'}, {'value': 0}, {'value': -1}, {'value': 'NaN'},
                       {'value': 'Infinity'}, {'ref': 'R"1'}, {'position': [-1, 100]}]:
            with self.subTest(update=update), self.assertRaises((ValueError, ArithmeticError)):
                build_payload({'components': [dict(valid, **update)]})

    def test_duplicate_ref_rejected(self):
        component = {'kind': 'battery', 'ref': 'V1', 'value': 12, 'unit': 'V'}
        with self.assertRaises(ValueError):
            build_payload({'components': [component, component]})

    def test_model_variants_include_exact_model_parameters(self):
        catalog = json.loads((ROOT / 'components.json').read_text(encoding='utf-8'))
        for entry in catalog['components']:
            for variant, evidence in entry.get('variants', {}).items():
                with self.subTest(kind=entry['kind'], variant=variant):
                    if evidence.get('generation_enabled') is False:
                        with self.assertRaises(ValueError):
                            build_payload({'components': [{'kind': entry['kind'], 'variant': variant, 'ref': 'X1'}]})
                        continue
                    payload = build_payload({'components': [{'kind': entry['kind'], 'variant': variant, 'ref': 'X1'}]})
                    model = (ROOT / evidence['model_template']).read_bytes()
                    self.assertIn(model, payload)
                    self.assertIn(('ModelName R "'+evidence['model_name']+'"').encode('ascii'), payload)
                    self.assertEqual(payload.count(b'{'), payload.count(b'}'))

    def test_npn_from_native_lab_save(self):
        scene = {'components': [{'kind': 'npn', 'ref': 'Q1'}, {'kind': 'npn', 'ref': 'Q2'},
                                {'kind': 'pnp', 'ref': 'Q3'}]}
        payload = build_payload(scene)
        parts = [(int(part), ref.decode('ascii')) for part, ref in re.findall(
            rb'PartNum i (\d+) \r\n        Position[^\r]*\r\n        ModelUnits[^\r]*\r\n'
            rb'        Common \r\n        \{ \r\n          RefID A "([^"]*)"', payload)]
        self.assertEqual(parts, [(5, 'Q1'), (5, 'Q2'), (11, 'Q3')])
        self.assertEqual(payload.count(b' Name R "spice:NPN_EDU"'), 1)
        self.assertEqual(payload.count(b' Name R "spice:PNP_EDU"'), 1)
        catalog = json.loads((ROOT / 'components.json').read_text(encoding='utf-8'))
        npn = next(c for c in catalog['components'] if c['kind'] == 'npn')['variants']['default']
        self.assertEqual(npn['pins'], {'B': 0, 'C': 1, 'E': 2})
        self.assertEqual(len(npn['parameters']), 41)

    def test_instrument_presets_keep_symbols_and_settings(self):
        catalog = json.loads((ROOT / 'components.json').read_text(encoding='utf-8'))
        for entry in catalog['instruments']:
            for preset, evidence in entry['variants'].items():
                with self.subTest(kind=entry['kind'], preset=preset):
                    payload = build_payload({'components': [], 'instruments': [{'kind': entry['kind'], 'preset': preset}]})
                    self.assertEqual(payload.count(b'      Instrument \r\n'), 1)
                    self.assertIn((ROOT / evidence['settings_template']).read_bytes(), payload)

    def test_external_transmission_line_record_and_model(self):
        payload = build_payload({'components': [{'kind': 'lossless_line', 'ref': 'T1'}]})
        self.assertEqual(payload.count(b'      ExtComp \r\n'), 1)
        self.assertIn(b'Name R "ANALOG:trans"', payload)
        self.assertIn(b'PartNum i 61 ', payload)
        self.assertIn(b'Params r:6 50 1e-07 1 0 0 0 ', payload)
        with tempfile.TemporaryDirectory() as directory:
            output = generate({'components': [{'kind': 'lossless_line', 'ref': 'T1'}]}, Path(directory)/'line.ewb')
            from native_ewb_codec import read_native
            self.assertEqual(read_native(output), payload)

    def test_wired_examples_address_elements_and_pins(self):
        # Both examples were opened in EWB 5.12 and solved with DC Operating Point.
        scene = json.loads((ROOT / 'examples/wired_common_emitter.json').read_text(encoding='utf-8'))
        payload = build_payload(scene)
        wires = re.findall(rb'pos i:4 (\d+) (\d+) (\d+) (\d+) ', payload)
        self.assertIn((b'2', b'0', b'3', b'1'), wires)  # Q1 base to RB
        self.assertIn((b'2', b'2', b'5', b'0'), wires)  # Q1 emitter to ground
        self.assertIn(b'Position i:3 3 777 789', payload)
        self.assertEqual(payload.count(b'segs i:2 1 1 '), len(scene['wires']))
        scene = json.loads((ROOT / 'examples/wired_divider_load.json').read_text(encoding='utf-8'))
        payload = build_payload(scene)
        self.assertEqual(payload.count(b'PartNum i 9 '), 1)
        self.assertEqual(len(re.findall(rb'pos i:4 ', payload)), 7)
        with tempfile.TemporaryDirectory() as directory:
            from native_ewb import inspect
            output = generate(scene, Path(directory) / 'divider.ewb')
            refs = [(w['from_ref'], w['to_ref']) for w in inspect(output)['wires']]
            self.assertIn(('R1', 'N1'), refs)

    def test_wire_rejections(self):
        base = [{'kind': 'resistor', 'ref': 'R1', 'value': 1, 'unit': 'kohm'},
                {'kind': 'resistor', 'ref': 'R2', 'value': 1, 'unit': 'kohm'},
                {'kind': 'ground', 'ref': '0'}, {'kind': 'ground', 'ref': '0'},
                {'kind': 'text_box', 'ref': 'Q1'}]
        for wires in (
                [{'from': ['R1', 0], 'to': ['R2', 0]}, {'from': ['R1', 0], 'to': [2, 0]}],  # pin reused
                [{'from': ['R1', 0], 'to': ['0', 0]}],  # ambiguous ground
                [{'from': ['R1', 2], 'to': ['R2', 0]}],  # no such pin
                [{'from': ['R1', 0], 'to': ['R1', 0]}],
                [{'from': ['Q1', 0], 'to': ['R1', 0]}],  # text box has no terminals
                [{'from': ['R1', 0], 'to': ['R2', 0], 'segments': [['diagonal', 3]]}],
                [{'from': ['R1', 0], 'to': ['R2', 0], 'node': 'a"b'}]):
            with self.subTest(wires=wires), self.assertRaises(ValueError):
                build_payload({'components': base, 'wires': wires})
        with self.assertRaises(ValueError):
            build_payload({'components': [dict(base[0], rotation=4)]})

    def test_every_bin_part_builds_with_its_models(self):
        # The all-parts sheet opened in EWB 5.12 and re-saved with the same 154 elements and models.
        catalog = json.loads((ROOT / 'components.json').read_text(encoding='utf-8'))
        parts = catalog['bin_parts']
        self.assertEqual(len(parts), 154)
        self.assertEqual(len({p['kind'] for p in parts}), 154)
        scene = json.loads((ROOT / 'examples/all_bin_parts.json').read_text(encoding='utf-8'))
        payload = build_payload(scene)
        records = re.findall(rb'^      (Comp|ExtComp|Instrument) \r\n', payload, re.M)
        self.assertEqual(len(records), 154)
        self.assertEqual(len(re.findall(rb'^      Model \r\n', payload, re.M)), len({Path(m).name for p in parts for m in p['model_templates']}))
        for part in parts:
            with self.subTest(kind=part['kind']):
                self.assertTrue((ROOT / part['template']).is_file())
                if part['record'] == 'Instrument':
                    self.assertEqual(part['pins'], 0)

    def test_bin_parts_keep_defaults_and_accept_wires(self):
        with self.assertRaises(ValueError):
            build_payload({'components': [{'kind': 'led', 'ref': 'D1', 'value': 2}]})
        with self.assertRaises(ValueError):
            build_payload({'components': [{'kind': 'oscilloscope', 'ref': 'XSC1'},
                                          {'kind': 'oscilloscope', 'ref': 'XSC2'}]})
        with self.assertRaisesRegex(ValueError, 'bin:voltage_switch'):
            build_payload({'components': [{'kind': 'voltage_switch', 'ref': 'S1', 'unit': '', 'value': 0}]})
        payload = build_payload({'components': [
            {'kind': 'bin:voltage_switch', 'ref': 'S1'}, {'kind': 'ic_74xx', 'ref': 'U1', 'rotation': 1},
            {'kind': 'ground', 'ref': '0'}],
            'wires': [{'from': ['U1', 13], 'to': ['S1', 0]}, {'from': ['U1', 6], 'to': ['0', 0]}]})
        self.assertIn(b'Name R "CHIP:7400"', payload)
        self.assertIn(b'pos i:4 1 13 0 0 ', payload)
        with self.assertRaises(ValueError):
            build_payload({'components': [{'kind': 'ic_74xx', 'ref': 'U1'}, {'kind': 'ground', 'ref': '0'}],
                           'wires': [{'from': ['U1', 14], 'to': ['0', 0]}]})


if __name__ == '__main__':
    unittest.main()
