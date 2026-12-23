# PYNQ-Z2 package pins from the TUL PYNQ-Z2 Reference Manual v1.1, tables 9, 11, 13 and 14.
# The PS supplies the 50 MHz clock, so there is no board clock pin here.
set_property IOSTANDARD LVCMOS33 [get_ports {btn0 pmoda[*] pmodb[*] led[*]}]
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
set_property PACKAGE_PIN W18 [get_ports {pmoda[6]}] ;# pin 9  uo4
set_property PACKAGE_PIN W19 [get_ports {pmoda[7]}] ;# pin 10 uo7

set_property PACKAGE_PIN R14 [get_ports {led[0]}] ;# heartbeat
set_property PACKAGE_PIN P14 [get_ports {led[1]}] ;# core out of reset
set_property PACKAGE_PIN N16 [get_ports {led[2]}] ;# IRQ
set_property PACKAGE_PIN M14 [get_ports {led[3]}] ;# host SPI active

# Header signals are asynchronous to the core: inputs enter through its 2-FF synchronizers,
# and outputs have no board-level clock relationship.
set_false_path -from [get_ports {btn0 pmodb[*]}]
set_false_path -to [get_ports {pmoda[*] pmodb[*] led[*]}]
set_property ASYNC_REG TRUE [get_cells -hierarchical -filter {NAME =~ *u_chip/u_sync/*_reg*}]
