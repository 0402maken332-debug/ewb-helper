from pathlib import Path
import re
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from native_ewb_library import build_payload
from native_ewb_netlist import netlist_scene

# Lab 10 variant 9; opened in EWB 5.12 and solved with DC Operating Point (VB 1.228 V, VC 12.94 V).
CE = """* common emitter
VCC vcc 0 14          @1300,1150
R1 vcc b 180k         @700,1200,1
R2 b 0 18k            @700,820,1
RC vcc c 1.8k         @900,1230,1
Q1 c b e 2N2222A      @880,1000
RE e 0 1k             @900,790,1
CE e 0 100u           @1020,790,1
CIN in b 10u          @560,1000
VIN in 0 SIN(0 0.02 1k) @330,900
COUT c out 10u        @1030,1100
RL out 0 10k          @1150,950,1
"""


class NetlistTests(unittest.TestCase):
    def test_common_emitter(self):
        scene = netlist_scene(CE)
        comps = {c['ref']: c for c in scene['components']}
        self.assertEqual(comps['R1']['unit'], 'kohm')
        self.assertEqual(comps['CE']['value'], 100.0)
        self.assertAlmostEqual(comps['VIN']['value'], 0.0141421, places=6)   # RMS of 20 mV peak
        self.assertEqual(comps['VIN']['frequency_hz'], 1000.0)
        self.assertEqual(comps['Q1']['variant'], '2N2222A')
        grounds = [c for c in scene['components'] if c['kind'] == 'ground']
        self.assertEqual(len(grounds), 6)
        # Nodes vcc, b, c, e have 3-4 pins and need one connector each.
        self.assertEqual(sum(c['kind'] == 'connector' for c in scene['components']), 4)
        payload = build_payload(scene)
        self.assertEqual(len(re.findall(rb'pos i:4 ', payload)), len(scene['wires']))
        # Each pin carries one wire at most.
        ends = [tuple(e) for w in scene['wires'] for e in (w['from'], w['to'])]
        self.assertEqual(len(ends), len(set(ends)))

    def test_connector_chain_and_meters(self):
        text = 'V1 a 0 5\n' + ''.join(f'R{i} a 0 1k\n' for i in range(6)) + 'VM1 a 0\nD1 a 0\n'
        scene = netlist_scene(text)
        connectors = [i for i, c in enumerate(scene['components']) if c['kind'] == 'connector']
        self.assertEqual(len(connectors), 4)   # 9 pins on node a -> ceil((9-2)/2)
        vm = next(i for i, c in enumerate(scene['components']) if c['ref'] == 'VM1')
        plus = [w for w in scene['wires'] if w['from'] == [vm, 1] or w['to'] == [vm, 1]]
        self.assertEqual(len(plus), 1)          # meter "+" (pin 1) goes to the first node
        self.assertTrue(any(w['from'][0] in connectors and w['to'][0] in connectors for w in scene['wires']))
        build_payload(scene)

    def test_rejections(self):
        for text in ('Z1 a 0 5', 'R1 a', 'V1 a 0 SIN(1 2 3)', 'Q1 c b e BC999', 'R1 a 0 -5', ''):
            with self.subTest(text=text), self.assertRaises(ValueError):
                build_payload(netlist_scene(text))


if __name__ == '__main__':
    unittest.main()
