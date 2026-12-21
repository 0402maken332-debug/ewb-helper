"""Turn a SPICE-like netlist into an EWB Helper scene: wires by node, parts on a grid or at @x,y[,rot].

Node 0 gets one ground symbol per pin; nodes with three or more pins get chained connectors,
because EWB attaches one wire per pin. EWB routes the wires itself; move parts in EWB if needed.
"""
from decimal import Decimal
import json
import math
import re

from check_cir import spice_number
from native_ewb_library import ROOT

GROUND = {'0', 'GND'}
# Unit name -> power of ten, per kind; codes for each name are in components.json (all seen in EWB 5.12).
SCALES = {
    'resistor': {'ohm': 0, 'kohm': 3, 'Mohm': 6},
    'capacitor': {'pF': -12, 'nF': -9, 'uF': -6, 'mF': -3, 'F': 0},
    'inductor': {'uH': -6, 'mH': -3, 'H': 0},
    'battery': {'mV': -3, 'V': 0},
    'ac_voltage': {'mV': -3, 'V': 0, 'kV': 3},
}


def shown(kind, token):
    """(value, unit) so that EWB shows the number the way a variant table writes it: 150n -> 150 nF,
    470 -> 470 ohm, 4.7k -> 4.7 kohm (the largest unit that keeps the number at 1 or more)."""
    value = spice_number(token)
    if value <= 0 and kind in ('resistor', 'capacitor', 'inductor'):
        raise ValueError(f'{token}: value must be positive')
    units = sorted(SCALES[kind].items(), key=lambda item: item[1])
    unit, power = units[0]
    for name, p in units:
        if abs(value) >= Decimal(10) ** p:
            unit, power = name, p
    number = value.scaleb(-power).normalize()
    return float(number), unit


def part(tokens, npn_variants):
    name, letter = tokens[0], tokens[0][0].upper()
    head = name.upper()
    if head.startswith(('VM', 'AM')):
        # Meter "+" is pin 1 (EWB 5.12 observation).
        return {'kind': 'voltmeter' if head.startswith('VM') else 'ammeter', 'ref': name}, [tokens[2], tokens[1]]
    if letter in 'RCL':
        kind = {'R': 'resistor', 'C': 'capacitor', 'L': 'inductor'}[letter]
        value, unit = shown(kind, tokens[3])
        return {'kind': kind, 'ref': name, 'value': value, 'unit': unit}, tokens[1:3]
    if letter == 'V':
        rest = ' '.join(tokens[3:])
        ac = re.fullmatch(r'(?i)AC\s*\(\s*(\S+)\s+(\S+)\s*\)', rest)
        if ac:
            # The number as written (EWB treats it as RMS), no peak conversion.
            value, unit = shown('ac_voltage', ac[1])
            return {'kind': 'ac_voltage', 'ref': name, 'value': value, 'unit': unit,
                    'frequency_hz': float(spice_number(ac[2]))}, tokens[1:3]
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
            raise ValueError(f'{name}: expected a DC value, AC(rms frequency) or SIN(0 peak frequency)')
        number, unit = shown('battery', value[1])
        return {'kind': 'battery', 'ref': name, 'value': number, 'unit': unit}, tokens[1:3]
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


def file_token(value):
    """4.7k -> 4k7, 100k -> 100k, 0.5 -> 0_5: safe in file names, like lab file names."""
    m = re.fullmatch(r'(\d+)\.(\d+)([A-Za-z]+)', value)
    return f'{m[1]}{m[3]}{m[2]}' if m else re.sub(r'[^A-Za-z0-9_]', '_', value)


def variants(text):
    """Expand `.param NAME=value ...` and `.sweep NAME v1 v2 ...` into [(suffix, netlist text)].

    `{NAME}` in element lines takes the parameter's value. Each .sweep line gives one file per value
    (other parameters keep their .param value); without .sweep the result is one netlist, suffix ''.
    """
    params, sweeps = {}, []
    for raw in text.splitlines():
        line = raw.split(';')[0].strip()
        head = line.split(None, 1)
        if not head:
            continue
        if head[0].lower() == '.param':
            for name, value in re.findall(r'(\w+)\s*=\s*(\S+)', line[6:]):
                params[name] = value
        elif head[0].lower() == '.sweep':
            tokens = line.split()
            if len(tokens) < 3:
                raise ValueError(f'.sweep needs a name and values: {line}')
            sweeps.append((tokens[1], tokens[2:]))

    def substitute(values):
        def one(match):
            if match[1] not in values:
                raise ValueError(f'No .param or .sweep value for {{{match[1]}}}')
            return values[match[1]]
        return re.sub(r'\{(\w+)\}', one, text)

    if not sweeps:
        return [('', substitute(params))]
    return [(f'{name}_{file_token(value)}', substitute({**params, name: value}))
            for name, values in sweeps for value in values]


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
