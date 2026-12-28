# Lane scheduling & fairness RTL comparison suite (Issue #11).
# Usage:
#   make -C test_internal/lane_fairness VARIANT=S7_toggle SIM=icarus
#   make -C test_internal/lane_fairness VARIANT=S7_toggle_C4wc SIM=verilator SIM_BUILD=sim_build/vl_S7_toggle_C4wc
SIM ?= icarus
VARIANT ?= S0
TOPLEVEL_LANG = verilog
TOPLEVEL = tb_lane_fairness
COCOTB_TEST_MODULES ?= test_lane_fairness
export PYTHONPATH := $(abspath ../chip):$(abspath ../../tools):$(PYTHONPATH)

SRC = ../../src
VDIR = sim_build/variants/$(VARIANT)
SIM_BUILD ?= sim_build/$(SIM)_$(VARIANT)

# Generate isolated override files from unmodified src/ (never modifies src/)
ifeq ($(filter clean,$(MAKECMDGOALS)),)
  _GEN := $(shell python3 make_variants.py --variant $(VARIANT) --out-dir sim_build/variants)
  ifneq ($(.SHELLSTATUS),0)
    $(error make_variants.py failed for VARIANT=$(VARIANT))
  endif
endif

CHIP_V := $(if $(wildcard $(VDIR)/trw_chip.v),$(VDIR)/trw_chip.v,$(SRC)/trw_chip.v)
LANE_V := $(if $(wildcard $(VDIR)/trw_lane.v),$(VDIR)/trw_lane.v,$(SRC)/trw_lane.v)

VERILOG_SOURCES = tb_lane_fairness.v \
	$(CHIP_V) $(SRC)/trw_sync.v $(SRC)/trw_fabric.v $(SRC)/trw_chan_port.v $(SRC)/trw_chan_prod.v \
	$(SRC)/trw_host.v $(SRC)/trw_spi.v $(LANE_V) $(SRC)/trw_alu.v $(SRC)/trw_slots.v $(SRC)/trw_sram.v \
	$(SRC)/trw_pin_cfg.v $(SRC)/trw_pin_io.v $(SRC)/trw_pin_tx.v $(SRC)/trw_pin_rx.v $(SRC)/trw_pin_bs.v \
	$(SRC)/trw_pin_unit.v $(SRC)/trw_pins.v \
	../../macro/RM_IHPSG13_1P_512x16_c2_bm_bist/RM_IHPSG13_1P_core_behavioral_bm_bist.v \
	../../macro/RM_IHPSG13_1P_512x16_c2_bm_bist/RM_IHPSG13_1P_512x16_c2_bm_bist.v

ifeq ($(SIM),icarus)
  COMPILE_ARGS += -I$(SRC) -DFUNCTIONAL -DSIM_ASSERT
else ifeq ($(SIM),verilator)
  COMPILE_ARGS += -I$(SRC) -DFUNCTIONAL -DSIM_ASSERT --Wno-MULTITOP --Wno-INITIALDLY --Wno-SYNCASYNCNET --Wno-UNOPTFLAT
  EXTRA_ARGS += --timing -Wno-fatal
endif

export FAIRNESS_VARIANT := $(VARIANT)
export FAIRNESS_SIM := $(SIM)

include $(shell cocotb-config --makefiles)/Makefile.sim
