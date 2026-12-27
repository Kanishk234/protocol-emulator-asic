# Arguments: repository or staged source root, run directory, Verilog sources.
set root [lindex $argv 0]
cd [lindex $argv 1]
create_project -force pynq project -part xc7z020clg400-1
add_files -norecurse [lrange $argv 2 end]
add_files -norecurse [file join $root fpga pynq-z2 text_font.mem]
add_files -fileset constrs_1 -norecurse [file join $root fpga pynq-z2 tripwire_pynq_z2.xdc]
set_property include_dirs [list [file join $root src]] [current_fileset]
set_property verilog_define {TRW_SLOTS_FLOPS TRW_PIN_CFG_FLOPS} [current_fileset]

# PYNQ Linux has already initialized the PS DDR and MIO. This design uses GP0, HP0, FCLK0 and FCLK1.
# The board's gigabit Ethernet is declared so Vivado picks the same 1000 MHz IO PLL as the board.
create_bd_design system
set ps [create_bd_cell -type ip -vlnv xilinx.com:ip:processing_system7 ps7]
set_property -dict [list CONFIG.PCW_CRYSTAL_PERIPHERAL_FREQMHZ 50 \
    CONFIG.PCW_USE_M_AXI_GP0 1 CONFIG.PCW_USE_S_AXI_HP0 1 CONFIG.PCW_EN_CLK0_PORT 1 \
    CONFIG.PCW_PRESET_BANK1_VOLTAGE {LVCMOS 1.8V} CONFIG.PCW_ENET0_PERIPHERAL_ENABLE 1 CONFIG.PCW_ENET0_ENET0_IO {MIO 16 .. 27} \
    CONFIG.PCW_FPGA0_PERIPHERAL_FREQMHZ 50 \
    CONFIG.PCW_EN_CLK1_PORT 1 CONFIG.PCW_FPGA1_PERIPHERAL_FREQMHZ 47.619] $ps
apply_bd_automation -rule xilinx.com:bd_rule:processing_system7 \
    -config {make_external "FIXED_IO, DDR" apply_board_preset "0"} $ps
# PYNQ programs the clocks from these divisors with a 1000 MHz IO PLL.
set io_pll [get_property CONFIG.PCW_IO_IO_PLL_FREQMHZ $ps]
foreach {index expected} {0 20 1 21} {
    set divisor [expr {[get_property CONFIG.PCW_FCLK${index}_PERIPHERAL_DIVISOR0 $ps] *
        [get_property CONFIG.PCW_FCLK${index}_PERIPHERAL_DIVISOR1 $ps]}]
    if {$divisor != $expected || $io_pll != 1000} {
        error "Expected FCLK$index = 1000 MHz / $expected, got $io_pll / $divisor"
    }
}

# Host SPI: mode 0 by software, SCK = 50 MHz / 16 = 3.125 MHz (core limit is clk/8).
set spi [create_bd_cell -type ip -vlnv xilinx.com:ip:axi_quad_spi host_spi]
set_property -dict [list CONFIG.C_USE_STARTUP 0 CONFIG.C_SPI_MODE 0 CONFIG.C_NUM_SS_BITS 1 \
    CONFIG.C_SCK_RATIO 16 CONFIG.C_FIFO_DEPTH 256] $spi
# Channel 1 is the control byte in tripwire_pynq_core.v and starts at 0, which holds the core in reset.
# Channel 2 reads {core running, IRQ}.
set gpio [create_bd_cell -type ip -vlnv xilinx.com:ip:axi_gpio control]
set_property -dict [list CONFIG.C_GPIO_WIDTH 8 CONFIG.C_ALL_OUTPUTS 1 CONFIG.C_DOUT_DEFAULT 0x00000000 \
    CONFIG.C_IS_DUAL 1 CONFIG.C_GPIO2_WIDTH 2 CONFIG.C_ALL_INPUTS_2 1] $gpio
create_bd_cell -type module -reference host_stream stream

# The test player reads recordings from DDR, because one can hold several megabytes.
create_bd_cell -type module -reference replay player
set dma [create_bd_cell -type ip -vlnv xilinx.com:ip:axi_dma player_dma]
set_property -dict [list CONFIG.c_include_sg 0 CONFIG.c_include_s2mm 0 CONFIG.c_sg_length_width 26 \
    CONFIG.c_m_axi_mm2s_data_width 64 CONFIG.c_m_axis_mm2s_tdata_width 64 CONFIG.c_mm2s_burst_size 16] $dma
set ddr_bus [create_bd_cell -type ip -vlnv xilinx.com:ip:smartconnect ddr_bus]
set_property -dict [list CONFIG.NUM_SI 1 CONFIG.NUM_MI 1] $ddr_bus

# Test partners, on the 47.6 MHz clock so they are not in step with the core.
# The SPI controller runs at 47.6 MHz / 256 = 186 kHz, which leaves the host time to service every byte.
set uart [create_bd_cell -type ip -vlnv xilinx.com:ip:axi_uartlite peer_uart]
set_property -dict [list CONFIG.C_BAUDRATE 115200] $uart
set pspi [create_bd_cell -type ip -vlnv xilinx.com:ip:axi_quad_spi peer_spi]
set_property -dict [list CONFIG.C_USE_STARTUP 0 CONFIG.C_SPI_MODE 0 CONFIG.C_NUM_SS_BITS 1 \
    CONFIG.C_SCK_RATIO 16 CONFIG.Multiples16 16 CONFIG.C_FIFO_DEPTH 256] $pspi
set iic [create_bd_cell -type ip -vlnv xilinx.com:ip:axi_iic peer_iic]
set_property -dict [list CONFIG.IIC_FREQ_KHZ 100] $iic

set bus [create_bd_cell -type ip -vlnv xilinx.com:ip:smartconnect axi_bus]
set_property -dict [list CONFIG.NUM_SI 1 CONFIG.NUM_MI 8 CONFIG.NUM_CLKS 2] $bus
foreach {clock reset} {FCLK_CLK0 reset_core FCLK_CLK1 reset_peer} {
    create_bd_cell -type ip -vlnv xilinx.com:ip:proc_sys_reset $reset
    connect_bd_net [get_bd_pins ps7/$clock] [get_bd_pins $reset/slowest_sync_clk]
    connect_bd_net [get_bd_pins ps7/FCLK_RESET0_N] [get_bd_pins $reset/ext_reset_in]
}
connect_bd_net [get_bd_pins ps7/FCLK_CLK0] [get_bd_pins ps7/M_AXI_GP0_ACLK] [get_bd_pins axi_bus/aclk] \
    [get_bd_pins host_spi/s_axi_aclk] [get_bd_pins host_spi/ext_spi_clk] [get_bd_pins control/s_axi_aclk] \
    [get_bd_pins stream/s_axi_aclk] [get_bd_pins player/s_axi_aclk] [get_bd_pins ps7/S_AXI_HP0_ACLK] \
    [get_bd_pins ddr_bus/aclk] [get_bd_pins player_dma/s_axi_lite_aclk] [get_bd_pins player_dma/m_axi_mm2s_aclk]
connect_bd_net [get_bd_pins ps7/FCLK_CLK1] [get_bd_pins axi_bus/aclk1] [get_bd_pins peer_uart/s_axi_aclk] \
    [get_bd_pins peer_spi/s_axi_aclk] [get_bd_pins peer_spi/ext_spi_clk] [get_bd_pins peer_iic/s_axi_aclk]
connect_bd_net [get_bd_pins reset_core/peripheral_aresetn] [get_bd_pins host_spi/s_axi_aresetn] \
    [get_bd_pins control/s_axi_aresetn] [get_bd_pins stream/s_axi_aresetn] \
    [get_bd_pins player/s_axi_aresetn] [get_bd_pins player_dma/axi_resetn]
connect_bd_net [get_bd_pins reset_core/interconnect_aresetn] [get_bd_pins axi_bus/aresetn] \
    [get_bd_pins ddr_bus/aresetn]
connect_bd_net [get_bd_pins reset_peer/peripheral_aresetn] [get_bd_pins peer_uart/s_axi_aresetn] \
    [get_bd_pins peer_spi/s_axi_aresetn] [get_bd_pins peer_iic/s_axi_aresetn]
connect_bd_intf_net [get_bd_intf_pins ps7/M_AXI_GP0] [get_bd_intf_pins axi_bus/S00_AXI]
connect_bd_intf_net [get_bd_intf_pins player_dma/M_AXI_MM2S] [get_bd_intf_pins ddr_bus/S00_AXI]
connect_bd_intf_net [get_bd_intf_pins ddr_bus/M00_AXI] [get_bd_intf_pins ps7/S_AXI_HP0]
connect_bd_intf_net [get_bd_intf_pins player_dma/M_AXIS_MM2S] [get_bd_intf_pins player/s_axis]
assign_bd_address -offset 0x00000000 -range 512M -target_address_space [get_bd_addr_spaces player_dma/Data_MM2S] \
    [get_bd_addr_segs ps7/S_AXI_HP0/HP0_DDR_LOWOCM]
set index 0
foreach {slave offset} {host_spi/AXI_LITE 0x41E00000 control/S_AXI 0x41200000 stream/s_axi 0x43C00000
                        peer_uart/S_AXI 0x42C00000 peer_spi/AXI_LITE 0x41E10000 peer_iic/S_AXI 0x41600000
                        player/s_axi 0x43C10000 player_dma/S_AXI_LITE 0x40400000} {
    set pin [get_bd_intf_pins $slave]
    connect_bd_intf_net [get_bd_intf_pins axi_bus/M0${index}_AXI] $pin
    assign_bd_address -offset $offset -range 64K -target_address_space [get_bd_addr_spaces ps7/Data] \
        [get_bd_addr_segs -of_objects $pin]
    incr index
}

foreach {port pin} {clk50 ps7/FCLK_CLK0 clk_peer ps7/FCLK_CLK1} {
    create_bd_port -dir O -type clk $port
    connect_bd_net [get_bd_pins $pin] [get_bd_ports $port]
}
create_bd_port -dir O -from 7 -to 0 control_out
connect_bd_net [get_bd_pins control/gpio_io_o] [get_bd_ports control_out]
create_bd_port -dir I -from 1 -to 0 status
connect_bd_net [get_bd_ports status] [get_bd_pins control/gpio2_io_i]
foreach {port pin} {spi_cs_n host_spi/ss_o spi_sck host_spi/sck_o spi_mosi host_spi/io0_o
                    stream_active stream/active stream_cs_n stream/cs_n stream_sck stream/sck stream_mosi stream/mosi
                    uart_txd peer_uart/tx peer_cs_n peer_spi/ss_o peer_sck peer_spi/sck_o peer_mosi peer_spi/io0_o
                    iic_sda_o peer_iic/sda_o iic_sda_t peer_iic/sda_t iic_scl_o peer_iic/scl_o iic_scl_t peer_iic/scl_t} {
    create_bd_port -dir O $port
    connect_bd_net [get_bd_pins $pin] [get_bd_ports $port]
}
foreach {port pin width} {replay_active active 1 replay_rst_n rst_n 1 replay_ui ui_in 8 replay_uio uio_in 8} {
    if {$width == 1} { create_bd_port -dir O $port } else { create_bd_port -dir O -from 7 -to 0 $port }
    connect_bd_net [get_bd_pins player/$pin] [get_bd_ports $port]
}
create_bd_port -dir I -from 23 -to 0 chip_pins
connect_bd_net [get_bd_ports chip_pins] [get_bd_pins player/pins]
create_bd_port -dir I spi_miso
connect_bd_net [get_bd_ports spi_miso] [get_bd_pins host_spi/io1_i] [get_bd_pins stream/miso]
foreach {port pin} {irq stream/irq uart_rxd peer_uart/rx peer_miso peer_spi/io1_i
                    iic_sda peer_iic/sda_i iic_scl peer_iic/scl_i} {
    create_bd_port -dir I $port
    connect_bd_net [get_bd_ports $port] [get_bd_pins $pin]
}
set zero [create_bd_cell -type ip -vlnv xilinx.com:ip:xlconstant zero]
set_property CONFIG.CONST_VAL 0 $zero
set one [create_bd_cell -type ip -vlnv xilinx.com:ip:xlconstant one]
foreach block {host_spi peer_spi} {
    connect_bd_net [get_bd_pins zero/dout] [get_bd_pins $block/io0_i] [get_bd_pins $block/sck_i]
    connect_bd_net [get_bd_pins one/dout] [get_bd_pins $block/ss_i]
}
validate_bd_design
save_bd_design
set bd [get_files system.bd]
set_property synth_checkpoint_mode None $bd
generate_target all $bd
set handoff [glob project/pynq.gen/sources_1/bd/system/hw_handoff/system.hwh]
file copy -force $handoff tripwire_pynq_z2.hwh
foreach {block ratio} {host_spi 16 peer_spi 256} {
    set stream [open [glob project/pynq.gen/sources_1/bd/system/ip/system_${block}_*/synth/system_${block}_*.vhd]]
    set text [read $stream]
    close $stream
    if {![regexp "C_SCK_RATIO => $ratio," $text]} { error "Expected SCK ratio $ratio for $block" }
}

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
report_cdc -file cdc.rpt
report_methodology -file methodology.rpt
report_io -file io.rpt
write_checkpoint -force tripwire_pynq_z2_routed.dcp

foreach {name pin period} {core u_core/core_rst_n_reg/C 20.0 partner u_core/u_memory/scl_q_reg/C 21.0} {
    set clock [get_clocks -of_objects [get_pins $pin]]
    if {[llength $clock] != 1 || abs([get_property PERIOD $clock] - $period) > 0.01} {
        error "Expected a single $period ns $name clock"
    }
    foreach {check delay_type} {setup max hold min} {
        set path [get_timing_paths -from $clock -to $clock -delay_type $delay_type \
            -sort_by slack -max_paths 1 -no_report_unconstrained]
        if {[llength $path] != 1} { error "No constrained $name $check timing path found" }
        set slack [get_property SLACK $path]
        puts "$name clock $check slack: $slack ns"
        if {![string is double -strict $slack] || $slack < 0.0} { error "$name clock $check timing failed" }
    }
}
# Every path, including the clock crossings.
foreach delay_type {max min} {
    if {[llength [get_timing_paths -delay_type $delay_type -slack_lesser_than 0 -max_paths 1]]} {
        error "A constrained path fails $delay_type timing"
    }
}
write_bitstream -force tripwire_pynq_z2.bit
