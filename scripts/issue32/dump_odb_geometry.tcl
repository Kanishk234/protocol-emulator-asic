# Issue #32 read-only OpenROAD/OpenDB geometry & tech-LEF RC extractor.
# Executed directly inside the pinned LibreLane Docker image via `openroad -exit -no_init`
# because LibreLane's STAPostPNR runs standalone `sta` (without `ord::get_db`).

proc i32_req_env {name} {
    if {![info exists ::env($name)] || $::env($name) eq ""} {
        error "Missing required env var $name"
    }
    return $::env($name)
}

set i32_odb [i32_req_env I32_ODB]
set i32_out [i32_req_env I32_OUT_DIR]
file mkdir $i32_out

read_db $i32_odb

set i32_db [ord::get_db]
set i32_tech [$i32_db getTech]
set i32_block [[$i32_db getChip] getBlock]
set i32_dbu [expr {double([$i32_tech getDbUnitsPerMicron])}]

# 1. Tech-LEF routing layer RC parameters (directly tests IHP-Open-PDK #1282)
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
    # Tech-LEF units: resistance Ohm/sq, area cap pF/um^2, edge cap pF/um -> Ohm/um and fF/um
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

# 2. Per-net routed wirelength, HPWL, dominant layer, via count CSV from exact ODB
set i32_csv [open [file join $i32_out issue32_odb_wirelengths.csv] w]
puts $i32_csv "net_name,sig_type,is_clock,fanout,hpwl_um,routed_len_um,dom_layer,via_count,layers_json"

proc i32_json_escape {s} {
    set s [string map {\\ \\\\ \" \\\" \n \\n \r \\r \t \\t} $s]
    return $s
}

set i32_path_itr_ok 0
set i32_box_fb_used 0
set i32_len_fb_used 0
set i32_path_itr_err ""
set i32_box_fb_err ""

foreach i32_net [$i32_block getNets] {
    set i32_stype [$i32_net getSigType]
    if {$i32_stype eq "POWER" || $i32_stype eq "GROUND" || $i32_stype eq "TIEOFF"} {
        continue
    }
    set i32_nname [$i32_net getName]
    set i32_is_clk 0
    if {$i32_stype eq "CLOCK"} {
        set i32_is_clk 1
    }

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
            incr i32_path_itr_ok
        } i32_err1]} {
            set i32_path_itr_err $i32_err1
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
                incr i32_box_fb_used
            } i32_err2]} {
                set i32_box_fb_err $i32_err2
                if {[catch { set i32_total_dbu [expr {double([$i32_wire getLength])}] }]} {
                    # Fallback failed too
                } else {
                    incr i32_len_fb_used
                }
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

# 3. Diagnostic summary + OpenROAD native report_wire_length cross-check
set i32_dfp [open [file join $i32_out issue32_wire_rc_info.txt] w]
puts $i32_dfp "PATH_ITR_OK $i32_path_itr_ok"
puts $i32_dfp "BOX_FB_USED $i32_box_fb_used"
puts $i32_dfp "LEN_FB_USED $i32_len_fb_used"
if {$i32_path_itr_err ne ""} { puts $i32_dfp "PATH_ITR_ERR $i32_path_itr_err" }
if {$i32_box_fb_err ne ""} { puts $i32_dfp "BOX_FB_ERR $i32_box_fb_err" }
puts $i32_dfp "--- REPORT_WIRE_LENGTH ---"
if {[catch { report_wire_length -detailed_route } i32_rwl_out]} {
    puts $i32_dfp "RWL_ERR $i32_rwl_out"
} else {
    puts $i32_dfp $i32_rwl_out
}
close $i32_dfp

puts "I32_ODB_DUMP_DONE ok=$i32_path_itr_ok box_fb=$i32_box_fb_used len_fb=$i32_len_fb_used"
