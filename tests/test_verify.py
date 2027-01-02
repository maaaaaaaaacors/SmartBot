import json
from pathlib import Path
import unittest

from smartbot.verify import VerificationInputError, verify_delivery

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


class TestVerifyDelivery(unittest.TestCase):
    def test_broken_example_catches_false_green_and_veto(self) -> None:
        raw = (EXAMPLES / "delivery_broken.json").read_text(encoding="utf-8")
        code, report = verify_delivery(raw)
        self.assertEqual(code, 1)
        self.assertEqual(report["decision"], "return_for_fix")
        codes = {i["code"] for i in report["issues"]}
        self.assertIn("header_mismatch", codes)
        self.assertIn("not_delivered", codes)
        self.assertIn("missing_evidence", codes)
        self.assertIn("missing_part", codes)
        self.assertIn("veto_violated", codes)

    def test_second_failure_escalates(self) -> None:
        data = json.loads((EXAMPLES / "delivery_broken.json").read_text(encoding="utf-8"))
        data["request"]["returns_count"] = 1
        code, report = verify_delivery(json.dumps(data))
        self.assertEqual(code, 1)
        self.assertEqual(report["decision"], "escalate")

    def test_fixed_example_passes_to_source_inspection(self) -> None:
        raw = (EXAMPLES / "delivery_fixed.json").read_text(encoding="utf-8")
        code, report = verify_delivery(raw)
        self.assertEqual(code, 0)
        self.assertEqual(report["decision"], "verify_sources")
        self.assertEqual(len(report["sources_to_inspect"]), 2)

    def test_scope_creep_part_is_flagged(self) -> None:
        data = json.loads((EXAMPLES / "delivery_fixed.json").read_text(encoding="utf-8"))
        data["delivery"]["parts"].append({
            "id": "unrequested-refactor",
            "status": "proven",
            "target": "repo",
            "action": "-",
            "evidence": {
                "kind": "artifact",
                "source": "diff.patch",
                "excerpt": "cleaned up extra files",
                "observed": "done",
            },
        })
        code, report = verify_delivery(json.dumps(data))
        self.assertEqual(code, 1)
        self.assertTrue(any(i["code"] == "unexpected_part" for i in report["issues"]))

    def test_duplicate_keys_rejected(self) -> None:
        with self.assertRaises(VerificationInputError):
            verify_delivery('{"request": {}, "request": {}}')

    def test_unhashable_mode_raises_input_error(self) -> None:
        data = json.loads((EXAMPLES / "delivery_fixed.json").read_text(encoding="utf-8"))
        data["request"]["mode"] = []
        with self.assertRaises(VerificationInputError):
            verify_delivery(json.dumps(data))


if __name__ == "__main__":
    unittest.main()
