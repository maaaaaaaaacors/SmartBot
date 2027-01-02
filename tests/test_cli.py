import io
import json
from pathlib import Path
import tempfile
import unittest
from contextlib import redirect_stdout

from smartbot.cli import main

ROOT = Path(__file__).resolve().parent.parent


class TestCLI(unittest.TestCase):
    def _run(self, *args: str) -> tuple[int, dict]:
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = main(list(args))
        return code, json.loads(buf.getvalue())

    def test_doctor_and_install_skills(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "sb"
            skills_dest = Path(tmp) / "skills"

            code, doc = self._run("--home", str(home), "doctor")
            self.assertEqual(code, 0)
            self.assertEqual(len(doc["bundled_skills"]), 4)

            code2, inst = self._run("--home", str(home), "install-skills", "--dir", str(skills_dest))
            self.assertEqual(code2, 0)
            self.assertEqual(len(inst["installed"]), 4)
            self.assertTrue((skills_dest / "smartbot-verify" / "SKILL.md").is_file())

    def test_end_to_end_lessons_and_verify(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "sb"
            sample = ROOT / "examples" / "lesson_sample.json"
            code, rec = self._run("--home", str(home), "lessons", "record", "--file", str(sample))
            self.assertEqual(code, 0)
            self.assertEqual(rec["topic"], "batch-delivery-count")

            code_v, rep_v = self._run(
                "--home", str(home), "verify", "--file", str(ROOT / "examples" / "delivery_fixed.json")
            )
            self.assertEqual(code_v, 0)
            self.assertEqual(rep_v["decision"], "verify_sources")

    def test_demo_works_in_en_and_pt(self) -> None:
        for lang in ("en", "pt"):
            code, out = self._run("demo", "--lang", lang)
            self.assertEqual(code, 0, out)
            self.assertEqual(out["broken_delivery"]["exit_code"], 1)
            self.assertEqual(out["broken_delivery"]["issue_count"], 6)
            self.assertEqual(out["fixed_delivery"]["exit_code"], 0)
            self.assertEqual(len(out["fixed_delivery"]["sources_to_inspect"]), 2)


if __name__ == "__main__":
    unittest.main()
