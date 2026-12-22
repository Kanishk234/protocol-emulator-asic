"""Exercise the actual default images with the existing protocol oracles."""
import json
import hashlib
import os
from pathlib import Path

import cocotb
from chiplib import ROOT
from tripc.compiler import compile_file
from spi_modes_reference import recipe
import test_spi_modes as spi
import test_uart_parity as uart

ROOT=Path(__file__).resolve().parents[2]
HASHES=dict(spi.HASHES)
for name,digest in uart.HASHES.items():
    if name in HASHES and HASHES[name]!=digest:raise ValueError('Default witness sources differ')
    HASHES[name]=digest
HASHES['test_internal/chip/test_firmware_defaults.py']=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


@cocotb.test()
async def test_default_spi_image(dut):
    path=ROOT/'programs/spi_controller_modes.trw'
    assert compile_file(path)[0]==compile_file(path,recipe(0,8,10))[0]
    await spi.test_native_spi_modes.test_template.func(dut,mode=0,bits=8,period=10)


@cocotb.test()
async def test_default_uart_even_tx(dut):
    path=ROOT/'programs/uart_even_parity.trw'
    assert compile_file(path)[0]==compile_file(path,{'BAUD':115200})[0]
    await uart.test_native_uart_even_parity.test_template.func(dut,direction='tx',baud=115200)


@cocotb.test()
async def test_default_uart_even_rx(dut):
    await uart.test_native_uart_even_parity.test_template.func(dut,direction='rx',baud=115200)


@cocotb.test(stage=99)
async def test_accept_default_images(dut):
    assert len(spi.RESULTS)==1 and len(uart.RESULTS)==2
    assert HASHES=={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in HASHES}
    Path(os.environ['TRIPWIRE_DEFAULT_RESULT']).write_text(json.dumps(dict(
        scope='Actual default SPI mode0/8-bit/period10 and UART8E1/115200 images; '
            'same port-level peer and independent decoder oracles as their matrices.',
        spi=spi.RESULTS,uart=uart.RESULTS,source_sha256=HASHES,
        gate_level=os.environ.get('GATES')=='yes',phase4_gate_complete=False),indent=2)+'\n')
