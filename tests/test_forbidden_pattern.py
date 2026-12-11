import contextlib
import io
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from hooks.forbidden_pattern import main


class ForbiddenPatternTest(unittest.TestCase):
    def run_hook(self, content, *args):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "input.txt"
            path.write_bytes(content)
            output = io.StringIO()
            with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
                result = main([*args, str(path)])
            return result, output.getvalue()

    def test_case_insensitive(self):
        result, output = self.run_hook(b"SECRET", "-f", "secret")
        self.assertEqual(result, 1)
        self.assertNotIn("SECRET", output)

    def test_no_match(self):
        self.assertEqual(self.run_hook(b"hello", "-f", "secret")[0], 0)

    def test_multiple_patterns(self):
        result, output = self.run_hook(b"one two", "-f", "one", "-f", "two")
        self.assertEqual(result, 1)
        self.assertIn("2 forbidden", output)

    def test_environment_expansion(self):
        with patch.dict(os.environ, {"HOOK_TEST": "confidential"}):
            result, output = self.run_hook(b"confidential", "-f", "${HOOK_TEST}")
        self.assertEqual(result, 1)
        self.assertNotIn("confidential", output)

    def test_binary(self):
        self.assertEqual(self.run_hook(b"secret\0", "-f", "secret")[0], 0)

    def test_invalid_utf8(self):
        self.assertEqual(self.run_hook(b"\xff", "-f", "secret")[0], 1)

    def test_missing_file(self):
        with tempfile.TemporaryDirectory() as directory, contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main(["-f", "secret", str(Path(directory) / "missing")]), 1)

    def test_bad_arguments(self):
        for args in ([], ["-f", ""], ["-f", "["]):
            with self.subTest(args=args), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as caught:
                    main(args)
                self.assertEqual(caught.exception.code, 2)
