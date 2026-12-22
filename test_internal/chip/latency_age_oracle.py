"""Replay every standalone age-policy poll from the validated SPI trace.

The full latency scorer verifies frame contents, epochs, memory transactions,
payload accounting and release confirmations. This additional oracle verifies
eligibility decisions even on attempts that returned no batch.
"""
from copy import deepcopy
from pathlib import Path
import argparse


def verify_age(row):
    """Audit no-loss age rows. Return the count of polls and empty attempts.

    Scope is the frozen standalone age policy (direct U0 flags, no fused
    read, known finite offered count, immediate caller acceptance). Use the
    full scoreboard first for the physical and transport checks.
    """
    assert row["name"].endswith("-age")
    assert not row["fault"], "failed age rows require separate loss adjudication"
    batches = row["batches"]
    snapshots = []
    observed = []
    empty = 0
    for j, (begin, _, addr, _, reply) in enumerate(row["tx"]):
        if addr != 0x80A0:
            continue
        _, snapshot_time, flags_addr, _, flags = row["tx"][j + 1]
        assert flags_addr == 16 and not int(flags[-4:], 16) & 1
        committed = int(reply[8:12], 16)
        cursor = sum(len(batch["words"]) for batch in batches
                     if batch["delivered"] <= begin)
        pending = any(batch["delivered"] <= begin < batch["confirmed"]
                      for batch in batches)
        postcheck = any(batch["delivered"] == snapshot_time for batch in batches)
        if not pending and not postcheck:
            # Compare the call's entry time against the earliest complete
            # validation that observed its next logical sequence. In
            # particular, newer commits cannot postpone an older deadline.
            first_seen = next((t for t, c in snapshots if c > cursor), None)
            expired = first_seen is not None and begin - first_seen >= 2400
            minimum = 1 if expired else min(48, len(row["events"]) - cursor)
            ready = min(48, committed - cursor)
            assert 0 < minimum <= 48 and 0 <= ready <= 48
            batch = next((b for b in batches if b["poll"] == begin), None)
            assert (batch is not None) == (ready >= minimum), "wrong age eligibility"
            if batch is not None:
                assert len(batch["words"]) == ready
                assert batch["minimum"] == minimum, "wrong age minimum"
                # Poll completion follows the final fresh validation.
                poll_completed = batch["delivered"]
                observed_commit = next(
                    int(t[4][8:12], 16) for k, t in enumerate(row["tx"])
                    if t[2] == 0x80A0
                    and row["tx"][k + 1][1] == poll_completed
                )
            else:
                poll_completed = snapshot_time
                observed_commit = committed
                empty += 1
            observed.append([begin, minimum, cursor, poll_completed, observed_commit])
            # The observation before payload is complete before the read
            # returns. It may already cover part of the next batch.
        snapshots.append((snapshot_time, committed))
    assert observed == row["polls"], "missing or inaccurate age poll events"
    return len(observed), empty


def mutation_controls(row):
    """Exercise deadline restart and unsuccessful-poll evidence vetoes."""
    delivered = {batch["delivered"] for batch in row["batches"]}
    empty_index = next(i for i, poll in enumerate(row["polls"])
                       if poll[3] not in delivered)
    age_index = next(i for i, batch in enumerate(row["batches"])
                     if batch["minimum"] == 1 and batch["start"] > 0)

    def omit_empty(mutant):
        mutant["polls"] = [p for p in mutant["polls"] if p[3] in delivered]

    def corrupt_empty(mutant):
        # The batch list is unchanged, a check limited to delivery misses it.
        mutant["polls"][empty_index][1] = 1
        mutant["polls"][empty_index][2] += 1
        mutant["polls"][empty_index][4] += 1

    def reset_deadline(mutant):
        # Falsely treat a newer observation as a fresh age deadline.
        batch = mutant["batches"][age_index]
        minimum = min(48, len(mutant["events"]) - batch["start"])
        assert minimum > batch["minimum"]
        batch["minimum"] = minimum
        poll = next(p for p in mutant["polls"] if p[3] == batch["delivered"])
        poll[1] = minimum

    for name, mutate in (
        ("omitted empty polls", omit_empty),
        ("corrupt empty poll", corrupt_empty),
        ("deadline restarted on later observation", reset_deadline),
    ):
        mutant = deepcopy(row)
        mutate(mutant)
        try:
            verify_age(mutant)
        except AssertionError:
            print("REJECTED", name)
        else:
            raise AssertionError(f"age oracle accepted corruption: {name}")


if __name__ == "__main__":
    # Local import avoids a cycle when latency_score calls verify_age.
    from latency_score import load, measure

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ledgers", type=Path, nargs="+")
    parser.add_argument("--mutations", action="store_true",
                        help="run controls on each supplied sparse age row")
    args = parser.parse_args()
    for path in args.ledgers:
        row = load(path)
        measure(row)
        count, empty = verify_age(row)
        print(f"{path}: {count} audited polls, {empty} empty")
        if args.mutations and row["name"] == "sparse-age":
            mutation_controls(row)
