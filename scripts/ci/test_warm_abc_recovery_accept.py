"""Warm witness replay acceptance requires its reviewed timeout budget."""
from copy import deepcopy

import pytest

from phase4_warm_abc_recovery_accept import check_phase


BASE = ['yosys-smtbmc','-s','z3','--noprogress','--aig',
        '/cloud/legacy.aim:engine_0/trace.aiw','--aig-noheader']


def test_accepts_complete_witness_check_with_reviewed_budget():
    record = dict(command=BASE+['--check-witness','model/design_smt2.smt2'],
                  timeout_seconds=9000, returncode=0, seconds=600,
                  log_sha256='0'*64)
    log = 'BMC failed!\nChecking witness constraints...\nStatus: PASSED\n'
    check_phase(record, log, 'force_failure', 0)


def test_rejects_old_budget_or_incomplete_replay():
    record = dict(command=BASE+['--check-witness','model/design_smt2.smt2'],
                  timeout_seconds=3600, returncode=0, seconds=600,
                  log_sha256='0'*64)
    log = 'BMC failed!\nChecking witness constraints...\nStatus: PASSED\n'
    with pytest.raises(ValueError, match='Wrong warm recovery command/status'):
        check_phase(record, log, 'force_failure', 0)
    record['timeout_seconds'] = 9000
    with pytest.raises(ValueError, match='Missing warm witness sufficiency result'):
        check_phase(record, log.replace('Status: PASSED',''), 'force_failure', 0)
