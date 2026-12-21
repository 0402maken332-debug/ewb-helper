# Native EWB 5.12 files

Use `scripts/native_ewb.py` for native work. The codec covers Version 5, EncryptionType 2, UsingVectorGraphics 0. The older `/4.83` format is not implemented. A generated project opened in EWB 5.12 after the wrapping fix; this supports that template/container, not every model or future circuit.

Read [the native catalog](native-library.md) before selecting components or units. The library is `assets/native-library/components.json`. `generate` accepts explicit wires between observed pins; it does not convert SPICE automatically or choose a layout.

## Commands

Use Python 3.9+; paths below are relative to this skill directory. Outputs must be new paths in the current task's output folder.

```sh
python scripts/native_ewb.py netlist assets/native-library/examples/common_emitter.net --output amp.ewb
python scripts/native_ewb.py inspect input.ewb --output inspection.json
python scripts/native_ewb.py decode input.ewb --output decoded.txt
python scripts/native_ewb.py generate assets/native-library/examples/components.json --output symbols.ewb
python scripts/native_ewb.py generate assets/native-library/examples/wired_divider_load.json --output divider.ewb
python scripts/native_ewb.py battery-ground --voltage 12 --output battery-ground.ewb
python scripts/native_ewb.py patch input.ewb --ref RB --kind resistor --value 4.7 --unit kohm --output changed.ewb
```

`inspect` checks the column-sensitive wrapper/CRCs and reports all Comp/ExtComp/Instrument entries, models and wires. `decode` writes exact original ANSI payload bytes; avoid changing encoding or CRLF. `patch` changes only the identified numeric Value/ModelUnits, optionally `--frequency-hz` for AC sources, retaining order and wiring. Find RefID by inspection; do not guess it.

`generate` creates a component sheet with copied models and optional instrument presets. Any `kind` from [ewb-parts.md](ewb-parts.md) is accepted with EWB bin defaults (no `value`/`unit`); `bin:<kind>` forces the bin version of a main-catalog kind. EWB allows one instrument of each kind. Without `wires` it is unwired. `battery-ground` remains a minimal routed example.

### Netlist (fastest)

`netlist` turns SPICE-like lines into a wired `.ewb`; add `--scene scene.json` to keep the scene for tweaks and `--force` to overwrite earlier outputs. Node `0`/`GND` gets one ground per pin; nodes with 3+ pins get chained connectors automatically.

Values are shown the way they are usually written: the largest unit that keeps the number at 1 or more (`470` → 470 Ohm, `4.7k` → 4.7 kOhm, `2.2Meg` → 2.2 MOhm, `150n` → 150 nF, `47p` → 47 pF, `100u` on L → 100 uH, `500m` on V → 500 mV). These unit codes were checked on screen in EWB 5.12 (2026-12-21); 500 mV also in DC Operating Point.

Variants in one run: `.param NAME=value` and `{NAME}` in element lines; each `.sweep NAME v1 v2 ...` line gives one file per value, named `<output>_<NAME>_<value>.ewb` (`4.7k` → `4k7`):

```
.param RB=100k
.sweep RB 100k 47k 22k 4.7k
RB in b {RB} @450,1100
```

| Line | Meaning |
|---|---|
| `R1 a b 1.8k`, `C1 a b 10u`, `L1 a b 10m` | value with SPICE suffixes; unit picked from the catalog |
| `V1 p n 14` | battery, `p` = + |
| `V1 p n AC(6 1k)` | EWB AC source with the number as written (EWB treats it as RMS); use this when the value is given as the source's setting |
| `V1 p n SIN(0 0.05 1k)` | EWB AC source; SPICE peak amplitude converted to RMS |
| `Q1 c b e 2N2222A` | NPN (`NPN` = NPN_EDU, or a catalog variant); `PNP` for PNP |
| `D1 a k`, `D1 a k LED` | diode / LED, anode first |
| `VM1 p n`, `AM1 p n` | voltmeter / ammeter, `p` = + |
| `X1 kind n0 n1 ...` | any kind from ewb-parts.md, nodes in EWB pin order |

Optional placement at the end of a line: `@x,y[,rot]` (y grows upward; EWB opens with y≈1000 in view). With rotation 1, R/C/L keep the first node on top. Without placement parts go on a grid that works but looks rough; move parts in EWB (wires follow). Verified in EWB 5.12: `examples/common_emitter.net` (DC Operating Point VB 1.228 V, VC 12.94 V) and a 5 V/330 ohm/diode/meter netlist (12.97 mA, diode pin 0 = anode).

### Wired scenes

Each component may set `rotation` 0..3 and `position` [x, y]; y grows **upward** on screen. A wire is `{"from": [ref, pin], "to": [ref, pin], "node": "optional label"}`. `ref` is the RefID, or the component's index in `components` when the RefID repeats (every ground is `0`). `pin` is a number, or a name from the catalog (`npn`: `B`, `C`, `E`).

Verified pins (EWB 5.12, 2026-11-02): two-terminal parts 0/1; battery and AC source 0 = +, 1 = −; LED and diode 0 = anode; meters 1 = +; R/C/L with rotation 1: pin 1 on top; ground 0; connector 0/1/2/3 = left/up/right/down; NPN B=0, C=1, E=2. Every element in [ewb-parts.md](ewb-parts.md) has a probed pin **count**; the generator accepts pin numbers below it. Roles of other pins are not identified: do not invent them, check the opened file in EWB.

EWB attaches **one wire per pin**. A node with three or more pins needs a `connector` (four pins), and each ground symbol takes one wire, so add a ground per grounded pin. The generator rejects reused pins.

`segments` (`[["right"|"up"|"left"|"down", length], ...]`) is optional. EWB recomputed identical routes from pin positions when given a placeholder segment, so the default `[["right", 1]]` is enough. Place parts with clear space between them; EWB's routing is readable only when the layout is.

All-parts evidence: `examples/all_bin_parts.json` (154 elements) opened in EWB and re-saved with identical elements and 43 models. EWB asked once about a Crystal model clash ("Use library model" opens it). A 5 V / 330 ohm / LED circuit from bin parts gave 12.966 mA in DC Operating Point.

Evidence: `wired_common_emitter.json` and `wired_divider_load.json` opened in EWB 5.12 with all wires drawn. DC Operating Point gave 3.33333 V at the divider node (10 V, 1k/1k||1k) and base/collector currents 0.908 mA / 11.91 mA for the common emitter, matching hand calculation. Treat other circuits as structurally checked until opened.

## Format invariants

- The leading `/` is outside the column count. Wrap the rest at **65 characters**, not 66. EWB skips CR/LF only at that boundary. Stripping all whitespace can hide a broken file.
- Blocks are independently PKWARE DCL compressed. The writer uses literal-only streams and produces larger files than EWB's usual saves.
- Final checksum is XOR of CRC32 of each **uncompressed block**, not CRC32 of the whole payload.
- Wire indexes address the complete Elements array, including ExtComp and Instrument. Reordering without updating wires corrupts connectivity.
- Value and ModelUnits are separate and component-specific: resistor 4.7 with unit code 1 means 4.7 kohm. Use only catalog mappings.
- Native AC sources in the observed saves use RMS; SPICE SIN uses peak. Do not convert twice. The 10 mA peak sample saved approximately 7.07108 mA RMS.
- Negative sources may be represented by swapped terminal connections and positive Value; compare wiring as well as numbers.
- `ANALOG:trans` is a transmission line, not a transformer. PartNum 61 belongs to its Model record; the symbol is ExtComp.

## Evidence limits

Imported switches have five zero values and no SW/CSW model: generation is blocked. MOS enhancement/depletion vectors match: depletion variants are blocked. MOS L/W, PNP VAF and full model equivalence are unresolved. Zero-valued named transformer/relay model vectors are preserved without promising their behavior.

PULSE/PWL/EXP are not faithful verified imports in this installation. Five saved cases became zero DC sources; voltage PULSE became `ANALOG:clock`, losing full timing. That prototype is evidence only, not an enabled configurable generator type. See [import observations](import-observations.md).

## Driving EWB: `scripts/ewbctl.py`

Standard library only (ctypes/Win32). It sends window messages, so it does not move the mouse, take keyboard focus or need EWB in front; use it instead of Computer Use for running circuits. It finds `WEWB32.EXE` in a usual `EWB512` folder (Downloads, Desktop, `C:\EWB512`, Program Files); set `EWB_EXE` to its full path otherwise. It takes no screenshots.

```sh
python scripts/ewbctl.py run circuit.ewb                 # DC Operating Point as JSON, then close
python scripts/ewbctl.py batch "out/key_*.ewb"           # one JSON line per file
python scripts/ewbctl.py open circuit.ewb ; python scripts/ewbctl.py sim 2 ; python scripts/ewbctl.py toggle
python scripts/ewbctl.py dc ; python scripts/ewbctl.py close
```

`run` = launch with the file, Analysis > DC Operating Point, read the table as text, close without saving (about 3–4 s per file). `dc` is `{"1": "4.99750", "V1#branch": "-5.00250m", "Q1#base": "717.11925m", ...}`: nodes are EWB's own numbers; branch currents and device terminal voltages are named. `sim N` switches the simulation on for N real seconds and pauses, printing the simulated time and any EWB message boxes (e.g. convergence errors); `toggle` switches it off again (DC Operating Point runs only with the simulation off). `status` shows the open circuit, status bar and message boxes.

Observed in EWB 5.12 (2026-12-21): started from a console/sandboxed process EWB stops with "internal error ewbinit.2769", so the tool starts it through Explorer with an 8.3 path; Analysis > Activate/Pause sent as WM_COMMAND are ignored, so it presses the on-screen switch and Pause button; Analysis items work only after WM_INITMENU/WM_INITMENUPOPUP. Meter readings on the schematic and oscilloscope traces are drawn, not text, so they are not read; use DC Operating Point, or look at them in EWB yourself. Close EWB yourself before `run` (it refuses to touch a running EWB).

## Learning and UI

Inspect a new native sample and compare it with a second save where one setting changed. Keep values, units and models separate; retain provenance and add regression tests. Record discrepancies rather than assuming the imported circuit is equivalent. Keep sample-derived frame metadata local unless distribution was authorized.

For running a circuit and reading the DC table use `ewbctl.py` above. For anything else in the EWB UI, on explicit request, use the available Computer Use skill. On Windows the EWB window was not found by display name; access worked when requested by executable path (`...\EWB512\WEWB32.EXE`). The 16-bit-style Open dialog rejects long paths: use the 8.3 short path or a file name inside the current folder. Decline "Save changes" prompts unless the user asked to save. Stop unchanged retries after failure. File generation does not repair the capture backend. File preparation alone does not request app automation.

Report separately: container/CRC checks, structure/units, analytical expectations, simulation and actual target opening. Round-trip success is not opening or simulation. Native files use File -> Open; .cir files use the target's SPICE import route.
