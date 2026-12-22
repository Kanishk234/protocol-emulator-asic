"""Test-only SPI mode 0 lookup, sharing SRAM with unmodified rolling UART."""

from chiplib import ROOT, tripc


# The 8-clock slip per exchange relative to five UART frames scans UART
# activity. Each of the four external offsets also shifts the SRAM phase.
FIRST, STRIDE, HALF, SETUP = 7512, 1208, 32, 16
COMMANDS = bytes((13 * i + 7) % 32 for i in range(32))


def active_image():
    source = (ROOT / "programs/uart_rolling_capture.trw").read_text()
    source = source.replace("connect L0.I0", """pin U1: pin_a=ui1 pin_b=ui2 pin_c=ui7 c_active=0 order=msb rxmode=linked_rx rx_edge=rise rx_nbits=8 ev_pin=c ev_edge=both
pin U2: pin_a=uio0 pin_b=ui2 pin_c=ui7 c_active=0 order=msb txmode=shift tx_edge=fall tx_preload=true tx_lentok=true c_oe=true idle=1
own uio0 U2
connect L1.I0 <- U1.rx
connect U2.tx <- L1.O0
connect L0.I0""")
    # Eight-bit DATA tokens with deliberately low first bit (idle is high).
    table = [hex(0x7000 | ((73 * i + 19) & 127)) for i in range(32)]
    source = source.replace("lane L0:", "table REPLIES:\n    " + ", ".join(table) + "\n\nlane L0:")
    source += """
lane L1:
    K0 = 0x7000
    states CMD FETCH WAIT GO DRAIN
    slot urgent: when I0 is EVENT do MOV none <- I0, deq then CMD
    slot: when CMD, I0 is DATA do MOV r0 <- I0, deq then FETCH
    slot: when FETCH do CALL lookup then WAIT
    slot: when WAIT, rb == 0 do MOVB O0 <- zero, K0, tag CTRL then GO
    slot: when GO do MOV O0 <- r1 then DRAIN
    slot: when DRAIN, I0 is DATA do MOV none <- I0, deq

routine lookup:
    ld r1, r0, REPLIES
    ret
"""
    return tripc.compile_text(source, {"PERIOD": 24, "ARM_ID": 771})[0]


def active_pads(clock):
    index, rel = divmod(clock - FIRST, STRIDE)
    if not 0 <= index < len(COMMANDS) or rel >= 2 * SETUP + 32 * HALF:
        return 0, 0, 1
    if not SETUP <= rel < SETUP + 32 * HALF:
        return 0, 0, 0
    bit, phase = divmod(rel - SETUP, 2 * HALF)
    return (COMMANDS[index] << 8) >> (15 - bit) & 1, int(phase >= HALF), 0


def check_active(record):
    """Decode actual rising edges and measure last command sample to response."""
    mosi, sck, cs, miso, oe = (record[k] for k in ("mosi", "sck", "cs", "miso", "oe"))
    assert len(mosi) == len(sck) == len(cs) == len(miso) == len(oe)
    assert cs[0] == cs[-1] == 1 and not sck[0] and not oe[0]
    frames, rises, setup = [], [], []
    for t in range(1, len(cs)):
        if cs[t] and oe[t]:
            assert t >= 3 and not all(cs[t-3:t]), ("late MISO release", t)
        if not cs[t] and cs[t-1]:
            start = t
            rises = []
        if sck[t] and not sck[t-1]:
            assert not cs[t] and oe[t], ("unselected or floating", t)
            rises.append(t)
        if cs[t] and not cs[t-1]:
            assert len(rises) == 16 and rises == [start + SETUP + (2*i + 1)*HALF for i in range(16)]
            request = sum(mosi[r] << (15-i) for i, r in enumerate(rises))
            assert request == COMMANDS[len(frames)] << 8
            cmd = request >> 8
            response = sum(miso[r] << (7-i) for i, r in enumerate(rises[8:]))
            assert response == (73 * cmd + 19) % 128, (cmd, response)
            last = rises[7]
            assert miso[last] == 1 and all(oe[last:rises[-1]+1])
            first = next(i for i in range(last+1, rises[8]+1) if not miso[i])
            assert not any(miso[first:rises[8]+1]), "unstable response onset"
            changed = last
            for r in rises[8:]:
                changed = max(i for i in range(changed, r+1) if miso[i] != miso[i-1])
                setup.append(r - changed - 1)
            frames.append(dict(command=cmd, response=response, last_rise=last,
                               first_low=first, response_clocks=first-last))
    assert len(frames) == len(COMMANDS) and min(setup) >= 1
    return dict(active=len(frames), setup_min=min(setup), frames=frames)
