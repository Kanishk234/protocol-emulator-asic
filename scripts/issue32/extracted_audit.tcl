# Issue #32 read-only extracted STA report helper.
# Invoked via STA_EXTRA_CORNER_TCL_FILE inside LibreLane OpenROAD.STAPostPNR (`sta`).
# Uses PURE OpenSTA commands only (no `ord::get_db` — geometry runs separately in OpenROAD).
if {![info exists corner_name]} {
    error "Missing corner_name variable"
}
if {$corner_name ne "nom_slow_1p08V_125C"} {
    return
}

# 1. Exact report_units snapshot (never hardcode unit scaling!)
puts "%OL_CREATE_REPORT issue32_units.txt"
report_units
puts "%OL_END_REPORT"

# Export effective unmasked slow-corner SDC (for apples-to-apples Pass B re-timing)
catch { write_sdc [file join $::env(STEP_DIR) issue32_effective_slow.sdc] }

# 2. Functional flop/output endpoints (matches functional_setup_frontier.tcl)
set i32_flop_d {}
foreach i32_cell [get_cells *] {
    set i32_master [get_property [get_lib_cells -of_objects $i32_cell] name]
    if {[string match "sg13cmos5l_df*" $i32_master]} {
        foreach i32_pin [get_pins -of_objects $i32_cell -filter "direction == input && name == D"] {
            lappend i32_flop_d $i32_pin
        }
    }
}
if {[llength $i32_flop_d] == 0} {
    error "Missing functional flop endpoints"
}
set i32_func_ends [concat $i32_flop_d [all_outputs]]

puts "%OL_CREATE_REPORT issue32_extracted_functional_25.rpt"
puts "TRIPWIRE_ISSUE32_EXTRACTED_FUNCTIONAL $corner_name"
puts "FLOP_DATA_ENDPOINTS [llength $i32_flop_d]"
puts "OUTPUT_ENDPOINTS [llength [all_outputs]]"
report_checks -path_delay max -to $i32_func_ends -sort_by_slack \
    -group_count 25 -endpoint_count 1 -format full_clock_expanded \
    -fields {slew cap input net fanout} -digits 6 -corner $corner_name
puts "%OL_END_REPORT"

puts "%OL_CREATE_REPORT issue32_extracted_all_25.rpt"
puts "TRIPWIRE_ISSUE32_EXTRACTED_ALL $corner_name"
report_checks -path_delay max -sort_by_slack \
    -group_count 25 -endpoint_count 1 -format full_clock_expanded \
    -fields {slew cap input net fanout} -digits 6 -corner $corner_name
puts "%OL_END_REPORT"

puts "%OL_CREATE_REPORT issue32_extracted_summary.txt"
puts "CORNER $corner_name"
puts -nonewline "WST_MAX: "; report_worst_slack -max -corner $corner_name
puts -nonewline "WST_MIN: "; report_worst_slack -min -corner $corner_name
puts -nonewline "WNS_MAX: "; report_wns -max -corner $corner_name
puts -nonewline "TNS_MAX: "; report_tns -max -corner $corner_name
puts "--- VIOLATORS MAX ---"
report_check_types -max_delay -violators -corner $corner_name
puts "%OL_END_REPORT"

puts "%OL_CREATE_REPORT issue32_clock_nets.txt"
catch {
    foreach i32_clk [all_clocks] {
        puts "CLOCK [get_name $i32_clk]"
        foreach i32_src [get_property $i32_clk sources] {
            puts "SRC [get_name $i32_src]"
        }
    }
}
puts "%OL_END_REPORT"
