import io
from html import unescape
import json
from pathlib import Path
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch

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


    def _verify(self, raw: str, *args: str) -> tuple[int, str]:
        buf = io.StringIO()
        with patch("sys.stdin", io.StringIO(raw)), redirect_stdout(buf):
            code = main(["verify", *args])
        return code, buf.getvalue()

    def test_verify_format_preserves_json_and_exit_codes(self) -> None:
        fixed = (ROOT / "examples" / "delivery_fixed.json").read_text(encoding="utf-8")
        broken = (ROOT / "examples" / "delivery_broken.json").read_text(encoding="utf-8")
        for raw, expected in [(fixed, 0), (broken, 1), ("{", 2), ("{}", 2)]:
            with self.subTest(expected=expected, raw=raw[:10]):
                code, default = self._verify(raw)
                self.assertEqual(code, expected)
                self.assertEqual(self._verify(raw, "--format", "json"), (code, default))
                md_code, md = self._verify(raw, "--format", "md")
                self.assertEqual(md_code, expected)
                self.assertIn("# Verification report", md)
                if code == 2:
                    self.assertIn("**Error:**", md)
                else:
                    self.assertIn(f"`{json.loads(default)['decision']}`", md)

    def test_verify_markdown_sources_and_issues(self) -> None:
        fixed = ROOT / "examples" / "delivery_fixed.json"
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = main(["verify", "--format", "md", "--file", str(fixed)])
        self.assertEqual(code, 0)
        md = buf.getvalue()
        self.assertIn("## Sources to inspect", md)
        self.assertIn("| Part ID | Evidence kind | Source | Excerpt | Criterion |", md)
        self.assertIn("unit-tests | test |", md)
        self.assertIn("All unit tests pass", md)
        self.assertIn("Open each declared primary source", md)
        raw = (ROOT / "examples" / "delivery_broken.json").read_text(encoding="utf-8")
        payload = json.loads(raw)
        payload["request"]["returns_count"] = 1
        code, md = self._verify(json.dumps(payload), "--format", "md")
        self.assertEqual(code, 1)
        self.assertIn("`escalate`", md)
        self.assertIn("## Issues", md)
        self.assertIn("| Location | Code | Detail |", md)
        self.assertIn("Escalate to human owner", md)
        self.assertNotIn("## Sources to inspect", md)

    def test_verify_markdown_escapes_untrusted_values(self) -> None:
        raw = (ROOT / "examples" / "delivery_fixed.json").read_text(encoding="utf-8")
        payload = json.loads(raw)
        evidence = payload["delivery"]["parts"][0]["evidence"]
        evidence["source"] = r"a|b\c [link](https://example.test) <img> &"
        evidence["excerpt"] = "`code` **bold** @user #123 café"
        code, md = self._verify(json.dumps(payload), "--format", "md")
        self.assertEqual(code, 0)
        row = next(line for line in md.splitlines() if line.startswith("| unit-tests"))
        self.assertEqual(row.count("|"), 6)
        self.assertNotIn("<img>", row)
        self.assertNotIn("[link]", row)
        self.assertNotIn("**bold**", row)
        self.assertNotIn("@user", row)
        self.assertNotIn("https://", row)
        self.assertIn("café", row)
        self.assertIn(evidence["source"], unescape(row))
        self.assertIn(evidence["excerpt"], unescape(row))
        payload["delivery"]["owner"] = evidence["source"]
        code, md = self._verify(json.dumps(payload), "--format", "md")
        self.assertEqual(code, 1)
        issue = next(line for line in md.splitlines() if line.startswith("| delivery"))
        self.assertEqual(issue.count("|"), 4)
        self.assertIn(evidence["source"], unescape(issue))
        self.assertNotIn("<img>", issue)
        # Invalid input can contain control characters in duplicate JSON keys.
        key = json.dumps("\n# heading")
        code, md = self._verify("{" + key + ": 0, " + key + ": 1}", "--format", "md")
        self.assertEqual(code, 2)
        self.assertIn("duplicate JSON key", md)
        self.assertNotIn("\n# heading", md)

    def test_verify_invalid_format_is_argparse_error(self) -> None:
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as cm:
            main(["verify", "--format", "csv"])
        self.assertEqual(cm.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
