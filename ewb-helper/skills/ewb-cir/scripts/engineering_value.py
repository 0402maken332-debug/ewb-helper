"""Convert SI values to readable engineering units and exact SPICE scaling tokens."""
import argparse
import json
from decimal import Decimal, localcontext

UNITS = {
    'capacitance': 'F', 'resistance': 'ohm', 'inductance': 'H',
    'voltage': 'V', 'current': 'A', 'frequency': 'Hz', 'time': 's',
}
PREFIXES = [(12, 'T', 'T'), (9, 'G', 'G'), (6, 'M', 'MEG'),
            (3, 'k', 'k'), (0, '', ''), (-3, 'm', 'm'),
            (-6, 'u', 'u'), (-9, 'n', 'n'), (-12, 'p', 'p'), (-15, 'f', 'f')]


def plain(value):
    result = format(value, 'f')
    if '.' in result:
        result = result.rstrip('0').rstrip('.')
    return '0' if value == 0 else result


def engineering(value, quantity, precision=6):
    if quantity not in UNITS:
        raise ValueError('Unknown quantity')
    value = Decimal(str(value))
    if not value.is_finite():
        raise ValueError('Value must be finite')
    if not 1 <= precision <= 15:
        raise ValueError('Display precision must be 1 through 15')
    chosen = next((p for p in PREFIXES if abs(value) >= Decimal(10)**p[0]), PREFIXES[-1]) if value else PREFIXES[4]
    with localcontext() as ctx:
        ctx.prec = max(50, len(value.as_tuple().digits) + 20)
        scaled = value / Decimal(10)**chosen[0]
        if scaled:
            quantum = Decimal(10)**(scaled.copy_abs().adjusted() - precision + 1)
            display = scaled.quantize(quantum)
        else:
            display = scaled
        # Avoid a rounded 1000 when the next larger engineering prefix exists.
        pos = PREFIXES.index(chosen)
        if abs(display) >= 1000 and pos > 0:
            chosen = PREFIXES[pos - 1]
            scaled = value / Decimal(10)**chosen[0]
            quantum = Decimal(10)**(scaled.copy_abs().adjusted() - precision + 1)
            display = scaled.quantize(quantum)
        return {'value': plain(display), 'unit': chosen[1] + UNITS[quantity],
                'spice_token': plain(scaled) + chosen[2], 'si_value': plain(value),
                'display_is_rounded': display != scaled}


def sine_settings(value, convention, precision=6):
    value = Decimal(str(value))
    if not value.is_finite() or value < 0:
        raise ValueError('Sine amplitude must be finite and nonnegative')
    with localcontext() as ctx:
        ctx.prec = 40
        sqrt2 = Decimal(2).sqrt()
        if convention == 'peak':
            peak = value
        elif convention == 'rms':
            peak = value * sqrt2
        elif convention == 'vpp':
            peak = value / 2
        else:
            raise ValueError('Unknown sine convention')
        return {'applies_to': 'zero-offset sine', 'peak': engineering(peak, 'voltage', precision),
                'ewb_ac_voltage_rms': engineering(peak / sqrt2, 'voltage', precision),
                'vpp': engineering(peak * 2, 'voltage', precision)}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('value', help='SI value, e.g. 4.7e-05 (not a suffixed token)')
    parser.add_argument('quantity', choices=UNITS)
    parser.add_argument('--precision', type=int, default=6)
    parser.add_argument('--sine', choices=['peak', 'rms', 'vpp'])
    args = parser.parse_args()
    if args.sine and args.quantity != 'voltage':
        parser.error('--sine requires voltage')
    try:
        result = sine_settings(args.value, args.sine, args.precision) if args.sine else engineering(args.value, args.quantity, args.precision)
    except (ValueError, ArithmeticError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=True, indent=2))
