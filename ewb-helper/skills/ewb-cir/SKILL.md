---
name: ewb-cir
description: Create or edit Electronics Workbench SPICE .cir files from circuit assignments, schematic images, or existing netlists; provide wiring tables, source settings, analytical expectations, and validation reports. Use for EWB circuit preparation and .cir troubleshooting, including Russian-language requests.
---

# EWB circuit preparation

Prepare a self-contained `.cir` and a concise description in the user's language. The current workflow covers files, calculations and validation; EWB UI editing and native `.ewb` creation are deferred. Read [Compatibility](references/ewb-compatibility.md) for target/version assumptions and [SPICE conventions](references/spice.md) when producing circuit files. Do not equate the checker's supported subset with confirmed EWB compatibility.

For value conversions or source settings, read [Engineering units](references/units-and-display.md). Read [Validation](references/validation.md) when checking output or interpreting warnings. Use [Examples](references/examples.md) for representative circuits and stated analytical expectations.

## Prepare the circuit

- Recover topology, variant, values, source waveform and requested measurements from the assignment. Preserve page/figure provenance when reading attachments. Resolve crossings, junctions, polarity and terminal order before encoding connectivity. An opaque subcircuit needs its internals or model when essential.
- If a missing value or unreadable connection changes the solution, request that information. Choose reasonable unspecified analysis/source settings when the task permits, and disclose them. Preserve assigned electrical values; do not round them to obtain prettier labels.
- Write ASCII SPICE with a title first, numeric nodes, ground `0`, unique component identifiers and `.END` last. Keep required models local, record their provenance, and distinguish generic teaching models from models for named parts. Prefer flat R/L/C, independent sources, diodes and BJTs when the target is unknown.
- Express ordinary values in engineering units, using ASCII prefixes in `.cir` and human units in descriptions. Distinguish peak, RMS and peak-to-peak voltage. Use `scripts/engineering_value.py` for conversions; its exact SPICE token and rounded human/UI display have different precision purposes.
- Keep analysis directives appropriate to the task. If a known target rejects analysis commands, prepare a separate simulation file without changing the circuit topology or component values. Apply corrections to the exact reported error and version; retain the prior file.

## Validate and deliver

Run `python <skill-directory>/scripts/check_cir.py <output-file>` with Python 3.9+. Treat errors as defects to resolve and warnings as incomplete validation to inspect. Use `--strict` when the requested workflow requires a nonzero exit status for warnings. Review units, polarity and device operating conditions in addition to automated checks. The topology checks are conservative; semiconductor edges are possible DC paths, not proof of a valid operating point. Unknown syntax or external dependencies can prevent topology validation.

For simple circuits, calculate expected results analytically. Use an available simulator only when warranted by the task, and preserve its log. Report file checks, analytical predictions, simulation results and target import evidence separately. Never describe analytical predictions as measurements or a clean checker result as proof of EWB compatibility.

Save `<name>.cir` and `<name>-description.md` in the requested workspace output location. The description includes assumptions, values, model provenance, terminal-to-node connections, source conventions, measurement connections, analysis settings and expected results with their validation status. Add a schematic view when it helps assembly and keep its connectivity consistent with the netlist.

Provide a settings table pairing each numeric entry with its unit and amplitude convention. Explain representation changes such as `47u` becoming `4.7e-05 F`; give version-qualified import guidance only when requested. Do not claim UI labels, layout or instruments were applied. The [native stage boundary](references/native-ewb.md) explains the deferred scope; do not start app automation or fabricate `.ewb` from a file-preparation request.

Link the generated files and state unresolved warnings or untested compatibility briefly. When maintaining the skill, run the script tests and the skill-creator frontmatter validator; these validate the helpers and packaging, not circuit simulation.
