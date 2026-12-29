"""AI-assisted CLI tests with mocked Keychain and offline SDK requests."""

import contextlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from homework import main
from actions.read_course_files import _recommend


class CourseFilesTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.session = self.base / "会话 cache.json"
        self.session.write_text(json.dumps(dict(cookie_header="JSESSIONID=fake-private-secret",
                                                csrf_token="fake-private-secret")))
        self.manual = ["--session-file", str(self.session)]
        self.args = ["--course-id", "代数 1"]
        self.root = self.base / "repo"
        self.target = self.root / "Algebra-1" / "7"
        self.target.mkdir(parents=True)
        (self.target / "7.tex").write_text("Existing homework")
        self.config = self.root / "homework.config.json"
        self.config.write_text(json.dumps({"courses": {"Algebra-1": {
            "semester": "2026", "defaultLanguage": "zh", "homeworkFilePattern": "^作业",
        }}}))
        subprocess.run(["git", "init", "-q", "-b", "main", str(self.root)], check=True)
        subprocess.run(["git", "-C", str(self.root), "-c", "user.name=Test",
                        "-c", "user.email=test@example.invalid", "commit", "-q",
                        "--allow-empty", "-m", "Fixture"], check=True)
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        self.store = stack.enter_context(patch("saved_login.LoginKeychain")).return_value
        stack.enter_context(patch("saved_login.login_lock"))
        self.store.load.return_value = {
            "credential": dict(username="fake", password="fake-private-secret", fingerPrint="fake"),
            "session": {"csrf_token": "fake-private-secret"},
        }

    def invoke(self, *options):
        out, err = io.StringIO(), io.StringIO()
        with patch.object(sys, "argv", ["homework.py", "ReadCourseFiles", *options,
                                         "--repo-path", str(self.root)]), \
             contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = main()
            except SystemExit as exc:
                code = exc.code
        self.assertNotIn("fake-private-secret", out.getvalue() + err.getvalue())
        return code, out.getvalue(), err.getvalue()

    def server(self, rows):
        script = self.base / "offline.mjs"
        script.write_text(r"""
globalThis.fetch = async input => {
  const url = new URL(input);
  if (/\/student\/downloadFile(?:Before)?$/.test(url.pathname)) {
    if (url.searchParams.get("wjid") !== "stored") throw Error("private");
    if (url.pathname.endsWith("Before")) return new Response(null, {status: 200});
    return new Response("%PDF-1.7\nfixture", {headers:{
      "content-disposition": "attachment; filename*=UTF-8''%E9%A2%98%E7%9B%AE.pdf"
    }});
  }
  if (url.searchParams.get("wlkcid") !== "代数 1") throw Error("private");
  if (url.pathname.endsWith("/student/pageList")) return Response.json({result:"success", object:{rows:[]}});
  if (!url.pathname.endsWith("/student/kjxxbByWlkcidAndSizeForStudent")) throw Error("private");
  return Response.json({result:"success", object: JSON.parse(process.env.FAKE_ROWS)});
};
""", encoding="utf-8")
        return patch.dict(os.environ, NODE_OPTIONS="--import=" + script.as_uri(), FAKE_ROWS=json.dumps(rows))

    @unittest.skipUnless(shutil.which("node"), "Requires Node")
    def test_real_node_pipes_display_identical_metadata(self):
        row = dict(kjxxid="entry", wjid="stored", bt="作业 &amp; 讲义", wjdx="512",
                   scsj="2026-12-10 12:30", wjlx="pdf", ms="private")
        original = self.session.read_bytes()
        with self.server([row]):
            code, output, error = self.invoke(*self.args, *self.manual)
            self.assertEqual(code, 0, error)
            self.store.load.assert_not_called()
            self.assertEqual(self.invoke(*self.args), (0, output, ""))
        self.store.save.assert_called_once()
        self.assertEqual(self.session.read_bytes(), original)
        for value in ("代数 1", "作业 & 讲义", "(not given)", "12:30:00+08:00", "512 bytes",
                      "pdf", "entry_id: entry", "file_id: stored"):
            self.assertIn(value, output)
        self.assertNotIn("https://", output)

    @unittest.skipUnless(shutil.which("node"), "Requires Node")
    def test_malformed_response_is_not_empty(self):
        with self.server({}):
            for mode in ([], self.manual):
                self.assertEqual(self.invoke(*self.args, *mode)[:2], (1, ""))
        self.store.save.assert_not_called()

    def test_empty_list(self):
        with patch("saved_login.run_saved_reader", return_value={"data": [], "session": {}}):
            code, output, error = self.invoke(*self.args)
            self.assertEqual(code, 0, error)
            self.assertIn("files: 0 in total", output)

    def test_invalid_records_do_not_print_partial_list_or_update_cache(self):
        row = dict(entry_id="one", file_id="file", title="作业", category=None,
                   uploaded_at="", size_bytes=10, file_type="")
        with patch("saved_login.run_saved_reader") as reader:
            for bad in (row, None, row | dict(entry_id="two", size_bytes=True),
                        row | dict(entry_id="two", category=[]), row | dict(file_id="")):
                reader.return_value = {"data": [row, bad], "session": {}}
                self.assertEqual(self.invoke(*self.args)[:2], (1, ""))
        self.store.save.assert_not_called()

    def test_invalid_options_stop_before_login(self):
        for options in ([], ["--course-id", " "], [*self.args, "--apply"],
                        [*self.args, "--overwrite"], [*self.args, "--output", "unused"]):
            self.assertEqual(self.invoke(*options)[0], 2)
        self.store.load.assert_not_called()

    def test_invalid_session_never_falls_back_to_saved_login(self):
        with patch("actions.read_course_files.read_node_course_files") as read:
            for path in (self.base / "missing", self.config):
                self.assertEqual(self.invoke(*self.args, "--session-file", str(path))[0], 1)
            read.assert_not_called()
        self.store.load.assert_not_called()

    def test_recommend_by_instant_not_input_order_and_defer_ambiguity(self):
        pattern = re.compile("^HW")
        first = dict(title="HW 1", uploaded_at="2026-12-10T09:00:00+08:00")
        second = dict(title="HW 2", uploaded_at="2026-12-10T03:00:00Z")
        notes = dict(title="Notes", uploaded_at="")
        self.assertEqual(_recommend([first, second, notes], pattern), 2)
        self.assertEqual(_recommend([second, notes, first], pattern), 1)
        self.assertIsNone(_recommend([notes], pattern))
        for time in ("2026-12-10T01:00:00Z", "?", "2026-12-10T19:00:00"):
            self.assertIsNone(_recommend([first, second | dict(uploaded_at=time)], pattern))

    def test_invalid_pattern_stops_before_login(self):
        data = json.loads(self.config.read_text())
        data["courses"]["Algebra-1"]["homeworkFilePattern"] = "["
        self.config.write_text(json.dumps(data))
        code, _, error = self.invoke(*self.args, "--course", "Algebra-1")
        self.assertEqual(code, 1)
        self.assertIn("courses.Algebra-1.homeworkFilePattern", error)
        self.store.load.assert_not_called()

    @unittest.skipUnless(shutil.which("node"), "Requires Node")
    def test_same_command_recommends_and_allows_manual_override_and_confirmation(self):
        row = dict(kjxxid="homework", wjid="different", bt="作业 1", wjdx="512",
                   scsj="2026-12-10 12:30", wjlx="pdf")
        other = row | dict(kjxxid="other", wjid="stored", bt="讲义")
        options = [*self.args, "--course", "Algebra-1", "--number", "7", "--apply"]
        with self.server([row, other]):
            with patch("builtins.input", side_effect=["2", "n"]):
                code, output, error = self.invoke(*options, *self.manual)
                self.assertEqual(code, 0, error)
                self.assertIn("Recommended: [1] 作业 1", output)
                self.assertEqual(list(self.target.glob("*.pdf")), [])
            for mode in (self.manual, []):
                with patch("builtins.input", side_effect=["2", "y"]):
                    code, output, error = self.invoke(*options, *mode)
                    self.assertEqual(code, 0, error)
                    self.assertIn("题目.pdf", output)
            self.assertEqual([file.name for file in self.target.glob("*.pdf")], ["题目.pdf"])
            self.assertEqual((self.target / "题目.pdf").read_bytes(), b"%PDF-1.7\nfixture")
            self.assertEqual((self.target / "7.tex").read_text(), "Existing homework")
