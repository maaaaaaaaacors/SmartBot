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

    def test_go_definitions_and_scopes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "main.go").write_text(
                "package main\n"
                "func total[T any](x T) T { return x }\n"
                "type Counter struct {}\n"
                "func (c *Counter) total(x int) int { return x }\n"
                "func run(c *Counter) {\n"
                "  total[int](1)\n"
                "  c.total(2)\n"
                "  if true { total(3) }\n"
                "  f := func() { total(4) }; f()\n"
                "}\n"
                "var last = total(5)\n", encoding="utf-8"
            )
            res = scan_impact(root, symbol="total")
            self.assertEqual(res["files_scanned"], 1)
            self.assertEqual(res["definitions"], [
                {"file": "main.go", "line": 2, "symbol": "total"},
                {"file": "main.go", "line": 4, "symbol": "total"},
            ])
            self.assertEqual([(e["line"], e["caller"]) for e in res["edges"]],
                             [(6, "run"), (7, "run"), (8, "run"), (9, "run"), (11, "<module>")])

    def test_go_ignores_literals_comments_and_interface_signatures(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "types.go").write_text(
                "package main\n"
                "type Runner interface { run() int }\n"
                "func declared() int\n"
                "func makeThing() struct { x int } {\n"
                "  // run() { }\n"
                "  /* run()\n  func fake() {} */\n"
                '  _ = "run() }"\n'
                "  _ = `run() {\n  func alsoFake(){}`\n"
                "  _ = '}'\n"
                "  run()\n"
                "  return struct { x int } { x: 1 }\n"
                "}\n", encoding="utf-8"
            )
            report = scan_impact(root)
            self.assertEqual([d["symbol"] for d in report["definitions"]], ["declared", "makeThing"])
            self.assertEqual([(e["target"], e["caller"], e["line"]) for e in report["edges"]],
                             [("run", "makeThing", 12)])

    def test_go_multiline_generic_method_and_module_call(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "generic.go").write_text(
                "package main\n"
                "type Box[T any] struct { value T }\n"
                "func (b *Box[T]) apply(\n"
                "  fn func(T) T,\n"
                ") (out T) {\n"
                "  return fn(b.value)\n"
                "}\n"
                "func collect[T interface { ~int }](v T) T { return v }\n"
                "func run() { collect[int](1); collect(2) }\n"
                "var x = collect(3)\n", encoding="utf-8"
            )
            report = scan_impact(root)
            self.assertEqual([d["symbol"] for d in report["definitions"]], ["apply", "collect", "run"])
            self.assertEqual([(e["target"], e["caller"], e["line"]) for e in report["edges"]],
                             [("fn", "apply", 6), ("collect", "run", 9),
                              ("collect", "run", 9), ("collect", "<module>", 10)])

    def test_go_sensitive_binary_and_symlink_files_are_skipped(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "safe.go").write_text("package main\nfunc run() {}\n", encoding="utf-8")
            (root / "token.go").write_text("package main\nfunc run() {}\n", encoding="utf-8")
            (root / "leaked.go").write_text(
                'package main\nvar api_key = "synthetic-fake-key"\nfunc run() {}\n', encoding="utf-8"
            )
            (root / "binary.go").write_bytes(b"\x00func run() {}")
            try:
                (root / "linked.go").symlink_to(root / "safe.go")
            except (OSError, NotImplementedError):
                symlinks = 0
            else:
                symlinks = 1
            report = scan_impact(root, symbol="run")
            self.assertEqual(report["files_scanned"], 1)
            self.assertEqual(report["files_skipped_safe"], 3 + symlinks)
            self.assertEqual(report["affected_files"], ["safe.go"])


if __name__ == "__main__":
    unittest.main()
