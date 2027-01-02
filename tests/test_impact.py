from pathlib import Path
import tempfile
import unittest

from smartbot.impact import scan_impact


class TestImpactScanner(unittest.TestCase):
    def test_python_and_ts_scan_skips_secrets(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "core.py").write_text(
                "def calculate_total(x):\n    return x * 2\n", encoding="utf-8"
            )
            (root / "worker.py").write_text(
                "from core import calculate_total\ndef run():\n    return calculate_total(5)\n",
                encoding="utf-8",
            )
            (root / "ui.ts").write_text(
                "export function renderTotal() { return calculate_total(3); }\n",
                encoding="utf-8",
            )
            # Secret filename and secret content must both be excluded
            (root / "secrets_config.py").write_text(
                "def calculate_total():\n    pass\n", encoding="utf-8"
            )
            (root / "leaked.py").write_text(
                "API_KEY = 'sk-1234567890abcdefghij'\ncalculate_total(9)\n", encoding="utf-8"
            )

            res = scan_impact(root, symbol="calculate_total")
            self.assertEqual(res["files_scanned"], 3)
            self.assertEqual(res["files_skipped_safe"], 2)
            self.assertEqual(res["affected_files"], ["core.py", "ui.ts", "worker.py"])
            self.assertEqual(len(res["definitions"]), 1)
            self.assertEqual(len(res["edges"]), 2)

    def test_js_call_immediately_after_function_definition(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "app.js").write_text(
                "function hello() {}\nhello();\n", encoding="utf-8"
            )
            res = scan_impact(root, symbol="hello")
            self.assertEqual(len(res["definitions"]), 1)
            self.assertEqual(len(res["edges"]), 1)
            self.assertEqual(res["edges"][0]["line"], 2)
            self.assertEqual(res["edges"][0]["caller"], "<module>")

    def test_same_line_js_call_and_quoted_json_secret_filter(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "inline.js").write_text("function hello() {} hello();\n", encoding="utf-8")
            (root / "quoted.js").write_text(
                'const cfg = { "api_key": "1234567890abcdef" }; hello();\n', encoding="utf-8"
            )
            res = scan_impact(root, symbol="hello")
            self.assertEqual(res["files_scanned"], 1)
            self.assertEqual(res["files_skipped_safe"], 1)
            self.assertEqual(len(res["edges"]), 1)
            self.assertEqual(res["edges"][0]["caller"], "<module>")


if __name__ == "__main__":
    unittest.main()
