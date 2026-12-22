"""Check that every explicit verification ID has evidence or an explanation."""
import argparse
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--json", action="store_true")
    args = cli.parse_args()
    doc = (ROOT / "docs/design/VERIFICATION.md").read_text().split("## 6.", 1)[1].split("## 7.", 1)[0]
    ids = set(re.findall(r"(?m)^(?:\| |[-] \*\*|### )((?:L[0-9]?|F)-[A-Z0-9-]+)(?=\b|\*)", doc))
    rows = json.loads((ROOT / "docs/reports/phase5_vplan.json").read_text())
    if ids != rows.keys():
        cli.error(f"missing {sorted(ids - rows.keys())}; extra {sorted(rows.keys() - ids)}")
    for check_id, row in rows.items():
        if not row["note"].strip() or row["status"] not in {"evidence", "partial", "open", "deferred"}:
            cli.error(f"invalid record for {check_id}")
        if row["status"] == "evidence" and not row["paths"]:
            cli.error(f"no evidence link for {check_id}")
        for name in row["paths"]:
            if not (ROOT / name).is_file():
                cli.error(f"missing path for {check_id}: {name}")
    if args.json:
        print(json.dumps(rows, indent=2))
    else:
        for check_id, row in sorted(rows.items()):
            print(check_id, row["status"], row["note"], *row["paths"], sep=" | ")
        print(f"{len(ids)}/{len(ids)} IDs accounted for")


if __name__ == "__main__":
    main()
