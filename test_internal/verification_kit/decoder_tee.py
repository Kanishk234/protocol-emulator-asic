#!/usr/bin/env python3
"""Private serial decoder observer with a bounded content-addressed artifact store."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

MAX_BYTES = 65536
MAX_CALLS = 12
MAX_RECORD_BYTES = 2048


def bounded(path, limit=MAX_BYTES):
    if path.resolve() != path.absolute() or not path.is_file():
        raise ValueError("expected regular local file")
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError("decoder artifact too large")
    return data


def records(data):
    """Validate exact JSONL framing before append, qualification and replay."""
    if not data.endswith(b"\n") or len(data) > MAX_CALLS * MAX_RECORD_BYTES:
        raise ValueError("missing LF or oversized decoder ledger")
    lines = data[:-1].split(b"\n")
    if len(lines) > MAX_CALLS:
        raise ValueError("too many decoder calls")

    def unique(items):
        if len(items) != len(dict(items)):
            raise ValueError("duplicate decoder record key")
        return dict(items)

    rows = []
    for line in lines:
        if not line or len(line) + 1 > MAX_RECORD_BYTES or line.strip() != line:
            raise ValueError("blank, padded or oversized decoder record")
        row = json.loads(line.decode("utf-8"), object_pairs_hook=unique)
        if not isinstance(row, dict) or set(row) != {
                "args", "exit", "input_bytes", "input_sha256", "output_bytes", "output_sha256",
                "launcher_sha256"}:
            raise ValueError("malformed decoder record")
        rows.append(row)
    return rows


def store(folder, kind, data):
    if not 0 < len(data) <= MAX_BYTES:
        raise ValueError("empty or oversized artifact")
    key = hashlib.sha256(data).hexdigest()
    path = folder / (key + kind)
    if folder.resolve() != folder.absolute():
        raise ValueError("redirected artifact directory")
    folder.mkdir(mode=0o700, exist_ok=True)
    try:
        with path.open("xb") as stream:
            stream.write(data)
        path.chmod(0o400)
    except FileExistsError:
        if bounded(path) != data:
            raise ValueError("artifact hash collision or drift")
    return key


def _limit():
    # Fresh single-threaded observer, Linux/POSIX only. Do not uncap an
    # existing host limit. One extra byte lets us detect rather than truncate.
    import resource
    soft, hard = resource.getrlimit(resource.RLIMIT_FSIZE)
    ceiling = min([MAX_BYTES + 1] + [x for x in (soft, hard) if x != resource.RLIM_INFINITY])
    resource.setrlimit(resource.RLIMIT_FSIZE, (ceiling, ceiling))


def decode(command, **kwargs):
    with tempfile.TemporaryFile() as sink:
        result = subprocess.run(command, stdout=sink, preexec_fn=_limit, **kwargs)
        sink.seek(0)
        result.stdout = sink.read(MAX_BYTES + 1)
        if len(result.stdout) > MAX_BYTES:
            raise ValueError("decoder output too large")
        return result


def main():
    real = Path(os.environ["TRIPWIRE_REAL_DECODER"])
    record = Path(os.environ["TRIPWIRE_DECODE_LOG"])
    folder = record.parent / "decoder-blobs"
    argv = sys.argv[1:]
    if len(argv) != 8 or argv[::2] != ["-i", "-I", "-P", "-A"] or argv[3] != "vcd":
        raise ValueError("unexpected decoder interface")
    source = Path(argv[1])
    if source.name != argv[1] or len(json.dumps(argv)) > 512:
        raise ValueError("expected local VCD and bounded arguments")
    if record.is_symlink():
        raise ValueError("redirected decoder ledger")
    previous = bounded(record, MAX_CALLS * MAX_RECORD_BYTES) if record.exists() else None
    if previous is not None and len(records(previous)) >= MAX_CALLS:
        raise ValueError("too many decoder calls")
    raw = bounded(source)
    # Store before invocation: the next upstream iteration reuses this filename.
    captured = store(folder, ".vcd", raw)
    result = decode([str(real), *argv], timeout=45)
    if bounded(source) != raw:
        raise ValueError("decoder input changed during invocation")
    if result.stdout:
        store(folder, ".stdout", result.stdout)
    row = {"args": argv, "exit": result.returncode, "input_bytes": len(raw),
           "input_sha256": captured, "output_bytes": len(result.stdout),
           "output_sha256": hashlib.sha256(result.stdout).hexdigest(),
           "launcher_sha256": hashlib.sha256(real.read_bytes()).hexdigest()}
    line = json.dumps(row) + "\n"
    encoded = line.encode("utf-8")
    records((previous or b"") + encoded)
    if previous is not None and bounded(record, MAX_CALLS * MAX_RECORD_BYTES) != previous:
        raise ValueError("decoder ledger changed during invocation")
    with record.open("xb" if previous is None else "ab") as stream:
        stream.write(encoded)
    sys.stdout.buffer.write(result.stdout)
    return result.returncode


if __name__ == "__main__":
    sys.exit(main())
