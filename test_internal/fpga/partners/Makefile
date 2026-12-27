# PYNQ-Z2 adapter, host_stream and test partners around the full chip, running shipped firmware.
SIM ?= icarus
TOPLEVEL_LANG ?= verilog
ROOT := $(abspath $(CURDIR)/../../..)
CHIP := $(shell cd $(ROOT) && python3 -c 'import sys; sys.path.insert(0, "scripts"); from check_basys3_synthesis import project_sources; print(*project_sources()[1])')
VERILOG_SOURCES = $(addprefix $(ROOT)/,$(CHIP)) $(ROOT)/fpga/pynq-z2/host_stream.v \
                  $(ROOT)/fpga/pynq-z2/peer_devices.v $(ROOT)/fpga/pynq-z2/text_screen.v $(ROOT)/fpga/pynq-z2/tripwire_pynq_core.v \
                  $(CURDIR)/tb_partners.v $(CURDIR)/codec_model.v
COMPILE_ARGS += -I$(ROOT)/src -DTRW_SLOTS_FLOPS -DTRW_PIN_CFG_FLOPS -gno-strict-declaration
TOPLEVEL = tb_partners
COCOTB_TEST_MODULES = test_partners,test_driver,test_plugs
export PYTHONPATH := $(ROOT)/tools:$(PYTHONPATH)
include $(shell cocotb-config --makefiles)/Makefile.sim
