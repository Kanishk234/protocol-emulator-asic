# Issue #32 read-only OpenROAD/OpenSTA re-timing script.
# Evaluates an exact saved ODB (pre-route OR final routed, NO SPEF loaded)
# under stock RC or explicitly fitted -signal / -clock set_wire_rc values.
# Always reads exact report_units and checks explicit unmasked SDC.

proc i32_req_env {name} {
    if {![info exists ::env($name)] || $::env($name) eq ""} {
        error "Missing required env var $name"
    }
    return $::env($name)
}

set i32_odb [i32_req_env I32_ODB]
set i32_sdc [i32_req_env I32_SDC]
set i32_libs_file [i32_req_env I32_LIBS_FILE]
set i32_out [i32_req_env I32_OUT_DIR]
set i32_mode [i32_req_env I32_MODE]
set i32_est [expr {[info exists ::env(I32_ESTIMATOR)] && $::env(I32_ESTIMATOR) ne "" ? $::env(I32_ESTIMATOR) : "global_routing"}]
file mkdir $i32_out

# Load exact resolved corner Liberty files (stdcells + SRAM macro slow corner)
set i32_fp [open $i32_libs_file r]
set i32_lib_lines [split [string trim [read $i32_fp]] "\n"]
close $i32_fp
set i32_lib_count 0
foreach i32_lib $i32_lib_lines {
    set i32_lib [string trim $i32_lib]
    if {$i32_lib eq ""} { continue }
    read_liberty $i32_lib
    incr i32_lib_count
}
if {$i32_lib_count == 0} {
    error "No Liberty files loaded from $i32_libs_file"
}

read_db $i32_odb
read_sdc $i32_sdc

# Dump units verbatim before any set_wire_rc call
redirect [file join $i32_out "${i32_mode}_units.txt"] { report_units }

# Apply wire RC if requested (units ALREADY converted in Python from report_units!)
if {[info exists ::env(I32_SIG_R)] && $::env(I32_SIG_R) ne ""} {
    set i32_sr $::env(I32_SIG_R)
    set i32_sc $::env(I32_SIG_C)
    set_wire_rc -signal -resistance $i32_sr -capacitance $i32_sc
} elseif {[info exists ::env(I32_SIG_LAYER)] && $::env(I32_SIG_LAYER) ne ""} {
    set_wire_rc -signal -layer $::env(I32_SIG_LAYER)
}
if {[info exists ::env(I32_CLK_R)] && $::env(I32_CLK_R) ne ""} {
    set i32_cr $::env(I32_CLK_R)
    set i32_cc $::env(I32_CLK_C)
    set_wire_rc -clock -resistance $i32_cr -capacitance $i32_cc
} elseif {[info exists ::env(I32_CLK_LAYER)] && $::env(I32_CLK_LAYER) ne ""} {
    set_wire_rc -clock -layer $::env(I32_CLK_LAYER)
}

set i32_est_used $i32_est
if {$i32_est eq "global_routing"} {
    if {[catch {estimate_parasitics -global_routing} i32_err]} {
        puts "I32_WARN: estimate_parasitics -global_routing failed ($i32_err); falling back to -placement"
        estimate_parasitics -placement
        set i32_est_used "placement_fallback"
    }
} elseif {$i32_est eq "placement"} {
    estimate_parasitics -placement
} else {
    error "Unknown I32_ESTIMATOR: $i32_est"
}

# Functional flop-D + output endpoints (exact match to functional_setup_frontier.tcl)
set i32_flop_d {}
foreach i32_cell [get_cells *] {
    set i32_master [get_property [get_lib_cells -of_objects $i32_cell] name]
    if {[string match "sg13cmos5l_df*" $i32_master]} {
        foreach i32_pin [get_pins -of_objects $i32_cell -filter "direction == input && name == D"] {
            lappend i32_flop_d $i32_pin
        }
    }
}
set i32_func_ends [concat $i32_flop_d [all_outputs]]

set i32_sfp [open [file join $i32_out "${i32_mode}_meta.txt"] w]
puts $i32_sfp "MODE $i32_mode"
puts $i32_sfp "ODB $i32_odb"
puts $i32_sfp "SDC $i32_sdc"
puts $i32_sfp "ESTIMATOR_REQUESTED $i32_est"
puts $i32_sfp "ESTIMATOR_USED $i32_est_used"
puts $i32_sfp "LIBS_LOADED $i32_lib_count"
puts $i32_sfp "FLOP_DATA_ENDPOINTS [llength $i32_flop_d]"
puts $i32_sfp "OUTPUT_ENDPOINTS [llength [all_outputs]]"
close $i32_sfp

redirect [file join $i32_out "${i32_mode}_summary.txt"] {
    puts "ESTIMATOR_USED $i32_est_used"
    report_worst_slack -max
    report_worst_slack -min
    report_wns -max
    report_tns -max
    report_check_types -max_delay -violators
}

redirect [file join $i32_out "${i32_mode}_functional_25.rpt"] {
    puts "TRIPWIRE_ISSUE32_RETIME $i32_mode"
    puts "ESTIMATOR_USED $i32_est_used"
    puts "FLOP_DATA_ENDPOINTS [llength $i32_flop_d]"
    puts "OUTPUT_ENDPOINTS [llength [all_outputs]]"
    report_checks -path_delay max -to $i32_func_ends -sort_by_slack \
        -group_path_count 25 -endpoint_path_count 1 -format full_clock_expanded \
        -fields {slew cap input net fanout} -digits 6
}

redirect [file join $i32_out "${i32_mode}_all_25.rpt"] {
    puts "TRIPWIRE_ISSUE32_RETIME_ALL $i32_mode"
    report_checks -path_delay max -sort_by_slack \
        -group_path_count 25 -endpoint_path_count 1 -format full_clock_expanded \
        -fields {slew cap input net fanout} -digits 6
}

puts "I32_RETIME_DONE $i32_mode estimator=$i32_est_used"
