"""Witness sufficiency cannot be replaced by an ordinary PASS or an ERROR."""
from copy import deepcopy
import pytest
from phase4_abc_recovery_accept import check_recovery_run, phase


def test_recovery_run_id_is_explicit_and_exact():
    check_recovery_run('49147318988','49147318988')
    with pytest.raises(ValueError):check_recovery_run('49147318988','49074081458')
    with pytest.raises(ValueError):check_recovery_run('not-a-run','not-a-run')


def test_requires_real_witness_sufficiency_and_native_failure():
    base=['yosys-smtbmc','-s','z3','--noprogress','--aig','/cloud/legacy.aim:engine_0/trace.aiw','--aig-noheader']
    record=dict(command=base+['--check-witness','model/design_smt2.smt2'],returncode=0,seconds=1)
    log='BMC failed!\nChecking witness constraints...\nStatus: PASSED\n'
    phase(record,log,'force_failure',0)
    for bad in [log.replace('Checking witness constraints...',''),log.replace('BMC failed!',''),log+'Traceback\n']:
        with pytest.raises(ValueError):phase(record,bad,'force_failure',0)
    wrong=deepcopy(record);wrong['command'].remove('--check-witness')
    with pytest.raises(ValueError):phase(wrong,log,'force_failure',0)


def test_requires_actual_failed_assert_and_complete_trace_command():
    record=dict(command=['yosys-smtbmc','-s','z3','--noprogress','--aig',
        '/cloud/legacy.aim:engine_0/trace.aiw','--aig-noheader','--dump-vcd','/cloud/trace.vcd',
        '--dump-yw','/cloud/trace.yw','model/design_smt2.smt2'],returncode=1,seconds=1)
    log='BMC failed!\nAssert failed in i2c_first_ack: service.sv:1\nStatus: FAILED\n'
    phase(record,log,'native_trace',1)
    for bad in [log.replace('Status: FAILED','Status: PASSED'),log.replace('Assert failed in i2c_first_ack:',''),log+'Traceback\n']:
        with pytest.raises(ValueError):phase(record,bad,'native_trace',1)
