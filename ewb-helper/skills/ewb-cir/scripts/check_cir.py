"""Check a conservative flat SPICE profile; never simulate or certify EWB imports."""
import argparse
import json
import re
from collections import Counter, defaultdict
from decimal import Decimal, DecimalException
from pathlib import Path

NUMBER = r'[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?'
NODE = r'(?:0|[1-9]\d*)'
SCALES = {'': 0, 'T': 12, 'G': 9, 'MEG': 6, 'K': 3, 'M': -3,
          'U': -6, 'N': -9, 'P': -12, 'F': -15}
MODEL_PARAMETERS = {
    'D': set('IS N RS CJO VJ M TT BV IBV'.split()),
    'NPN': set('IS BF BR NF NR VAF VAR IKF IKR ISE ISC NE NC RB RC RE '
               'CJE CJC VJE VJC MJE MJC TF TR TNOM'.split()),
}
MODEL_PARAMETERS['PNP'] = MODEL_PARAMETERS['NPN']
POSITIVE_PARAMETERS = set('IS N BF BR NF NR NE NC VJ VJE VJC BV'.split())


def spice_number(token):
    """Parse exactly, with bounded input/exponents and a consistent ValueError API."""
    if len(token) > 256:
        raise ValueError('Numeric token exceeds the 256-character profile limit.')
    match = re.fullmatch(f'({NUMBER})(MEG|[TGKMUNPF])?', token, re.I)
    if not match:
        raise ValueError(f'Invalid numeric value: {token}')
    exponent = re.search(r'[eE]([+-]?\d+)$', match[1])
    if exponent and (len(exponent[1].lstrip('+-')) > 4 or abs(int(exponent[1])) > 300):
        raise ValueError(f'Numeric exponent is outside the -300..300 profile: {token}')
    try:
        value = Decimal(match[1])
        parts = value.as_tuple()
        value = Decimal((parts.sign, parts.digits,
                         parts.exponent + SCALES[(match[2] or '').upper()]))
        if value and not -300 <= value.adjusted() <= 300:
            raise ValueError(f'Scaled magnitude is outside the -300..300 profile: {token}')
        return value
    except DecimalException as exc:
        raise ValueError(f'Invalid numeric value: {token}') from exc


def check_source(payload, num, errors, warnings):
    remaining = payload.strip()
    seen = set()
    try:
        while remaining:
            tokens = remaining.split()
            tag = tokens[0].upper()
            if re.match(r'^SIN\b', remaining, re.I):
                match = re.match(r'SIN\s*\(([^()]*)\)', remaining, re.I)
                if not match:
                    raise ValueError('Malformed SIN source.')
                args = match[1].split()
                if not 3 <= len(args) <= 6:
                    raise ValueError('SIN needs offset, peak amplitude, frequency and up to 3 optional values.')
                values = [spice_number(arg) for arg in args]
                if values[2] <= 0:
                    raise ValueError('SIN frequency must be positive in this profile.')
                if len(values) >= 4 and values[3] < 0:
                    raise ValueError('SIN delay must be nonnegative.')
                if len(values) >= 5 and values[4] < 0:
                    raise ValueError('SIN damping must be nonnegative in this profile.')
                tag = 'SIN'
                remaining = remaining[match.end():].strip()
            elif tag in {'DC', 'AC'}:
                if len(tokens) < 2:
                    raise ValueError(f'{tag} source value is missing.')
                value = spice_number(tokens[1])
                if tag == 'AC' and value < 0:
                    raise ValueError('AC source magnitude must be nonnegative.')
                consumed = 2
                if tag == 'AC' and len(tokens) > 2 and not re.match(r'^(DC|AC|SIN|PULSE|PWL)\b', tokens[2], re.I):
                    spice_number(tokens[2])
                    consumed = 3
                remaining = ' '.join(tokens[consumed:])
            elif not seen and re.fullmatch(f'{NUMBER}(MEG|[TGKMUNPF])?', tokens[0], re.I):
                spice_number(tokens[0])
                tag = 'DC'
                remaining = ' '.join(tokens[1:])
            else:
                if not seen and len(tokens) == 1 and not re.match(r'^[A-Za-z]+\s*\(', remaining):
                    spice_number(remaining)
                else:
                    warnings.append(f'Line {num}: source waveform/combined syntax needs manual or simulator validation.')
                break
            if tag in seen:
                warnings.append(f'Line {num}: repeated {tag} source clause needs manual review.')
            seen.add(tag)
    except ValueError as exc:
        errors.append(f'Line {num}: {exc}')


def check_model(line, num, errors, warnings):
    match = re.fullmatch(r'\.MODEL\s+(\S+)\s+(\w+)\s*(.*)', line, re.I)
    if not match:
        errors.append(f'Line {num}: .MODEL needs a name and model type.')
        return None
    name, kind, body = match.groups()
    name, kind = name.upper(), kind.upper()
    if '(' in body or ')' in body:
        if not body.startswith('(') or not body.endswith(')') or '(' in body[1:] or ')' in body[:-1]:
            errors.append(f'Line {num}: unbalanced or nested model parameter parentheses.')
            return name, kind
        body = body[1:-1].strip()
    supported = kind in MODEL_PARAMETERS
    if not supported:
        warnings.append(f'Line {num}: model type {kind} needs manual syntax and parameter review.')
    seen = set()
    while body:
        parameter = re.match(r'([A-Za-z]\w*)\s*=\s*([^\s,]+)(?:[\s,]+|$)', body)
        if not parameter:
            errors.append(f'Line {num}: malformed model parameter near {body!r}.')
            break
        key, raw = parameter[1].upper(), parameter[2]
        if key in seen:
            warnings.append(f'Line {num}: repeated model parameter {key}.')
        seen.add(key)
        try:
            value = spice_number(raw)
            if supported and key in MODEL_PARAMETERS[kind]:
                if key in POSITIVE_PARAMETERS and value <= 0:
                    errors.append(f'Line {num}: {key} must be positive in this profile.')
                elif key not in POSITIVE_PARAMETERS and key != 'TNOM' and value < 0:
                    errors.append(f'Line {num}: {key} must be nonnegative in this profile.')
            elif supported:
                warnings.append(f'Line {num}: model parameter {key} needs semantic review.')
        except ValueError as exc:
            errors.append(f'Line {num}: {exc}')
        body = body[parameter.end():]
    return name, kind


def check_directive(tokens, num, errors, warnings, components, nodes, analyses):
    name, args = tokens[0].upper(), tokens[1:]
    try:
        if name == '.OP':
            if args:
                raise ValueError('.OP takes no arguments in this profile.')
        elif name == '.TRAN':
            if args and args[-1].upper() == 'UIC':
                args = args[:-1]
                warnings.append(f'Line {num}: UIC skips the operating point; inspect initial conditions separately.')
            if not 2 <= len(args) <= 4:
                raise ValueError('.TRAN needs step, stop and optionally start, maximum step.')
            values = [spice_number(a) for a in args]
            if values[0] <= 0 or values[1] <= 0:
                raise ValueError('.TRAN step and stop must be positive.')
            if len(values) >= 3 and not 0 <= values[2] < values[1]:
                raise ValueError('.TRAN start must be nonnegative and below stop.')
            if len(values) == 4 and values[3] <= 0:
                raise ValueError('.TRAN maximum step must be positive.')
        elif name == '.AC':
            if len(args) != 4 or args[0].upper() not in {'DEC', 'OCT', 'LIN'}:
                raise ValueError('.AC needs DEC/OCT/LIN, point count, start and stop frequencies.')
            if not re.fullmatch(r'[1-9]\d*', args[1]):
                raise ValueError('.AC point count must be a positive integer.')
            start, stop = map(spice_number, args[2:])
            if start <= 0 or stop < start:
                raise ValueError('.AC frequencies must be positive and stop must not precede start.')
        elif name == '.DC':
            if len(args) not in (4, 8):
                raise ValueError('.DC needs one or two groups of source, start, stop, step.')
            for pos in range(0, len(args), 4):
                source = args[pos].upper()
                if source not in components or components[source] not in 'VI':
                    raise ValueError(f'.DC target {source} must be a declared independent V/I source in this profile.')
                start, stop, step = map(spice_number, args[pos + 1:pos + 4])
                if step == 0 or (stop > start and step < 0) or (stop < start and step > 0):
                    raise ValueError('.DC step must be nonzero and point toward stop.')
        elif name in {'.PRINT', '.PLOT'}:
            if len(args) < 2 or args[0].upper() not in {'DC', 'AC', 'TRAN'}:
                raise ValueError(f'{name} needs DC/AC/TRAN and at least one output expression.')
            analysis = args[0].upper()
            if '.' + analysis not in analyses:
                warnings.append(f'Line {num}: output requests {analysis}, but no matching analysis is declared.')
            for expression in args[1:]:
                output = re.fullmatch(r'(V|VM|VP|VDB|VR|VI|I|IM|IP|IDB|IR|II)\(([^()]+)\)', expression, re.I)
                if not output:
                    warnings.append(f'Line {num}: output expression {expression} needs manual review.')
                    continue
                if analysis != 'AC' and output[1].upper() not in {'V', 'I'}:
                    warnings.append(f'Line {num}: AC-specific output {expression} in {analysis} needs simulator review.')
                terminals = output[2].upper().split(',')
                if output[1].upper().startswith('V'):
                    if len(terminals) not in (1, 2) or any(not re.fullmatch(NODE, t) or t not in nodes for t in terminals):
                        raise ValueError(f'Output {expression} refers to invalid or undeclared nodes.')
                elif len(terminals) != 1 or terminals[0] not in components:
                    raise ValueError(f'Output {expression} refers to an undeclared component.')
                elif components[terminals[0]] != 'V':
                    warnings.append(f'Line {num}: branch-current output {expression} needs target simulator review.')
        elif name not in {'.END', '.MODEL'}:
            warnings.append(f'Line {num}: directive {name} needs target compatibility review.')
    except ValueError as exc:
        errors.append(f'Line {num}: {exc}')


def connect(graph, terminals):
    for node in terminals:
        graph[node]
    for first, second in zip(terminals, terminals[1:]):
        graph[first].add(second)
        graph[second].add(first)


def reachable(graph, start):
    visited, pending = set(), [start]
    while pending:
        node = pending.pop()
        if node not in visited:
            visited.add(node)
            pending.extend(graph[node] - visited)
    return visited


def check_topology(devices, nodes, warnings):
    graph, dc_graph, ideal_graph = (defaultdict(set) for _ in range(3))
    for name, kind, terminals in devices:
        connect(graph, terminals)
        if kind in 'RLVDQ':
            connect(dc_graph, terminals)
        if kind in 'VL':
            if terminals[1] in reachable(ideal_graph, terminals[0]):
                warnings.append(f'Ideal voltage-source/inductor loop includes {name}; inspect constraints and operating point.')
            connect(ideal_graph, terminals)
    grounded = reachable(graph, '0')
    remaining = set(nodes) - grounded
    while remaining:
        island = reachable(graph, next(iter(remaining)))
        remaining -= island
        label = ', '.join(sorted(island, key=lambda n: (len(n), n)))
        warnings.append(f'Floating island at nodes {label}: no connection to ground in the supported topology.')
    isolated_dc = (set(nodes) & grounded) - reachable(dc_graph, '0')
    if isolated_dc:
        label = ', '.join(sorted(isolated_dc, key=lambda n: (len(n), n)))
        warnings.append(f'Nodes {label} have no structural DC path to ground; capacitors and current sources do not provide one.')


def check(path):
    errors, warnings = [], []
    try:
        text = Path(path).read_bytes().decode('ascii')
    except UnicodeDecodeError:
        return {'errors': ['File must be ASCII without BOM for this compatibility profile.'], 'warnings': []}
    lines = text.splitlines()
    if any((ord(c) < 32 and c not in '\t\r\n') or ord(c) == 127 for c in text):
        errors.append('Unsupported control character in file.')
    if not lines or not lines[0].strip() or lines[0].lstrip().startswith(('.', '*')):
        errors.append('First line must be a nonempty circuit title.')
    elif re.match(r'^[RCLVIDQ]\w*\s+\d+\s+\d+\s+', lines[0], re.I):
        warnings.append('First line looks like a component; SPICE treats it as the title and ignores it.')
    records = []
    for num, line in enumerate(lines[1:], 2):
        line = line.strip()
        if not line or line.startswith('*'):
            continue
        if line.startswith('+'):
            if not records:
                errors.append(f'Line {num}: continuation without a preceding record.')
            else:
                records[-1][1] += ' ' + line[1:].strip()
        else:
            records.append([num, line])
    ends = [i for i, (_, line) in enumerate(records) if line.upper() == '.END']
    if len(ends) != 1 or ends[0] != len(records) - 1:
        errors.append('Exactly one .END must be the last non-comment record.')
    if any(re.match(r'^\.(SUBCKT|ENDS)\b', line, re.I) for _, line in records):
        warnings.append('Hierarchical netlist: local nodes/models need manual or simulator review; flat checks skipped.')
        return {'errors': errors, 'warnings': warnings}
    models = {}
    for num, line in records:
        if re.match(r'^\.MODEL\b', line, re.I):
            model = check_model(line, num, errors, warnings)
            if model:
                name, kind = model
                if name in models:
                    errors.append(f'Line {num}: duplicate model {name}.')
                models[name] = kind
    components, nodes, devices = {}, Counter(), []
    external = any(re.match(r'^\.(INCLUDE|LIB)\b', line, re.I) for _, line in records)
    incomplete_topology = external
    if external:
        warnings.append('External libraries require separate availability/model review.')
    for num, line in records:
        tokens = line.split()
        name = tokens[0].upper()
        if name.startswith('.'):
            continue
        if name in components:
            errors.append(f'Line {num}: duplicate component {name}.')
        kind = name[0]
        components[name] = kind
        count = {'R': 2, 'C': 2, 'L': 2, 'V': 2, 'I': 2, 'D': 2, 'Q': 3}.get(kind)
        if count is None:
            incomplete_topology = True
            warnings.append(f'Line {num}: {name} needs manual syntax, terminals and model review.')
            continue
        if len(tokens) < count + 2:
            errors.append(f'Line {num}: incomplete {name}.')
            incomplete_topology = True
            continue
        terminals = tokens[1:count + 1]
        if any(not re.fullmatch(NODE, n) for n in terminals):
            errors.append(f'Line {num}: use canonical nonnegative numeric node names.')
            incomplete_topology = True
        else:
            devices.append((name, kind, terminals))
        nodes.update(terminals)
        if len(set(terminals)) == 1:
            warnings.append(f'Line {num}: all terminals of {name} are on the same node.')
        if kind in 'RCL':
            value = tokens[count + 1]
            try:
                if spice_number(value) <= 0:
                    errors.append(f'Line {num}: passive value must be positive in this profile.')
                if value.endswith('M'):
                    warnings.append(f'Line {num}: M means milli; use MEG for mega.')
            except ValueError as exc:
                errors.append(f'Line {num}: {exc}')
            if len(tokens) > 4:
                warnings.append(f'Line {num}: passive parameters after the value need manual review.')
        elif kind in 'VI':
            check_source(' '.join(tokens[3:]), num, errors, warnings)
        elif kind in 'DQ':
            model = tokens[count + 1].upper()
            if model not in models and not external:
                errors.append(f'Line {num}: undefined model {model}; review optional terminal syntax if applicable.')
            elif model in models:
                expected = {'D'} if kind == 'D' else {'NPN', 'PNP'}
                if models[model] in MODEL_PARAMETERS and models[model] not in expected:
                    errors.append(f'Line {num}: {name} uses incompatible model type {models[model]}.')
            if len(tokens) > count + 2:
                warnings.append(f'Line {num}: device parameters/optional terminals after the model need manual review.')
                incomplete_topology = True
    analyses = {line.split()[0].upper() for _, line in records}
    for num, line in records:
        tokens = line.split()
        if tokens[0].startswith('.'):
            check_directive(tokens, num, errors, warnings, components, nodes, analyses)
    if not components:
        errors.append('No components found.')
    if components and '0' not in nodes:
        message = 'No ground node 0 in supported components; inspect any unsupported devices.'
        (warnings if incomplete_topology else errors).append(message)
    for node, count in nodes.items():
        if node != '0' and count == 1:
            warnings.append(f'Node {node} appears once in supported components; check for a dangling connection.')
    if incomplete_topology:
        warnings.append('Topology/DC-path checks skipped because unsupported syntax or external files may add connections.')
    elif devices:
        check_topology(devices, nodes, warnings)
    return {'errors': errors, 'warnings': warnings}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file')
    parser.add_argument('--strict', action='store_true', help='Exit 1 for warnings as well as errors.')
    args = parser.parse_args()
    try:
        result = check(args.file)
    except OSError as exc:
        result = {'errors': [str(exc)], 'warnings': []}
    print(json.dumps(result, indent=2, ensure_ascii=True))
    raise SystemExit(1 if result['errors'] or (args.strict and result['warnings']) else 0)
