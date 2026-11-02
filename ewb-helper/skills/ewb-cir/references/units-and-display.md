# Engineering units and source conventions

## Preserve electrical values

Use ordinary engineering units in explanations: 47 мкФ, 100 нФ, 1,2 кОм, 820 Ом, 40 Гц, 5 мс and 12 В пик. Prefer a readable numeric part between 1 and 1000 when a suitable prefix exists, while respecting the requested unit and significant precision. Published semiconductor model parameters can retain scientific notation.

Choose an unspecified source value from the circuit's purpose and operating ranges, and disclose it. Preserve assigned supplies, component values and variants. Changing a nominal solely to make its label look simpler changes the circuit.

The helper provides equivalent representations:

```sh
python <skill-directory>/scripts/engineering_value.py 4.7e-05 capacitance
python <skill-directory>/scripts/engineering_value.py 12 voltage --sine peak
```

For the capacitance, `47u` is the SPICE representation of 47 µF. The helper's SPICE token preserves the Decimal input value; the human/UI strings are rounded display values. The numeric limits of the circuit checker are listed separately in [Validation](validation.md).

## Peak, RMS and peak-to-peak

For a sine without DC offset:

- `V_RMS = V_peak / sqrt(2)`.
- `V_pp = 2 × V_peak`.
- `SIN(0 12 40)` specifies 12 V peak at 40 Hz.
- 12 V peak corresponds to approximately 8.485281374 V RMS and 24 Vpp.

`AC 1` is small-signal frequency-domain excitation; it does not define a 1 V transient sine. Nonzero offset and nonsinusoidal waveforms need separate RMS reasoning. The helper's `--sine` conversion applies only to a zero-offset sinusoid.

For each EWB/Multisim source, identify the actual field convention before suggesting an entry. If the ordinary AC Voltage Source dialog uses an RMS field, the 12 V peak example requires approximately `8.4853 / V`. A function generator's Amplitude field may use another convention. Check the target source's dialog/manual rather than inheriting an amplitude convention from a different component.

| Quantity | Electrical intent | Entry if the specified dialog convention applies |
|---|---|---|
| Sine voltage | 12 V peak | Approximately 8.4853 / V in an RMS voltage field |
| Sine voltage | 12 V peak | 12 / V in a peak-amplitude field |
| Frequency | 40 Hz | 40 / Hz |
| Capacitor | 47 microfarads | 47 / µF or uF |
| Resistor | 1200 ohms | 1.2 / kΩ |

Entering 12 into an RMS field produces approximately 16.9706 V peak. Using mV merely to avoid a fractional number does not improve accuracy and can obscure the source convention. Record the exact intended amplitude separately from any rounded display entry.

## SPICE values and interface labels

In `.cir`, use ASCII prefixes and a decimal point: `47u`, `100n`, `1.2k`. Avoid Unicode µ, Cyrillic unit symbols and comma decimal separators. SPICE `m`/`M` means milli; `MEG` means mega. `u` means micro. See [SPICE conventions](spice.md).

`47u` and `4.7e-05 F` denote the same capacitance. Importers can normalise values into SI notation; a plain netlist does not guarantee how labels or unit selectors will appear. When preparing settings, pair the numeric part with its unit: `47 / µF`, not `47 / F`. The latter would change capacitance by a factor of one million.

Any later manual entry must check the final value/unit pair because some dialogs rescale the number when the unit selector changes. Use the target dialog's decimal format; the SPICE file always uses `.`. Changing a component label alone does not change its electrical value.

Current deliverables are file data and instructions. They do not establish that any UI label or unit selector was applied. Compatibility is tracked in [EWB compatibility](ewb-compatibility.md), and native template editing is described in [native EWB files](native-ewb.md). Native Value/ModelUnits can be written using observed mappings, while target display still requires inspection.
