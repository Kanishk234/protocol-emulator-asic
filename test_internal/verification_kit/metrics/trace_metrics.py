"""Aggregate a versioned *normalized* fabric trace, not simulator-specific logs."""
from collections import Counter
import json
from pathlib import Path
import sys


def summarize(trace):
    if trace.get("schema") != "tripwire.fabric.v1":
        raise ValueError("unknown trace schema")
    start, stop = trace["start"], trace["stop"]
    if type(start) is not int or type(stop) is not int or not 0 <= start < stop:
        raise ValueError("invalid half-open cycle window")
    if trace["boundary"] != "drained":
        raise ValueError("v1 requires a drained trace at both window boundaries")
    rows = trace["events"]
    if not isinstance(rows, list):
        raise ValueError("events must be a list")
    accepted, seen, delivered, misses = {}, set(), set(), set()
    counts = Counter()
    latencies = []
    last_cycle = start
    for event in rows:
        cycle, kind, token = event["cycle"], event["kind"], event["token"]
        if type(cycle) is not int or not last_cycle <= cycle < stop:
            raise ValueError("unordered or out-of-window cycle")
        last_cycle = cycle
        if not isinstance(token, str) or not token:
            raise ValueError("invalid token")
        if kind in ("accept", "reject"):
            if token in seen:
                raise ValueError("duplicate offer outcome")
            seen.add(token)
            if kind == "accept":
                routes = event["subscribers"]
                if not isinstance(routes, dict) or not routes or any(
                    not isinstance(s, str) or not s or m not in ("block", "tap")
                    for s, m in routes.items()
                ):
                    raise ValueError("invalid subscriber contract")
                accepted[token] = (cycle, routes)
        elif kind in ("take", "miss"):
            start_cycle, routes = accepted.get(token, (None, {}))
            subscriber = event["subscriber"]
            pair = (token, subscriber)
            if subscriber not in routes or pair in delivered or pair in misses:
                raise ValueError("invalid or repeated subscriber outcome")
            if kind == "miss":
                if routes[subscriber] != "tap":
                    raise ValueError("blocked-route miss violates v1 contract")
                misses.add(pair)
            else:
                delivered.add(pair)
                latencies.append(cycle - start_cycle)
        else:
            raise ValueError("unknown event type")
        counts[kind] += 1
    offered = len(seen)
    expected = sum(len(subs) for _, subs in accepted.values())
    if len(delivered) + len(misses) != expected:
        raise ValueError("trace is not drained: subscriber outcomes are unresolved")
    latencies.sort()
    pct95 = latencies[(95 * len(latencies) + 99) // 100 - 1] if latencies else None
    return {
        "evidence": "trace-derived, not silicon measurement",
        "cycles": stop - start,
        "offers": offered,
        "accepted": counts["accept"],
        "rejected": counts["reject"],
        "offer_rejection_rate": counts["reject"] / offered if offered else None,
        "subscriber_opportunities": expected,
        "takes": len(delivered),
        "tap_misses": len(misses),
        "subscriber_delivery_loss_rate": len(misses) / expected if expected else None,
        "takes_per_cycle": len(delivered) / (stop - start),
        "take_latency_cycles": {"p95_nearest_rank": pct95, "max": max(latencies) if latencies else None},
    }


if __name__ == "__main__":
    print(json.dumps(summarize(json.loads(Path(sys.argv[1]).read_text())), indent=2))
