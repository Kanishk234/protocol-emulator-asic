# LibreLane 3.1.0 base.sdc, evaluated with the values in the release's resolved.json
create_clock [get_ports clk] -name clk -period 20
set_driving_cell -lib_cell sg13cmos5l_buf_4 -pin X [get_ports clk]
set ins [list]
foreach p [all_inputs] { if {[get_property $p full_name] ne "clk"} { lappend ins $p } }
set_input_delay 4 -clock [get_clocks clk] $ins
set_output_delay 4 -clock [get_clocks clk] [all_outputs]
set_driving_cell -lib_cell sg13cmos5l_buf_4 -pin X $ins
set_load 0.006 [all_outputs]
set_clock_uncertainty 0.25 [get_clocks clk]
set_clock_transition 0.15 [get_clocks clk]
set_timing_derate -early 0.95
set_timing_derate -late 1.05
set_propagated_clock [all_clocks]
