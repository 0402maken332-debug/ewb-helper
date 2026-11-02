# All EWB 5.12 parts-bin elements

Every icon of the 13 parts bins of the observed EWB 5.12 installation, saved from EWB itself. Use `kind` in a scene; parts keep EWB bin defaults (values are changed in EWB). Kinds that also exist in the [main catalog](native-library.md) with editable values use that entry; prefix `bin:` to force the bin default (for example `bin:voltage_switch`, which the main catalog blocks).

`pins` is the number of terminals found by the EWB probe; wire them by number. Pin **roles** are confirmed only for: two-terminal parts 0/1 (battery 0 = +, LED 0 = anode), ground 0, connector 0..3 = left/up/right/down, NPN B=0 C=1 E=2. For others, open the generated file in EWB and check before relying on a pin role. Pins 0 = not wireable from the generator (text, title block, instruments).

Digital ICs, gate ICs and Digital families were placed with the first chip offered (7400, 74107, 74238, 74350, 74445, 4000, 4073, 4071, 4011, 4001, 4009, 4030, 4077, 4010, generic MUX/DEMUX/encoder/counter/shift, 74181, 4013); other chips of a family are chosen in EWB.

| bin | kind | element | record | pins |
|---|---|---|---|---|
| Sources | `ground` | Ground | Comp 8 | 1 |
| Sources | `battery` | Battery | Comp 2 | 2 |
| Sources | `dc_current` | DC current source | Comp 10 | 2 |
| Sources | `ac_voltage` | AC voltage source | Comp 0 | 2 |
| Sources | `ac_current` | AC current source | Comp 7 | 2 |
| Sources | `vcvs` | Voltage-controlled voltage source | Comp 32 | 4 |
| Sources | `vccs` | Voltage-controlled current source | Comp 34 | 4 |
| Sources | `ccvs` | Current-controlled voltage source | Comp 35 | 4 |
| Sources | `cccs` | Current-controlled current source | Comp 33 | 4 |
| Sources | `vcc` | Vcc voltage source | ExtComp DIGITAL:Volt | 1 |
| Sources | `vdd` | Vdd voltage source | ExtComp DIGITAL:Vdd | 1 |
| Sources | `clock` | Clock | ExtComp ANALOG:clock | 2 |
| Sources | `am_source` | AM source | ExtComp ANALOG:am | 2 |
| Sources | `fm_source` | FM source | ExtComp ANALOG:fm | 2 |
| Sources | `vco_sine` | Voltage-controlled sine wave oscillator | ExtComp ANALOG:sinewave | 4 |
| Sources | `vco_triangle` | Voltage-controlled triangle wave oscillator | ExtComp ANALOG:triwave | 4 |
| Sources | `vco_square` | Voltage-controlled square wave oscillator | ExtComp ANALOG:sqrwave | 4 |
| Sources | `controlled_one_shot` | Controlled one-shot | ExtComp ANALOG:con1shot | 8 |
| Sources | `pwl_source` | Piecewise linear source (ASCII table, 2 terminals) | ExtComp ANALOG:ascts | 2 |
| Sources | `vc_pwl_source` | Voltage-controlled piecewise linear source | ExtComp ANALOG:pwl | 4 |
| Sources | `fsk_source` | Frequency-shift-keying source | ExtComp ANALOG:fsk | 4 |
| Sources | `polynomial_source` | Polynomial source | ExtComp ANALOG:poly | 8 |
| Sources | `nonlinear_source` | Nonlinear dependent source | ExtComp ANALOG:arbsrc | 10 |
| Basic | `connector` | Connector | Comp 9 | 4 |
| Basic | `resistor` | Resistor | Comp 1 | 2 |
| Basic | `capacitor` | Capacitor | Comp 3 | 2 |
| Basic | `inductor` | Inductor | Comp 6 | 2 |
| Basic | `transformer` | Transformer | Comp 14 | 5 |
| Basic | `relay` | Relay | Comp 20 | 5 |
| Basic | `switch` | Switch (keyboard) | Comp 38 | 3 |
| Basic | `time_delay_switch` | Time-delay switch | Comp 21 | 3 |
| Basic | `voltage_switch` | Voltage-controlled switch | Comp 36 | 4 |
| Basic | `current_switch` | Current-controlled switch | Comp 37 | 4 |
| Basic | `pull_up` | Pull-up resistor | ExtComp DIGITAL:Pull | 1 |
| Basic | `potentiometer` | Potentiometer | ExtComp ANALOG:pot | 3 |
| Basic | `resistor_pack` | Resistor pack | ExtComp ANALOG:respk | 16 |
| Basic | `analog_switch` | Voltage-controlled analog switch | ExtComp ANALOG:analogsw | 4 |
| Basic | `polarized_capacitor` | Polarized capacitor | ExtComp ANALOG:polcap | 2 |
| Basic | `variable_capacitor` | Variable capacitor | ExtComp ANALOG:varc | 2 |
| Basic | `variable_inductor` | Variable inductor | ExtComp ANALOG:varl | 2 |
| Basic | `coupled_inductors` | Coupled inductors | ExtComp ANALOG:lcouple | 4 |
| Basic | `magnetic_core` | Magnetic core | ExtComp ANALOG:mcore | 2 |
| Basic | `nonlinear_transformer` | Nonlinear transformer | ExtComp ANALOG:nltrnfr | 4 |
| Diodes | `diode` | Diode | Comp 4 | 2 |
| Diodes | `zener` | Zener diode | Comp 16 | 2 |
| Diodes | `led` | LED | Comp 17 | 2 |
| Diodes | `bridge_rectifier` | Full-wave bridge rectifier | ExtComp ANALOG:fwb | 4 |
| Diodes | `shockley_diode` | Shockley diode | ExtComp ANALOG:shock | 2 |
| Diodes | `scr` | Silicon-controlled rectifier | ExtComp ANALOG:scr | 3 |
| Diodes | `diac` | Diac | ExtComp ANALOG:diac | 2 |
| Diodes | `triac` | Triac | ExtComp ANALOG:triac | 3 |
| Transistors | `npn` | NPN transistor | Comp 5 | 3 |
| Transistors | `pnp` | PNP transistor | Comp 11 | 3 |
| Transistors | `n_jfet` | N-channel JFET | Comp 22 | 3 |
| Transistors | `p_jfet` | P-channel JFET | Comp 23 | 3 |
| Transistors | `n_mosfet_depletion_3t` | 3-terminal N-channel depletion MOSFET | Comp 24 | 3 |
| Transistors | `p_mosfet_depletion_3t` | 3-terminal P-channel depletion MOSFET | Comp 25 | 3 |
| Transistors | `n_mosfet_depletion_4t` | 4-terminal N-channel depletion MOSFET | Comp 26 | 4 |
| Transistors | `p_mosfet_depletion_4t` | 4-terminal P-channel depletion MOSFET | Comp 27 | 4 |
| Transistors | `n_mosfet_enhancement_3t` | 3-terminal N-channel enhancement MOSFET | Comp 28 | 3 |
| Transistors | `p_mosfet_enhancement_3t` | 3-terminal P-channel enhancement MOSFET | Comp 29 | 3 |
| Transistors | `n_mosfet` | 4-terminal N-channel enhancement MOSFET | Comp 30 | 4 |
| Transistors | `p_mosfet` | 4-terminal P-channel enhancement MOSFET | Comp 31 | 4 |
| Transistors | `n_gaasfet` | N-channel GaAsFET | ExtComp ANALOG:nmesfet | 3 |
| Transistors | `p_gaasfet` | P-channel GaAsFET | ExtComp ANALOG:pmesfet | 3 |
| Analog ICs | `opamp_3t` | 3-terminal opamp | Comp 15 | 3 |
| Analog ICs | `opamp_5t` | 5-terminal opamp (741) | ExtComp ANALOG:opamp | 5 |
| Analog ICs | `opamp_7t` | 7-terminal opamp (UA748) | ExtComp ANALOG:7oamp | 7 |
| Analog ICs | `opamp_9t` | 9-terminal opamp (AD620) | ExtComp ANALOG:9oamp | 9 |
| Analog ICs | `comparator` | Comparator | ExtComp ANALOG:comp | 3 |
| Analog ICs | `pll` | Phase-locked loop | ExtComp ANALOG:pll | 5 |
| Mixed ICs | `adc` | Analog-to-digital converter | ExtComp DIGITAL:AD | 14 |
| Mixed ICs | `dac_current` | Current DAC | ExtComp DIGITAL:DA | 12 |
| Mixed ICs | `dac_voltage` | Voltage DAC | ExtComp DIGITAL:VDA | 11 |
| Mixed ICs | `monostable` | Monostable multivibrator | ExtComp DIGITAL:Mono | 7 |
| Mixed ICs | `timer_555` | 555 timer | ExtComp ANALOG:555 | 8 |
| Digital ICs | `ic_74xx` | 74xx family (7400 by default) | ExtComp CHIP:7400 | 14 |
| Digital ICs | `ic_741xx` | 741xx family (74107 by default) | ExtComp CHIP:74107 | 14 |
| Digital ICs | `ic_742xx` | 742xx family (74238 by default) | ExtComp CHIP:74238 | 16 |
| Digital ICs | `ic_743xx` | 743xx family (74350 by default) | ExtComp CHIP:74350 | 16 |
| Digital ICs | `ic_744xx` | 744xx family (74445 by default) | ExtComp CHIP:74445 | 16 |
| Digital ICs | `ic_4xxx` | 4xxx family (4000 by default) | ExtComp CHIP:4000 | 14 |
| Logic Gates | `and_gate` | 2-input AND gate | ExtComp DIGITAL:And2 | 3 |
| Logic Gates | `or_gate` | 2-input OR gate | ExtComp DIGITAL:Or2 | 3 |
| Logic Gates | `not_gate` | NOT gate | ExtComp DIGITAL:Not | 2 |
| Logic Gates | `nor_gate` | 2-input NOR gate | ExtComp DIGITAL:Nor2 | 3 |
| Logic Gates | `nand_gate` | 2-input NAND gate | ExtComp DIGITAL:Nand2 | 3 |
| Logic Gates | `xor_gate` | 2-input XOR gate | ExtComp DIGITAL:Xor2 | 3 |
| Logic Gates | `xnor_gate` | 2-input XNOR gate | ExtComp DIGITAL:Xnor2 | 3 |
| Logic Gates | `tristate_buffer` | Tristate buffer | ExtComp DIGITAL:Tri | 3 |
| Logic Gates | `buffer` | Buffer | ExtComp DIGITAL:Buf | 2 |
| Logic Gates | `schmitt_trigger` | Schmitt trigger | ExtComp DIGITAL:Schmitt | 2 |
| Logic Gates | `and_ic` | AND gate IC (4073 by default) | ExtComp CHIP:4073 | 14 |
| Logic Gates | `or_ic` | OR gate IC (4071 by default) | ExtComp CHIP:4071 | 14 |
| Logic Gates | `nand_ic` | NAND gate IC (4011 by default) | ExtComp CHIP:4011 | 14 |
| Logic Gates | `nor_ic` | NOR gate IC (4001 by default) | ExtComp CHIP:4001 | 14 |
| Logic Gates | `not_ic` | NOT gate IC (4009 by default) | ExtComp CHIP:4009 | 16 |
| Logic Gates | `xor_ic` | XOR gate IC (4030 by default) | ExtComp CHIP:4030 | 14 |
| Logic Gates | `xnor_ic` | XNOR gate IC (4077 by default) | ExtComp CHIP:4077 | 14 |
| Logic Gates | `buffer_ic` | Buffer IC (4010 by default) | ExtComp CHIP:4010 | 16 |
| Digital | `half_adder` | Half adder | ExtComp DIGITAL:HA | 4 |
| Digital | `full_adder` | Full adder | ExtComp DIGITAL:FA | 5 |
| Digital | `rs_flip_flop` | RS flip-flop | ExtComp DIGITAL:RS | 4 |
| Digital | `jk_flip_flop_async` | JK flip-flop with active-low asynchronous inputs | ExtComp DIGITAL:JK3 | 7 |
| Digital | `jk_flip_flop` | JK flip-flop | ExtComp DIGITAL:JK | 7 |
| Digital | `d_flip_flop` | D flip-flop | ExtComp DIGITAL:D | 4 |
| Digital | `d_flip_flop_async` | D flip-flop with active-low asynchronous inputs | ExtComp DIGITAL:DN | 6 |
| Digital | `multiplexer` | Multiplexer (generic 1-of-8 by default) | ExtComp CHIP:muxer | 14 |
| Digital | `demultiplexer` | Decoder/demultiplexer (generic) | ExtComp CHIP:demux | 12 |
| Digital | `encoder` | Encoder (generic 8-to-3) | ExtComp CHIP:83enc | 14 |
| Digital | `alu_74181` | Arithmetic family (74181 by default) | ExtComp CHIP:74181 | 24 |
| Digital | `counter` | Counter (generic) | ExtComp CHIP:count | 8 |
| Digital | `shift_register` | Shift register (generic) | ExtComp CHIP:shift | 14 |
| Digital | `flip_flop_ic` | Flip-flop IC (4013 by default) | ExtComp CHIP:4013 | 14 |
| Indicators | `voltmeter` | Voltmeter | Comp 13 | 2 |
| Indicators | `ammeter` | Ammeter | Comp 12 | 2 |
| Indicators | `lamp` | Bulb | Comp 18 | 2 |
| Indicators | `probe` | Red probe | ExtComp DIGITAL:ProbeR | 1 |
| Indicators | `seven_segment` | Seven-segment display | ExtComp DIGITAL:Seg7 | 7 |
| Indicators | `seven_segment_decoded` | Decoded seven-segment display | ExtComp DIGITAL:Seg7D | 4 |
| Indicators | `buzzer` | Buzzer | ExtComp ANALOG:beeper | 2 |
| Indicators | `bargraph` | Bargraph display | ExtComp ANALOG:bar | 20 |
| Indicators | `bargraph_decoded` | Decoded bargraph display | ExtComp ANALOG:dbar | 2 |
| Controls | `differentiator` | Voltage differentiator | ExtComp ANALOG:diff | 4 |
| Controls | `integrator` | Voltage integrator | ExtComp ANALOG:int | 4 |
| Controls | `gain_block` | Voltage gain block | ExtComp ANALOG:gain | 4 |
| Controls | `transfer_function` | Transfer function block | ExtComp ANALOG:tran | 4 |
| Controls | `multiplier` | Multiplier | ExtComp ANALOG:mult | 3 |
| Controls | `divider_block` | Divider | ExtComp ANALOG:div | 3 |
| Controls | `summer` | Three-way voltage summer | ExtComp ANALOG:sum | 4 |
| Controls | `voltage_limiter` | Voltage limiter | ExtComp ANALOG:lim | 4 |
| Controls | `controlled_limiter` | Voltage-controlled limiter | ExtComp ANALOG:conlimit | 8 |
| Controls | `current_limiter` | Current limiter block | ExtComp ANALOG:curlimit | 6 |
| Controls | `hysteresis_block` | Voltage hysteresis block | ExtComp ANALOG:hyst | 4 |
| Controls | `slew_rate_block` | Voltage slew rate block | ExtComp ANALOG:slew | 4 |
| Miscellaneous | `fuse` | Fuse | Comp 19 | 2 |
| Miscellaneous | `data_table` | Write data (digital table) | ExtComp DIGITAL:Table | 8 |
| Miscellaneous | `lossy_line` | Lossy transmission line | ExtComp ANALOG:lotra | 4 |
| Miscellaneous | `lossless_line` | Lossless transmission line | ExtComp ANALOG:trans | 4 |
| Miscellaneous | `crystal` | Crystal | ExtComp ANALOG:cryst | 2 |
| Miscellaneous | `dc_motor` | DC motor | ExtComp ANALOG:motr | 5 |
| Miscellaneous | `triode` | Vacuum triode | ExtComp ANALOG:vacum | 3 |
| Miscellaneous | `boost_converter` | Boost converter | ExtComp ANALOG:boost | 3 |
| Miscellaneous | `buck_converter` | Buck converter | ExtComp ANALOG:buck | 3 |
| Miscellaneous | `buck_boost_converter` | Buck-boost converter | ExtComp ANALOG:bckbst | 3 |
| Miscellaneous | `text_box` | Text box | ExtComp ANALOG:textbox | 0 |
| Miscellaneous | `title_block` | Title block | ExtComp ANALOG:titleblk | 0 |
| Instruments | `multimeter` | Multimeter | Instrument 3 | 0 |
| Instruments | `function_generator` | Function generator | Instrument 2 | 0 |
| Instruments | `oscilloscope` | Oscilloscope | Instrument 4 | 0 |
| Instruments | `bode_plotter` | Bode plotter | Instrument 5 | 0 |
| Instruments | `word_generator` | Word generator | Instrument 6 | 0 |
| Instruments | `logic_analyzer` | Logic analyzer | Instrument 7 | 0 |
| Instruments | `logic_converter` | Logic converter | Instrument 8 | 0 |
