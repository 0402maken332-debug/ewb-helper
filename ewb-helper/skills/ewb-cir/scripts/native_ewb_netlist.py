"""Turn a SPICE-like netlist into an EWB Helper scene: wires by node, parts on a grid or at @x,y[,rot].

Node 0 gets one ground symbol per pin; nodes with three or more pins get chained connectors,
because EWB attaches one wire per pin. EWB routes the wires itself; move parts in EWB if needed.
"""
import json
import math
import re

from check_cir import spice_number
from native_ewb_library import ROOT

GROUND = {'0', 'GND'}


def part(tokens, npn_variants):
    name, letter = tokens[0], tokens[0][0].upper()
    head = name.upper()
    if head.startswith(('VM', 'AM')):
        # Meter "+" is pin 1 (EWB 5.12 observation).
        return {'kind': 'voltmeter' if head.startswith('VM') else 'ammeter', 'ref': name}, [tokens[2], tokens[1]]
    if letter == 'R':
        v = spice_number(tokens[3])
        c = {'kind': 'resistor', 'ref': name, 'value': float(v / 1000), 'unit': 'kohm'} if v >= 1000 else \
            {'kind': 'resistor', 'ref': name, 'value': float(v), 'unit': 'ohm'}
        return c, tokens[1:3]
    if letter == 'C':
        v = spice_number(tokens[3])
        c = {'kind': 'capacitor', 'ref': name, 'value': float(v), 'unit': 'F'} if v >= 1 else \
            {'kind': 'capacitor', 'ref': name, 'value': float(v * 10**6), 'unit': 'uF'}
        return c, tokens[1:3]
    if letter == 'L':
        v = spice_number(tokens[3])
        c = {'kind': 'inductor', 'ref': name, 'value': float(v), 'unit': 'H'} if v >= 1 else \
            {'kind': 'inductor', 'ref': name, 'value': float(v * 1000), 'unit': 'mH'}
        return c, tokens[1:3]
    if letter == 'V':
        rest = ' '.join(tokens[3:])
        sine = re.fullmatch(r'(?i)SIN\s*\(\s*(\S+)\s+(\S+)\s+(\S+)\s*\)', rest)
        if sine:
            if spice_number(sine[1]) != 0:
                raise ValueError(f'{name}: DC offset in SIN is not supported by the EWB AC source')
            # EWB AC source value is RMS; SPICE SIN amplitude is peak.
            rms = float(spice_number(sine[2])) / math.sqrt(2)
            return {'kind': 'ac_voltage', 'ref': name, 'value': round(rms, 9), 'unit': 'V',
                    'frequency_hz': float(spice_number(sine[3]))}, tokens[1:3]
        value = re.fullmatch(r'(?i)(?:DC\s+)?(\S+)', rest)
        if not value:
            raise ValueError(f'{name}: expected a DC value or SIN(0 amplitude frequency)')
        return {'kind': 'battery', 'ref': name, 'value': float(spice_number(value[1])), 'unit': 'V'}, tokens[1:3]
    if letter == 'Q':
        nc, nb, ne, model = tokens[1:5]
        if model.upper() == 'PNP':
            return {'kind': 'pnp', 'ref': name}, [nb, nc, ne]
        variant = model if model in npn_variants else 'default'
        if model.upper() not in ('NPN', variant.upper()):
            raise ValueError(f'{name}: unknown transistor model {model}; use NPN, PNP or one of {sorted(npn_variants)}')
        return {'kind': 'npn', 'ref': name, 'variant': variant}, [nb, nc, ne]   # pins B=0, C=1, E=2
    if letter == 'D':
        return {'kind': 'led' if len(tokens) > 3 and tokens[3].upper() == 'LED' else 'diode', 'ref': name}, tokens[1:3]
    if letter == 'X':
        # Any EWB part by kind, pins listed in EWB pin order: X1 kind n0 n1 ...
        return {'kind': tokens[1], 'ref': name}, tokens[2:]
    raise ValueError(f'Unsupported element {name}; use R, C, L, V, Q, D, VM*, AM* or X<name> <kind> <nodes>')


def netlist_scene(text):
    catalog = json.loads((ROOT / 'components.json').read_text(encoding='utf-8'))
    npn_variants = set(next(c for c in catalog['components'] if c['kind'] == 'npn')['variants'])
    comps, nodes = [], {}
    for raw in text.splitlines():
        line = raw.split(';')[0].strip()
        if not line or line[0] in '*.':
            continue
        tokens = line.split()
        place = re.fullmatch(r'@(\d+),(\d+)(?:,([0-3]))?', tokens[-1])
        if place:
            tokens.pop()
        try:
            comp, pins = part(tokens, npn_variants)
        except IndexError:
            raise ValueError(f'Too few fields: {line}') from None
        if place:
            comp['position'] = [int(place[1]), int(place[2])]
            comp['rotation'] = int(place[3] or 0)
            if comp['rotation'] == 1 and comp['kind'] in ('resistor', 'capacitor', 'inductor'):
                pins = pins[::-1]   # rotation 1 puts pin 1 on top; keep the first node on top
        i = len(comps)
        comps.append(comp)
        for pin, node in enumerate(pins):
            nodes.setdefault(node.upper() if node.upper() in GROUND else node, []).append((i, pin))
    if not comps:
        raise ValueError('Netlist has no elements')
    # EWB opens with y around 1000 in view and y growing upward; keep the grid near it.
    top = max(1300, 300 * math.ceil(len(comps) / 4) + 200)
    for i, comp in enumerate(comps):
        comp.setdefault('position', [300 + (i % 4) * 350, top - (i // 4) * 300])
    wires = []
    for node, members in nodes.items():
        if node in GROUND:
            for i, pin in members:
                x, y = comps[i]['position']
                comps.append({'kind': 'ground', 'ref': '0', 'position': [x + 40 * pin, y - 150]})
                wires.append({'from': [i, pin], 'to': [len(comps) - 1, 0]})
        elif len(members) == 2:
            wires.append({'from': list(members[0]), 'to': list(members[1]), 'node': node})
        elif len(members) > 2:
            # Chain of connectors: each has 4 pins, two of the inner ones link to neighbours.
            count = math.ceil((len(members) - 2) / 2)
            xs = [comps[i]['position'][0] for i, _ in members]
            ys = [comps[i]['position'][1] for i, _ in members]
            first = len(comps)
            for k in range(count):
                comps.append({'kind': 'connector', 'ref': f'N_{re.sub(r"[^A-Za-z0-9_]", "_", node)}_{k}',
                              'position': [sum(xs) // len(xs) + 60 * k, sum(ys) // len(ys) + 80]})
                if k:
                    wires.append({'from': [first + k - 1, 2], 'to': [first + k, 0]})
            free = [(first + k, p) for k in range(count) for p in range(4)
                    if not (k and p == 0) and not (k < count - 1 and p == 2)]
            for (i, pin), (conn, cpin) in zip(members, free):
                wires.append({'from': [i, pin], 'to': [conn, cpin], 'node': node})
    for w in wires:
        w.setdefault('node', '')
        if not re.fullmatch(r'[A-Za-z0-9_]{0,32}', w['node']):
            w['node'] = ''
    return {'components': comps, 'wires': wires}
