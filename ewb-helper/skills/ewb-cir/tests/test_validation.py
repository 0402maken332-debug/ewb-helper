"""Regressions for false clean results, bounded numbers and structural checks."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from decimal import Decimal

SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'
sys.path.insert(0, str(SCRIPTS))
from check_cir import check, spice_number


class ValidationTests(unittest.TestCase):
    def inspect(self, extra='', base='V1 1 0 DC 12\nR1 1 0 1k'):
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / 'test.cir'
            file.write_bytes(f'Test circuit\n{base}\n{extra}\n.END\n'.encode('ascii'))
            return check(file)

    def test_bad_analysis_directives_are_errors(self):
        for directive in ['.OP garbage', '.TRAN bananas', '.TRAN 1u',
                          '.TRAN 0 1m', '.TRAN 1u -1m', '.TRAN 1u 1m 2m',
                          '.TRAN 1u 1m 0 0', '.AC', '.AC DEC 0 10 100',
                          '.AC DEC 2.5 10 100', '.AC DEC 10 100 10',
                          '.AC LOG 10 1 100', '.DC', '.DC V1 0 12 0',
                          '.DC V1 0 12 -1', '.DC V1 12 0 1',
                          '.DC UNKNOWN 0 12 1', '.PRINT TRAN']:
            with self.subTest(directive=directive):
                self.assertTrue(self.inspect(directive)['errors'])

    def test_valid_analysis_directives(self):
        for directive in ['.OP', '.TRAN 1u 1m', '.TRAN 1u 1m 100u 2u',
                          '.AC DEC 10 1 100', '.AC OCT 20 1 1k',
                          '.AC LIN 2 10 10', '.DC v1 0 12 1', '.DC V1 12 0 -1',
                          '.DC V1 0 12 1 I1 0 1m 100u',
                          '.PRINT DC V(1) V(1,0) I(V1)',
                          '.PRINT AC VM(1) VP(1)', '.PLOT TRAN V(1)']:
            with self.subTest(directive=directive):
                base = 'V1 1 0 DC 12 AC 1\nR1 1 0 1k\nI1 1 0 DC 0'
                if directive.startswith(('.PRINT', '.PLOT')):
                    analysis = directive.split()[1]
                    directive = {'DC': '.DC V1 0 12 1', 'AC': '.AC DEC 10 1 100',
                                 'TRAN': '.TRAN 1u 1m'}[analysis] + '\n' + directive
                self.assertEqual(self.inspect(directive, base), {'errors': [], 'warnings': []})

    def test_output_analysis_mismatch_warns(self):
        result = self.inspect('.AC DEC 10 1 1k\n.PRINT TRAN V(1)')
        self.assertFalse(result['errors'])
        self.assertTrue(any('no matching analysis' in warning for warning in result['warnings']))

    def test_ac_specific_outputs_in_transient_warn(self):
        result = self.inspect('.TRAN 1u 1m\n.PRINT TRAN VDB(1) VP(1)')
        self.assertFalse(result['errors'])
        self.assertTrue(any('AC-specific output' in warning for warning in result['warnings']))

    def test_output_undeclared_nodes_or_components(self):
        for directive in ['.PRINT TRAN V(999)', '.PRINT DC I(V999)', '.PRINT DC V(01)']:
            self.assertTrue(self.inspect(directive)['errors'])

    def test_unparsed_output_and_branch_current_warn(self):
        for directive in ['.PRINT AC DB(V(1))', '.PRINT DC I(R1)']:
            self.assertTrue(self.inspect(directive)['warnings'])

    def test_uic_requires_initial_condition_review(self):
        result = self.inspect('.TRAN 1u 1m UIC')
        self.assertFalse(result['errors'])
        self.assertTrue(result['warnings'])

    def test_combined_dc_ac_sine(self):
        for payload in ['AC 1', 'AC 1 -90', 'DC 0 AC 1',
                        '0 AC 1 SIN(0 1 1k)', 'DC 0 AC 1 90 SIN(0 1 1k)',
                        'DC 0 SIN(0 1 1k)', 'SIN(0 1 1k) AC 1',
                        'AC 1 SIN(0 1 1k) DC 0']:
            with self.subTest(payload=payload):
                result = self.inspect(base=f'V1 1 0 {payload}\nR1 1 0 1k')
                self.assertEqual(result, {'errors': [], 'warnings': []})

    def test_bad_ac_source(self):
        for payload in ['AC', 'AC bananas', 'AC -1', 'AC 1 bananas', 'DC 0 AC']:
            with self.subTest(payload=payload):
                self.assertTrue(self.inspect(base=f'V1 1 0 {payload}\nR1 1 0 1k')['errors'])

    def test_unknown_or_extra_source_syntax_is_not_clean(self):
        for payload in ['DC 0 AC 1 PULSE(0 1 0 1u 1u 1m 2m)', 'DC 1 extra',
                        'DC 1 DC 2', 'PWL(0 0 1m 1)']:
            with self.subTest(payload=payload):
                self.assertTrue(self.inspect(base=f'V1 1 0 {payload}\nR1 1 0 1k')['warnings'])

    def test_unknown_model_and_device_extras_not_clean(self):
        for extra, device in [('.MODEL DM BANANA', 'D1 1 0 DM'),
                              ('.MODEL DM D(IS=1n)', 'D1 1 0 DM unexpected garbage'),
                              ('.MODEL DM D(IS=1n LEVEL=2)', 'D1 1 0 DM')]:
            with self.subTest(extra=extra, device=device):
                result = self.inspect(extra, f'V1 1 0 DC 1\n{device}')
                self.assertFalse(result['errors'])
                self.assertTrue(result['warnings'])

    def test_malformed_models_are_errors(self):
        for model in ['.MODEL DM', '.MODEL DM D(IS=1n', '.MODEL DM D(IS=bananas)',
                      '.MODEL DM D(IS=0)', '.MODEL DM D(N=-1)',
                      '.MODEL DM D(RS=-1)', '.MODEL DM D(IS=1n nonsense)']:
            with self.subTest(model=model):
                self.assertTrue(self.inspect(model, 'V1 1 0 DC 1\nD1 1 0 DM')['errors'])

    def test_model_type_mismatch(self):
        self.assertTrue(self.inspect('.MODEL DM NPN(IS=1n)', 'V1 1 0 DC 1\nD1 1 0 DM')['errors'])
        self.assertTrue(self.inspect('.MODEL QM D(IS=1n)', 'V1 1 0 DC 1\nQ1 1 1 0 QM')['errors'])

    def test_valid_model_parameters_and_optional_parentheses(self):
        for model in ['.MODEL DM D', '.MODEL DM D(IS = 1n, N=1.8, RS=0)',
                      '.MODEL DM D IS=1n N=1.8', '.MODEL DM D(IS=1n\n+ N=1.8)']:
            with self.subTest(model=model):
                self.assertEqual(self.inspect(model, 'V1 1 0 DC 1\nD1 1 0 DM'), {'errors': [], 'warnings': []})

    def test_duplicate_model_parameters_warn(self):
        result = self.inspect('.MODEL DM D(IS=1n IS=2n)', 'V1 1 0 DC 1\nD1 1 0 DM')
        self.assertFalse(result['errors'])
        self.assertTrue(result['warnings'])

    def test_floating_island_despite_ground_elsewhere(self):
        result = self.inspect('R2 2 3 1k\nR3 2 3 2k')
        self.assertFalse(result['errors'])
        self.assertTrue(any('Floating island' in warning for warning in result['warnings']))

    def test_capacitor_only_dc_path(self):
        result = self.inspect(base='V1 1 0 DC 1\nC1 1 2 1u\nC2 2 0 1u')
        self.assertFalse(result['errors'])
        self.assertTrue(any('no structural DC path' in warning for warning in result['warnings']))

    def test_current_source_is_not_dc_conductance(self):
        result = self.inspect(base='V1 1 0 DC 1\nI1 1 2 DC 1m\nC1 2 0 1u')
        self.assertTrue(any('no structural DC path' in warning for warning in result['warnings']))

    def test_resistor_restores_dc_path(self):
        base = 'V1 1 0 DC 1\nC1 1 2 1u\nC2 2 0 1u\nR1 2 0 1MEG'
        self.assertEqual(self.inspect(base=base), {'errors': [], 'warnings': []})

    def test_voltage_source_and_inductor_loops_warn(self):
        for base in ['V1 1 0 DC 1\nV2 1 0 DC 2',
                     'V1 1 0 DC 0\nL1 1 0 1m',
                     'V1 1 0 DC 1\nV2 1 2 DC 1\nL1 2 0 1m']:
            with self.subTest(base=base):
                self.assertTrue(any('loop' in warning for warning in self.inspect(base=base)['warnings']))

    def test_voltage_source_tree_is_valid(self):
        base = 'V1 1 0 DC 1\nV2 2 1 DC 1\nR1 2 0 1k'
        self.assertEqual(self.inspect(base=base), {'errors': [], 'warnings': []})

    def test_unknown_device_or_external_file_skips_structural_claims(self):
        for extra in ['X1 2 3 UNIT', '.INCLUDE library.cir']:
            result = self.inspect('R2 2 3 1k\nR3 2 3 2k\n' + extra)
            self.assertTrue(any('checks skipped' in warning for warning in result['warnings']))
            self.assertFalse(any('Floating island' in warning for warning in result['warnings']))

    def test_bad_nodes_do_not_crash_graph(self):
        for node in ['01', '-1', 'output']:
            with self.subTest(node=node):
                self.assertTrue(self.inspect(base=f'V1 {node} 0 DC 1\nR1 {node} 0 1k')['errors'])

    def test_extreme_numbers_are_structured_errors(self):
        for value in ['1e999999999999999999999999', '1e301', '1e-301',
                      '1e300T', '1' * 257, '0e999999999999999999999999']:
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    spice_number(value)
                self.assertTrue(self.inspect(base=f'V1 1 0 DC 1\nR1 1 0 {value}')['errors'])

    def test_long_numeric_nodes_do_not_crash_structural_checks(self):
        node = '1' * 5000
        result = self.inspect(f'R2 {node} 2 1k\nR3 2 {node} 2k')
        self.assertFalse(result['errors'])
        self.assertTrue(any('Floating island' in warning for warning in result['warnings']))

    def test_bounded_numbers_keep_decimal_precision(self):
        for token, expected in [('1e300', '1e300'), ('1e-300', '1e-300'),
                                ('1.2345678901234567890123456789k', '1234.5678901234567890123456789')]:
            self.assertEqual(spice_number(token), Decimal(expected))

    def test_cli_strict_and_numeric_error_have_json_no_traceback(self):
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / 'test.cir'
            file.write_text('Test\nV1 1 0 DC 1\nR1 1 0 1k\n.MODEL DM BANANA\n.END\n', encoding='ascii')
            for strict, expected in [(False, 0), (True, 1)]:
                command = [sys.executable, str(SCRIPTS / 'check_cir.py'), str(file)]
                result = subprocess.run(command + (['--strict'] if strict else []), capture_output=True, text=True)
                self.assertEqual(result.returncode, expected)
                self.assertTrue(json.loads(result.stdout)['warnings'])
                self.assertNotIn('Traceback', result.stderr)
            file.write_text('Test\nV1 1 0 DC 1\nR1 1 0 1e999999999999999999999999\n.END\n', encoding='ascii')
            result = subprocess.run([sys.executable, str(SCRIPTS / 'check_cir.py'), str(file)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 1)
            self.assertTrue(json.loads(result.stdout)['errors'])
            self.assertNotIn('Traceback', result.stderr)


if __name__ == '__main__':
    unittest.main()
