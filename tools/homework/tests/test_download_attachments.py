"""AI-assisted download CLI tests; all credentials, network and Git repositories are fake."""

import contextlib
from copy import deepcopy
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

PROGRAM = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROGRAM / "scripts"))
from attachment_bridge import download_node_attachments, validate_downloaded_attachments
from common import HomeworkError
from homework import main
from saved_login import download_saved_attachments, run_saved_reader

AUTH = {
    "credential": {"username": "fake-user", "password": "fake-private-password", "fingerPrint": "fake-fingerprint"},
    "session": {"csrf_token": "fake-private-token", "cookie_jar": {"cookies": [{
        "key": "JSESSIONID", "value": "fake-private-cookie", "domain": "learn.tsinghua.edu.cn",
        "path": "/", "secure": True, "hostOnly": True,
    }]}},
}


class DownloadAttachmentsTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="homework-download-cli-")
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name).resolve()
        self.root = self.base / "仓库 with spaces"
        self.assignment = self.root / "Algebra-1" / "7"
        self.assignment.mkdir(parents=True)
        (self.assignment / "7.tex").write_text("existing homework", encoding="utf-8")
        (self.assignment / "7.pdf").write_bytes(b"existing compiled PDF")
        (self.assignment / "homework.sty").write_text("existing style", encoding="utf-8")
        (self.assignment / ".gitignore").write_text("!/7.pdf\n", encoding="utf-8")
        (self.root / ".gitignore").write_text("*.[pP][dD][fF]\n", encoding="utf-8")
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "Homework Test")
        self.git("config", "user.email", "test@example.invalid")
        self.git("add", "--", "Algebra-1", ".gitignore")
        self.git("commit", "-qm", "Fixture")
        (self.assignment / "7.tex").write_text("user's unfinished proof", encoding="utf-8")
        (self.root / "unrelated.txt").write_text("keep user's file", encoding="utf-8")
        self.bindings = self.base / "bindings.json"
        self.binding = {"course_id": "course_1", "assignment_id": "hw_1", "local_course": "Algebra-1", "local_number": 7}
        self.write_bindings([self.binding])
        self.session = self.base / "session cache.json"
        self.session.write_text(json.dumps({
            "cookie_header": "JSESSIONID=fake-private-cookie", "csrf_token": "fake-private-token",
        }), encoding="utf-8")
        self.store = Mock()
        self.store.load.return_value = deepcopy(AUTH)
        self.originals = {path: path.read_bytes() for path in self.assignment.iterdir()}
        self.status = self.git("status", "--porcelain")
        self.refs = self.git("show-ref")

    def git(self, *args):
        result = subprocess.run(["git", "-C", str(self.root), *args], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout

    def write_bindings(self, records):
        self.bindings.write_text(json.dumps(records), encoding="utf-8")

    def invoke(self, *extra, options=None):
        args = options if options is not None else [
            "--course-id", "course_1", "--assignment-id", "hw_1", "--bindings", str(self.bindings),
        ]
        argv = ["homework.py", "DownloadAttachments", *args, *extra, "--repo-path", str(self.root)]
        output, errors = io.StringIO(), io.StringIO()
        with patch.object(sys, "argv", argv), contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            try:
                code = main()
            except SystemExit as error:
                code = error.code
        return code, output.getvalue(), errors.getvalue()

    def fake_entry(self, entry):
        wrapper = self.base / (entry + "-fake.mjs")
        fixture = PROGRAM / "tests/fixtures/mock_attachment.mjs"
        wrapper.write_text(
            f"import {{main}} from {json.dumps((PROGRAM / 'node' / entry).as_uri())};\n"
            f"import {{fakeAttachmentFetch}} from {json.dumps(fixture.as_uri())};\n"
            "globalThis.fetch = fakeAttachmentFetch();\nprocess.exitCode = await main();\n",
            encoding="utf-8",
        )
        return wrapper

    def assert_preserved(self):
        for path, content in self.originals.items():
            self.assertEqual(path.read_bytes(), content)
        self.assertEqual(self.git("status", "--porcelain"), self.status)
        self.assertEqual(self.git("show-ref"), self.refs)
        self.assertEqual((self.root / "unrelated.txt").read_text(), "keep user's file")

    def staged_file(self, course, assignment, stage):
        self.last_stage = stage
        path = stage / "7.pdf"
        path.write_bytes(b"%PDF-1.7\nfake problem\n")
        return [{"attachment_id": "file_1", "filename": "7.pdf", "path": str(path), "size": path.stat().st_size}]

    def test_preview_does_not_read_credentials_session_or_create_temporary_files(self):
        for mode in ([], ["--session-file", str(self.session)]):
            with self.subTest(mode=mode), patch("actions.download_attachments.download_saved_attachments") as saved, \
                 patch("actions.download_attachments.download_node_attachments") as manual, \
                 patch("actions.download_attachments.TemporaryDirectory") as staging, \
                 patch("saved_login.LoginKeychain") as store:
                code, output, errors = self.invoke(*mode)
                self.assertEqual(code, 0, errors)
                self.assertIn(str(self.assignment), output)
                self.assertIn("Preview only", output)
                saved.assert_not_called()
                manual.assert_not_called()
                staging.assert_not_called()
                store.assert_not_called()
        self.assert_preserved()

    def test_missing_blank_and_unbound_identities_fail_before_any_download(self):
        options = ["--course-id", "course_1", "--assignment-id", "hw_1", "--bindings", str(self.bindings)]
        cases = [options[2:], options[:2] + options[4:], options[:4],
                 ["--course-id", " ", *options[2:]], ["--course-id", "other", *options[2:]]]
        with patch("actions.download_attachments.download_saved_attachments") as reader:
            for values in cases:
                with self.subTest(options=values):
                    code, _, _ = self.invoke("--apply", options=values)
                    self.assertEqual(code, 1)
            reader.assert_not_called()
        self.assert_preserved()

    def test_overwrite_output_and_local_target_overrides_are_parser_errors(self):
        for extra in (["--overwrite"], ["--output", str(self.base / "out")],
                      ["--course", "Physics-1"], ["--number", "8"]):
            with self.subTest(extra=extra):
                code, _, _ = self.invoke(*extra)
                self.assertEqual(code, 2)
        self.assert_preserved()

    def test_missing_target_or_tex_is_rejected_without_creating_an_assignment(self):
        with patch("actions.download_attachments.download_saved_attachments") as reader:
            self.write_bindings([dict(self.binding, local_number=8)])
            self.assertEqual(self.invoke("--apply")[0], 1)
            self.assertFalse((self.assignment.parent / "8").exists())
            self.write_bindings([self.binding])
            (self.assignment / "7.tex").unlink()
            self.assertEqual(self.invoke("--apply")[0], 1)
            outside = self.base / "other.tex"
            outside.write_text("keep other source")
            (self.assignment / "7.tex").symlink_to(outside)
            self.assertEqual(self.invoke("--apply")[0], 1)
            reader.assert_not_called()

    def test_symbolic_link_or_escaping_binding_target_is_rejected(self):
        alias = self.assignment.parent / "8"
        alias.symlink_to(self.assignment, target_is_directory=True)
        self.status = self.git("status", "--porcelain")
        with patch("actions.download_attachments.download_saved_attachments") as reader:
            for record in (dict(self.binding, local_number=8), dict(self.binding, local_course="../outside")):
                self.write_bindings([record])
                self.assertEqual(self.invoke("--apply")[0], 1)
            reader.assert_not_called()
        self.assert_preserved()

    @unittest.skipUnless(shutil.which("node"), "Node is required for the real SDK CLI chain")
    def test_both_login_modes_use_real_node_pipes_and_preserve_git_bindings_and_homework(self):
        binding_before, session_before = self.bindings.read_bytes(), self.session.read_bytes()
        for mode in ("saved", "manual"):
            with self.subTest(mode=mode), patch("saved_login.LoginKeychain", return_value=self.store), \
                 patch("saved_login.READER", self.fake_entry("saved-reader.mjs")), \
                 patch("attachment_bridge.READER", self.fake_entry("download-attachments.mjs")):
                extra = [] if mode == "saved" else ["--session-file", str(self.session)]
                code, output, errors = self.invoke(*extra, "--apply")
                self.assertEqual(code, 0, output + errors)
                self.assertIn("source-7.pdf", output)
                self.assertNotIn("fake-private", output + errors)
                self.assertEqual((self.assignment / "source-7.pdf").read_bytes(),
                                 b"%PDF-1.7\nfake original attachment\n%%EOF\n")
        self.assertEqual(self.bindings.read_bytes(), binding_before)
        self.assertEqual(self.session.read_bytes(), session_before)
        self.store.save.assert_called_once()
        self.assertEqual({p.name for p in self.assignment.iterdir()}, {p.name for p in self.originals} | {"source-7.pdf"})
        self.assert_preserved()

    def test_conflict_is_renamed_and_a_retry_reuses_the_identical_copy(self):
        first = self.assignment / "source-7.pdf"
        first.write_bytes(b"older original")
        with patch("actions.download_attachments.download_saved_attachments", side_effect=self.staged_file):
            for _ in range(2):
                code, output, errors = self.invoke("--apply")
                self.assertEqual(code, 0, errors)
                self.assertIn("source-7-2.pdf", output)
                self.assertFalse(self.last_stage.exists())
        self.assertEqual(first.read_bytes(), b"older original")
        self.assertEqual((self.assignment / "source-7-2.pdf").read_bytes(), b"%PDF-1.7\nfake problem\n")
        self.assert_preserved()

    def test_failures_and_interrupts_cleanup_staging_and_never_report_success(self):
        for error in (HomeworkError("Network failed"), KeyboardInterrupt()):
            with self.subTest(error=type(error).__name__):
                def fail(course, assignment, stage):
                    self.staged_file(course, assignment, stage)
                    raise error
                with patch("actions.download_attachments.download_saved_attachments", side_effect=fail):
                    code, output, _ = self.invoke("--apply")
                self.assertEqual(code, 130 if isinstance(error, KeyboardInterrupt) else 1)
                self.assertNotIn("Attachment available", output)
                self.assertFalse(self.last_stage.exists())
                self.assertEqual(set(self.assignment.iterdir()), set(self.originals))
        self.assert_preserved()

    def test_empty_attachment_result_leaves_assignment_unchanged(self):
        with patch("actions.download_attachments.download_saved_attachments", return_value=[]):
            code, output, errors = self.invoke("--apply")
        self.assertEqual(code, 0, errors)
        self.assertIn("No teacher attachment", output)
        self.assertEqual(set(self.assignment.iterdir()), set(self.originals))
        self.assert_preserved()

    def test_save_failure_keeps_existing_files_cleans_staging_and_reports_no_success(self):
        with patch("actions.download_attachments.download_saved_attachments", side_effect=self.staged_file), \
             patch("actions.download_attachments.archive_attachment", side_effect=OSError("Disk full")):
            code, output, errors = self.invoke("--apply")
        self.assertEqual(code, 1)
        self.assertIn("Disk full", errors)
        self.assertNotIn("Attachment available", output)
        self.assertFalse(self.last_stage.exists())
        self.assertEqual(set(self.assignment.iterdir()), set(self.originals))
        self.assert_preserved()

    def test_changed_binding_or_branch_stops_before_publishing(self):
        other = self.assignment.parent / "8"
        other.mkdir()
        (other / "8.tex").write_text("other homework")
        for change in ("binding", "branch"):
            with self.subTest(change=change):
                self.write_bindings([self.binding])
                def altered(course, assignment, stage):
                    result = self.staged_file(course, assignment, stage)
                    if change == "binding":
                        self.write_bindings([dict(self.binding, local_number=8)])
                    else:
                        self.git("switch", "-c", "other")
                    return result
                with patch("actions.download_attachments.download_saved_attachments", side_effect=altered):
                    code, output, errors = self.invoke("--apply")
                self.assertEqual(code, 1)
                self.assertIn("changed during download", errors)
                self.assertNotIn("Attachment available", output)
                self.assertFalse(self.last_stage.exists())
                self.assertFalse((self.assignment / "source-7.pdf").exists())

    def test_invalid_staging_path_never_reaches_assignment(self):
        outside = self.base / "outside.pdf"
        outside.write_bytes(b"keep outside")
        record = {"attachment_id": "id", "filename": outside.name, "path": str(outside), "size": outside.stat().st_size}
        with patch("actions.download_attachments.download_saved_attachments", return_value=[record]):
            code, output, _ = self.invoke("--apply")
        self.assertEqual(code, 1)
        self.assertNotIn("Attachment available", output)
        self.assertEqual(outside.read_bytes(), b"keep outside")
        self.assert_preserved()


class AttachmentBridgeTests(unittest.TestCase):
    def test_metadata_rejects_wrong_fields_sizes_duplicates_links_and_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            stage = base / "stage"
            stage.mkdir()
            source = stage / "original.pdf"
            source.write_bytes(b"fake bytes")
            link = stage / "link.pdf"
            link.symlink_to(source)
            good = {"attachment_id": "id", "filename": source.name, "path": str(source), "size": 10}
            self.assertEqual(validate_downloaded_attachments([good], stage), [good])
            self.assertEqual(validate_downloaded_attachments([], stage), [])
            for bad in ({}, [None], [dict(good, size=True)], [dict(good, size=9)],
                        [dict(good, filename="other.pdf")], [good, good],
                        [dict(good, filename=link.name, path=str(link))],
                        [dict(good, path=str(base / source.name))]):
                with self.subTest(data=bad), self.assertRaises(HomeworkError):
                    validate_downloaded_attachments(bad, stage)

    def test_manual_process_failures_never_echo_raw_output_or_timeout_data(self):
        failures = [OSError("fake-private"), subprocess.TimeoutExpired("node", 120, output="fake-private"),
                    subprocess.CompletedProcess([], 1, "fake-private", "fake-private"),
                    subprocess.CompletedProcess([], 0, "fake-private", "")]
        for failure in failures:
            options = {"side_effect": failure} if isinstance(failure, BaseException) else {"return_value": failure}
            with patch("attachment_bridge.subprocess.run", **options):
                with self.assertRaises(HomeworkError) as caught:
                    download_node_attachments("course", "hw", "fake-session", "fake-stage")
            self.assertNotIn("fake-private", str(caught.exception))

    def test_saved_pipe_keeps_credentials_on_stdin_and_includes_only_scope_arguments(self):
        response = {"data": [], "session": AUTH["session"]}
        with tempfile.TemporaryDirectory() as directory, patch("saved_login.subprocess.run", return_value=
                subprocess.CompletedProcess([], 0, json.dumps(response), "")) as run:
            run_saved_reader("attachments", AUTH, "course_1", assignment_id="hw_1", temporary_dir=Path(directory))
        command = run.call_args.args[0]
        self.assertEqual(command[2:4], ["attachments", "course_1"])
        self.assertEqual(command[4], "hw_1")
        self.assertNotIn("fake-private", repr(command))
        self.assertEqual(json.loads(run.call_args.kwargs["input"]), AUTH)

    def test_saved_invalid_files_do_not_update_keychain_and_refusal_still_blocks_login(self):
        store = Mock()
        store.load.return_value = deepcopy(AUTH)
        with tempfile.TemporaryDirectory() as directory, patch("saved_login.LoginKeychain", return_value=store):
            with patch("saved_login.run_saved_reader", return_value={"data": [{}], "session": AUTH["session"]}):
                with self.assertRaises(HomeworkError):
                    download_saved_attachments("course_1", "hw_1", Path(directory))
            store.save.assert_not_called()
            error = HomeworkError("refused")
            error.login_reason = "BAD_CREDENTIAL"
            with patch("saved_login.run_saved_reader", side_effect=error), self.assertRaises(HomeworkError):
                download_saved_attachments("course_1", "hw_1", Path(directory))
            self.assertEqual(store.save.call_args.args[0]["blocked_reason"], "BAD_CREDENTIAL")


if __name__ == "__main__":
    unittest.main()
