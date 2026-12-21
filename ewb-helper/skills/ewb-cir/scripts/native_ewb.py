"""Inspect or edit observed EWB 5.12 containers and generate template scenes."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

from native_ewb_codec import pack, read_native
from native_ewb_library import ROOT, build_payload, generate, number

MARKER = b'UsingVectorGraphics: 0\r\n'


def records(payload, name):
    text = payload.decode('cp1251')
    return list(re.finditer(r'^      (' + name + r') \r\n      \{.*?^      \}', text, re.M | re.S))


def inspect(path):
    payload = read_native(path)
    elements = []
    for i, match in enumerate(records(payload, 'Comp|ExtComp|Instrument')):
        text = match[0]
        item = {'index': i, 'record': match[1]}
        for field, expression in {
            'ref': r'RefID A "([^"]*)"', 'part_number': r'PartNum i (\d+)',
            'external_name': r'Name R "([^"]*)"', 'model': r'ModelName R "([^"]*)"',
            'values': r'Value r:\d+ ([^\r\n]*)', 'unit_codes': r'ModelUnits i:\d+ ([^\r\n]*)',
            'position': r'(?:Position|Pos) i:3 ([^\r\n]*)',
        }.items():
            result = re.search(expression, text)
            if result:
                item[field] = result[1].split() if field in ('values', 'unit_codes', 'position') else result[1]
        elements.append(item)
    wires = []
    for match in records(payload, 'wire'):
        a, pa, b, pb = map(int, re.search(r'pos i:4 ([^\r\n]*)', match[0])[1].split())
        if not (0 <= a < len(elements) and 0 <= b < len(elements)):
            raise ValueError('Wire references an element outside Elements')
        wires.append({'from_index': a, 'from_ref': elements[a].get('ref'), 'from_pin': pa,
                      'to_index': b, 'to_ref': elements[b].get('ref'), 'to_pin': pb})
    models = [match[0] for match in records(payload, 'Model')]
    return {'format': 'EWB5 / EncryptionType2', 'payload_sha256': hashlib.sha256(payload).hexdigest(),
            'elements': elements, 'models': models, 'wires': wires,
            'validation': 'container CRC and observed structural indexes; no simulation or UI confirmation'}


def save_new(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    # Exclusive creation preserves existing user work, including the source.
    with path.open('xb') as output:
        output.write(data)


def save_project(path, header, payload):
    encoded = pack(header, payload)
    save_new(path, encoded)
    if read_native(path) != payload:
        raise ValueError('Written project failed container round-trip')
    return Path(path)


def patch_value(source, output, ref, kind, value, unit, frequency_hz=None):
    payload = read_native(source)
    definitions = json.loads((ROOT / 'components.json').read_text(encoding='utf-8'))['components']
    choices = [spec for spec in definitions if spec['kind'] == kind]
    if len(choices) != 1:
        raise ValueError('Unknown component kind')
    spec = choices[0]
    if spec.get('generation_enabled') is False or 'variants' in spec or kind == 'ground':
        raise ValueError('This component has no verified editable numeric schema')
    if unit not in spec['units']:
        raise ValueError('Unit has not been evidenced for this component kind')
    matches = [match for match in records(payload, 'Comp|ExtComp')
               if re.search(r'RefID A "([^"]*)"', match[0])[1] == ref]
    if len(matches) != 1:
        raise ValueError('Component reference is missing or ambiguous')
    match = matches[0]
    old = match[0]
    if f'PartNum i {spec["part_number"]} ' not in old:
        raise ValueError('Component type does not match the requested schema')
    values = re.search(r'Value r:(\d+) ([^\r\n]*)', old)
    vector = values[2].split()
    vector[0] = number(value, positive=kind in ('resistor', 'capacitor', 'inductor'))
    if frequency_hz is not None:
        if kind not in ('ac_voltage', 'ac_current'):
            raise ValueError('Frequency applies only to observed AC sources')
        vector[1] = number(frequency_hz, positive=True)
    new = old[:values.start(2)] + ' '.join(vector) + ' ' + old[values.end(2):]
    units = re.search(r'ModelUnits i:(\d+) ([^\r\n]*)', new)
    vector = units[2].split()
    vector[0] = str(spec['units'][unit])
    if spec['units'][unit] != 0:
        vector.extend(['0'] * max(0, int(values[1]) - len(vector)))
    new_units = 'ModelUnits i:' + str(len(vector)) + ' ' + ' '.join(vector) + ' '
    new = new[:units.start()] + new_units + new[units.end():]
    text = payload.decode('cp1251')
    changed = (text[:match.start()] + new + text[match.end():]).encode('cp1251')
    header = Path(source).read_bytes().split(MARKER, 1)[0] + MARKER
    return save_project(output, header, changed)


def battery_ground(output, voltage):
    number(voltage, positive=True)
    scene = {'components': [
        {'kind': 'battery', 'ref': 'V1', 'value': voltage, 'unit': 'V', 'position': [400, 1100]},
        {'kind': 'ground', 'ref': '0', 'unit': '', 'position': [329, 1100]},
    ]}
    text = build_payload(scene).decode('cp1251')
    text = text.replace('Position i:3 0 400 1100', 'Position i:3 3 400 1100')
    text = text.replace('Position i:3 0 329 1100', 'Position i:3 3 329 1100')
    wire = ('    Wires \r\n    { \r\n      wire \r\n      { \r\n'
            '        pos i:4 1 0 0 1 \r\n        segs i:2 1 31 \r\n'
            '        colour i 0 \r\n        wire_id i 0 \r\n        node_p A "0" \r\n'
            '        x_factor r 1 \r\n        y_factor r 1 \r\n      }\r\n    }\r\n')
    text = text.replace('    InstSettings \r\n', wire + '    InstSettings \r\n', 1)
    return save_project(output, (ROOT / 'templates/header.txt').read_bytes(), text.encode('cp1251'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    for name in ('inspect', 'decode'):
        sub = commands.add_parser(name)
        sub.add_argument('input', type=Path)
        sub.add_argument('--output', type=Path, required=name == 'decode')
    sub = commands.add_parser('generate')
    sub.add_argument('scene', type=Path)
    sub.add_argument('--output', type=Path, required=True)
    sub = commands.add_parser('netlist', help='SPICE-like netlist -> wired .ewb (.sweep: one file per value)')
    sub.add_argument('input', type=Path)
    sub.add_argument('--output', type=Path, required=True)
    sub.add_argument('--scene', type=Path, help='also save the generated scene JSON for manual tweaks')
    sub.add_argument('--force', action='store_true', help='overwrite existing output files')
    sub = commands.add_parser('patch')
    sub.add_argument('input', type=Path)
    for key in ('ref', 'kind', 'value', 'unit'):
        sub.add_argument('--' + key, required=True)
    sub.add_argument('--frequency-hz')
    sub.add_argument('--output', type=Path, required=True)
    sub = commands.add_parser('battery-ground')
    sub.add_argument('--voltage', default='12')
    sub.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == 'inspect':
            result = inspect(args.input)
            if args.output:
                save_new(args.output, (json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
            else:
                print(json.dumps(result, ensure_ascii=True, indent=2))
        elif args.command == 'decode':
            save_new(args.output, read_native(args.input))
        elif args.command == 'generate':
            generate(json.loads(args.scene.read_text(encoding='utf-8')), args.output)
        elif args.command == 'netlist':
            from native_ewb_netlist import netlist_scene, variants
            jobs = variants(args.input.read_text(encoding='utf-8'))
            for suffix, text in jobs:
                output = args.output.with_name(f'{args.output.stem}_{suffix}{args.output.suffix}') if suffix else args.output
                scene = netlist_scene(text)
                if args.scene:
                    path = args.scene.with_name(f'{args.scene.stem}_{suffix}{args.scene.suffix}') if suffix else args.scene
                    save_new(path, (json.dumps(scene, ensure_ascii=False, indent=1) + '\n').encode('utf-8'))
                if args.force and output.exists():
                    output.unlink()
                generate(scene, output)
                print(output)
        elif args.command == 'patch':
            patch_value(args.input, args.output, args.ref, args.kind, args.value, args.unit, args.frequency_hz)
        else:
            battery_ground(args.output, args.voltage)
    except (OSError, ValueError, KeyError, ArithmeticError) as error:
        parser.exit(1, f'Error: {ascii(str(error))}\n')


if __name__ == '__main__':
    main()
