# Arguments: repository or staged source root, run directory, Verilog sources.
set root [lindex $argv 0]
cd [lindex $argv 1]
create_project -force pynq project -part xc7z020clg400-1
add_files -norecurse [lrange $argv 2 end]
add_files -fileset constrs_1 -norecurse [file join $root fpga pynq-z2 tripwire_pynq_z2.xdc]
set_property include_dirs [list [file join $root src]] [current_fileset]
set_property verilog_define {TRW_SLOTS_FLOPS TRW_PIN_CFG_FLOPS} [current_fileset]

# PYNQ Linux has already initialized the PS DDR and MIO. This design uses only GP0 and FCLK0.
# The board's gigabit Ethernet is declared so Vivado picks the same 1000 MHz IO PLL as the board.
create_bd_design system
set ps [create_bd_cell -type ip -vlnv xilinx.com:ip:processing_system7 ps7]
set_property -dict [list CONFIG.PCW_CRYSTAL_PERIPHERAL_FREQMHZ 50 \
    CONFIG.PCW_USE_M_AXI_GP0 1 CONFIG.PCW_EN_CLK0_PORT 1 \
    CONFIG.PCW_PRESET_BANK1_VOLTAGE {LVCMOS 1.8V} CONFIG.PCW_ENET0_PERIPHERAL_ENABLE 1 CONFIG.PCW_ENET0_ENET0_IO {MIO 16 .. 27} \
    CONFIG.PCW_FPGA0_PERIPHERAL_FREQMHZ 50] $ps
apply_bd_automation -rule xilinx.com:bd_rule:processing_system7 \
    -config {make_external "FIXED_IO, DDR" apply_board_preset "0"} $ps
# PYNQ programs FCLK0 from these divisors with a 1000 MHz IO PLL.
set divisor [expr {[get_property CONFIG.PCW_FCLK0_PERIPHERAL_DIVISOR0 $ps] *
    [get_property CONFIG.PCW_FCLK0_PERIPHERAL_DIVISOR1 $ps]}]
set io_pll [get_property CONFIG.PCW_IO_IO_PLL_FREQMHZ $ps]
if {$divisor != 20 || $io_pll != 1000} { error "Expected FCLK0 = 1000 MHz / 20, got $io_pll / $divisor" }

# Host SPI: mode 0 by software, SCK = 50 MHz / 16 = 3.125 MHz (core limit is clk/8).
set spi [create_bd_cell -type ip -vlnv xilinx.com:ip:axi_quad_spi host_spi]
set_property -dict [list CONFIG.C_USE_STARTUP 0 CONFIG.C_SPI_MODE 0 CONFIG.C_NUM_SS_BITS 1 \
    CONFIG.C_SCK_RATIO 16 CONFIG.C_FIFO_DEPTH 256] $spi
# Channel 1 bit 0 releases the core reset and starts low. Channel 2 reads {core running, IRQ}.
set gpio [create_bd_cell -type ip -vlnv xilinx.com:ip:axi_gpio control]
set_property -dict [list CONFIG.C_GPIO_WIDTH 1 CONFIG.C_ALL_OUTPUTS 1 CONFIG.C_DOUT_DEFAULT 0x00000000 \
    CONFIG.C_IS_DUAL 1 CONFIG.C_GPIO2_WIDTH 2 CONFIG.C_ALL_INPUTS_2 1] $gpio
foreach slave {host_spi/AXI_LITE control/S_AXI} {
    apply_bd_automation -rule xilinx.com:bd_rule:axi4 \
        -config {Master "/ps7/M_AXI_GP0" Clk "/ps7/FCLK_CLK0 (50 MHz)"} [get_bd_intf_pins $slave]
}
connect_bd_net [get_bd_pins ps7/FCLK_CLK0] [get_bd_pins host_spi/ext_spi_clk]
foreach segment [get_bd_addr_segs ps7/Data/*] {
    if {[string match *host_spi* $segment]} { set_property offset 0x41E00000 $segment }
    if {[string match *control* $segment]} { set_property offset 0x41200000 $segment }
}

create_bd_port -dir O -type clk clk50
create_bd_port -dir O host_rst_n
create_bd_port -dir O spi_cs_n
create_bd_port -dir O spi_sck
create_bd_port -dir O spi_mosi
create_bd_port -dir I spi_miso
create_bd_port -dir I -from 1 -to 0 status
connect_bd_net [get_bd_pins ps7/FCLK_CLK0] [get_bd_ports clk50]
connect_bd_net [get_bd_pins control/gpio_io_o] [get_bd_ports host_rst_n]
connect_bd_net [get_bd_ports status] [get_bd_pins control/gpio2_io_i]
connect_bd_net [get_bd_pins host_spi/ss_o] [get_bd_ports spi_cs_n]
connect_bd_net [get_bd_pins host_spi/sck_o] [get_bd_ports spi_sck]
connect_bd_net [get_bd_pins host_spi/io0_o] [get_bd_ports spi_mosi]
connect_bd_net [get_bd_ports spi_miso] [get_bd_pins host_spi/io1_i]
set zero [create_bd_cell -type ip -vlnv xilinx.com:ip:xlconstant zero]
set_property CONFIG.CONST_VAL 0 $zero
connect_bd_net [get_bd_pins zero/dout] [get_bd_pins host_spi/io0_i] [get_bd_pins host_spi/sck_i]
set one [create_bd_cell -type ip -vlnv xilinx.com:ip:xlconstant one]
connect_bd_net [get_bd_pins one/dout] [get_bd_pins host_spi/ss_i]
validate_bd_design
save_bd_design
set bd [get_files system.bd]
set_property synth_checkpoint_mode None $bd
generate_target all $bd
set handoff [glob project/pynq.gen/sources_1/bd/system/hw_handoff/system.hwh]
file copy -force $handoff tripwire_pynq_z2.hwh

set_property top tripwire_pynq_z2 [current_fileset]
update_compile_order -fileset sources_1
synth_design -top tripwire_pynq_z2 -part xc7z020clg400-1
opt_design
place_design
route_design

report_route_status -file route_status.rpt
report_utilization -file utilization.rpt
report_timing_summary -delay_type min_max -report_unconstrained -file timing.rpt
report_drc -file drc.rpt
report_methodology -file methodology.rpt
report_io -file io.rpt
write_checkpoint -force tripwire_pynq_z2_routed.dcp

set core_clock [get_clocks -of_objects [get_pins u_core/core_rst_n_reg/C]]
if {[llength $core_clock] != 1 || abs([get_property PERIOD $core_clock] - 20.0) > 0.001} {
    error "Expected a single 20 ns core clock"
}
foreach {check delay_type} {setup max hold min} {
    set path [get_timing_paths -from $core_clock -to $core_clock -delay_type $delay_type \
        -sort_by slack -max_paths 1 -no_report_unconstrained]
    if {[llength $path] != 1} { error "No constrained 50 MHz $check timing path found" }
    set slack [get_property SLACK $path]
    puts "50 MHz internal $check slack: $slack ns"
    if {![string is double -strict $slack] || $slack < 0.0} { error "50 MHz internal $check timing failed" }
}
write_bitstream -force tripwire_pynq_z2.bit
