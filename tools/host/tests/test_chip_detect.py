"""Unit, negative-control, and 10/10 verification tests for Issue #54 chip detection."""
from __future__ import annotations

import warnings

import pytest

import tripc
import tripwire_spec as S
from host import Host, frame_write
from host.chip_detect import verify_chip_detection_10x
from host.host import (
    CHIP_VERSION_UNKNOWN,
    CHIP_VERSION_V1_1,
    CHIP_VERSION_V1_2,
    EXPECTED_IDENT,
    HM,
    LANES,
    clear_sequence,
)


class _RevisionChip:
    """Faithful SPI-level behavioral model of src/trw_host.v RUN[15] on v1.1.0 vs v1.2."""

    def __init__(self, revision: str):
        assert revision in (CHIP_VERSION_V1_1, CHIP_VERSION_V1_2)
        self.revision = revision
        self.run = 0
        self.live = 0
        self.ident = list(EXPECTED_IDENT)
        self.mem: dict[int, int] = {}
        self.writes: list[tuple[int, list[int]]] = []
        self.fault_run_reads: list[int] = []
        self.fault_ident_on_read: list[list[int]] = []

    def hw_reset(self) -> None:
        self.run = 0
        self.live = 0

    def trigger_run(self) -> None:
        # Simulate a lane having executed a program and then halted (live=1, run=0).
        self.live = 1
        self.run = 0

    def xfer(self, frame: bytes) -> bytes:
        cmd, addr = frame[0], frame[1] << 8 | frame[2]
        if cmd & 0x80:
            words = [frame[i] << 8 | frame[i + 1] for i in range(3, len(frame), 2)]
            self.writes.append((addr, words))
            for i, w in enumerate(words):
                a = addr + i
                if a == HM["run"]:
                    lanes = w & ((1 << LANES) - 1)
                    if self.revision == CHIP_VERSION_V1_1:
                        # src/trw_host.v on main: live stays 1 until rst_n
                        self.live = int(bool(self.live) or bool(lanes))
                    else:
                        # src/trw_host.v on v1.2-asic: bit 15 clears live when lanes == 0
                        clear = bool(w >> S.HOST_RUN_LIVE_BIT & 1)
                        self.live = int((bool(self.live) and not clear) or bool(lanes))
                    self.run = lanes
                else:
                    self.mem[a] = w
            return bytes(len(frame))

        n = (len(frame) - 4) // 2
        out = []
        for i in range(n):
            a = addr + i
            if a == HM["version"]:
                if self.fault_ident_on_read:
                    v = self.fault_ident_on_read[0][0]
                else:
                    v = self.ident[0]
            elif a == HM["version"] + 1:
                if self.fault_ident_on_read:
                    v = self.fault_ident_on_read.pop(0)[1]
                else:
                    v = self.ident[1]
            elif a == HM["run"]:
                if self.fault_run_reads:
                    v = self.fault_run_reads.pop(0)
                else:
                    v = (self.live << S.HOST_RUN_LIVE_BIT) | self.run
            else:
                v = self.mem.get(a, 0)
            out += [v >> 8, v & 0xFF]
        return bytes(4) + bytes(out)


@pytest.mark.parametrize("rev", [CHIP_VERSION_V1_1, CHIP_VERSION_V1_2])
def test_unknown_before_any_run(rev: str) -> None:
    chip = _RevisionChip(rev)
    h = Host(chip.xfer)
    assert h.detect_chip_version(allow_clear=False) == CHIP_VERSION_UNKNOWN
    assert h.detect_chip_version(allow_clear=True) == CHIP_VERSION_UNKNOWN
    assert h.detected_chip_version is None
    assert chip.writes == []


@pytest.mark.parametrize("rev", [CHIP_VERSION_V1_1, CHIP_VERSION_V1_2])
def test_detect_after_run_10x(rev: str) -> None:
    chip = _RevisionChip(rev)
    h = Host(chip.xfer)
    report = verify_chip_detection_10x(
        h,
        run_once=chip.trigger_run,
        reset_once=chip.hw_reset,
        expected_version=rev,
        iterations=10,
    )
    assert report["all_ok"] is True
    assert report["passed"] == 10
    assert report["pre_run_check"]["ok"] is True
    assert report["pre_run_check"]["detected"] == CHIP_VERSION_UNKNOWN
    for rec in report["records"]:
        assert rec["detected"] == rev
        assert rec["ident_hex"] == ["0x102", "0x7157"]
        assert rec["run_before_hex"] == "0x8000"
        assert rec["run_after_hex"] == ("0x8000" if rev == CHIP_VERSION_V1_1 else "0x0")


def test_allow_clear_false_performs_no_writes() -> None:
    chip = _RevisionChip(CHIP_VERSION_V1_2)
    chip.trigger_run()
    h = Host(chip.xfer)
    assert h.detect_chip_version(allow_clear=False) == CHIP_VERSION_UNKNOWN
    assert chip.writes == []


def test_active_running_lane_not_halted() -> None:
    chip = _RevisionChip(CHIP_VERSION_V1_2)
    chip.run = 1
    chip.live = 1
    h = Host(chip.xfer)
    assert h.detect_chip_version(allow_clear=True) == CHIP_VERSION_UNKNOWN
    assert chip.run == 1 and chip.live == 1
    assert chip.writes == []


@pytest.mark.parametrize("bad_ident", [[0x0000, 0x0000], [0xFFFF, 0xFFFF], [0x0103, 0x7157]])
def test_dead_floating_or_wrong_ident_rejected(bad_ident: list[int]) -> None:
    chip = _RevisionChip(CHIP_VERSION_V1_2)
    chip.trigger_run()
    chip.ident = bad_ident
    h = Host(chip.xfer)
    with pytest.warns(RuntimeWarning, match="unexpected chip ident"):
        assert h.detect_chip_version(allow_clear=True) == CHIP_VERSION_UNKNOWN
    assert h.detected_chip_version is None
    assert chip.writes == []


def test_reserved_run_bits_and_unstable_double_read_rejected() -> None:
    chip = _RevisionChip(CHIP_VERSION_V1_2)
    chip.trigger_run()
    chip.fault_run_reads = [0x8004]  # reserved bit 2 set
    h = Host(chip.xfer)
    with pytest.warns(RuntimeWarning, match="invalid RUN register"):
        assert h.detect_chip_version(allow_clear=True) == CHIP_VERSION_UNKNOWN
    assert chip.writes == []

    # Unstable post-probe double-read: 0x8000 then 0x0000
    chip.fault_run_reads = [0x8000, 0x8000, 0x0000]
    with pytest.warns(RuntimeWarning, match="unstable RUN probe"):
        assert h.detect_chip_version(allow_clear=True) == CHIP_VERSION_UNKNOWN
    assert h.detected_chip_version is None

    # Trailing ident drop
    chip.trigger_run()
    chip.fault_ident_on_read = [list(EXPECTED_IDENT), [0x0000, 0x0000]]
    with pytest.warns(RuntimeWarning, match="unstable RUN probe"):
        assert h.detect_chip_version(allow_clear=True) == CHIP_VERSION_UNKNOWN


def test_mismatch_warning_and_strict_mode() -> None:
    chip = _RevisionChip(CHIP_VERSION_V1_2)
    chip.trigger_run()
    h = Host(chip.xfer)
    with pytest.warns(RuntimeWarning, match="mismatch: declared v1.1.0, detected v1.2"):
        assert h.detect_chip_version(allow_clear=True, expected_version=CHIP_VERSION_V1_1) == CHIP_VERSION_V1_2
    with pytest.raises(RuntimeError, match="mismatch: declared v1.1.0, detected v1.2"):
        h.detect_chip_version(allow_clear=False, expected_version=CHIP_VERSION_V1_1, strict=True)

    # Unknown version warns when declared version cannot be verified.
    h.reset_detection()
    chip.hw_reset()
    with pytest.warns(RuntimeWarning, match="could not be verified"):
        assert h.detect_chip_version(allow_clear=True, expected_version=CHIP_VERSION_V1_2) == CHIP_VERSION_UNKNOWN

    with pytest.raises(ValueError, match="expected_version"):
        h.detect_chip_version(expected_version="v9.9")


def test_cache_contradiction_invalidates_and_warns() -> None:
    chip = _RevisionChip(CHIP_VERSION_V1_2)
    chip.trigger_run()
    h = Host(chip.xfer)
    assert h.detect_chip_version(allow_clear=True) == CHIP_VERSION_V1_2
    assert h.detected_chip_version == CHIP_VERSION_V1_2

    # Swap to a v1.1.0 chip without calling reset_detection().
    swapped = _RevisionChip(CHIP_VERSION_V1_1)
    swapped.trigger_run()
    h.xfer = swapped.xfer
    with pytest.warns(RuntimeWarning, match="contradiction"):
        assert h.detect_chip_version(allow_clear=True) == CHIP_VERSION_UNKNOWN
    assert h.detected_chip_version is None


def test_load_piggyback_records_revision_without_extra_writes() -> None:
    image, _ = tripc.compile_text("program p\nlane L0:\n    states S0\n    slot: when S0 do MOV r1 <- r0\n")

    # v1.1.0: caches v1.1.0 BEFORE raising RuntimeError
    c1 = _RevisionChip(CHIP_VERSION_V1_1)
    c1.trigger_run()
    h1 = Host(c1.xfer)
    with pytest.raises(RuntimeError, match="rst_n"):
        h1.load(image)
    assert h1.detected_chip_version == CHIP_VERSION_V1_1
    assert [frame_write(a, w) for a, w in c1.writes] == [frame_write(a, w) for a, w in clear_sequence()]

    # v1.2: caches v1.2 cleanly after clear succeeds
    c2 = _RevisionChip(CHIP_VERSION_V1_2)
    c2.trigger_run()
    h2 = Host(c2.xfer)
    h2.load(image)
    assert h2.detected_chip_version == CHIP_VERSION_V1_2

    # Freshly reset chip (live == 0): load succeeds, revision remains None (not guessed!)
    c3 = _RevisionChip(CHIP_VERSION_V1_2)
    h3 = Host(c3.xfer)
    h3.load(image)
    assert h3.detected_chip_version is None

    # Corrupt 0xFFFF RUN read during load must clear stale cache and NOT cache v1.1.0
    c4 = _RevisionChip(CHIP_VERSION_V1_2)
    c4.fault_run_reads = [0x8000, 0xFFFF]
    h4 = Host(c4.xfer)
    h4.detected_chip_version = CHIP_VERSION_V1_2
    with pytest.raises(RuntimeError, match="rst_n"):
        h4.load(image)
    assert h4.detected_chip_version is None

    # Stuck-low 0x0000 MISO drop (ident != EXPECTED_IDENT) during load must NOT cache v1.2
    c5 = _RevisionChip(CHIP_VERSION_V1_2)
    c5.trigger_run()
    c5.fault_ident_on_read = [[0x0000, 0x0000]]
    h5 = Host(c5.xfer)
    h5.load(image)
    assert h5.detected_chip_version is None

    # Running lane before load (0x8001) still classifies v1.1.0 vs v1.2 accurately
    for rev, expect_err in ((CHIP_VERSION_V1_1, True), (CHIP_VERSION_V1_2, False)):
        cx = _RevisionChip(rev)
        cx.live = 1
        cx.run = 1
        hx = Host(cx.xfer)
        if expect_err:
            with pytest.raises(RuntimeError, match="rst_n"):
                hx.load(image)
        else:
            hx.load(image)
        assert hx.detected_chip_version == rev


def test_unexpected_post_clear_run_warns() -> None:
    chip = _RevisionChip(CHIP_VERSION_V1_2)
    chip.trigger_run()
    chip.fault_run_reads = [0x8000, 0x8001, 0x8001]
    h = Host(chip.xfer)
    with pytest.warns(RuntimeWarning, match="unexpected post-clear RUN"):
        assert h.detect_chip_version(allow_clear=True) == CHIP_VERSION_UNKNOWN
    assert h.detected_chip_version is None


def test_board_check_dead_spi_pre_check_and_validation() -> None:
    chip = _RevisionChip(CHIP_VERSION_V1_2)
    chip.ident = [0xFFFF, 0xFFFF]
    chip.fault_run_reads = [0xFFFF]
    h = Host(chip.xfer)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        report = verify_chip_detection_10x(
            h,
            run_once=chip.trigger_run,
            reset_once=chip.hw_reset,
            expected_version=CHIP_VERSION_V1_2,
            iterations=2,
        )
    assert report["all_ok"] is False
    assert report["pre_run_check"]["ok"] is False

    with pytest.raises(ValueError, match="expected_version"):
        verify_chip_detection_10x(h, run_once=chip.trigger_run, expected_version="v1.2.0")


def test_board_check_reports_mismatch_with_raw_hex() -> None:
    chip = _RevisionChip(CHIP_VERSION_V1_2)
    h = Host(chip.xfer)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        report = verify_chip_detection_10x(
            h,
            run_once=chip.trigger_run,
            expected_version=CHIP_VERSION_V1_1,
            iterations=10,
        )
    assert report["all_ok"] is False
    assert report["passed"] == 0
    assert report["records"][0]["detected"] == CHIP_VERSION_V1_2
    assert report["records"][0]["run_before_hex"] == "0x8000"
    assert report["records"][0]["run_after_hex"] == "0x0"
