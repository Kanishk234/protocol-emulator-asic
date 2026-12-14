"""Fixed two-offer experiment, native observations -> trace contract."""
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "metrics"))
from trace_metrics import summarize

PORTS = {"fast": "L0.I0", "late": "L1.I0"}
WORDS = {0x35: "a", 0x53: "b"}
CLOCKS = 10
CASES = {f"{mode}-{late}": (mode, late) for mode in ("block", "tap") for late in (3, 4, 8)}


def stimulus(cycle, late):
    return {0: 0x35, 4: 0x53}.get(cycle), {"fast": cycle in (2, 6), "late": cycle in (late, 8)}


def encode(mode, late, rows):
    """Only classify transfers from observed pre-edge handshakes and drop deltas."""
    if len(rows) != CLOCKS or any(rows[0]["pre"]["head"].values()) or not rows[0]["pre"]["free"]:
        raise ValueError("bad or undrained initial window")
    routes = {"fast": "block", "late": mode}
    events = []
    for n, row in enumerate(rows):
        a, b = row["pre"], row["post"]
        if row["cycle"] != n or (n and rows[n-1]["post"] != a):
            raise ValueError(f"discontinuous samples at {n}")
        if (row["request"], row["take"]) != stimulus(n, late):
            raise ValueError(f"wrong stimulus at {n}")
        accept = row["accepted"]
        if accept != (row["request"] is not None and a["free"]):
            raise ValueError(f"incorrect acceptance at {n}")
        for name in PORTS:
            old = a["head"][name]
            took = old is not None and row["take"][name]
            lost = b["drops"][name] - a["drops"][name]
            if lost not in (0, 1) or (lost and (old is None or took or not accept or routes[name] != "tap")):
                raise ValueError(f"bad drop counter at {n}")
            if took or lost:
                events.append(dict(cycle=n, kind="take" if took else "miss",
                                   token=WORDS[old], subscriber=name))
            expected = row["request"] if accept else (None if took else old)
            if b["head"][name] != expected:
                raise ValueError(f"replacement error at {n}")
        if row["request"] is not None:
            event = dict(cycle=n, kind="accept" if accept else "reject", token=WORDS[row["request"]])
            if accept:
                event["subscribers"] = routes
            events.append(event)
    if any(x is not None for x in b["head"].values()) or not b["free"]:
        raise ValueError("not drained")
    return dict(schema="tripwire.fabric.v1", start=0, stop=CLOCKS, boundary="drained", events=events)


def grade(cases):
    golden = json.loads((HERE / "oracle.json").read_text())
    if set(golden) != set(CASES) or set(cases) != set(CASES):
        raise ValueError("wrong case inventory")
    result = {}
    for name, (mode, late) in CASES.items():
        trace = encode(mode, late, cases[name])
        actual = [" ".join(str(e[k]) for k in ("cycle", "kind", "token", "subscriber") if k in e)
                  for e in trace["events"]]
        if actual != golden[name]:
            raise ValueError(f"{name} differs from frozen ledger: {actual!r}")
        result[name] = dict(trace=trace, metrics=summarize(trace))
    return result


def simulate():
    from tripsim.fabric import Fabric
    import tripwire_spec as spec
    traces = {}
    for case, (mode, late) in CASES.items():
        fabric = Fabric(legal_sources=spec.LEGAL_SOURCES)
        src = fabric.producer("HOST_IN")
        ports = {key: fabric.port(name) for key, name in PORTS.items()}
        for key, name in PORTS.items():
            fabric.connect(name, src.name, "tap" if key == "late" and mode == "tap" else "blocking")

        def snapshot():
            return dict(free=bool(src.free()),
                        head={k: p.head()[1] if p.avail() else None for k, p in ports.items()},
                        drops={k: p.dropped for k, p in ports.items()})
        rows = []
        for n in range(CLOCKS):
            request, takes = stimulus(n, late)
            before = snapshot()
            count = src.loads
            if request is not None and src.free():
                src.load(spec.TAGS["DATA"], request)
            for key, port in ports.items():
                if takes[key] and port.avail():
                    port.take()
            fabric.commit()
            rows.append(dict(cycle=n, pre=before, request=request, take=takes,
                             accepted=src.loads == count+1, post=snapshot()))
        traces[case] = rows
    return traces
