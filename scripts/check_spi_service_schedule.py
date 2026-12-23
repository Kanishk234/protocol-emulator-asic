"""Screen a declared mode-0 SPI service schedule against the scoped digital proof."""
import argparse
import json
from pathlib import Path


def check_schedule(schedule):
    """Check declared clocks, not actual signals or firmware behavior."""
    if type(schedule) is not dict or set(schedule) != {"continuous_host_out_drain", "bytes"}:
        raise ValueError("expected continuous_host_out_drain and bytes")
    if schedule["continuous_host_out_drain"] is not True:
        raise ValueError("the proof requires continuous HOST_OUT drain")
    transfers = schedule["bytes"]
    if type(transfers) is not list or not transfers:
        raise ValueError("declare at least one complete byte")
    previous_end = None
    for index, item in enumerate(transfers, 1):
        fields = {"publication", "first_sample", "phases", "tail", "gap", "complete", "partial_abort"}
        if type(item) is not dict or set(item) != fields:
            raise ValueError(f"byte {index}: invalid fields")
        if item["complete"] is not True or item["partial_abort"] is not False:
            raise ValueError(f"byte {index}: partial-byte abort is outside the proof")
        for key in ("publication", "first_sample", "tail", "gap"):
            if type(item[key]) is not int or item[key] < 0:
                raise ValueError(f"byte {index}: invalid {key}")
        phases = item["phases"]
        if type(phases) is not list or len(phases) != 15 or any(type(x) is not int or x < 2 for x in phases):
            raise ValueError(f"byte {index}: expected 8 high and 7 intervening low phases of at least two clocks")
        if item["first_sample"] - item["publication"] < 8:
            raise ValueError(f"byte {index}: insufficient publication-to-sample setup")
        if item["tail"] < 5 or item["gap"] < 5:
            raise ValueError(f"byte {index}: insufficient tail or gap")
        if previous_end is not None and item["publication"] < previous_end:
            raise ValueError(f"byte {index}: publication overlaps preceding tail/gap")
        previous_end = item["first_sample"] + sum(phases) + item["tail"] + item["gap"]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("schedule", type=Path)
    args = parser.parse_args(argv)
    try:
        check_schedule(json.loads(args.schedule.read_text()))
    except (ValueError, OSError) as exc:
        parser.exit(1, f"Outside declared envelope: {exc}\n")
    print("Declared schedule passed the numeric screen; no wire behavior was measured.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
