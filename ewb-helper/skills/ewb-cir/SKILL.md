---
name: ewb-cir
description: Build circuits for Electronics Workbench (EWB 5.12) — ready-to-open native .ewb files from a short netlist, or SPICE .cir for import — and read, patch or inspect existing .ewb files. Use whenever a request mentions EWB, Electronics Workbench, Multisim-like lab schemes, .ewb or .cir, or asks to "сделай схему", "нужен .ewb", "смоделируй в EWB", even if no file format is named; also for engineering units, peak/RMS source settings and EWB import problems, in Russian or English.
---

# EWB circuit preparation

Answer in the user's language and keep the deliverable small: the circuit file the user asked for, plus a short reply with the expected values.

## Choose the output first

- **The user wants a scheme they can open in EWB, a `.ewb`, or a lab circuit without a named format** → build a native `.ewb`: write a SPICE-like netlist and run `scripts/native_ewb.py netlist net.txt --output name.ewb` (connectors, grounds, pin roles, table-style units and peak→RMS are handled automatically). Read the Netlist section of [Native EWB files](references/native-ewb.md) for the line syntax and `@x,y,rot` placement; check the result with `native_ewb.py inspect`. Do not try to decode EWB's own sample files or hand-write the binary format: the codec already does this.
- **Readings from EWB** → the fast loop, no Computer Use: one netlist with the values as given (`.param`/`.sweep` for a series of values, `AC(6 1k)` for an AC source's setting) → `native_ewb.py netlist circuit.net --output out/circuit.ewb --force` → `ewbctl.py batch "out/circuit*.ewb"` → take the values from the JSON (`dc`, DC Operating Point).
- **The user asks for `.cir` / SPICE import** → follow the `.cir` route below.
- **The user supplies an `.ewb` to read or change** → `inspect`, `decode`, `patch` in [Native EWB files](references/native-ewb.md).

Read [Compatibility](references/ewb-compatibility.md) for target/version assumptions and [SPICE conventions](references/spice.md) when producing circuit files. Do not equate the checker's supported subset with confirmed EWB compatibility.

## Running the scripts

The scripts need Python 3.9+ and only the standard library. On Windows `python` may resolve to the Microsoft Store stub; if it prints "Python was not found", take the first interpreter this finds and use it for every call instead of searching further:

```sh
ls /c/Users/*/AppData/Local/Python/pythoncore-*/python.exe 2>/dev/null || py -3 -c "import sys; print(sys.executable)"
```

Run the scripts from any folder by passing full paths.

For value conversions or source settings, read [Engineering units](references/units-and-display.md). Read [Validation](references/validation.md) when checking output or interpreting warnings. Use [Examples](references/examples.md) for representative circuits and stated analytical expectations.

## Prepare the circuit (both routes)

- Recover topology, variant, values, source waveform and requested measurements from the assignment. Preserve page/figure provenance when reading attachments. Resolve crossings, junctions, polarity and terminal order before encoding connectivity. An opaque subcircuit needs its internals or model when essential.
- If a missing value or unreadable connection changes the solution, request that information. Choose reasonable unspecified analysis/source settings when the task permits, and disclose them. Preserve assigned electrical values; do not round them to obtain prettier labels.
- Write ASCII SPICE with a title first, numeric nodes, ground `0`, unique component identifiers and `.END` last. Keep required models local, record their provenance, and distinguish generic teaching models from models for named parts. Prefer flat R/L/C, independent sources, diodes and BJTs when the target is unknown.
- Express ordinary values in engineering units, using ASCII prefixes in `.cir` and human units in descriptions. Distinguish peak, RMS and peak-to-peak voltage. Use `scripts/engineering_value.py` for conversions; its exact SPICE token and rounded human/UI display have different precision purposes.
- Keep analysis directives appropriate to the task. Add a separate simulation `.cir` only when the user asks for analyses or a known target rejects them in the main file; do not change topology or values between the two. Apply corrections to the exact reported error and version; retain the prior file.

## Validate and deliver

For `.cir`, run `scripts/check_cir.py <output-file>`. Treat errors as defects to resolve and warnings as incomplete validation to inspect. Use `--strict` when the requested workflow requires a nonzero exit status for warnings. Review units, polarity and device operating conditions in addition to automated checks. The topology checks are conservative; semiconductor edges are possible DC paths, not proof of a valid operating point. Unknown syntax or external dependencies can prevent topology validation.

For simple circuits, calculate expected results analytically. Use an available simulator only when warranted by the task, and preserve its log; do not write ad-hoc simulation scripts just to double-check a hand calculation. Report file checks, analytical predictions, simulation results and target import evidence separately. Never describe analytical predictions as measurements or a clean checker result as proof of EWB compatibility.

Save the circuit file (`<name>.ewb` and/or `<name>.cir`, plus the netlist used for an `.ewb`) and `<name>-description.md` in the requested output location; skip extra helper files nobody asked for. The description includes assumptions, values, model provenance, terminal-to-node connections, source conventions, measurement connections, analysis settings and expected results with their validation status. Add a schematic view when it helps assembly and keep its connectivity consistent with the netlist.

Provide a settings table pairing each numeric entry with its unit and amplitude convention. Explain representation changes such as `47u` becoming `4.7e-05 F`; give version-qualified import guidance only when requested. Distinguish written native fields from UI values actually inspected. For native output read [Native EWB files](references/native-ewb.md); for importer losses and manual fixtures read [Import observations](references/import-observations.md). Do not claim opening or simulation without evidence; an `ewbctl.py run` result (`dc`) is that evidence. Run EWB through `ewbctl.py` when readings are needed; file preparation alone does not need it.

Link the generated files and state unresolved warnings or untested compatibility briefly. When maintaining the skill, run the script tests and the skill-creator frontmatter validator; these validate the helpers and packaging, not circuit simulation.

## Maintaining native support

The [native catalog](references/native-library.md) records 26 value-editable component types and two instruments; [all parts-bin elements](references/ewb-parts.md) adds all 154 elements of the 13 EWB 5.12 parts bins with EWB defaults and probed pin counts; recognition is not full behavioral support. Respect disabled switches and depletion variants, model uncertainty and observed unit mappings. Do not present PULSE/PWL/EXP as verified import forms in this observed installation, or the 34 manual fixtures as completed target-element circuits. Run the bundled tests and skill frontmatter validator after changes. Native tests cover wrapping, CRC, DCL and patching without rewiring; passing tests are not target opening.
