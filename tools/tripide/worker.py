"""Execute one IDE request in a bounded child process."""

import json
import sys

from tripc import TrwError
from tripide.experiments import run

MEMORY_LIMIT = 512 * 1024 * 1024


def main():
    if sys.platform.startswith("linux"):
        import resource

        _, hard = resource.getrlimit(resource.RLIMIT_AS)
        cap = MEMORY_LIMIT if hard == resource.RLIM_INFINITY else min(MEMORY_LIMIT, hard)
        resource.setrlimit(resource.RLIMIT_AS, (cap, hard))

    payload = json.load(sys.stdin)
    try:
        result = run(payload["session"], simulate=payload["simulate"])
    except MemoryError:
        result = {"error": "This run exceeded the IDE memory limit."}
    except (ValueError, TrwError) as exc:
        result = {"error": str(exc)}
    json.dump(result, sys.stdout)


if __name__ == "__main__":
    main()
