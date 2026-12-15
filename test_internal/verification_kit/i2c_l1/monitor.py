"""Cycle oracle: this function is never given the requested fault mode."""

import re

NAMES = """active tm rst done terminal post sda scl oe pad guard cmd rxreq rx data over late glate tk load st v sq fwd av rel last head mt ft ml ms mv token en wr addr rd mstate rb regs cmdtok l0head pin_in pin_av pin_tk pin_ld port_tk out""".split()


def parse(text):
    lines = text.splitlines()
    assert lines.pop() == "bench.sv:14: $finish called at 2160 (1s)"
    rows = []
    events = []
    for line in lines:
        if not line.startswith("ROW "):
            events.append((len(rows), line.rstrip()))
            continue
        items = line.split()[1:]
        assert len(items) == len(NAMES)
        assert all(re.fullmatch("[0-9a-fx]+", v) for v in items)
        row = {k: int(v, 16) if "x" not in v else None for k, v in zip(NAMES, items)}
        if len(rows) >= 10:
            assert all(
                v is not None or (k == "rd" and len(rows) <= 125)
                for k, v in row.items()
            )
        rows.append(row)
    assert len(rows) == 216
    return rows, events


def finite(rows, msk, field):
    return [i for i, r in enumerate(rows) if i >= 10 and r[field] & msk]


def bit(r, n, k):
    return r[k] >> n & 1


def inspect(R, n, hi, rom):
    # Verify the entire prefix and physical edge sequence independently.
    assert [j for j, x in enumerate(R) if x["active"]] == list(range(10, 216))
    assert [j for j, x in enumerate(R) if x["rst"]] == list(range(4, 216))
    assert [x["tm"] for x in R[10:]] == list(range(6, 212))
    assert all(x["wr"] == x["late"] == x["over"] == x["glate"] == 0 for x in R[10:])
    assert finite(R, 1, "done") == list(range(203, 216))
    assert finite(R, 1, "terminal") == list(range(212, 216))
    assert finite(R, 1, "post") == [213, 214, 215]
    assert all(x["scl"] and x["sda"] == (j < 14) for j, x in enumerate(R[10:54], 10))
    rising = [j for j in range(11, 216) if R[j]["scl"] and not R[j - 1]["scl"]]
    falling = [j for j in range(11, 216) if not R[j]["scl"] and R[j - 1]["scl"]]
    assert rising == list(range(58, 115, 8)) + [131] + list(range(139, 196, 8)) + [207]
    assert falling == list(range(54, 111, 8)) + list(range(127, 200, 8)) + [211 + hi]
    assert "".join(
        str(R[j]["sda"]) for j in rising
    ) == "10100001" + "0" + "11111111" + str(n)
    assert finite(R, 1, "rxreq") == finite(R, 1, "rx") == [16, 116, 209]
    assert R[116]["data"] == 0xA1 and R[209]["data"] == n
    assert finite(R, 1, "tk") == [17, 120, 210] and finite(R, 2, "load") == [
        18,
        121,
        211,
    ]
    assert finite(R, 1, "cmd") == [121, 130]
    assert [R[j]["cmdtok"] for j in [121, 130]] == [0, 0x70FF]
    assert finite(R, 3, "mt") == [19, 122, 212] and finite(R, 1, "mt") == []
    assert [(R[j]["head"], R[j]["mstate"]) for j in [19, 122]] == [(0x13009, 0), (1, 1)]
    assert [i for i in finite(R, 1, "ml") if i < 213] == [123]
    assert [i for i in finite(R, 2, "tk") if i < 213] == [124]
    assert R[124]["l0head"] == 255 and R[124]["ms"] == R[124]["mv"] == 1
    reads = finite(R, 1, "en")
    assert reads == list(range(125, 150, 4))
    assert [R[j]["addr"] for j in reads] == [2, 299, 300, 301, 302, 33, 303]
    for j in reads:
        assert R[j]["tm"] % 4 == 1 and R[j + 1]["rd"] == rom[R[j]["addr"]]
    for x in R[10:]:
        assert (
            x["pin_tk"] == x["mt"]
            and x["pin_ld"] == x["ml"]
            and x["pin_av"] == ((x["av"] >> 2) & 3)
        )
        assert x["pin_in"] == x["head"] and x["port_tk"] == x["ft"]
    assert all(
        x["port_tk"] == x["pin_tk"] for j, x in enumerate(R[10:], 10) if j != 212
    )
    for j, x in enumerate(R[203:]):
        assert x["oe"] == x["pad"] == x["guard"] == 0 and x["sda"] == (
            n if 1 <= j <= 9 else 1
        )
        assert x["regs"] == 0x00FF0001
        assert x["st"] == (6 if j < 8 else 0 if n else 4) or j >= 12
        assert x["sq"] >> 1 == int(j >= 9)
        if j <= 9:
            assert x["mstate"] == 7 and x["rb"] == 0 and x["ms"] == 1 and x["mv"] == 1
        if j < 9:
            assert not bit(x, 3, "av") and bit(x, 5, "rel") and not bit(x, 1, "av")
        if j >= 9:
            assert x["fwd"] == n and x["v"] == 3 and not bit(x, 5, "av")
    x = R[212]
    assert x["pin_av"] == 2 and x["pin_tk"] == 2 and not bit(x, 5, "rel")
    assert not bit(x, 3, "last") and not bit(x, 5, "last")
    defects = set()
    if x["pin_in"] != n:
        defects.add("misforward")
    if x["port_tk"] != 2:
        defects.add("missing_take")
    if R[213]["mstate"] != (0 if n else 6):
        defects.add("branch")
    if not all(
        x["pin_av"] == 0 and bit(x, 5, "rel") and bit(x, 3, "last") for x in R[213:]
    ):
        defects.add("stale")
    assert all(bit(x, 5, "last") for x in R[213:])
    if n:
        ok = all(
            x["mstate"] == 0
            and not x["ml"]
            and not x["rb"]
            and not bit(x, 1, "av")
            and x["ms"] == 1
            and x["st"] == 0
            and not x["tk"]
            and not x["load"]
            for x in R[213:]
        )
    else:
        ok = (
            [x["ml"] for x in R[213:]] == [1, 0, 0]
            and [x["ms"] for x in R[213:]] == [1, 0, 0]
            and [x["tk"] for x in R[213:]] == [0, 2, 0]
            and [x["load"] for x in R[213:]] == [0, 0, 1]
            and [bit(x, 1, "av") for x in R[213:]] == [0, 1, 0]
            and [bit(x, 6, "rel") for x in R[213:]] == [1, 0, 1]
            and R[214]["l0head"] == R[214]["token"] == 255
            and R[215]["st"] == 6
            and all(x["mstate"] == 7 and x["rb"] == 1 for x in R[214:])
        )
    if not ok:
        defects.add("reply")
    return sorted(defects)


def check(text, case, mode, rom, baseline):
    R, errors = parse(text)
    defects = inspect(R, case & 1, case >> 1, rom)
    assert errors == (
        [(213, "ERROR: service.sv:1109:"), (213, "       Time: 2125  Scope: bench.dut")]
        if mode == 1
        else []
    )
    assert (
        defects
        == [[], ["branch", "misforward", "reply"], ["missing_take", "stale"]][mode]
    )
    if mode:
        assert R[:203] == baseline[:203]
        for rr, br in zip(R[203:212], baseline[203:212]):
            assert rr["pin_av"] == br["pin_av"] == 0
            assert rr == dict(
                br, head=br["head"] ^ (mode == 1), pin_in=br["pin_in"] ^ (mode == 1)
            )
        if mode == 1:
            assert R[212]["pin_in"] == ((case & 1) ^ 1)
            assert R[213]["mstate"] == (6 if case & 1 else 0)
        else:
            assert R[212] == dict(baseline[212], ft=0, port_tk=0)
            assert all(
                x["pin_av"] == 2 and not bit(x, 5, "rel") and not bit(x, 3, "last")
                for x in R[213:]
            )
    return R, defects
