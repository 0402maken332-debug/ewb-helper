"""Check shipped circuit examples and analytic invariants; never run a simulator."""
import json
import math
from pathlib import Path
import re
import subprocess
import sys
import unittest

SKILL = Path(__file__).resolve().parents[1]
ASSETS = SKILL / 'assets'
CHECKER = SKILL / 'scripts' / 'check_cir.py'
EXAMPLES = ('divider', 'rc-lowpass', 'rectifier', 'bjt-common-emitter')
SCALES = {'': 1, 'T': 1e12, 'G': 1e9, 'MEG': 1e6, 'K': 1e3,
          'M': 1e-3, 'U': 1e-6, 'N': 1e-9, 'P': 1e-12, 'F': 1e-15}


def number(token):
    """Independent reader for the numeric subset used by the examples."""
    match = re.fullmatch(r'([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:E[+-]?\d+)?)(MEG|[TGKMUNPF])?', token.upper())
    if not match:
        raise ValueError(f'Unexpected example number: {token}')
    return float(match[1]) * SCALES[match[2] or '']


def read_example(name, simulate=False):
    suffix = '-simulate' if simulate else ''
    lines = (ASSETS / f'{name}{suffix}.cir').read_text(encoding='ascii').splitlines()
    components, models, directives = {}, {}, []
    for line in lines[1:]:
        line = line.strip().upper()
        if not line or line.startswith('*') or line == '.END':
            continue
        if line.startswith('.MODEL '):
            match = re.fullmatch(r'\.MODEL (\w+) (\w+)\((.*)\)', line)
            if not match:
                raise ValueError(f'Unexpected example model: {line}')
            params = {key: number(value) for key, value in re.findall(r'(\w+)=([^\s]+)', match[3])}
            models[match[1]] = (match[2], params)
        elif line.startswith('.'):
            directives.append(line.split())
        else:
            tokens = line.split()
            components[tokens[0]] = tokens
    return components, models, directives


def sine(component):
    match = re.search(r'SIN\(([^()]*)\)', ' '.join(component))
    if not match:
        raise ValueError('Expected a sine source in this example.')
    return tuple(number(token) for token in match[1].split())


def remove_analysis_excitation(component):
    # Only DC 0 AC 1 before the unchanged zero-offset sine is allowed.
    if component[0].startswith('V') and component[3:7] == ['DC', '0', 'AC', '1']:
        if sine(component)[0] != 0:
            raise ValueError('DC 0 may only be added to these zero-offset examples.')
        return component[:3] + component[7:]
    return component


class ExampleTests(unittest.TestCase):
    def test_all_eight_files_are_ascii_crlf_and_have_title_and_end(self):
        for name in EXAMPLES:
            for suffix in ('', '-simulate'):
                with self.subTest(name=name, suffix=suffix):
                    raw = (ASSETS / f'{name}{suffix}.cir').read_bytes()
                    text = raw.decode('ascii')
                    self.assertTrue(raw.endswith(b'\r\n'))
                    self.assertNotIn(b'\n', raw.replace(b'\r\n', b''))
                    self.assertNotIn(b'\r', raw.replace(b'\r\n', b''))
                    lines = text.splitlines()
                    self.assertTrue(lines[0].strip())
                    self.assertFalse(lines[0].lstrip().startswith(('*', '.')))
                    records = [line.strip().upper() for line in lines[1:]
                               if line.strip() and not line.lstrip().startswith('*')]
                    self.assertEqual(records[-1], '.END')
                    self.assertEqual(records.count('.END'), 1)

    def test_all_examples_pass_strict_checker(self):
        for name in EXAMPLES:
            for suffix in ('', '-simulate'):
                with self.subTest(name=name, suffix=suffix):
                    result = subprocess.run(
                        [sys.executable, str(CHECKER), str(ASSETS / f'{name}{suffix}.cir'), '--strict'],
                        capture_output=True, text=True)
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                    self.assertEqual(json.loads(result.stdout), {'errors': [], 'warnings': []})

    def test_analysis_variants_preserve_electrical_circuit(self):
        for name in EXAMPLES:
            with self.subTest(name=name):
                imported, models, _ = read_example(name)
                simulated, sim_models, analyses = read_example(name, True)
                normalized = {key: remove_analysis_excitation(value)
                              for key, value in simulated.items()}
                self.assertEqual(imported, normalized)
                self.assertEqual(models, sim_models)
                self.assertTrue(analyses)

    def test_import_files_have_no_analysis_directives(self):
        for name in EXAMPLES:
            with self.subTest(name=name):
                _, _, directives = read_example(name)
                self.assertEqual(directives, [])

    def test_divider_voltage_current_and_power(self):
        circuit, _, _ = read_example('divider')
        self.assertEqual(circuit['V1'][1:4], ['1', '0', 'DC'])
        self.assertEqual(circuit['R1'][1:3], ['1', '2'])
        self.assertEqual(circuit['R2'][1:3], ['2', '0'])
        supply = number(circuit['V1'][4])
        r_top, r_bottom = number(circuit['R1'][3]), number(circuit['R2'][3])
        current = supply / (r_top + r_bottom)
        self.assertAlmostEqual(current, 0.006)
        self.assertAlmostEqual(current * r_bottom, 6)
        self.assertAlmostEqual(current ** 2 * r_top, 0.036)
        self.assertAlmostEqual(current ** 2 * r_bottom, 0.036)
        # Positive passive dissipation equals power delivered by the source.
        self.assertAlmostEqual(current ** 2 * (r_top + r_bottom), supply * current)

    def test_divider_sweep_covers_its_working_point(self):
        circuit, _, directives = read_example('divider', True)
        sweep = next(d for d in directives if d[0] == '.DC')
        self.assertEqual(sweep[1], 'V1')
        start, stop, step = map(number, sweep[2:])
        self.assertLessEqual(start, number(circuit['V1'][4]))
        self.assertGreaterEqual(stop, number(circuit['V1'][4]))
        self.assertEqual((stop - start) / step, 12)
        self.assertIn(['.OP'], directives)
        self.assertIn(['.PRINT', 'DC', 'V(1)', 'V(2)', 'I(V1)'], directives)

    def test_rc_cutoff_gain_and_phase_from_actual_values(self):
        circuit, _, _ = read_example('rc-lowpass')
        self.assertEqual(circuit['VIN'][1:3], ['1', '0'])
        self.assertEqual(circuit['R1'][1:3], ['1', '2'])
        self.assertEqual(circuit['C1'][1:3], ['2', '0'])
        offset, amplitude, frequency = sine(circuit['VIN'])
        self.assertEqual((offset, amplitude, frequency), (0, 1, 1000))
        time_constant = number(circuit['R1'][3]) * number(circuit['C1'][3])
        omega_tau = 2 * math.pi * frequency * time_constant
        self.assertAlmostEqual(time_constant, 0.0001)
        self.assertAlmostEqual(1 / (2 * math.pi * time_constant), 1591.549430919, places=6)
        self.assertAlmostEqual(amplitude / math.sqrt(1 + omega_tau ** 2), 0.846733015965, places=9)
        self.assertAlmostEqual(-math.degrees(math.atan(omega_tau)), -32.1419076353, places=7)

    def test_rectifier_polarity_and_illustrative_model(self):
        circuit, models, _ = read_example('rectifier')
        self.assertEqual(circuit['VIN'][1:3], ['1', '0'])
        self.assertEqual(circuit['D1'][1:4], ['1', '2', 'DTEACH'])
        self.assertEqual(circuit['RLOAD'][1:3], ['2', '0'])
        self.assertEqual(circuit['C1'][1:3], ['2', '0'])
        kind, params = models[circuit['D1'][3]]
        self.assertEqual(kind, 'D')
        self.assertEqual(params, {'IS': 1e-8, 'N': 1.8, 'RS': 0.1})
        self.assertEqual(sine(circuit['VIN']), (0, 12, 40))

    def test_rectifier_discharge_time_does_not_support_small_ripple_assumption(self):
        circuit, _, _ = read_example('rectifier')
        period = 1 / sine(circuit['VIN'])[2]
        time_constant = number(circuit['RLOAD'][3]) * number(circuit['C1'][3])
        self.assertAlmostEqual(period, 0.025)
        self.assertAlmostEqual(time_constant, 0.03854)
        self.assertLess(time_constant / period, 2)
        # A full period without recharge is only a scale estimate, not a simulated waveform.
        discharge_fraction = 1 - math.exp(-period / time_constant)
        self.assertGreater(discharge_fraction, 0.4)
        self.assertAlmostEqual(discharge_fraction, 0.4772629425, places=8)

    def test_bjt_pin_order_and_bias_active_region(self):
        circuit, models, _ = read_example('bjt-common-emitter')
        connections = {'VCC': ['5', '0'], 'VIN': ['1', '0'], 'CIN': ['1', '2'],
                       'RBT': ['5', '2'], 'RBB': ['2', '0'],
                       'RC': ['5', '4'], 'RE': ['3', '0']}
        for component, expected in connections.items():
            self.assertEqual(circuit[component][1:3], expected)
        self.assertEqual(circuit['Q1'][1:5], ['4', '2', '3', 'QTEACH'])
        kind, params = models[circuit['Q1'][4]]
        self.assertEqual(kind, 'NPN')
        self.assertEqual(params, {'IS': 1e-14, 'BF': 100, 'VAF': 100})
        self.assertEqual(sine(circuit['VIN']), (0, 0.01, 1000))
        supply = number(circuit['VCC'][4])
        top, bottom = number(circuit['RBT'][3]), number(circuit['RBB'][3])
        collector_r, emitter_r = number(circuit['RC'][3]), number(circuit['RE'][3])
        beta = params['BF']
        vth = supply * bottom / (top + bottom)
        rth = top * bottom / (top + bottom)
        base_current = (vth - 0.7) / (rth + (beta + 1) * emitter_r)
        collector_current = beta * base_current
        emitter_current = (beta + 1) * base_current
        ve = emitter_current * emitter_r
        vb = ve + 0.7
        vc = supply - collector_current * collector_r
        self.assertTrue(supply > vc > vb > ve > 0)
        self.assertAlmostEqual(collector_current, 0.001286333708, places=10)
        self.assertAlmostEqual(ve, 1.299197045126, places=9)
        self.assertAlmostEqual(vc, 7.755098763449, places=9)
        self.assertAlmostEqual(vc - ve, 6.455901718323, places=9)
        gain_estimate = -collector_r / (emitter_r + 0.02585 / emitter_current)
        self.assertAlmostEqual(gain_estimate, -3.235621153744, places=9)

    def test_transient_settings_resolve_source_and_cover_multiple_periods(self):
        minimum_cycles = {'rc-lowpass': 5, 'rectifier': 20, 'bjt-common-emitter': 10}
        for name, cycles in minimum_cycles.items():
            with self.subTest(name=name):
                circuit, _, directives = read_example(name, True)
                frequency = sine(circuit['VIN'])[2]
                tran = next(d for d in directives if d[0] == '.TRAN')
                step, stop = map(number, tran[1:])
                self.assertLessEqual(step * frequency, 0.002 + 1e-12)
                self.assertGreaterEqual(stop * frequency, cycles - 1e-12)
                printed = next(d for d in directives if d[:2] == ['.PRINT', 'TRAN'])
                self.assertIn('V(1)', printed)
                self.assertIn('V(2)' if name != 'bjt-common-emitter' else 'V(4)', printed)

    def test_ac_excitation_and_ranges(self):
        for name, top_frequency, output in [('rc-lowpass', 100000, '2'),
                                             ('bjt-common-emitter', 1000000, '4')]:
            with self.subTest(name=name):
                circuit, _, directives = read_example(name, True)
                self.assertEqual(circuit['VIN'][3:7], ['DC', '0', 'AC', '1'])
                ac = next(d for d in directives if d[0] == '.AC')
                self.assertEqual(ac[1:3], ['DEC', '20'])
                low, high = map(number, ac[3:])
                self.assertEqual((low, high), (10, top_frequency))
                self.assertLess(low, sine(circuit['VIN'])[2])
                self.assertGreater(high, sine(circuit['VIN'])[2])
                self.assertIn(['.PRINT', 'AC', f'VM({output})', f'VP({output})'], directives)


if __name__ == '__main__':
    unittest.main()
