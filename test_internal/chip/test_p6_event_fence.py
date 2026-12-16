import json
import os
import cocotb
from cocotb.triggers import ClockCycles
from chiplib import Wire, load, start
from protomodels.i2c_recovery import RecoveryController

@cocotb.test()
async def paired_late_stop(dut):
    for index, (name, kind) in enumerate((name, kind)
            for name in ('i2c_target_eeprom', 'i2c_target_eeprom_guard') for kind in ('address', 'write')):
        p = await start(dut, uio=0xFF, clock=index == 0)
        await load(p, name)
        ctrl = RecoveryController(kind, 7, period=50, high=13, idle_clocks=0)
        verify_first = []
        def environment(uo, outputs, enables, bus):
            assert not (enables & outputs & 1) and not (enables & 2)
            if ctrl.stage == 'verify' and len(verify_first) < 100:
                verify_first.append([ctrl.scl, ctrl.sda, bus & 1, enables & 1])
            scl, sda = ctrl.step(bus >> 1 & 1, bus & 1)
            return {}, {0: sda, 1: scl}
        wire = Wire(p, environment, {})
        try:
            for _ in range(150):
                if ctrl.done():
                    break
                await ClockCycles(dut.clk, 100)
        finally:
            wire.stop()
        assert ctrl.done()
        assert ('recovery', 'STOP') in ctrl.edges and ('verify', 'START') in ctrl.edges
        reads = [x[1] for x in ctrl.log if x[0] == 'R']
        legacy = (name == 'i2c_target_eeprom' and int(os.environ.get('RX_EVENT_FENCE_UNIT', '-1')) != 0)
        if legacy:
            assert reads == []
            assert ctrl.ack_records[-1]['byte'] == 0xA0
            assert not ctrl.ack_records[-1]['acked']
            assert any(a and b and not bus and oe for a,b,bus,oe in verify_first), 'missing stale low on released sampled SDA'
        else:
            ctrl.check_recovered()
            assert not any(a and b and not bus and oe for a,b,bus,oe in verify_first)
        dut._log.info('P6_PAIR %s', json.dumps(dict(profile=name, kind=kind, reads=reads,
          verify_stale_low=sum(bool(a and b and not bus and oe) for a,b,bus,oe in verify_first),
          last_ack=ctrl.ack_records[-1]['acked'], edges=ctrl.edges)))
