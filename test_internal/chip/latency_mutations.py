"""Demonstrate that the offline scoreboard rejects corrupted saved ledgers."""
from copy import deepcopy
import argparse
from pathlib import Path

from latency_score import load, measure


def replace_tail(tx, value):
    tx[4] = tx[4][:-4] + f"{value:04x}"


def cases(row):
    data = row["tx"]
    p = next(i for i,t in enumerate(data) if 0x8020 <= t[2] < 0x80a0)
    # Require the stock detailed P1 fixture as the mutation source.
    assert row["name"] == "p1-stock" and row["memory"]
    yield "wrong payload response", lambda a: replace_tail(a["tx"][p], 0)
    yield "wrong post-payload epoch", lambda a: replace_tail(a["tx"][p+1], 772)
    yield "unreported post-read loss", lambda a: replace_tail(a["tx"][p+2], 1)
    yield "duplicate/reordered delivery", lambda a: a["batches"][1].update(start=0)
    yield "premature SDK delivery", lambda a: a["batches"][0].update(
        delivered=a["batches"][0]["delivered"]-1000)
    yield "fabricated release confirmation", lambda a: a["batches"][-1].update(
        confirmed=a["batches"][-1]["confirmed"]+300)
    yield "missing SRAM trace", lambda a: a["memory"].clear()
    yield "missing poll trace", lambda a: a["polls"].clear()
    p_read = next(i for i, m in enumerate(row["memory"]) if not m[4])
    yield "late SRAM read return", lambda a: a["memory"][p_read].__setitem__(
        5, a["memory"][p_read][5]+1)
    yield "starved SRAM grant", lambda a: a["memory"][p_read].__setitem__(
        1, a["memory"][p_read][1]-4)
    yield "missing committed payload", lambda a: a["writes"].pop(0)
    yield "spurious arm write", lambda a: a["writes"].append([9999999,162,771])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ledger",type=Path)
    row = load(parser.parse_args().ledger)
    measure(row)
    passed = 0
    for name, change in cases(row):
        altered = deepcopy(row)
        change(altered)
        try:
            measure(altered)
        except (AssertionError, KeyError):
            print("REJECTED", name)
            passed += 1
        else:
            raise AssertionError(f"corruption accepted: {name}")
    print(f"{passed}/{passed} deliberate ledger corruptions rejected")


if __name__ == "__main__":
    main()
