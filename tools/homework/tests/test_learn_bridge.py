# AI-assisted offline tests for Python/Node process communication.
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
from learn_bridge import read_node_homeworks


class NodeStartupTests(unittest.TestCase):
    def test_missing_node_is_an_error(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.dict(os.environ, {"PATH": directory}):
                with self.assertRaisesRegex(HomeworkError, "Cannot start Node"):
                    read_node_homeworks("course_1", "unused-session.json", "unused.mjs")

    def test_timeout_is_an_error_without_exposing_output(self):
        error = subprocess.TimeoutExpired(
            "node", 30, output="private output", stderr="private diagnostic"
        )
        with patch("learn_bridge.subprocess.run", side_effect=error):
            with self.assertRaisesRegex(HomeworkError, "timed out") as caught:
                read_node_homeworks("course_1", "unused-session.json", "unused.mjs")
        self.assertNotIn("private", str(caught.exception))
        self.assertTrue(caught.exception.__suppress_context__)

    def test_startup_and_decode_errors_suppress_private_traceback_context(self):
        for error, message in (
            (OSError("fake-secret-payload"), "Cannot start Node"),
            (UnicodeDecodeError("utf-8", b"\xfffake-secret-payload", 0, 1, "invalid"), "UTF-8"),
        ):
            with self.subTest(error=type(error).__name__):
                with patch("learn_bridge.subprocess.run", side_effect=error):
                    try:
                        read_node_homeworks("course_1", "unused-session.json", "unused.mjs")
                    except HomeworkError as caught:
                        self.assertRegex(str(caught), message)
                        self.assertTrue(caught.__suppress_context__)
                        self.assertNotIn("fake-secret-payload", traceback.format_exc())
                    else:
                        self.fail("Expected HomeworkError")

    def test_process_arguments_keep_paths_separate_and_use_the_existing_budget(self):
        session = Path("会话 ; $(literal).json")
        script = Path("模拟 reader.mjs")
        result = subprocess.CompletedProcess([], 0, stdout="[]", stderr="private diagnostic")
        with patch("learn_bridge.subprocess.run", return_value=result) as run:
            self.assertEqual(read_node_homeworks("course 空格", session, script), [])
        self.assertEqual(run.call_args.args[0], [
            "node", str(script.resolve()), str(session.resolve()), "course 空格",
        ])
        self.assertEqual(run.call_args.kwargs, {
            "stdin": subprocess.DEVNULL, "capture_output": True, "text": True,
            "encoding": "utf-8", "timeout": 30,
        })

    def test_both_paths_expand_tilde_before_resolution(self):
        result = subprocess.CompletedProcess([], 0, stdout="[]", stderr="")
        # No real home-directory files are opened: subprocess execution is mocked.
        with patch("learn_bridge.subprocess.run", return_value=result) as run:
            read_node_homeworks("course_1", "~/会话 cache.json", "~/模拟 reader.mjs")
        self.assertEqual(run.call_args.args[0], [
            "node", str((Path.home() / "模拟 reader.mjs").resolve()),
            str((Path.home() / "会话 cache.json").resolve()), "course_1",
        ])


@unittest.skipUnless(shutil.which("node"), "Node.js is required for process tests")
class NodeCommunicationTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="作业 bridge ")
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name)
        self.script = self.directory / "模拟 reader.mjs"
        self.session = self.directory / "会话 ; $(literal) cache.json"
        self.session.write_text("private fake session", encoding="utf-8")

    def run_script(self, source):
        self.script.write_text(source, encoding="utf-8")
        return read_node_homeworks("course_1", self.session, self.script)

    def test_mock_reader_with_unicode_spaces_and_separate_stderr(self):
        fixture = Path(__file__).parent / "fixtures" / "mock_learn.mjs"
        shutil.copyfile(fixture, self.script)
        actual = read_node_homeworks(
            "course_1", str(self.session), Path(os.path.relpath(self.script))
        )
        self.assertEqual(actual, [{
            "course_id": "course_1",
            "assignment_id": "homework_1",
            "title": "第一次作业：ε-δ",
            "due_at": "2026-11-30T23:59:00+08:00",
        }])

    def test_session_path_and_course_id_are_separate_single_arguments(self):
        self.script.write_text(
            "if (process.argv.length !== 4) process.exit(7); "
            "process.stdout.write(JSON.stringify([{baseId: process.argv[3], "
            "title: process.argv[2], deadline: ''}]));",
            encoding="utf-8",
        )
        course_id = "course 空格 ; $(mock)"
        actual = read_node_homeworks(course_id, self.session, self.script)
        self.assertEqual(actual[0]["assignment_id"], course_id)
        self.assertEqual(actual[0]["course_id"], course_id)
        self.assertEqual(actual[0]["title"], str(self.session.resolve()))
        self.assertEqual(self.session.read_text(encoding="utf-8"), "private fake session")

    def test_valid_empty_list(self):
        self.assertEqual(self.run_script("process.stdout.write('[]');"), [])

    def test_nonzero_exit_rejects_even_valid_json(self):
        with self.assertRaisesRegex(HomeworkError, "exit code 7") as caught:
            self.run_script(
                "process.stdout.write('[]'); "
                "console.error('private diagnostic'); process.exitCode = 7;"
            )
        self.assertNotIn("private diagnostic", str(caught.exception))

    def test_invalid_json_is_an_error(self):
        for output in ("", "private not JSON", "log message\n[]"):
            with self.subTest(output=output):
                try:
                    self.run_script(f"process.stdout.write({json.dumps(output)});")
                except HomeworkError as caught:
                    self.assertRegex(str(caught), "valid JSON")
                    self.assertTrue(caught.__suppress_context__)
                    self.assertNotIn("private", traceback.format_exc())
                else:
                    self.fail("Expected HomeworkError")

    def test_invalid_record_structure_is_an_error(self):
        valid = {"baseId": "hw_1", "title": "mock", "deadline": ""}
        cases = [({}, "JSON list"), ([None], "record 1 must be an object")]
        for field in valid:
            missing = dict(valid)
            del missing[field]
            cases.append(([missing], f"{field} must be a string"))
            cases.append(([dict(valid, **{field: 123})], f"{field} must be a string"))
        for data, message in cases:
            with self.subTest(data=data):
                with self.assertRaisesRegex(HomeworkError, message):
                    self.run_script(f"process.stdout.write(JSON.stringify({json.dumps(data)}));")

    def test_duplicate_identity_uses_existing_validation(self):
        record = {"baseId": "hw_1", "title": "mock", "deadline": ""}
        with self.assertRaisesRegex(ValueError, "hw_1"):
            self.run_script(
                f"process.stdout.write(JSON.stringify({json.dumps([record, record])}));"
            )

    def test_invalid_utf8_is_an_error(self):
        with self.assertRaisesRegex(HomeworkError, "UTF-8"):
            self.run_script("process.stdout.write(Buffer.from([0xff]));")

    def test_real_sdk_reader_reaches_python_using_only_mock_responses(self):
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
const requests = [];
const endpoints = ['zyListWj', 'zyListYjwg', 'zyListYpg', 'yxzylist'];
globalThis.fetch = async (input, init) => {
  const url = new URL(input);
  const endpoint = url.pathname.split('/').at(-1);
  requests.push(endpoint);
  assert.equal(url.origin, 'https://learn.tsinghua.edu.cn');
  assert.equal(url.pathname, '/b/wlxt/kczy/zy/student/' + endpoint);
  assert.ok(endpoints.includes(endpoint));
  assert.equal(url.searchParams.get('_csrf'), 'fake-token');
  assert.equal(new Headers(init.headers).get('cookie'), 'JSESSIONID=fake-session');
  assert.equal(init.method, 'POST');
  assert.deepEqual(JSON.parse(init.body.get('aoData')), [{name: 'wlkcid', value: 'course_1'}]);
  if (endpoint === FAILED_ENDPOINT) {
    return Response.json({result: 'failure', message: 'private server body _csrf=fake-token'});
  }
  return Response.json({result: 'success', object: {aaData: endpoint === 'zyListWj' ? [{
    zyid: 'hw_1', xszyid: 'student_hw_1', wlkcid: 'course_1',
    bt: '代数 &amp; 几何', jzsj: '2026-12-08 23:59:00'
  }] : [], iTotalDisplayRecords: endpoint === 'zyListWj' ? '1' : '0'}});
};
process.exitCode = await main(process.argv.slice(2));
assert.deepEqual(requests.toSorted(), endpoints.toSorted());
""".replace("READER_URL", json.dumps((node_directory / "read-homeworks.mjs").as_uri()))
        for failed in (None, "zyListYjwg"):
            with self.subTest(failed=failed):
                script = source.replace("FAILED_ENDPOINT", json.dumps(failed))
                if failed is None:
                    self.assertEqual(self.run_script(script), [{
                        "course_id": "course_1", "assignment_id": "hw_1",
                        "title": "代数 & 几何", "due_at": "2026-12-08T23:59:00+08:00",
                    }])
                else:
                    with self.assertRaisesRegex(HomeworkError, "exit code 1") as caught:
                        self.run_script(script)
                    self.assertNotIn("private", str(caught.exception))
                self.assertEqual(self.session.read_bytes(), original)
