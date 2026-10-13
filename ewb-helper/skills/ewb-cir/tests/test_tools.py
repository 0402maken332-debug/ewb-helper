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
from engineering_value import engineering, sine_settings


class CircuitTests(unittest.TestCase):
    def inspect(self, body):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / 'test.cir'
            p.write_bytes(body.encode('utf-8'))
            return check(p)

    def test_valid_divider(self):
        self.assertEqual(self.inspect('Divider\nV1 1 0 DC 12\nR1 1 2 1k\nR2 2 0 1k\n.END\n'), {'errors': [], 'warnings': []})

    def test_rectifier(self):
        r = self.inspect('Rectifier\nV1 3 0 SIN(0 12 40)\nD1 3 4 DM\nR1 4 0 820\nC1 4 0 47u\n.MODEL DM D(IS=1e-8\n+ N=1.8)\n.END\n')
        self.assertFalse(r['errors'] or r['warnings'])

    def test_bad_dc_rejected(self):
        for value in ['DC', 'DC bananas', 'NaN', '12,5']:
            with self.subTest(value=value):
                self.assertTrue(self.inspect(f'Title\nV1 1 0 {value}\nR1 1 0 1k\n.END')['errors'])

    def test_bad_sines_rejected(self):
        for value in ['SIN(0 12)', 'SIN(0 twelve 40)', 'SIN(0 12 -40)', 'SIN(0 12 0)', 'SIN(0 12 40', 'SIN(0 12 40 -1)', 'SIN(0 12 40 0 -1)']:
            with self.subTest(value=value):
                self.assertTrue(self.inspect(f'Title\nV1 1 0 {value}\nR1 1 0 1k\n.END')['errors'])

    def test_valid_optional_sine(self):
        r = self.inspect('Title\nV1 1 0 SIN(0 -12 40 0 0 -90)\nR1 1 0 1k\n.END')
        self.assertFalse(r['errors'])

    def test_unknown_waveform_not_clean(self):
        r = self.inspect('Title\nV1 1 0 PULSE(0 5 1u 1u 1u 1m 2m)\nR1 1 0 1k\n.END')
        self.assertTrue(r['warnings'])

    def test_duplicate_case_insensitive(self):
        self.assertTrue(self.inspect('Title\nR1 1 0 1k\nr1 1 0 2k\n.END')['errors'])

    def test_missing_ground(self):
        self.assertTrue(self.inspect('Title\nV1 1 2 DC 1\nR1 1 2 1k\n.END')['errors'])

    def test_missing_model(self):
        self.assertTrue(self.inspect('Title\nD1 1 0 UNKNOWN\nV1 1 0 DC 1\n.END')['errors'])

    def test_duplicate_model(self):
        self.assertTrue(self.inspect('Title\nD1 1 0 DM\n.MODEL DM D(IS=1n)\n.MODEL dm D(IS=2n)\n.END')['errors'])

    def test_bad_end(self):
        for body in ['Title\nR1 1 0 1k', 'Title\nR1 1 0 1k\n.END\n.END', 'Title\n.END\nR1 1 0 1k']:
            self.assertTrue(self.inspect(body)['errors'])

    def test_unicode_and_control_characters(self):
        for value in ['47µ', '47u\x00']:
            self.assertTrue(self.inspect(f'Title\nC1 1 0 {value}\n.END')['errors'])

    def test_bad_passives(self):
        for value in ['0', '-1k', 'nan', '1,2k']:
            self.assertTrue(self.inspect(f'Title\nR1 1 0 {value}\n.END')['errors'])

    def test_milli_mega(self):
        self.assertEqual(spice_number('1M'), Decimal('0.001'))
        self.assertEqual(spice_number('1MEG'), Decimal('1000000'))
        self.assertTrue(self.inspect('Title\nR1 1 0 1M\n.END')['warnings'])

    def test_extra_passive_tokens_not_clean(self):
        self.assertTrue(self.inspect('Title\nR1 1 0 1k unexpected\n.END')['warnings'])

    def test_hierarchy_manual_review(self):
        self.assertTrue(self.inspect('Title\n.SUBCKT UNIT 1 0\nR1 1 0 1k\n.ENDS\nX1 1 0 UNIT\n.END')['warnings'])

    def test_cli_missing_file(self):
        with tempfile.TemporaryDirectory() as folder:
            result = subprocess.run([sys.executable, str(SCRIPTS/'check_cir.py'), str(Path(folder)/'missing.cir')], capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertTrue(json.loads(result.stdout)['errors'])
        self.assertNotIn('Traceback',result.stderr)


class UnitsTests(unittest.TestCase):
    def test_common_units(self):
        for raw,q,value,unit,token in [('4.7e-5','capacitance','47','uF','47u'),('1200','resistance','1.2','kohm','1.2k'),('820','resistance','820','ohm','820'),('40','frequency','40','Hz','40'),('0.005','time','5','ms','5m'),('1e6','resistance','1','Mohm','1MEG')]:
            with self.subTest(raw=raw):
                r=engineering(raw,q)
                self.assertEqual((r['value'],r['unit'],r['spice_token']),(value,unit,token))

    def test_exact_roundtrip(self):
        for raw in ['0.0000471234567890123456789','-0.002','0','999.9999','1e-18','1e15']:
            r=engineering(raw,'voltage')
            self.assertEqual(spice_number(r['spice_token']),Decimal(raw))

    def test_display_rounding(self):
        r=engineering('999.9999','voltage')
        self.assertEqual((r['value'],r['unit']),('1','kV'))
        self.assertTrue(r['display_is_rounded'])

    def test_peak_to_rms(self):
        r=sine_settings('12','peak')
        self.assertEqual(r['peak']['spice_token'],'12')
        self.assertEqual(r['vpp']['spice_token'],'24')
        self.assertAlmostEqual(float(r['ewb_ac_voltage_rms']['si_value']),12/(2**0.5),places=12)

    def test_rms_and_vpp(self):
        self.assertAlmostEqual(float(sine_settings('12','rms')['peak']['si_value']),12*2**0.5,places=12)
        self.assertEqual(sine_settings('24','vpp')['peak']['spice_token'],'12')

    def test_invalid_units_input(self):
        for raw in ['NaN','Infinity','-Infinity']:
            with self.assertRaises(ValueError): engineering(raw,'voltage')
        with self.assertRaises(ValueError): engineering('1','nonsense')
        with self.assertRaises(ValueError): engineering('1','voltage',0)
        with self.assertRaises(ValueError): sine_settings('-1','peak')

    def test_cli_wrong_sine_quantity(self):
        result=subprocess.run([sys.executable,str(SCRIPTS/'engineering_value.py'),'12','resistance','--sine','peak'],capture_output=True,text=True)
        self.assertEqual(result.returncode,2)
        self.assertNotIn('Traceback',result.stderr)


if __name__ == '__main__':
    unittest.main()
