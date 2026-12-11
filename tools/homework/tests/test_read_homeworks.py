# AI-assisted Action tests; bridge calls are mocked and no real session is read.
from argparse import Namespace
from contextlib import redirect_stdout
from copy import deepcopy
import io
import json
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
        self.args = Namespace(session_file=self.path, course_id="course_a", output=None,
                              apply=False, overwrite=False)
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

    def test_snapshot_preview_does_not_read_either_login_source_or_write_files(self):
        target = self.repo.root / "作业 snapshot.json"
        self.args.output = target
        for session in (None, self.base / "missing-session.json"):
            with self.subTest(saved_login=session is None):
                self.args.session_file = session
                output = io.StringIO()
                with patch("actions.read_homeworks.read_saved") as saved, patch(
                    "actions.read_homeworks.read_node_homeworks"
                ) as reader, patch("actions.read_homeworks.save_assignments") as writer, redirect_stdout(output):
                    self.assertIsNone(run(self.repo, self.args))
                saved.assert_not_called()
                reader.assert_not_called()
                writer.assert_not_called()
                self.assertIn("Course: course_a", output.getvalue())
                self.assertIn(f"Output: {target}", output.getvalue())
                self.assertIn("Operation: create snapshot", output.getvalue())
                self.assertIn("Preview only", output.getvalue())
                self.assertNotIn("assignments:", output.getvalue())
                self.assertFalse(target.exists())

    def test_snapshot_apply_saves_unicode_and_empty_results_from_both_login_sources(self):
        self.args.apply = True
        original = deepcopy(self.data)
        for source in ("saved", "file"):
            for index, assignments in enumerate((self.data, [])):
                with self.subTest(source=source, count=len(assignments)):
                    target = self.base / f"作业 {source}-{index}.json"
                    self.args.output = target
                    self.args.session_file = self.path if source == "file" else None
                    output = io.StringIO()
                    with patch("actions.read_homeworks.read_saved", return_value=assignments) as saved, patch(
                        "actions.read_homeworks.read_node_homeworks", return_value=assignments
                    ) as reader, redirect_stdout(output):
                        run(self.repo, self.args)
                    if source == "saved":
                        saved.assert_called_once_with("homeworks", "course_a")
                        reader.assert_not_called()
                    else:
                        reader.assert_called_once_with("course_a", self.path, self.script)
                        saved.assert_not_called()
                    self.assertEqual(json.loads(target.read_text(encoding="utf-8")), assignments)
                    if assignments:
                        self.assertIn("代数 ε-δ", target.read_text(encoding="utf-8"))
                    self.assertIn(f"Saved {len(assignments)} assignments to {target}", output.getvalue())
                    self.assertIn(f"assignments: {len(assignments)} in total", output.getvalue())
        self.assertEqual(self.data, original)
        self.assertEqual(self.path.read_bytes(), b"fake-private-session")

    def test_snapshot_overwrite_requires_permission_and_preview_preserves_old_file(self):
        target = self.base / "snapshot.json"
        target.write_bytes(b"previous snapshot")
        self.args.output = target
        with patch("actions.read_homeworks.read_node_homeworks") as reader:
            with self.assertRaisesRegex(HomeworkError, "overwrite"):
                run(self.repo, self.args)
        reader.assert_not_called()
        self.args.overwrite = True
        output = io.StringIO()
        with patch("actions.read_homeworks.read_node_homeworks") as reader, redirect_stdout(output):
            run(self.repo, self.args)
        reader.assert_not_called()
        self.assertIn("Operation: replace snapshot", output.getvalue())
        self.assertEqual(target.read_bytes(), b"previous snapshot")
        self.args.apply = True
        with patch("actions.read_homeworks.read_node_homeworks", return_value=[]), redirect_stdout(io.StringIO()):
            run(self.repo, self.args)
        self.assertEqual(json.loads(target.read_text(encoding="utf-8")), [])
        self.assertFalse(target.with_name(target.name + ".bak").exists())

    def test_snapshot_bad_paths_fail_before_any_read_and_preserve_targets(self):
        target = self.base / "existing.json"
        target.write_bytes(b"keep")
        directory = self.base / "output-directory"
        directory.mkdir()
        link = self.base / "output-link"
        link.symlink_to(target)
        dangling = self.base / "dangling-link"
        dangling.symlink_to(self.base / "absent.json")
        for path in (target, directory, link, dangling, self.base / "missing-parent" / "snapshot.json"):
            for apply in (False, True):
                with self.subTest(path=path.name, apply=apply):
                    self.args.output, self.args.apply = path, apply
                    with patch("actions.read_homeworks.read_saved") as saved, patch(
                        "actions.read_homeworks.read_node_homeworks"
                    ) as reader, redirect_stdout(io.StringIO()):
                        with self.assertRaises(HomeworkError):
                            run(self.repo, self.args)
                    saved.assert_not_called()
                    reader.assert_not_called()
        self.assertEqual(target.read_bytes(), b"keep")
        self.assertTrue(link.is_symlink())
        self.assertTrue(dangling.is_symlink())
        self.assertEqual(list(directory.iterdir()), [])
        self.assertFalse((self.base / "missing-parent").exists())

    def test_snapshot_read_failure_or_interrupt_does_not_save_or_show_assignments(self):
        target = self.base / "snapshot.json"
        target.write_bytes(b"keep previous snapshot")
        self.args.output, self.args.apply, self.args.overwrite = target, True, True
        for error in (HomeworkError("Reader failed"), ValueError("Invalid data"), KeyboardInterrupt()):
            with self.subTest(error=type(error).__name__):
                output = io.StringIO()
                with patch("actions.read_homeworks.read_node_homeworks", side_effect=error), patch(
                    "actions.read_homeworks.save_assignments"
                ) as writer, redirect_stdout(output):
                    with self.assertRaises(type(error)):
                        run(self.repo, self.args)
                writer.assert_not_called()
                self.assertEqual(target.read_bytes(), b"keep previous snapshot")
                self.assertNotIn("Saved", output.getvalue())
                self.assertNotIn("assignments:", output.getvalue())

    def test_snapshot_save_failure_propagates_without_a_success_message(self):
        target = self.base / "snapshot.json"
        target.write_bytes(b"keep previous snapshot")
        self.args.output, self.args.apply, self.args.overwrite = target, True, True
        output = io.StringIO()
        with patch("actions.read_homeworks.read_node_homeworks", return_value=self.data), patch(
            "actions.read_homeworks.save_assignments", side_effect=OSError("Save failed")
        ) as writer, redirect_stdout(output):
            with self.assertRaisesRegex(OSError, "Save failed"):
                run(self.repo, self.args)
        writer.assert_called_once_with(target, self.data, overwrite=True)
        self.assertEqual(target.read_bytes(), b"keep previous snapshot")
        self.assertNotIn("Saved", output.getvalue())
        self.assertNotIn("assignments:", output.getvalue())

    def test_snapshot_created_during_read_is_not_overwritten(self):
        target = self.base / "snapshot.json"
        self.args.output, self.args.apply = target, True

        def read(*args):
            target.write_bytes(b"created by another writer")
            return self.data

        output = io.StringIO()
        with patch("actions.read_homeworks.read_node_homeworks", side_effect=read), redirect_stdout(output):
            with self.assertRaises(FileExistsError):
                run(self.repo, self.args)
        self.assertEqual(target.read_bytes(), b"created by another writer")
        self.assertNotIn("Saved", output.getvalue())

    def test_snapshot_relative_and_home_paths_are_expanded(self):
        self.args.apply = True
        self.args.output = Path(os.path.relpath(self.base / "relative snapshot.json"))
        with patch("actions.read_homeworks.read_node_homeworks", return_value=[]), redirect_stdout(io.StringIO()):
            run(self.repo, self.args)
        self.assertEqual(json.loads((self.base / "relative snapshot.json").read_text()), [])
        self.args.output = Path("~/home snapshot.json")
        with patch.dict(os.environ, {"HOME": str(self.base)}), patch(
            "actions.read_homeworks.read_node_homeworks", return_value=[]
        ), redirect_stdout(io.StringIO()):
            run(self.repo, self.args)
        self.assertEqual(json.loads((self.base / "home snapshot.json").read_text()), [])
