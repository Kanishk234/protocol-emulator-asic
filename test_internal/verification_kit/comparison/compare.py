"""Compare pinned synthetic controls, not TRIPWIRE design or signoff evidence."""
import argparse
from decimal import Context, Decimal, ROUND_HALF_EVEN, localcontext
from hashlib import sha256
import json
from pathlib import Path
import re

ARMS = ("baseline", "candidate")
GATES = ("correctness", "timing", "signoff")
LABEL = "synthetic controls only; not chip results or signoff"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def exact(obj, keys):
    require(type(obj) is dict and obj.keys() == set(keys), "wrong fields")


def token(value):
    require(type(value) is str and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_./:+-]{0,127}", value),
            "invalid label")


def strict_dict(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "duplicate key")
    return result


def invalid_number(_):
    raise ValueError("invalid number")


def checked_file(path, pin, raw=False):
    require(type(pin) is str and re.fullmatch("[0-9a-f]{64}", pin), "invalid checksum")
    require(not path.is_symlink() and path.is_file(), "missing or linked " + path.name)
    with path.open("rb") as f:
        data = f.read(1_048_577)
    require(0 < len(data) <= 1_048_576 and sha256(data).hexdigest() == pin,
            "size or checksum mismatch: " + path.name)
    if not raw:
        return json.loads(data.decode("utf-8"), object_pairs_hook=strict_dict,
                          parse_float=Decimal, parse_constant=invalid_number)


def check_contract(plan):
    exact(plan, ("schema", "variable", "arms", "context", "metrics"))
    require(plan["schema"] == "fixture-comparison/v1", "not a fixture plan")
    token(plan["variable"])
    exact(plan["arms"], ARMS)
    for record in plan["arms"].values():
        exact(record, ("setting", "source_sha256", "receipt_sha256"))
        token(record["setting"])
    for field in ("source_sha256", "setting"):
        require(plan["arms"]["baseline"][field] != plan["arms"]["candidate"][field],
                "experiment must change " + field)
    ctx = plan["context"]
    exact(ctx, ("workload_sha256", "seed", "tool", "runtime", "clock_hz",
                "start_inclusive", "stop_exclusive", "scope"))
    for key in ("seed", "clock_hz", "start_inclusive", "stop_exclusive"):
        require(type(ctx[key]) is int and 0 <= ctx[key] < 2**64, "invalid " + key)
    require(ctx["clock_hz"] and ctx["start_inclusive"] < ctx["stop_exclusive"], "bad window/clock")
    for key in ("tool", "runtime", "scope"):
        token(ctx[key])
    metrics = plan["metrics"]
    require(type(metrics) is dict and 0 < len(metrics) <= 64, "invalid metric roster")
    for key, spec in metrics.items():
        token(key)
        exact(spec, ("unit", "denominator", "prefer"))
        token(spec["unit"])
        token(spec["denominator"])
        require(spec["prefer"] in ("higher", "lower"), "invalid direction")


def check_arm(plan, arm, row):
    expected = plan["arms"][arm]
    exact(row, ("arm", "status", "source", "context", "gates", "metrics"))
    require(row["arm"] == arm, "wrong arm")
    require(row["status"] in ("complete", "not-run", "blocked", "missing", "timeout",
                              "unsupported", "fail"), arm + " invalid status")
    require(row["status"] == "complete", arm + " status: " + row["status"])
    ctx = row["context"]
    require(ctx == plan["context"] and all(type(ctx[k]) is type(v)
            for k, v in plan["context"].items()), arm + " context mismatch")
    source = row["source"]
    require(type(source) is dict and source.get(plan["variable"]) == expected["setting"],
            arm + " wrong experiment setting")
    for name, value in source.items():
        token(name)
        token(value)
    encoded = json.dumps(source, sort_keys=True, separators=(",", ":")).encode()
    require(sha256(encoded).hexdigest() == expected["source_sha256"], arm + " source mismatch")
    require(type(row["gates"]) is dict and row["gates"].keys() == set(GATES),
            arm + " missing or unexpected gate")
    for gate, status in row["gates"].items():
        require(status in ("pass", "fail"), arm + " unavailable gate: " + gate)
    exact(row["metrics"], plan["metrics"])
    for name, spec in plan["metrics"].items():
        metric = row["metrics"][name]
        exact(metric, ("unit", "denominator", "value"))
        require(all(metric[k] == spec[k] for k in ("unit", "denominator")),
                arm + " metric definition mismatch: " + name)
        raw = metric["value"]
        require(type(raw) in (int, Decimal), "invalid numeric type")
        n = Decimal(raw)
        require(n.is_finite() and n >= 0 and len(n.as_tuple().digits) <= 32
                and -100 <= n.as_tuple().exponent <= 100, "invalid or unbounded metric")


def deltas(specs, a, b):
    changes, better, worse = {}, [], []
    for name, spec in specs.items():
        old, new = (Decimal(run["metrics"][name]["value"]) for run in (a, b))
        # Aligning two 32-digit nonnegative coefficients at exponent -100
        # costs at most 200 extra digits. The exact difference thus has
        # <=232 digits; scaling by 100 needs <=234. Round only the division.
        with localcontext(Context(prec=240, rounding=ROUND_HALF_EVEN)) as ctx:
            diff = new - old
            numerator = 100 * diff
            ctx.prec = 12
            relative = str(numerator / old) if old else None
        changes[name] = dict(spec, baseline=str(old), candidate=str(new),
                             delta=str(diff), relative_pct=relative)
        if diff:
            (better if (diff > 0) == (spec["prefer"] == "higher") else worse).append(name)
    relation = ("tradeoff" if better and worse else "candidate_dominates" if better
                else "baseline_dominates" if worse else "equal")
    return dict(pareto=relation, improved=better, regressed=worse, metrics=changes)


def compare(folder, pin):
    result = {"scope": LABEL, "required_gates": list(GATES), "status": "no_comparison"}
    try:
        require(not folder.is_symlink(), "linked bundle")
        plan = checked_file(folder / "manifest.json", pin)
        check_contract(plan)
        checked_file(folder / "workload.txt", plan["context"]["workload_sha256"], raw=True)
        result.update(manifest_sha256=pin, experiment=plan["variable"], context=plan["context"],
                      arms=plan["arms"])
        rows = {}
        for arm in ARMS:
            row = checked_file(folder / (arm + ".json"), plan["arms"][arm]["receipt_sha256"])
            check_arm(plan, arm, row)
            rows[arm] = row
        a, b = rows["baseline"], rows["candidate"]
        require(a["source"].keys() == b["source"].keys() and
                {k for k in a["source"] if a["source"][k] != b["source"][k]} == {plan["variable"]},
                "unexpected source changes")
        result["gates"] = {arm: row["gates"] for arm, row in rows.items()}
        failed = [arm + ":" + gate for arm in ARMS for gate in GATES
                  if rows[arm]["gates"][gate] == "fail"]
        if failed:
            return dict(result, status="gate_failure", failed=failed)
        return dict(result, status="compared", **deltas(plan["metrics"], a, b))
    except (ValueError, OSError, ArithmeticError, RecursionError) as exc:
        result["reason"] = str(exc) if type(exc) is ValueError else "unreadable or invalid input"
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--pin", required=True, help="trusted SHA-256 of exact manifest bytes")
    args = parser.parse_args()
    report = compare(args.folder, args.pin)
    print(json.dumps(report, sort_keys=True, allow_nan=False))
    return {"compared": 0, "gate_failure": 1, "no_comparison": 2}[report["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
