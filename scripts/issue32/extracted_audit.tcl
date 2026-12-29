# Issue #32 read-only extracted STA & ODB dump helper.
# Invoked via STA_EXTRA_CORNER_TCL_FILE inside LibreLane OpenROAD.STAPostPNR.
# Only writes detailed dumps on the slow signoff corner (nom_slow_1p08V_125C);
# fast/typ corners execute normally so parity checks against official metrics stay exact.
if {![info exists corner_name]} {
    error "Missing corner_name variable"
}
if {$corner_name ne "nom_slow_1p08V_125C"} {
    return
}

set i32_out [expr {[info exists ::env(I32_EXTRACTED_DIR)] ? $::env(I32_EXTRACTED_DIR) : $::env(STEP_DIR)}]
file mkdir $i32_out

# 1. Exact report_units snapshot (never hardcode unit scaling!)
puts "%OL_CREATE_REPORT issue32_units.txt"
report_units
puts "%OL_END_REPORT"

# 2. Tech-LEF routing layer RC parameters (directly tests IHP-Open-PDK #1282)
set i32_db [ord::get_db]
set i32_tech [$i32_db getTech]
set i32_block [[$i32_db getChip] getBlock]
set i32_dbu [expr {double([$i32_tech getDbUnitsPerMicron])}]

set i32_tech_fp [open [file join $i32_out issue32_tech_layer_rc.json] w]
puts $i32_tech_fp "\{"
puts $i32_tech_fp "  \"dbu_per_um\": $i32_dbu,"
puts $i32_tech_fp "  \"layers\": \{"
set i32_first_layer 1
foreach i32_layer [$i32_tech getLayers] {
    if {[$i32_layer getType] ne "ROUTING"} {
        continue
    }
    set i32_lname [$i32_layer getName]
    set i32_w_um [expr {double([$i32_layer getWidth]) / $i32_dbu}]
    set i32_r_sq [expr {double([$i32_layer getResistance])}]
    set i32_c_sq [expr {double([$i32_layer getCapacitance])}]
    set i32_c_edge [expr {double([$i32_layer getEdgeCapacitance])}]
    # Tech-LEF units: resistance is Ohm/square, area cap is pF/um^2, edge cap is pF/um
    # Convert to Ohm/um and fF/um (note: Python cross-checks raw values too!)
    set i32_r_ohm_um [expr {$i32_w_um > 0.0 ? ($i32_r_sq / $i32_w_um) : 0.0}]
    set i32_c_ff_um [expr {($i32_c_sq * $i32_w_um + 2.0 * $i32_c_edge) * 1000.0}]
    set i32_dir [$i32_layer getDirection]
    if {!$i32_first_layer} { puts $i32_tech_fp "," }
    set i32_first_layer 0
    puts -nonewline $i32_tech_fp "    \"$i32_lname\": \{\"width_um\": $i32_w_um, \"direction\": \"$i32_dir\", \"r_per_sq_ohm\": $i32_r_sq, \"c_area_pf_per_um2\": $i32_c_sq, \"c_edge_pf_per_um\": $i32_c_edge, \"r_ohm_per_um\": $i32_r_ohm_um, \"c_ff_per_um\": $i32_c_ff_um\}"
}
puts $i32_tech_fp ""
puts $i32_tech_fp "  \}"
puts $i32_tech_fp "\}"
close $i32_tech_fp

# 3. Build set of clock net names from OpenSTA clocks
array set i32_clk_nets {}
catch {
    foreach i32_clk [all_clocks] {
        foreach i32_src [get_property $i32_clk sources] {
            set i32_cnet [get_nets -of_objects $i32_src]
            foreach i32_cn $i32_cnet {
                set i32_clk_nets([get_name $i32_cn]) 1
            }
        }
    }
}

# 4. Per-net routed wirelength, HPWL, dominant layer, via count CSV from exact ODB
set i32_csv [open [file join $i32_out issue32_odb_wirelengths.csv] w]
puts $i32_csv "net_name,sig_type,is_clock,fanout,hpwl_um,routed_len_um,dom_layer,via_count,layers_json"

proc i32_json_escape {s} {
    set s [string map {\\ \\\\ \" \\\" \n \\n \r \\r \t \\t} $s]
    return $s
}

foreach i32_net [$i32_block getNets] {
    set i32_stype [$i32_net getSigType]
    if {$i32_stype eq "POWER" || $i32_stype eq "GROUND" || $i32_stype eq "TIEOFF"} {
        continue
    }
    set i32_nname [$i32_net getName]
    set i32_is_clk 0
    if {$i32_stype eq "CLOCK" || [info exists i32_clk_nets($i32_nname)]} {
        set i32_is_clk 1
    }

    # Bounding box from ITerms + BTerms (HPWL) & fanout
    set i32_minx 1e30
    set i32_miny 1e30
    set i32_maxx -1e30
    set i32_maxy -1e30
    set i32_pin_count 0
    set i32_sink_count 0

    foreach i32_it [$i32_net getITerms] {
        incr i32_pin_count
        if {[$i32_it getIoType] eq "INPUT" || [$i32_it getIoType] eq "INOUT"} {
            incr i32_sink_count
        }
        set i32_bb [$i32_it getBBox]
        if {$i32_bb ne "NULL" && $i32_bb ne ""} {
            set i32_x [expr {0.5 * ([$i32_bb xMin] + [$i32_bb xMax])}]
            set i32_y [expr {0.5 * ([$i32_bb yMin] + [$i32_bb yMax])}]
            if {$i32_x < $i32_minx} { set i32_minx $i32_x }
            if {$i32_x > $i32_maxx} { set i32_maxx $i32_x }
            if {$i32_y < $i32_miny} { set i32_miny $i32_y }
            if {$i32_y > $i32_maxy} { set i32_maxy $i32_y }
        }
    }
    foreach i32_bt [$i32_net getBTerms] {
        incr i32_pin_count
        if {[$i32_bt getIoType] eq "OUTPUT" || [$i32_bt getIoType] eq "INOUT"} {
            incr i32_sink_count
        }
        set i32_bb [$i32_bt getBBox]
        if {$i32_bb ne "NULL" && $i32_bb ne ""} {
            set i32_x [expr {0.5 * ([$i32_bb xMin] + [$i32_bb xMax])}]
            set i32_y [expr {0.5 * ([$i32_bb yMin] + [$i32_bb yMax])}]
            if {$i32_x < $i32_minx} { set i32_minx $i32_x }
            if {$i32_x > $i32_maxx} { set i32_maxx $i32_x }
            if {$i32_y < $i32_miny} { set i32_miny $i32_y }
            if {$i32_y > $i32_maxy} { set i32_maxy $i32_y }
        }
    }
    if {$i32_pin_count < 2 || $i32_maxx < $i32_minx} {
        set i32_hpwl 0.0
    } else {
        set i32_hpwl [expr {(($i32_maxx - $i32_minx) + ($i32_maxy - $i32_miny)) / $i32_dbu}]
    }

    # Exact routed wirelength per layer & via count via dbWirePathItr (with guarded fallback)
    set i32_total_dbu 0.0
    set i32_vias 0
    array unset i32_lmap
    array set i32_lmap {}
    set i32_wire [$i32_net getWire]
    if {$i32_wire ne "NULL" && $i32_wire ne ""} {
        if {[catch {
            set i32_pit [odb::dbWirePathItr]
            set i32_path [odb::dbWirePath]
            set i32_shape [odb::dbWirePathShape]
            $i32_pit begin $i32_wire
            while {[$i32_pit getNextPath $i32_path]} {
                set i32_px [$i32_path cget -point]
                set i32_prev_x [$i32_px getX]
                set i32_prev_y [$i32_px getY]
                while {[$i32_pit getNextShape $i32_shape]} {
                    if {[$i32_shape isVia]} {
                        incr i32_vias
                    }
                    set i32_sp [$i32_shape cget -point]
                    set i32_cx [$i32_sp getX]
                    set i32_cy [$i32_sp getY]
                    set i32_layer [$i32_shape cget -layer]
                    if {$i32_layer ne "NULL" && $i32_layer ne ""} {
                        set i32_seg [expr {abs($i32_cx - $i32_prev_x) + abs($i32_cy - $i32_prev_y)}]
                        if {$i32_seg > 0 && [$i32_layer getType] eq "ROUTING"} {
                            set i32_ln [$i32_layer getName]
                            if {![info exists i32_lmap($i32_ln)]} {
                                set i32_lmap($i32_ln) 0.0
                            }
                            set i32_lmap($i32_ln) [expr {$i32_lmap($i32_ln) + double($i32_seg) / $i32_dbu}]
                            set i32_total_dbu [expr {$i32_total_dbu + double($i32_seg)}]
                        }
                    }
                    set i32_prev_x $i32_cx
                    set i32_prev_y $i32_cy
                }
            }
        } i32_wire_err]} {
            # Fallback: OpenDB wire shape list via dbWire::getBoxes if SWIG differs
            if {[catch {
                foreach i32_box [$i32_wire getBoxes] {
                    set i32_bl [$i32_box getTechLayer]
                    if {$i32_bl ne "NULL" && $i32_bl ne "" && [$i32_bl getType] eq "ROUTING"} {
                        set i32_dx [$i32_box getDX]
                        set i32_dy [$i32_box getDY]
                        set i32_seg [expr {max($i32_dx, $i32_dy) - min($i32_dx, $i32_dy)}]
                        set i32_ln [$i32_bl getName]
                        if {![info exists i32_lmap($i32_ln)]} {
                            set i32_lmap($i32_ln) 0.0
                        }
                        set i32_lmap($i32_ln) [expr {$i32_lmap($i32_ln) + double($i32_seg) / $i32_dbu}]
                        set i32_total_dbu [expr {$i32_total_dbu + double($i32_seg)}]
                    } else {
                        incr i32_vias
                    }
                }
            } i32_box_err]} {
                # Final fallback: OpenDB total length only
                catch { set i32_total_dbu [expr {double([$i32_wire getLength])}] }
            }
        }
    }
    set i32_rlen [expr {$i32_total_dbu / $i32_dbu}]
    set i32_dom "none"
    set i32_dom_len -1.0
    set i32_lparts {}
    foreach i32_ln [lsort [array names i32_lmap]] {
        set i32_lv $i32_lmap($i32_ln)
        if {$i32_lv > $i32_dom_len} {
            set i32_dom_len $i32_lv
            set i32_dom $i32_ln
        }
        lappend i32_lparts [format "\"%s\":%.4f" $i32_ln $i32_lv]
    }
    set i32_ljson "\{[join $i32_lparts ","]\}"
    set i32_esc_name [i32_json_escape $i32_nname]
    set i32_esc_json [string map {\" \"\"} $i32_ljson]
    puts $i32_csv "\"$i32_esc_name\",$i32_stype,$i32_is_clk,$i32_sink_count,[format %.4f $i32_hpwl],[format %.4f $i32_rlen],$i32_dom,$i32_vias,\"$i32_esc_json\""
}
close $i32_csv

# 5. Functional flop/output endpoints (matches functional_setup_frontier.tcl)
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

puts "%OL_CREATE_REPORT issue32_wire_rc_info.txt"
catch { report_wire_rc } i32_wrc_err
puts $i32_wrc_err
puts "--- REPORT_WIRE_LENGTH ---"
catch { report_wire_length -detailed_route } i32_rwl_err
puts $i32_rwl_err
if {[info exists i32_wire_err]} {
    puts "I32_PATH_ITR_ERR: $i32_wire_err"
}
if {[info exists i32_box_err]} {
    puts "I32_BOX_ERR: $i32_box_err"
}
puts "%OL_END_REPORT"
