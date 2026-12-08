# Read-only geometry probe; no placement, connectivity or timing edits.
set trw_block [ord::get_db_block]
set trw_macro [$trw_block findInst u_chip.u_sram.sram]
if {$trw_macro eq "NULL"} {error "Missing exact SRAM macro"}
set trw_dbu [$trw_block getDbUnitsPerMicron]
puts "%OL_CREATE_REPORT sram_output_geometry.rpt"
for {set trw_bit 0} {$trw_bit < 16} {incr trw_bit} {
    set trw_driver [$trw_macro findITerm [format {A_DOUT[%d]} $trw_bit]]
    if {$trw_driver eq "NULL"} {error "Missing SRAM output"}
    lassign [$trw_driver getAvgXY] trw_valid trw_x trw_y
    if {!$trw_valid} {error "Missing SRAM output geometry"}
    set trw_net [$trw_driver getNet]
    set trw_loads 0
    set trw_drivers 0
    set trw_max_distance 0.0
    foreach trw_term [$trw_net getITerms] {
        if {[$trw_term getIoType] eq "OUTPUT"} {incr trw_drivers; continue}
        if {[$trw_term getIoType] ne "INPUT"} {error "Unexpected SRAM net terminal"}
        incr trw_loads
        lassign [$trw_term getAvgXY] trw_ok trw_sx trw_sy
        if {!$trw_ok} {error "Missing SRAM sink geometry"}
        set trw_distance [expr {(abs($trw_sx-$trw_x)+abs($trw_sy-$trw_y))/double($trw_dbu)}]
        set trw_max_distance [expr {max($trw_max_distance,$trw_distance)}]
    }
    puts [format "OUTPUT %d DRIVERS %d LOADS %d MAX_MANHATTAN_UM %.6f" \
        $trw_bit $trw_drivers $trw_loads $trw_max_distance]
}
puts "%OL_END_REPORT"
