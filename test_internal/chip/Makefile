# Chip-level tests (test_internal/chip): trw_chip through its pins, with the SRAM macro's behavioural model.
# Run inside the project venv (source .venv/bin/activate): make
# Uses the committed, licensed SRAM behavioral models.
SIM ?= icarus
TOPLEVEL_LANG ?= verilog
TB_DIR ?= $(CURDIR)
EXTRA_VERILOG_SOURCES ?=
SRC_DIR ?= $(CURDIR)/../../src
MACRO_DIR ?= $(abspath $(CURDIR)/../../macro/RM_IHPSG13_1P_512x16_c2_bm_bist)

CHIP_SOURCES = trw_chip.v trw_sync.v trw_fabric.v trw_chan_port.v trw_chan_prod.v trw_host.v trw_spi.v \
               trw_lane.v trw_alu.v trw_slots.v trw_sram.v trw_pin_cfg.v trw_pin_io.v trw_pin_tx.v \
               trw_pin_rx.v trw_pin_bs.v trw_pin_unit.v trw_pins.v
MACRO_MODELS = $(MACRO_DIR)/RM_IHPSG13_1P_core_behavioral_bm_bist.v $(MACRO_DIR)/RM_IHPSG13_1P_512x16_c2_bm_bist.v
ifneq ($(GATES),yes)
# RTL
SIM_BUILD = sim_build/rtl
VERILOG_SOURCES = $(addprefix $(SRC_DIR)/,$(CHIP_SOURCES)) $(addprefix $(SRC_DIR)/,trw_autonomous_session.sv autonomous_prefetch.sv lease_release_observer.sv leased_spi_query.sv) $(MACRO_MODELS) $(TB_DIR)/tb_chip.v
COMPILE_ARGS += -I$(SRC_DIR) -DFUNCTIONAL -DSIM_ASSERT
else
# Gate level: supply NETLIST and matching PDK_ROOT explicitly (with the UDP file,
# BUGS #1). Run with Tiny Tapeout's Icarus 13 (ICARUS_BIN_DIR=...), as scripts/gl_local.sh does.
SIM_BUILD = sim_build/gl
ifndef NETLIST
$(error Set NETLIST to the official submission netlist)
endif
ifndef PDK_ROOT
$(error Set PDK_ROOT to the matching submission PDK)
endif
CELLS = $(PDK_ROOT)/ihp-sg13cmos5l/libs.ref/sg13cmos5l_stdcell/verilog
VERILOG_SOURCES = $(CELLS)/sg13cmos5l_stdcell.v $(CELLS)/sg13cmos5l_udp.v $(MACRO_MODELS) \
                  $(NETLIST) $(TB_DIR)/tb_chip_gl.v
COMPILE_ARGS += -DFUNCTIONAL -DGL_TEST -DSIM
COCOTB_RESULTS_FILE = results_gl.xml
endif
VERILOG_SOURCES += $(EXTRA_VERILOG_SOURCES)
TOPLEVEL ?= tb_chip
ifeq ($(SIM),verilator)
# L-XSIM: the macro's behavioural model has # delays (honour them, as Icarus does); its warnings are not ours
EXTRA_ARGS += --timing -Wno-fatal
endif
ifneq ($(origin RX_EXTRA_SLOT_UNIT),undefined)
ifeq ($(GATES),yes)
$(error RX_EXTRA_SLOT_UNIT is RTL-only)
endif
ifeq ($(SIM),verilator)
COMPILE_ARGS += -GRX_EXTRA_SLOT_UNIT=$(RX_EXTRA_SLOT_UNIT)
else
COMPILE_ARGS += -Ptb_chip.RX_EXTRA_SLOT_UNIT=$(RX_EXTRA_SLOT_UNIT)
endif
export RX_EXTRA_SLOT_UNIT
endif
ifneq ($(origin RX_EVENT_FENCE_UNIT),undefined)
ifeq ($(GATES),yes)
$(error RX_EVENT_FENCE_UNIT is RTL-only)
endif
ifeq ($(SIM),verilator)
COMPILE_ARGS += -GRX_EVENT_FENCE_UNIT=$(RX_EVENT_FENCE_UNIT)
else
COMPILE_ARGS += -Ptb_chip.RX_EVENT_FENCE_UNIT=$(RX_EVENT_FENCE_UNIT)
endif
export RX_EVENT_FENCE_UNIT
endif
ifneq ($(origin ENABLE_AUTONOMOUS),undefined)
ifeq ($(GATES),yes)
$(error ENABLE_AUTONOMOUS is RTL-only)
endif
ifeq ($(SIM),verilator)
COMPILE_ARGS += -GENABLE_AUTONOMOUS=$(ENABLE_AUTONOMOUS)
else
COMPILE_ARGS += -Ptb_chip.ENABLE_AUTONOMOUS=$(ENABLE_AUTONOMOUS)
endif
endif
COCOTB_TEST_MODULES ?= test_chip

include $(shell cocotb-config --makefiles)/Makefile.sim
