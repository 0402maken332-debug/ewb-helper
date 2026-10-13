# Deferred native EWB stage

The current EWB Helper workflow prepares `.cir`, wiring descriptions, component/source settings and validation reports. Editing the application's UI, arranging symbols or instrument panels, and creating/saving native `.ewb` files are deferred.

A SPICE netlist does not contain the native document's layout and UI settings. Renaming `.cir` to `.ewb` does not convert formats. This package provides no binary `.ewb` writer.

A future native workflow requires a separately requested task, a known target version, working application access and inspection of the actual circuit. It would need to preserve user work, verify imported connections and values, save through a supported route, and reopen the result before claiming a verified native document. File existence alone would not prove electrical correctness or saved display choices.

For current work, deliver checked `.cir` files and precise settings tables. State import/simulation status according to available evidence. Do not start UI automation as a consequence of a file-preparation request or a complaint about number formatting.

See [Compatibility](ewb-compatibility.md), [Engineering units](units-and-display.md) and [Validation](validation.md) for the active workflow.
