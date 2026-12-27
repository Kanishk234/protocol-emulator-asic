# PYNQ-Z2 package pins from the TUL PYNQ-Z2 Reference Manual v1.1, tables 9, 11, 13, 14, 16 and 17.
# The PS supplies the 50 MHz clock, so there is no board clock pin here.
set_property IOSTANDARD LVCMOS33 [get_ports {btn0 pmoda[*] pmodb[*] ar[*] led[*] ddc[*] hdmi_hpd cec usb[*]}]
set_property PACKAGE_PIN D19 [get_ports btn0]

# Pmod B, the protocol header. Comments give the connector pin and the TRIPWIRE signal.
set_property PACKAGE_PIN W14 [get_ports {pmodb[0]}] ;# pin 1  ui0
set_property PACKAGE_PIN Y14 [get_ports {pmodb[1]}] ;# pin 2  uo1
set_property PACKAGE_PIN T11 [get_ports {pmodb[2]}] ;# pin 3  ui1
set_property PACKAGE_PIN T10 [get_ports {pmodb[3]}] ;# pin 4  uo0
set_property PACKAGE_PIN V16 [get_ports {pmodb[4]}] ;# pin 7  uio0
set_property PACKAGE_PIN W16 [get_ports {pmodb[5]}] ;# pin 8  ui2
set_property PACKAGE_PIN V12 [get_ports {pmodb[6]}] ;# pin 9  uio1
set_property PACKAGE_PIN W13 [get_ports {pmodb[7]}] ;# pin 10 uo2
# Idle levels for unconnected pins. I2C still needs external pull-ups.
set_property PULLUP TRUE [get_ports {pmodb[0] pmodb[3] pmodb[4] pmodb[5] pmodb[6] pmodb[7]}]
set_property PULLDOWN TRUE [get_ports {pmodb[1] pmodb[2]}]

# Pmod A, analyzer outputs only. These pins are shared with the Raspberry Pi header.
set_property PACKAGE_PIN Y18 [get_ports {pmoda[0]}] ;# pin 1  host CS_n
set_property PACKAGE_PIN Y19 [get_ports {pmoda[1]}] ;# pin 2  host SCK
set_property PACKAGE_PIN Y16 [get_ports {pmoda[2]}] ;# pin 3  host MOSI
set_property PACKAGE_PIN Y17 [get_ports {pmoda[3]}] ;# pin 4  host MISO
set_property PACKAGE_PIN U18 [get_ports {pmoda[4]}] ;# pin 7  IRQ
set_property PACKAGE_PIN U19 [get_ports {pmoda[5]}] ;# pin 8  core reset_n
set_property PACKAGE_PIN W18 [get_ports {pmoda[6]}] ;# pin 9  uio1
set_property PACKAGE_PIN W19 [get_ports {pmoda[7]}] ;# pin 10 uio0

# Arduino header AR0-AR11, the test partners. These have 200 ohm series resistors on the board.
set_property PACKAGE_PIN T14 [get_ports {ar[0]}] ;# partner UART in
set_property PACKAGE_PIN U12 [get_ports {ar[1]}] ;# partner UART out
set_property PACKAGE_PIN U13 [get_ports {ar[2]}] ;# partner SPI SCK
set_property PACKAGE_PIN V13 [get_ports {ar[3]}] ;# partner SPI MOSI
set_property PACKAGE_PIN V15 [get_ports {ar[4]}] ;# partner SPI CS_n
set_property PACKAGE_PIN T15 [get_ports {ar[5]}] ;# partner SPI MISO
set_property PACKAGE_PIN R16 [get_ports {ar[6]}] ;# SPI device SCK
set_property PACKAGE_PIN U17 [get_ports {ar[7]}] ;# SPI device MOSI
set_property PACKAGE_PIN V17 [get_ports {ar[8]}] ;# SPI device CS_n
set_property PACKAGE_PIN V18 [get_ports {ar[9]}] ;# SPI device MISO
set_property PACKAGE_PIN T16 [get_ports {ar[10]}] ;# SDA
set_property PACKAGE_PIN R17 [get_ports {ar[11]}] ;# SCL
set_property PULLUP TRUE [get_ports {ar[0] ar[1] ar[3] ar[4] ar[5] ar[7] ar[8] ar[9] ar[10] ar[11]}]
set_property PULLDOWN TRUE [get_ports {ar[2] ar[6]}]

# HDMI input: only the wires that a PC uses to identify a monitor. Pins from the PYNQ base overlay's base.xdc.
set_property PACKAGE_PIN U15 [get_ports {ddc[0]}] ;# SDA  uio0
set_property PACKAGE_PIN U14 [get_ports {ddc[1]}] ;# SCL  uio1
set_property PACKAGE_PIN T19 [get_ports hdmi_hpd]

# HDMI output: CEC, the wire that controls a TV, which the board pulls up with 27 kohm (TUL schematic R12, sheets 6 and 11),
# and the picture of text_screen.v.
set_property PACKAGE_PIN G15 [get_ports cec] ;# uio0
set_property IOSTANDARD TMDS_33 [get_ports {tmds_clk_p tmds_clk_n tmds_p[*] tmds_n[*]}]
set_property PACKAGE_PIN L16 [get_ports tmds_clk_p]
set_property PACKAGE_PIN K17 [get_ports {tmds_p[0]}] ;# blue
set_property PACKAGE_PIN K19 [get_ports {tmds_p[1]}] ;# green
set_property PACKAGE_PIN J18 [get_ports {tmds_p[2]}] ;# red

# USB low speed on AR12 and AR13. No internal pull-ups: D+ must stay low, and D- needs 1.5 kohm to 3.3 V outside.
set_property PACKAGE_PIN P18 [get_ports {usb[0]}] ;# AR12  D-  uio0
set_property PACKAGE_PIN N17 [get_ports {usb[1]}] ;# AR13  D+  uio1

set_property PACKAGE_PIN R14 [get_ports {led[0]}] ;# heartbeat
set_property PACKAGE_PIN P14 [get_ports {led[1]}] ;# core out of reset
set_property PACKAGE_PIN N16 [get_ports {led[2]}] ;# IRQ
set_property PACKAGE_PIN M14 [get_ports {led[3]}] ;# host SPI active

# ADAU1761 audio chip, on the pins of the PYNQ base design. The clock and address pins are outputs only.
# The three sound wires stay undriven until software asks for them.
set_property IOSTANDARD LVCMOS33 [get_ports {codec_sda codec_scl codec_mclk codec_addr[*] codec_dac[*] codec_adc}]
set_property PACKAGE_PIN T9 [get_ports codec_sda]
set_property PACKAGE_PIN U9 [get_ports codec_scl]
set_property PACKAGE_PIN U5 [get_ports codec_mclk]
set_property PACKAGE_PIN M17 [get_ports {codec_addr[0]}]
set_property PACKAGE_PIN M18 [get_ports {codec_addr[1]}]
set_property PULLUP TRUE [get_ports {codec_sda codec_scl}]
set_property PACKAGE_PIN R18 [get_ports {codec_dac[0]}] ;# bit clock         uo0
set_property PACKAGE_PIN G18 [get_ports {codec_dac[1]}] ;# data to the DACs  uo1
set_property PACKAGE_PIN T17 [get_ports {codec_dac[2]}] ;# left/right clock  uo2
set_property PACKAGE_PIN F17 [get_ports codec_adc]      ;# data from the ADCs ui0
set_property PULLDOWN TRUE [get_ports {codec_dac[*] codec_adc}]

# Header signals are asynchronous to both clocks: inputs enter through 2-FF synchronizers,
# and outputs have no board-level clock relationship.
set_false_path -from [get_ports {btn0 pmodb[*] ar[*] ddc[*] cec usb[*] codec_sda codec_scl codec_adc codec_dac[*]}]
set_false_path -to [get_ports {pmoda[*] pmodb[*] ar[*] led[*] ddc[*] hdmi_hpd cec usb[*]}]
set_false_path -to [get_ports {codec_sda codec_scl codec_mclk codec_addr[*] codec_dac[*]}]

# The core and the partners use unrelated clocks. Every crossing ends at the first flop of a synchronizer,
# except the control byte, which software changes only while the core is in reset.
set sync_flops [get_cells -hierarchical -filter {NAME =~ *u_chip/u_sync/s1_reg* || NAME =~ u_core/*/meta_reg*}]
set_max_delay -datapath_only 10.0 -to $sync_flops -from [get_clocks {clk_fpga_0 clk_fpga_1}]
set_false_path -from [get_cells -hierarchical -filter {NAME =~ u_system/*control/*gpio_Data_Out_reg*}] -to [get_clocks clk_fpga_1]
set_property ASYNC_REG TRUE [get_cells -hierarchical -filter {NAME =~ *u_chip/u_sync/*_reg*}]

# The picture has clocks of its own. Between them and the core there is only a block RAM with two clocks and a reset.
set_clock_groups -asynchronous -group [get_clocks -of_objects [get_pins {u_screen/u_mmcm/CLKOUT0 u_screen/u_mmcm/CLKOUT1}]]
