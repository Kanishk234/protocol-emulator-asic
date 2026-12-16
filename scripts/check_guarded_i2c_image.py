"""Opt-in adoption gate for the built-in STOP-recovery EEPROM image."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from tripc import compile_file  # noqa: E402


def check_image(path: Path) -> bool:
    candidate = json.loads(path.read_text())
    expected, _ = compile_file(ROOT / "programs/i2c_target_eeprom_guard.trw")
    # Normalize exactly as the compiler's JSON output does. Keep structural
    # equality type-sensitive (e.g. true must not be mistaken for integer 1).
    return json.dumps(candidate, sort_keys=True) == json.dumps(expected, sort_keys=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    args = parser.parse_args(argv)
    try:
        accepted = check_image(args.image)
    except (ValueError, OSError) as exc:
        parser.exit(2, f"Invalid image: {exc}\n")
    if not accepted:
        parser.exit(1, "Image differs from the built-in guarded EEPROM profile.\n")
    print("Image matches the built-in guarded EEPROM profile (identity only).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
