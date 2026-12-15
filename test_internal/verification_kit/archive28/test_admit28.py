"""Small archive-free controls. Not a substitute for the external receipt."""
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import admit28 as gate


class Controls(unittest.TestCase):
    def test_identity_before_read(self):
        for pin, backend in [("main", gate.BACKEND), (gate.PIN, "Verilator")]:
            with self.assertRaisesRegex(ValueError, "wrong pin or backend"):
                gate.admit(None, None, None, None, pin, backend)

    def test_memory(self):
        row = dict(group="memory", passed=[["m", "test"]], count=1, excluded_rtl_only=gate.EXCLUDED)
        observed = {"m.test": {"sim_ns": 1, "wall_sec": 2}}
        case = '<testcase classname="m" name="test" sim_time_ns="1" time="2">{}</testcase>'
        clean = case.format("")
        exc = ('<testcase classname="test_ack_path" name="test_ack_entry_path" sim_time_ns="0">'
               '<skipped/></testcase>')

        def check(body):
            gate.cases(f"<testsuites><testsuite>{body}</testsuite></testsuites>", row, observed)

        check(clean + exc)
        for altered in [clean, exc, clean * 2 + exc, clean + exc * 2, clean + exc.replace("<skipped/>", ""),
                        clean + exc.replace("<skipped/>", "<skipped/><error/>"),
                        case.format("<skipped/>") + exc, case.format("<failure/>") + exc,
                        clean.replace('name="test"', 'name="wrong"') + exc]:
            with self.subTest(body=altered), self.assertRaises(ValueError):
                check(altered)

    def test_manifest(self):
        def digest(data):
            return hashlib.sha256(data).hexdigest()

        with TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            seal = root / "seal"
            data = b"good"
            f = root / "test"
            f.write_bytes(data)
            line = (digest(data) + "  test\n").encode()
            seal.write_bytes(line)
            gate.manifest(root, "seal", digest(line))
            f.write_bytes(b"modified")
            with self.assertRaises(ValueError):
                gate.manifest(root, "seal", digest(line))
            f.write_bytes(data)
            seal.write_bytes(line * 2)
            with self.assertRaises(ValueError):
                gate.manifest(root, "seal", digest(line))
            with self.assertRaisesRegex(ValueError, "duplicate"):
                gate.manifest(root, "seal", digest(line * 2))
            (root / "alias").symlink_to(f)
            with self.assertRaises(OSError):
                gate.read(root, "alias")
            with self.assertRaises(ValueError):
                gate.read(root, "../test")

    def test_unexpected_slot(self):
        with TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            replay = root / gate.BUILD
            replay.mkdir(parents=True)
            (replay / "receipt_unknown.json").write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError, "unknown result slot"):
                gate.slots(root, 18, {})


if __name__ == "__main__":
    unittest.main()
