# AI-assisted tests; real processes use only disposable files and simulated responses.
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import traceback
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
from common import HomeworkError
from learn_bridge import read_node_courses


class CourseProcessErrorsTests(unittest.TestCase):
    def check_error(self, error, message):
        with patch("learn_bridge.subprocess.run", side_effect=error) as run:
            with self.assertRaisesRegex(HomeworkError, message) as caught:
                read_node_courses("unused-session.json", "unused-reader.mjs")
        formatted = "".join(traceback.format_exception(
            type(caught.exception), caught.exception, caught.exception.__traceback__
        ))
        self.assertNotIn("secret-course-data", formatted)
        self.assertTrue(caught.exception.__suppress_context__)
        return run.call_args

    def test_startup_error_is_redacted(self):
        self.check_error(FileNotFoundError("secret-course-data"), "Cannot start Node")

    def test_timeout_is_redacted_and_budget_is_thirty_seconds(self):
        error = subprocess.TimeoutExpired(
            "node", 30, output="secret-course-data", stderr="secret-course-data"
        )
        arguments = self.check_error(error, "timed out after 30 seconds")
        self.assertEqual(arguments.kwargs["timeout"], 30)
        self.assertEqual(arguments.kwargs["stdin"], subprocess.DEVNULL)
        self.assertEqual(arguments.kwargs["encoding"], "utf-8")
        self.assertTrue(arguments.kwargs["capture_output"])
        self.assertFalse(arguments.kwargs.get("shell", False))

    def test_decode_error_is_redacted(self):
        self.check_error(
            UnicodeDecodeError("utf-8", b"\xffsecret-course-data", 0, 1, "invalid"), "UTF-8"
        )


@unittest.skipUnless(shutil.which("node"), "Node.js is required for process tests")
class CourseCommunicationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="课程 bridge ")
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name).resolve()
        self.script = self.directory / "课程 reader.mjs"
        self.session = self.directory / "会话 ; $(literal) cache.json"
        self.session.write_text("{}", encoding="utf-8")
        self.data = {
            "semester_id": "semester_demo",
            "courses": [{"course_id": "course_a", "english_name": "Algebra α"}],
        }

    def run_script(self, source):
        self.script.write_text(source, encoding="utf-8")
        return read_node_courses(self.session, self.script)

    def test_unicode_paths_json_and_diagnostics_are_separate(self):
        self.data["extra"] = {"keep": True}
        self.script.write_text(
            "console.error('secret-course-data'); process.stdout.write(JSON.stringify("
            + json.dumps(self.data, ensure_ascii=False) + "));", encoding="utf-8"
        )
        actual = read_node_courses(str(self.session), Path(os.path.relpath(self.script)))
        self.assertEqual(actual, self.data)
        self.assertEqual(self.session.read_text(encoding="utf-8"), "{}")

    def test_session_path_is_one_argument_and_no_session_content_is_passed(self):
        actual = self.run_script("""
if (process.argv.length !== 3) process.exit(7);
process.stdout.write(JSON.stringify({semester_id: process.argv[2], courses: []}));
""")
        self.assertEqual(actual, {"semester_id": str(self.session), "courses": []})

    def test_valid_empty_courses_keep_the_semester(self):
        expected = {"semester_id": "semester_demo", "courses": []}
        self.assertEqual(self.run_script(
            "process.stdout.write(JSON.stringify(" + json.dumps(expected) + "));"
        ), expected)

    def test_nonzero_exit_rejects_even_valid_json(self):
        with self.assertRaisesRegex(HomeworkError, "exit code 7") as caught:
            self.run_script("process.stdout.write(JSON.stringify(" + json.dumps(self.data)
                            + ")); console.error('secret-course-data'); process.exitCode = 7;")
        self.assertNotIn("secret-course-data", str(caught.exception))

    def test_invalid_json_is_redacted_even_in_a_traceback(self):
        for output in ("", "secret-course-data", "log\n{}"):
            with self.subTest(output=output):
                with self.assertRaisesRegex(HomeworkError, "valid JSON") as caught:
                    self.run_script("process.stdout.write(" + json.dumps(output) + ");")
                self.assertTrue(caught.exception.__suppress_context__)
                self.assertNotIn("secret-course-data", str(caught.exception))

    def test_invalid_records_reuse_course_validation(self):
        for data in (
            [], {"semester_id": "semester_demo"},
            dict(self.data, courses=[{"course_id": "course_a", "english_name": 12}]),
            dict(self.data, courses=self.data["courses"] * 2),
        ):
            with self.subTest(data=data):
                with self.assertRaises(ValueError):
                    self.run_script("process.stdout.write(JSON.stringify(" + json.dumps(data) + "));")

    def test_invalid_utf8_is_an_error(self):
        with self.assertRaisesRegex(HomeworkError, "UTF-8"):
            self.run_script("process.stdout.write(Buffer.from([0xff]));")

    def test_real_sdk_reader_connects_to_python_with_only_mock_fetch(self):
        node_directory = SCRIPTS.parent / "node"
        if not (node_directory / "node_modules/@robertying/thu-learn-lib").is_dir():
            self.skipTest("Install the locked Node dependencies for SDK integration")
        self.session.write_text(json.dumps({
            "cookie_header": "JSESSIONID=fake-session", "csrf_token": "fake-token",
        }), encoding="utf-8")
        original = self.session.read_bytes()
        source = """
import assert from 'node:assert/strict';
import { main } from READER_URL;
let calls = 0;
globalThis.fetch = async (input, init) => {
  calls += 1;
  const url = new URL(input);
  assert.equal(url.origin, 'https://learn.tsinghua.edu.cn');
  assert.equal(url.searchParams.get('_csrf'), 'fake-token');
  assert.equal(new Headers(init.headers).get('cookie'), 'JSESSIONID=fake-session');
  if (calls === 1) {
    assert.ok(url.pathname.endsWith('/getCurrentAndNextSemester'));
    return Response.json({message: 'success', result: {
      id: 'semester_demo', xnxq: '2026-2027-1', kssj: '2026-09-01', jssj: '2027-01-31'
    }});
  }
  assert.equal(calls, 2);
  assert.ok(url.pathname.includes('/student/loadCourseBySemesterId/semester_demo/'));
  return Response.json({message: 'success', resultList: [{
    wlkcid: 'course_a', zywkcm: '物理-1', kcm: '物理-1', ywkcm: 'Physics I', kxh: 1
  }]});
};
process.exitCode = await main(process.argv.slice(2));
assert.equal(calls, 2);
""".replace("READER_URL", json.dumps((node_directory / "read-courses.mjs").as_uri()))
        self.assertEqual(self.run_script(source), {
            "semester_id": "semester_demo",
            "courses": [{"course_id": "course_a", "english_name": "Physics I"}],
        })
        self.assertEqual(self.session.read_bytes(), original)
