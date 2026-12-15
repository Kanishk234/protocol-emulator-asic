"""Archive-free unit controls; full byte validation requires private evidence."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import admit


class AdmissionTest(unittest.TestCase):
    def test_wrong_pin_before_read(self):
        with self.assertRaisesRegex(ValueError, "wrong historical pin"):
            admit.admit(None, None, "main")

    def test_partial_only(self):
        ident = dict(netlist_sha256="n", rtl_only_exclusions=admit.EXCLUDED)
        local = dict(source=admit.PIN, official_gds=admit.GDS, reference_receipt=admit.REFERENCE,
                     netlist_sha256="n", sdf_annotated=False, passed=18, completed_groups=admit.ADMITTED,
                     remaining_groups=admit.PENDING, rtl_only_excluded=admit.EXCLUDED)
        admit.scope(local, ident)
        for override in [dict(passed=28), dict(completed_groups=admit.ADMITTED | admit.PENDING),
                         dict(remaining_groups={}), dict(sdf_annotated=True), dict(source="another"),
                         dict(netlist_sha256="wrong"), dict(rtl_only_excluded=[])]:
            with self.subTest(override=override), self.assertRaises(ValueError):
                admit.scope(local | override, ident)

    def test_corrupt_receipt_and_links(self):
        with TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            receipt = root / "receipt.json"
            receipt.write_bytes(b"corrupt")
            with self.assertRaises(ValueError):
                admit.read(root, receipt.name, "0" * 64)
            (root / "link").symlink_to(receipt)
            (root / "alias").symlink_to(root, target_is_directory=True)
            for name in ["link", "alias/receipt.json", "../receipt.json", str(receipt)]:
                with self.subTest(name=name), self.assertRaises((ValueError, OSError)):
                    admit.read(root, name)

    def test_cases(self):
        case = '<testcase classname="module" name="test" sim_time_ns="1" time="2">{}</testcase>'
        clean = case.format("")
        expected = {"module.test": {"sim_ns": 1, "wall_sec": 2}}

        def grade(body):
            report = f"<testsuites><testsuite>{body}</testsuite></testsuites>"
            admit.cases(report, set(expected), expected)

        grade(clean)
        for altered in ["", clean * 2, clean.replace("module", "wrong"), clean.replace('"1"', '"3"'),
                        case.format("<skipped/>"), case.format("<failure/>"), case.format("<error/>"),
                        clean.replace('name="test"', 'name="test" status="skipped"')]:
            with self.subTest(altered=altered), self.assertRaises(ValueError):
                grade(altered)


if __name__ == "__main__":
    unittest.main()
