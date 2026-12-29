# L1 pin-unit tests (white-box): make [FULL=0|1] [MODULE=test_pin_tx,test_pin_rx]
# Run inside the project venv (source .venv/bin/activate).
SIM ?= icarus
TOPLEVEL_LANG ?= verilog
FULL ?= 0
FRAC ?= 8
SRC_DIR ?= $(abspath $(CURDIR)/../../src)
# Keep the harness compatible with both the earlier and promoted interfaces.
CACHED_CARRIER ?= $(shell grep -Eq 'output[[:space:]]+wire.*carrier_active' $(SRC_DIR)/trw_pin_cfg.v && echo 1 || echo 0)
CACHED_SAMPLE_DELTA ?= $(shell grep -Eq 'output[[:space:]]+wire.*sample_delta' $(SRC_DIR)/trw_pin_cfg.v && echo 1 || echo 0)
CACHED_BITSYNC_ACTIVE ?= $(shell grep -Eq 'output[[:space:]]+wire.*bitsync_active' $(SRC_DIR)/trw_pin_cfg.v && echo 1 || echo 0)
CACHED_IDLE_NEXT ?= $(shell grep -Eq 'input[[:space:]]+wire.*idle_next' $(SRC_DIR)/trw_pin_unit.v && echo 1 || echo 0)
MERGED_LEVEL ?= $(shell grep -Eq 'input[[:space:]]+wire.*bitsync_next' $(SRC_DIR)/trw_pin_unit.v && echo 1 || echo 0)
ifeq ($(MERGED_LEVEL),1)
COMPILE_ARGS += -DTRIPWIRE_MERGED_LEVEL
endif
ifeq ($(CACHED_BITSYNC_ACTIVE),1)
COMPILE_ARGS += -DTRIPWIRE_BITSYNC_ACTIVE
endif
ifeq ($(CACHED_IDLE_NEXT),1)
COMPILE_ARGS += -DTRIPWIRE_IDLE_NEXT
endif
ifeq ($(CACHED_CARRIER),1)
COMPILE_ARGS += -DTRIPWIRE_CACHED_CARRIER
endif
ifeq ($(CACHED_SAMPLE_DELTA),1)
COMPILE_ARGS += -DTRIPWIRE_SAMPLE_DELTA
endif
SIM_BUILD = sim_build/full$(FULL)_frac$(FRAC)

VERILOG_SOURCES = $(SRC_DIR)/trw_pin_cfg.v $(SRC_DIR)/trw_pin_io.v $(SRC_DIR)/trw_pin_tx.v \
                  $(SRC_DIR)/trw_pin_rx.v $(SRC_DIR)/trw_pin_bs.v $(SRC_DIR)/trw_pin_unit.v $(CURDIR)/tb_pin.v
COMPILE_ARGS += -I$(SRC_DIR) -DSIM_ASSERT
ifeq ($(SIM),verilator)
COMPILE_ARGS += -GFULL=$(FULL) -GFRAC=$(FRAC) $(abspath $(CURDIR)/../../scripts/ci/promoted_rtl.vlt)
else
COMPILE_ARGS += -Ptb_pin.FULL=$(FULL) -Ptb_pin.FRAC=$(FRAC)
endif
# Isolated exact native producer experiment; leave maintained stand-in tests unchanged.
ifneq ($(origin EXTRA_SLOT),undefined)
VERILOG_SOURCES += $(SRC_DIR)/trw_chan_prod.v
COMPILE_ARGS += -DTRW_NATIVE_EXTRA_TEST
ifeq ($(SIM),verilator)
COMPILE_ARGS += -GEXTRA_SLOT=$(EXTRA_SLOT)
else
COMPILE_ARGS += -Ptb_pin.EXTRA_SLOT=$(EXTRA_SLOT)
endif
export EXTRA_SLOT
endif
TOPLEVEL = tb_pin
ifneq ($(origin RX_EVENT_TX_FENCE),undefined)
ifeq ($(SIM),verilator)
COMPILE_ARGS += -GRX_EVENT_TX_FENCE=$(RX_EVENT_TX_FENCE)
else
COMPILE_ARGS += -Ptb_pin.RX_EVENT_TX_FENCE=$(RX_EVENT_TX_FENCE)
endif
endif
DEFAULT_PIN_TEST_MODULES = test_pin_tx,test_pin_rx,test_pin_full,test_pin_bs,test_pin_bs_frame,test_pin_bs_tx,test_pin_bs_b3,test_pin_event_phase_reset,test_fixed_faults
ifeq ($(FULL),1)
DEFAULT_PIN_TEST_MODULES += test_pin_bs_flag_priority
endif
# Preserve explicit caller selectors and the existing lean/full roster.
comma := ,
empty :=
space := $(empty) $(empty)
COCOTB_TEST_MODULES ?= $(subst $(space),$(comma),$(strip $(DEFAULT_PIN_TEST_MODULES)))
export FULL
COCOTB_RESULTS_FILE = results_full$(FULL)_frac$(FRAC).xml

include $(shell cocotb-config --makefiles)/Makefile.sim
