# Electronics Workbench compatibility

## Evidence and current status

No installed EWB or Multisim version has been used to confirm this package's imports, generated schematic topology or simulation results. The checker implements its own conservative subset; acceptance by the checker is not a statement about an application's parser.

The official [Multisim 8 User Guide](https://download.ni.com/support/manuals/371590a.pdf), section 11.22.3 (PDF pages 662–663), describes opening SPICE files through `File → Open → Spice Netlist Files (*.cir)` and creating the schematic equivalent. This establishes an import route for that documented version, not compatibility of every component, model or directive generated here.

For legacy Electronics Workbench, `File → Import from SPICE` is a candidate route that must be checked against the installed version's menu/manual. The package does not include a verified legacy parser specification. Do not substitute the Multisim menu for EWB or promise identical behavior between versions.

## Compatibility matrix

| Feature | EWB Helper checker | EWB/Multisim target status |
|---|---|---|
| Flat R/C/L and independent V/I sources | Basic syntax, numeric values and supported source fields | Import and simulation unverified |
| DC, AC and SIN sources, supported combined forms | Numeric parsing and selected field checks | Source mapping and target grammar unverified |
| Diodes and three-terminal BJTs | Connections, referenced models and selected numeric D/NPN/PNP models | Target models, pin mapping and behavior unverified |
| `.OP`, `.TRAN`, `.AC`, `.DC`, `.PRINT`, `.PLOT` | Supported forms checked | Acceptance and analysis mapping unverified |
| Ground, circuit islands, possible DC paths, ideal V/L loops | Conservative topology checks on understood self-contained syntax | Convergence and operating point unverified |
| PULSE, other waveforms, extended model parameters | Manual-review warnings outside supported forms | Target documentation required |
| Hierarchy, includes and other unsupported syntax | Warnings; topology may be skipped | External definitions and target support must be reviewed |
| Symbol layout, value labels, virtual instruments, `.ewb` | Outside current scope | Deferred |

Detailed supported forms, skip conditions and exit codes are maintained in [Validation](validation.md). Examples and their evidence levels are listed in [Examples](examples.md).

## File preparation decisions

Prefer numeric nodes and a self-contained ASCII file with standard SPICE syntax. Include model definitions or explicitly state missing dependencies. A netlist specifies connectivity and model behavior; it does not establish layout, wire colours or instrument-panel settings. Provide virtual instrument connections in the description instead of inventing device keywords.

State the target version when known. Otherwise state that a conservative legacy-oriented syntax was chosen and compatibility remains untested. Clearly distinguish peak/RMS, Hz/rad/s and phase/time delay; source dialogs and SPICE syntax can use different conventions. See [Engineering units](units-and-display.md).

If the user later supplies an import error, first check the exact version and error, encoding, title, `.END`, suffixes, node names, model definitions and terminal order. Separate unsupported analysis commands into a simulation file only when warranted; preserve electrical values. Confirm the effect of a correction with new evidence before calling the problem resolved.

UI import, schematic inspection and native saving belong to the [deferred native stage](native-ewb.md).
