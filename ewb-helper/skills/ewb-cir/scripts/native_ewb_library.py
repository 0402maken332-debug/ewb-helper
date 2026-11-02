"""Build EWB component sheets, optionally wired, from observed EWB 5.12 templates."""
import argparse
from decimal import Decimal
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1] / 'assets' / 'native-library'
from native_ewb_codec import pack, read_native


def number(value, positive=False):
    if len(str(value)) > 256:
        raise ValueError('Numeric entry is too long')
    result = Decimal(str(value))
    if not result.is_finite() or (positive and result <= 0):
        raise ValueError('Expected finite numeric value' + (' greater than zero' if positive else ''))
    if result and abs(result.adjusted()) > 300:
        raise ValueError('Numeric magnitude is outside the supported range')
    return format(result, 'f')


# Pin counts: hand-checked lab saves, then the EWB pin probe recorded per bin part.
PINS = {
    'resistor': 2, 'capacitor': 2, 'inductor': 2, 'battery': 2, 'dc_current': 2,
    'ac_voltage': 2, 'ac_current': 2, 'ground': 1, 'connector': 4, 'npn': 3,
}
PINS.update({p['kind']: p['pins'] for p in json.loads((ROOT / 'components.json').read_text(encoding='utf-8'))
             .get('bin_parts', []) if p.get('pins')})
# Segment directions in observed wire records: +x, +y, -x, -y.
DIRECTIONS = {'right': 1, 'up': 2, 'left': 4, 'down': 8}


def endpoint(value, refs, kinds, scene):
    if not (isinstance(value, list) and len(value) == 2):
        raise ValueError('Wire endpoint must be [ref, pin]')
    ref, pin = value
    if type(ref) is int and 0 <= ref < len(refs):
        index = ref
    elif isinstance(ref, str) and refs.count(ref) == 1:
        index = refs.index(ref)
    else:
        raise ValueError(f'Wire references unknown or ambiguous component {ref!r}; use its index')
    kind = base_kind(scene['components'][index]['kind'])
    if kind not in PINS:
        raise ValueError(f'Pin geometry for {kind} has not been observed; wire it in EWB')
    if isinstance(pin, str):
        variant = kinds.get(kind, {}).get('variants', {}).get(scene['components'][index].get('variant', 'default'), {})
        pin = (variant.get('pins') or {}).get(pin)
    if type(pin) is not int or not 0 <= pin < PINS[kind]:
        raise ValueError(f'Invalid pin for {ref}')
    return index, pin


def build_wires(scene, kinds):
    refs = [c['ref'] for c in scene['components']]
    records, seen = [], set()
    for wire in scene.get('wires', []):
        a, pa = endpoint(wire['from'], refs, kinds, scene)
        b, pb = endpoint(wire['to'], refs, kinds, scene)
        if (a, pa) == (b, pb):
            raise ValueError('Wire must join two distinct pins')
        for index, pin in ((a, pa), (b, pb)):
            # EWB draws one wire per pin; branches go through a connector.
            if (index, pin) in seen:
                raise ValueError(f'Pin {pin} of {refs[index]} already has a wire; add a connector or another ground')
            seen.add((index, pin))
        node = str(wire.get('node', ''))
        if not re.fullmatch(r'[A-Za-z0-9_]{0,32}', node):
            raise ValueError('Invalid node label')
        segs = []
        for direction, length in wire.get('segments', [['right', 1]]):
            if direction not in DIRECTIONS or type(length) is not int or not 0 < length <= 5000:
                raise ValueError('Segments are [direction, positive length] pairs')
            segs += [DIRECTIONS[direction], length]
        records.append('      wire \r\n      { \r\n'
                       f'        pos i:4 {a} {pa} {b} {pb} \r\n'
                       f'        segs i:{len(segs)} {" ".join(map(str, segs))} \r\n'
                       '        colour i 0 \r\n        wire_id i 0 \r\n'
                       f'        node_p A "{node}" \r\n'
                       '        x_factor r 1 \r\n        y_factor r 1 \r\n      }\r\n')
    return '    Wires \r\n    { \r\n' + ''.join(records) + '    }\r\n' if records else ''


def base_kind(kind):
    return kind[4:] if kind.startswith('bin:') else kind


def bin_block(part, ref, rotation, x, y, models):
    """Copy an element saved straight from an EWB parts bin, keeping its default values."""
    block = (ROOT / part['template']).read_bytes().decode('cp1251')
    block = re.sub(r'RefID A "[^"]*"', lambda _: f'RefID A "{ref}"', block)
    block, count = re.subn(r'(Position|Pos) i:3 \d+ \d+ \d+', lambda m: f'{m[1]} i:3 {rotation} {x} {y}', block)
    if count != 1:
        raise ValueError(f'Template for {part["kind"]} has no position')
    for name in part['model_templates']:
        model = (ROOT / name).read_bytes().decode('cp1251')
        key = (int(re.search(r'PartNum i (\d+)', model)[1]), re.search(r'Name R "([^"]*)"', model)[1])
        models.setdefault(key, model)
    return block


def build_payload(scene):
    catalog = json.loads((ROOT / 'components.json').read_text(encoding='utf-8'))
    kinds = {c['kind']: c for c in catalog['components']}
    bin_parts = {p['kind']: p for p in catalog.get('bin_parts', [])}
    blocks, refs, models = [], set(), {}
    placed_instruments = set()
    for index, component in enumerate(scene['components']):
        kind = base_kind(component['kind'])
        ref = component['ref']
        if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]*|0', ref) or (ref in refs and ref != '0'):
            raise ValueError('Invalid or duplicate component identifier')
        if (kind == 'ground') != (ref == '0'):
            raise ValueError('Ground must have identifier 0; other components cannot')
        refs.add(ref)
        x, y = component.get('position', [150 + (index % 3) * 300, 1000 + (index // 3) * 160])
        if any(type(v) is not int or not 0 <= v <= 5000 for v in [x, y]):
            raise ValueError('Position must contain two integers in 0..5000')
        rotation = component.get('rotation', 0)
        if type(rotation) is not int or not 0 <= rotation <= 3:
            raise ValueError('Rotation must be an integer in 0..3')
        if component['kind'].startswith('bin:') or kind not in kinds:
            part = bin_parts.get(kind)
            if part is None:
                raise ValueError(f'Unknown component kind {component["kind"]!r}')
            if any(key in component for key in ('value', 'unit', 'frequency_hz', 'variant')):
                raise ValueError(f'{kind} is placed with EWB bin defaults; change its values in EWB')
            if part['record'] == 'Instrument':
                if kind in placed_instruments:
                    raise ValueError('EWB allows one instrument of each kind')
                placed_instruments.add(kind)
            blocks.append(bin_block(part, ref, rotation, x, y, models))
            continue
        spec = kinds[kind]
        if spec.get('generation_enabled') is False:
            hint = f'; use "bin:{kind}" for the EWB default' if kind in bin_parts else ''
            raise ValueError(spec.get('issue', 'This component has not been verified') + hint)
        unit = component.get('unit', '')
        if 'variants' not in spec and unit not in spec['units']:
            raise ValueError(f'Unverified unit {unit!r} for {kind}')
        if 'variants' in spec:
            variant = spec['variants'][component.get('variant', 'default')]
            if variant.get('generation_enabled') is False:
                raise ValueError(variant.get('issue', 'This variant has not been verified'))
            block = (ROOT / variant['template']).read_bytes().decode('cp1251')
            model = (ROOT / variant['model_template']).read_bytes().decode('cp1251')
            models[(spec['part_number'], variant['model_name'])] = model
        else:
            block = (ROOT / spec['template']).read_bytes().decode('cp1251')
        block = re.sub(r'RefID A "[^"]*"', lambda _: f'RefID A "{ref}"', block)
        block = re.sub(r'Position i:3 \d+ \d+ \d+', lambda _: f'Position i:3 {rotation} {x} {y}', block)
        if kind not in ('ground', 'connector') and 'variants' not in spec:
            values = re.search(r'Value r:(\d+) ([^\r\n]*)', block)
            vector = values[2].split()
            vector[0] = number(component['value'], positive=kind in ('resistor', 'capacitor', 'inductor'))
            if kind in ('ac_voltage', 'ac_current'):
                vector[1] = number(component['frequency_hz'], positive=True)
                if component.get('phase_deg', 0) != 0:
                    raise ValueError('Only phase 0 has been evidenced by these samples')
            block = block[:values.start(2)] + ' '.join(vector) + ' ' + block[values.end(2):]
            units = re.search(r'ModelUnits i:(\d+) ([^\r\n]*)', block)
            vector = units[2].split()
            vector[0] = str(spec['units'][unit])
            block = block[:units.start(2)] + ' '.join(vector) + ' ' + block[units.end(2):]
        blocks.append(block)
    instruments = {i['kind']: i for i in catalog.get('instruments', [])}
    settings_changes = {}
    for index, instrument in enumerate(scene.get('instruments', [])):
        kind = instrument['kind']
        if kind in settings_changes or kind in placed_instruments:
            raise ValueError('Only one instrument of each kind is supported')
        spec = instruments[kind]
        preset = instrument.get('preset', 'default' if kind == 'function_generator' else 'V_DC')
        variant = spec['variants'][preset]
        block = (ROOT / variant['template']).read_bytes().decode('cp1251')
        x, y = instrument.get('position', [150 + index * 350, 1450])
        if any(type(v) is not int or not 0 <= v <= 5000 for v in [x, y]):
            raise ValueError('Invalid instrument position')
        block = re.sub(r'Pos i:3 \d+ \d+ \d+', lambda _: f'Pos i:3 0 {x} {y}', block)
        blocks.append(block)
        settings_changes[kind] = (variant['settings_key'], (ROOT / variant['settings_template']).read_bytes().decode('cp1251'))
    if not blocks:
        raise ValueError('At least one component required')
    skeleton = (ROOT / 'templates/project.txt').read_bytes().decode('cp1251')
    if models:
        section = '    Models \r\n    { \r\n' + '\r\n'.join(models.values()) + '\r\n    }\r\n'
        skeleton = skeleton.replace('    Preferences \r\n', section + '    Preferences \r\n', 1)
    for key, settings in settings_changes.values():
        skeleton, count = re.subn(r'^      ' + key + r' \r\n      \{.*?^      \}',
                                  lambda _: settings, skeleton, count=1, flags=re.M | re.S)
        if count != 1:
            raise ValueError('Instrument settings section missing')
    wires = build_wires(scene, kinds)
    if wires:
        skeleton = skeleton.replace('    InstSettings \r\n', wires + '    InstSettings \r\n', 1)
    payload = skeleton.replace('__COMPONENTS__', '\r\n'.join(blocks)).encode('cp1251')
    if payload.count(b'{') != payload.count(b'}'):
        raise ValueError('Unbalanced project structure')
    return payload


def generate(scene, output):
    payload = build_payload(scene)
    header = (ROOT / 'templates/header.txt').read_bytes()
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        raise FileExistsError(f'Refusing to overwrite {output}')
    with output.open('xb') as handle:
        handle.write(pack(header, payload))
    if read_native(output) != payload:
        raise ValueError('EWB-style container validation failed')
    return output


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('scene', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    print(generate(json.loads(args.scene.read_text(encoding='utf-8')), args.output))
