# AI-assisted Action tests; bridge calls are mocked and no account is accessed.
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
from actions.read_courses import run
from common import HomeworkError


class ReadCoursesTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="课程 action ")
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name).resolve()
        self.repo = Namespace(root=self.base / "Homework")
        self.repo.root.mkdir()
        self.path = self.base / "会话 cache.json"
        self.path.write_bytes(b"fake-private-session")
        self.args = Namespace(session_file=self.path)
        self.script = SCRIPTS.parent / "node" / "read-courses.mjs"
        self.data = {"semester_id": "semester_demo", "courses": [
            {"course_id": "course_a", "english_name": "Algebra I"},
            {"course_id": "course_b", "english_name": "Algebra I"},
            {"course_id": "course_c", "english_name": ""},
        ]}

    def test_display_and_resource_path_preserve_input_and_files(self):
        original = deepcopy(self.data)
        output = io.StringIO()
        with patch("actions.read_courses.read_node_courses", return_value=self.data) as reader:
            with patch("actions.read_courses.Path.cwd", return_value=self.base / "elsewhere"):
                with redirect_stdout(output):
                    self.assertIsNone(run(self.repo, self.args))

        reader.assert_called_once_with(self.path, self.script)
        self.assertTrue(self.script.is_file())
        text = output.getvalue()
        for expected in ("semester_demo", "3 in total", "course_a", "course_b", "course_c", "(not given)"):
            self.assertIn(expected, text)
        self.assertEqual(text.count("Algebra I"), 2)
        self.assertLess(text.index("course_a"), text.index("course_b"))
        self.assertLess(text.index("course_b"), text.index("course_c"))
        self.assertNotIn("fake-private-session", text)
        self.assertEqual(self.data, original)
        self.assertEqual(self.path.read_bytes(), b"fake-private-session")
        self.assertEqual(list(self.repo.root.iterdir()), [])

    def test_empty_courses_show_semester_and_zero(self):
        output = io.StringIO()
        with patch("actions.read_courses.read_node_courses", return_value={
            "semester_id": "semester_demo", "courses": [],
        }), redirect_stdout(output):
            run(self.repo, self.args)
        self.assertIn("semester_demo", output.getvalue())
        self.assertIn("0 in total", output.getvalue())

    def test_no_session_path_uses_saved_login(self):
        self.args.session_file = None
        with patch("actions.read_courses.read_node_courses") as reader, patch(
            "actions.read_courses.read_saved", side_effect=HomeworkError("No saved login")
        ) as saved:
            with self.assertRaisesRegex(HomeworkError, "No saved login"):
                run(self.repo, self.args)
        reader.assert_not_called()
        saved.assert_called_once_with("courses")

    def test_unsuitable_paths_stop_before_bridge(self):
        directory = self.base / "directory"
        directory.mkdir()
        link = self.base / "session-link"
        link.symlink_to(self.path)
        for target in (self.repo.root / "session.json", directory, link):
            with self.subTest(target=target):
                self.args.session_file = target
                with patch("actions.read_courses.read_node_courses") as reader:
                    with self.assertRaises(ValueError):
                        run(self.repo, self.args)
                reader.assert_not_called()
        self.assertTrue(link.is_symlink())
        self.assertEqual(self.path.read_bytes(), b"fake-private-session")

    def test_relative_session_path_is_normalized_before_bridge(self):
        self.args.session_file = Path(os.path.relpath(self.path))
        with patch("actions.read_courses.read_node_courses", return_value=self.data) as reader:
            with redirect_stdout(io.StringIO()):
                run(self.repo, self.args)
        reader.assert_called_once_with(self.path, self.script)

    def test_bridge_failures_propagate_without_partial_output(self):
        for error in (HomeworkError("Reader failed"), ValueError("Bad data"), KeyboardInterrupt()):
            with self.subTest(error=type(error).__name__):
                output = io.StringIO()
                with patch("actions.read_courses.read_node_courses", side_effect=error):
                    with redirect_stdout(output):
                        with self.assertRaises(type(error)) as caught:
                            run(self.repo, self.args)
                self.assertIs(caught.exception, error)
                self.assertEqual(output.getvalue(), "")
                self.assertEqual(self.path.read_bytes(), b"fake-private-session")

    def test_nonexistent_file_is_left_to_the_loading_layer(self):
        missing = self.base / "missing.json"
        self.args.session_file = missing
        with patch("actions.read_courses.read_node_courses", side_effect=HomeworkError("Read failed")) as reader:
            with self.assertRaises(HomeworkError):
                run(self.repo, self.args)
        reader.assert_called_once_with(missing, self.script)
        self.assertFalse(missing.exists())
