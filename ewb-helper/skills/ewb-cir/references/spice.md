# Conservative SPICE conventions

## File structure and devices

Use a title on line 1, `*` comment lines, a decimal point, whitespace-separated tokens and `.END` last. Prefer ASCII and CRLF for legacy Windows imports. Use numeric nodes; `0` is ground. These examples show the preparation baseline, not guaranteed target-parser compatibility:

```text
EWB Helper basic syntax example
V1 1 0 DC 12
R1 1 2 1k
R2 2 0 2k
C1 2 0 100n
L1 2 3 10m
R3 3 0 1k
I1 0 2 DC 1m
V2 4 0 SIN(0 1 1000)
D1 4 0 DMOD
.MODEL DMOD D(IS=1e-14 N=1)
Q1 5 2 0 QMOD
R4 1 5 10k
.MODEL QMOD NPN(IS=1e-14 BF=100)
.OP
.END
```

This is a syntax illustration rather than a validated operating-point design. The semiconductor models are generic teaching approximations; do not present them as calibrated models of named real parts. For realistic designs, preserve model provenance, assumptions and terminal order. Refer to [Examples](examples.md) for circuits with analytical expectations.

A voltage source defines the first node's voltage minus the second. A current source's positive direction is from the first node to the second. Diodes use anode, cathode. Three-terminal BJTs use collector, base, emitter. Extra substrate terminals, MOSFETs and subcircuits require explicit target/model review; a subcircuit's pin order comes from its declaration, not the visual symbol.

## Numbers and sources

SPICE suffixes: `T=1e12`, `G=1e9`, `MEG=1e6`, `K=1e3`, `M=1e-3`, `U=1e-6`, `N=1e-9`, `P=1e-12`, `F=1e-15`. Case does not distinguish milli and mega. Write `MEG` for mega and `u` for micro; avoid Cyrillic letters and Unicode µ in files.

`SIN(offset amplitude frequency)` uses peak amplitude and frequency in Hz. Optional source fields depend on the supported syntax and target. `AC 1` sets small-signal AC excitation, not a transient sine. DC, AC and SIN fields may coexist in a source; their meanings remain tied to the respective analysis. Never convert an assigned peak value to RMS inside a SIN amplitude field. See [Engineering units](units-and-display.md) for dialog settings.

PULSE and other waveform functions may be useful in SPICE but require manual review in this package. Expressions, hierarchy, includes and unsupported model parameters also need separate review; retain their warnings and disclose unresolved dependencies.

## Analyses and measurements

Common analysis examples:

```text
.OP
.TRAN 10u 20m
.AC DEC 10 10 100k
.DC V1 0 12 1
.PRINT TRAN V(2)
.PLOT AC V(2)
```

Choose directives for the actual circuit and requested measurement; do not copy every example into every file. A DC operating point is not a transient experiment. Transient step and duration must resolve the relevant signal/edge and show settling; describe initial conditions when they matter. Importers may support directives differently. Record intended target analysis settings in the accompanying description and keep ngspice `.control` blocks or simulator-specific behavioural syntax out of a legacy import file unless explicitly needed.

Connect voltmeters in parallel and ammeters in series. Describe oscilloscope reference nodes and DC/AC coupling. A justified series 0 V source can measure SPICE branch current; document its direction and inserted nodes. It is not an imported virtual instrument symbol. Check power sign and the passive sign convention.

Run the checker and inspect its warnings. Review DC isolation, ideal voltage-source/inductor loops, current-source/capacitor cutsets, device operating regions and convergence separately as needed. Automated possible-path checks do not establish semiconductor conduction or convergence. Do not silently add leakage resistors or series resistance to suppress a failure; disclose numerical stabilisation and its electrical effect.

See [Validation](validation.md) for exactly what the checker accepts and skips, and [Compatibility](ewb-compatibility.md) for unverified target behavior.
