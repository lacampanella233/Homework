# AI-assisted tests; getpass is replaced with fake input and never reads a terminal.
from argparse import Namespace
from contextlib import redirect_stdout
import getpass
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import warnings

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

from actions.import_session import read_session_input, run
from common import HomeworkError


class ReadSessionInputTests(unittest.TestCase):
    def test_return_fields_and_strip_surrounding_whitespace(self):
        for inputs in (
            ["JSESSIONID=fake-session", "fake-token"],
            [" \tJSESSIONID=fake-session \t", " \tfake-token \t"],
        ):
            with self.subTest(inputs=inputs):
                with patch("actions.import_session.getpass.getpass", side_effect=inputs):
                    actual = read_session_input()

                self.assertEqual(actual, {
                    "cookie_header": "JSESSIONID=fake-session",
                    "csrf_token": "fake-token",
                })

    def test_empty_cookie_is_rejected_without_exposing_token(self):
        token = "fake-private-csrf-token"
        for cookie in ("", " \t "):
            with self.subTest(cookie=cookie):
                with patch("actions.import_session.getpass.getpass", side_effect=[cookie, token]):
                    with self.assertRaises(ValueError) as caught:
                        read_session_input()

                self.assertNotIn(token, str(caught.exception))

    def test_empty_token_is_rejected_without_exposing_cookie(self):
        cookie = "JSESSIONID=fake-private-cookie"
        for token in ("", " \t "):
            with self.subTest(token=token):
                with patch("actions.import_session.getpass.getpass", side_effect=[cookie, token]):
                    with self.assertRaises(ValueError) as caught:
                        read_session_input()

                self.assertNotIn(cookie, str(caught.exception))

    def test_warning_stops_before_fallback_input(self):
        for failed_call in (1, 2):
            with self.subTest(failed_call=failed_call):
                calls = []

                def fake_getpass(prompt):
                    calls.append(prompt)
                    if len(calls) == failed_call:
                        warnings.warn("fake-private-warning", getpass.GetPassWarning)
                        self.fail("Input must stop before the echoed fallback")
                    return "JSESSIONID=fake-private-cookie"

                with patch("actions.import_session.getpass.getpass", side_effect=fake_getpass):
                    with self.assertRaises(HomeworkError) as caught:
                        read_session_input()

                self.assertEqual(len(calls), failed_call)
                self.assertIsInstance(caught.exception.__cause__, getpass.GetPassWarning)
                self.assertNotIn("fake-private", str(caught.exception))

    def test_eof_during_either_input_becomes_homework_error(self):
        for failed_call in (1, 2):
            with self.subTest(failed_call=failed_call):
                error = EOFError("fake-private-eof-details")
                inputs = ["JSESSIONID=fake-private-cookie"] * (failed_call - 1) + [error]
                with patch("actions.import_session.getpass.getpass", side_effect=inputs) as mocked:
                    with self.assertRaises(HomeworkError) as caught:
                        read_session_input()

                self.assertEqual(mocked.call_count, failed_call)
                self.assertIs(caught.exception.__cause__, error)
                self.assertNotIn("fake-private", str(caught.exception))

    def test_keyboard_interrupt_during_either_input_propagates(self):
        for failed_call in (1, 2):
            with self.subTest(failed_call=failed_call):
                error = KeyboardInterrupt()
                inputs = ["JSESSIONID=fake-cookie"] * (failed_call - 1) + [error]
                with patch("actions.import_session.getpass.getpass", side_effect=inputs) as mocked:
                    with self.assertRaises(KeyboardInterrupt) as caught:
                        read_session_input()

                self.assertIs(caught.exception, error)
                self.assertEqual(mocked.call_count, failed_call)

    def test_warning_filter_is_restored_after_each_exit(self):
        cases = [
            (["JSESSIONID=fake-cookie", "fake-token"], None),
            (["", "fake-token"], ValueError),
            ([getpass.GetPassWarning("fake warning")], HomeworkError),
            ([EOFError()], HomeworkError),
            ([KeyboardInterrupt()], KeyboardInterrupt),
        ]
        for inputs, expected_error in cases:
            with self.subTest(expected_error=expected_error):
                with warnings.catch_warnings(record=True) as recorded:
                    warnings.simplefilter("always", getpass.GetPassWarning)
                    with patch("actions.import_session.getpass.getpass", side_effect=inputs):
                        if expected_error is None:
                            read_session_input()
                        else:
                            with self.assertRaises(expected_error):
                                read_session_input()

                    # This must be recorded normally, rather than raised as an error.
                    warnings.warn("after session input", getpass.GetPassWarning)
                    self.assertEqual(len(recorded), 1)


class ImportSessionActionTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="会话 action ")
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name).resolve()
        self.repo = Namespace(root=self.base / "Homework")
        self.repo.root.mkdir()
        self.path = self.base / "private data" / "session.json"
        self.args = Namespace(session_file=self.path, overwrite=False, apply=False)
        self.session = {"cookie_header": "JSESSIONID=fake-private-cookie", "csrf_token": "fake-private-token"}

    def test_preview_does_not_read_input_or_change_files(self):
        for existing in (False, True):
            with self.subTest(existing=existing):
                if existing:
                    self.path.parent.mkdir()
                    self.path.write_bytes(b"keep existing session")
                    self.args.overwrite = True
                output = io.StringIO()
                with patch("actions.import_session.read_session_input") as read_input:
                    with patch("actions.import_session.save_session") as save:
                        with redirect_stdout(output):
                            run(self.repo, self.args)

                read_input.assert_not_called()
                save.assert_not_called()
                self.assertIn(str(self.path), output.getvalue())
                operation = "replace" if existing else "create"
                self.assertIn(f"Operation: {operation} session file", output.getvalue())
                self.assertIn("Preview only", output.getvalue())
                if existing:
                    self.assertEqual(self.path.read_bytes(), b"keep existing session")
                    self.assertEqual(list(self.path.parent.iterdir()), [self.path])
                else:
                    self.assertFalse(self.path.parent.exists())
                self.assertEqual(list(self.repo.root.iterdir()), [])

    def test_missing_path_stops_before_input(self):
        self.args.session_file = None
        self.args.apply = True
        with patch("actions.import_session.read_session_input") as read_input:
            with self.assertRaisesRegex(HomeworkError, "session-file"):
                run(self.repo, self.args)
        read_input.assert_not_called()
        self.assertFalse(self.path.parent.exists())

    def test_unsuitable_paths_stop_before_input(self):
        directory = self.base / "directory"
        directory.mkdir()
        link = self.base / "session-link"
        link.symlink_to(self.path)
        self.args.apply = True
        self.args.overwrite = True
        for target in (self.repo.root / "session.json", directory, link):
            with self.subTest(target=target):
                self.args.session_file = target
                with patch("actions.import_session.read_session_input") as read_input:
                    with self.assertRaises(ValueError):
                        run(self.repo, self.args)
                read_input.assert_not_called()
        self.assertTrue(link.is_symlink())
        self.assertEqual(list(directory.iterdir()), [])
        self.assertEqual(list(self.repo.root.iterdir()), [])
        self.assertFalse(self.path.parent.exists())

    def test_existing_file_requires_overwrite_before_input(self):
        self.path.parent.mkdir()
        self.path.write_bytes(b"keep existing session")
        for apply in (False, True):
            with self.subTest(apply=apply):
                self.args.apply = apply
                with patch("actions.import_session.read_session_input") as read_input:
                    with self.assertRaises(HomeworkError):
                        run(self.repo, self.args)
                read_input.assert_not_called()
                self.assertEqual(self.path.read_bytes(), b"keep existing session")
                self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_apply_saves_input_to_requested_file_without_printing_values(self):
        self.args.apply = True
        output = io.StringIO()
        with patch("actions.import_session.read_session_input", return_value=self.session) as read_input:
            with redirect_stdout(output):
                result = run(self.repo, self.args)

        self.assertIsNone(result)
        read_input.assert_called_once_with()
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8")), self.session)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])
        self.assertEqual(list(self.repo.root.iterdir()), [])
        for value in self.session.values():
            self.assertNotIn(value, output.getvalue())

    def test_apply_with_overwrite_replaces_existing_file(self):
        self.path.parent.mkdir()
        self.path.write_bytes(b"old fake session")
        self.args.apply = True
        self.args.overwrite = True
        with patch("actions.import_session.read_session_input", return_value=self.session):
            with redirect_stdout(io.StringIO()):
                run(self.repo, self.args)

        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8")), self.session)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_input_error_or_interrupt_does_not_save(self):
        self.args.apply = True
        for error in (ValueError("Invalid fake input"), KeyboardInterrupt()):
            with self.subTest(error=type(error).__name__):
                output = io.StringIO()
                with patch("actions.import_session.read_session_input", side_effect=error):
                    with patch("actions.import_session.save_session") as save:
                        with redirect_stdout(output):
                            with self.assertRaises(type(error)) as caught:
                                run(self.repo, self.args)

                self.assertIs(caught.exception, error)
                save.assert_not_called()
                self.assertFalse(self.path.parent.exists())
                self.assertNotIn("success", output.getvalue().lower())

    def test_save_error_propagates_without_success_message(self):
        self.args.apply = True
        error = OSError("Simulated publish failure")
        output = io.StringIO()
        with patch("actions.import_session.read_session_input", return_value=self.session):
            with patch("session_storage.os.link", side_effect=error):
                with redirect_stdout(output):
                    with self.assertRaises(OSError) as caught:
                        run(self.repo, self.args)

        self.assertIs(caught.exception, error)
        self.assertFalse(self.path.exists())
        self.assertEqual(list(self.path.parent.iterdir()), [])
        self.assertNotIn("success", output.getvalue().lower())
