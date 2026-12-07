# AI-assisted Action tests; bridge calls are mocked and no real session is read.
from argparse import Namespace
from contextlib import redirect_stdout
from copy import deepcopy
import io
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
from actions.read_homeworks import run
from common import HomeworkError


class ReadHomeworksTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="作业 action ")
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name).resolve()
        self.repo = Namespace(root=self.base / "Homework")
        self.repo.root.mkdir()
        self.path = self.base / "会话 cache.json"
        self.path.write_bytes(b"fake-private-session")
        self.args = Namespace(session_file=self.path, course_id="course_a")
        self.script = SCRIPTS.parent / "node" / "read-homeworks.mjs"
        self.data = [
            {"course_id": "course_a", "assignment_id": "hw_1", "title": "代数 ε-δ",
             "due_at": "2026-12-08T23:59:00+08:00"},
            {"course_id": "course_a", "assignment_id": "hw_2", "title": "代数 ε-δ",
             "due_at": ""},
        ]

    def test_display_resource_path_and_input_files_are_preserved(self):
        original = deepcopy(self.data)
        original_args = vars(self.args).copy()
        output = io.StringIO()
        with patch("actions.read_homeworks.read_node_homeworks", return_value=self.data) as reader:
            with patch("actions.read_homeworks.Path.cwd", return_value=self.base / "elsewhere"):
                with redirect_stdout(output):
                    self.assertIsNone(run(self.repo, self.args))
        reader.assert_called_once_with("course_a", self.path, self.script)
        self.assertTrue(self.script.is_file())
        text = output.getvalue()
        for expected in (
            "course_id: course_a", "assignments: 2 in total", "assignment_id: hw_1",
            "assignment_id: hw_2", "due_at: 2026-12-08T23:59:00+08:00", "due_at: (not given)",
        ):
            self.assertIn(expected, text)
        self.assertEqual(text.count("title: 代数 ε-δ"), 2)
        self.assertLess(text.index("hw_1"), text.index("hw_2"))
        self.assertNotIn("fake-private-session", text)
        self.assertEqual(self.data, original)
        self.assertEqual(vars(self.args), original_args)
        self.assertEqual(self.path.read_bytes(), b"fake-private-session")
        self.assertEqual(list(self.repo.root.iterdir()), [])

    def test_empty_list_displays_course_and_zero(self):
        output = io.StringIO()
        with patch("actions.read_homeworks.read_node_homeworks", return_value=[]), redirect_stdout(output):
            run(self.repo, self.args)
        self.assertIn("course_id: course_a", output.getvalue())
        self.assertIn("assignments: 0 in total", output.getvalue())
        self.assertNotIn("assignment_id:", output.getvalue())

    def test_no_session_path_uses_saved_login(self):
        self.args.session_file = None
        output = io.StringIO()
        with patch("actions.read_homeworks.read_node_homeworks") as reader, patch(
            "actions.read_homeworks.read_saved", side_effect=HomeworkError("No saved login")
        ) as saved, redirect_stdout(output):
            with self.assertRaisesRegex(HomeworkError, "No saved login"):
                run(self.repo, self.args)
        reader.assert_not_called()
        saved.assert_called_once_with("homeworks", "course_a")
        self.assertEqual(output.getvalue(), "")

    def test_missing_or_blank_course_id_stops_before_bridge(self):
        for value in (None, "", " \t\n"):
            with self.subTest(course_id=value):
                self.args.course_id = value
                output = io.StringIO()
                with patch("actions.read_homeworks.read_node_homeworks") as reader, redirect_stdout(output):
                    with self.assertRaisesRegex(HomeworkError, "course-id"):
                        run(self.repo, self.args)
                reader.assert_not_called()
                self.assertEqual(output.getvalue(), "")

    def test_unsuitable_session_paths_stop_before_bridge(self):
        directory = self.base / "directory"
        directory.mkdir()
        link = self.base / "session-link"
        link.symlink_to(self.path)
        for target in (self.repo.root / "session.json", directory, link):
            with self.subTest(target=target):
                self.args.session_file = target
                with patch("actions.read_homeworks.read_node_homeworks") as reader:
                    with self.assertRaises(ValueError):
                        run(self.repo, self.args)
                reader.assert_not_called()
        self.assertTrue(link.is_symlink())
        self.assertEqual(self.path.read_bytes(), b"fake-private-session")

    def test_relative_session_path_is_normalized_before_bridge(self):
        self.args.session_file = Path(os.path.relpath(self.path))
        with patch("actions.read_homeworks.read_node_homeworks", return_value=[]) as reader:
            with redirect_stdout(io.StringIO()):
                run(self.repo, self.args)
        reader.assert_called_once_with("course_a", self.path, self.script)

    def test_bridge_errors_and_interrupts_propagate_without_partial_output(self):
        for error in (HomeworkError("Reader failed"), ValueError("Invalid records"), KeyboardInterrupt()):
            with self.subTest(error=type(error).__name__):
                output = io.StringIO()
                with patch("actions.read_homeworks.read_node_homeworks", side_effect=error):
                    with redirect_stdout(output):
                        with self.assertRaises(type(error)) as caught:
                            run(self.repo, self.args)
                self.assertIs(caught.exception, error)
                self.assertEqual(output.getvalue(), "")
                self.assertEqual(self.path.read_bytes(), b"fake-private-session")

    def test_nonexistent_session_file_is_left_to_the_loading_layer(self):
        missing = self.base / "missing.json"
        self.args.session_file = missing
        with patch("actions.read_homeworks.read_node_homeworks", side_effect=HomeworkError("Read failed")) as reader:
            with self.assertRaises(HomeworkError):
                run(self.repo, self.args)
        reader.assert_called_once_with("course_a", missing, self.script)
        self.assertFalse(missing.exists())
