# Observed native component catalog

26 component types and two instruments. Counts include two disabled switches; model presence does not certify behavior. JSON/templates are in `assets/native-library`.

| kind | Native identity | Units / mode |
|---|---|---|
| `dc_current` | Comp 10 | A=2; kA=3 |
| `ac_voltage` | Comp 0 | V=2; kV=3 |
| `battery` | Comp 2 | V=2 |
| `resistor` | Comp 1 | ohm=0; kohm=1 |
| `capacitor` | Comp 3 | uF=2; F=4 |
| `ground` | Comp 8 | none=0 |
| `connector` | Comp 9 | none=0; junction from the Basic bin |
| `transformer` | Comp 14 | variants: misc_25_to_1, default |
| `inductor` | Comp 6 | mH=1; H=2 |
| `zener` | Comp 16 | variants: 1N4733, default |
| `diode` | Comp 4 | variants: 727z, default |
| `relay` | Comp 20 | variants: EMR011A06, default |
| `ac_current` | Comp 7 | A=2 |
| `npn` | Comp 5 | variants: default (native lab save) |
| `pnp` | Comp 11 | variants: default |
| `n_jfet` | Comp 22 | variants: default |
| `p_jfet` | Comp 23 | variants: default |
| `n_mosfet` | Comp 30 | variants: default, depletion_unverified |
| `p_mosfet` | Comp 31 | variants: default, depletion_unverified |
| `vcvs` | Comp 32 | V/V=0 |
| `vccs` | Comp 34 | S=0 |
| `cccs` | Comp 33 | A/A=0 |
| `ccvs` | Comp 35 | ohm=0 |
| `voltage_switch` | Comp 36 | GENERATION BLOCKED: settings lost |
| `current_switch` | Comp 37 | GENERATION BLOCKED: settings lost |
| `lossless_line` | ExtComp ANALOG:trans | variants: default |
| `function_generator` | Instrument 2 | presets: custom, default |
| `multimeter` | Instrument 3 | presets: A_AC, V_DC |

Entries use displayed units: 4.7/kohm = 4700 ohm; 47/uF = 47 microfarad. Native AC values are RMS. Nonzero phase and unlisted unit codes are not evidenced.

Models are copied literally. Depletion variants and imported zero switch settings are blocked. Named transformer/relay model parameters are zero in supplied samples; behavior is unverified. PNP VAF and MOS L/W are unresolved.

NPN (native lab save 09_v09, model spice:NPN_EDU) and PNP observations: B=0,C=1,E=2. JFET: G=0,D=1,S=2. MOS: G=0,D=1, pins 2/3 tied together, so individual S/B assignment is unresolved. F/H have a separate native control pair; the SPICE VSENSE name is not a native wire description.

Clock is an evidence-only prototype. Transmission-line model PartNum 61 is not a Comp identity. Sample-derived frame metadata belongs to the observed installation; portability to other versions is untested.
