"""AI-assisted tests; no real account, password, Keychain item or network is used."""
from argparse import Namespace
from contextlib import contextmanager, redirect_stdout
from copy import deepcopy
import ctypes as C
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import traceback
import unittest
from unittest.mock import Mock, patch

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
from common import HomeworkError
from actions import login, forget_login
from login_keychain import LoginKeychain, DUPLICATE, NOT_FOUND, login_lock
from saved_login import read_credentials, read_saved, run_saved_reader

CREDENTIAL = {"username": "fake-user", "password": "fake-secret-payload", "fingerPrint": "fake-fingerprint"}
AUTH = {"credential": CREDENTIAL, "session": {"csrf_token": "old-token", "cookie_jar": {"cookies": []}}}
COURSES = {"semester_id": "semester_1", "courses": [{"course_id": "course_1", "english_name": "Algebra I"}]}
SESSION = {"csrf_token": "new-token", "cookie_jar": {"cookies": []}}


class SavedLoginTests(unittest.TestCase):
    def setUp(self):
        self.store = Mock()
        self.store.load.return_value = deepcopy(AUTH)
        self.patch = patch("saved_login.LoginKeychain", return_value=self.store)
        self.patch.start()
        self.addCleanup(self.patch.stop)

    def test_pipe_input_keeps_credentials_out_of_arguments_and_checks_budget(self):
        response = {"data": COURSES, "session": SESSION}
        result = subprocess.CompletedProcess([], 0, json.dumps(response), "fake-secret-payload")
        with patch("saved_login.subprocess.run", return_value=result) as run:
            self.assertEqual(run_saved_reader("courses", AUTH), response)
        args, options = run.call_args
        self.assertNotIn("fake-secret-payload", repr(args))
        self.assertEqual(json.loads(options["input"]), AUTH)
        self.assertEqual(options["timeout"], 120)
        self.assertEqual(options["encoding"], "utf-8")
        self.assertTrue(options["capture_output"])
        self.assertFalse(options.get("shell", False))

    def test_subprocess_failures_and_bad_json_do_not_expose_input_in_tracebacks(self):
        cases = [
            OSError("fake-secret-payload"),
            subprocess.TimeoutExpired("node", 120, output="fake-secret-payload"),
            UnicodeDecodeError("utf8", b"\xfffake-secret-payload", 0, 1, "bad"),
            subprocess.CompletedProcess([], 1, "fake-secret-payload {", "fake-secret-payload"),
        ]
        for failure in cases:
            with self.subTest(kind=type(failure).__name__):
                setting = {"side_effect": failure} if isinstance(failure, BaseException) else {"return_value": failure}
                with patch("saved_login.subprocess.run", **setting):
                    try:
                        run_saved_reader("courses", AUTH)
                    except HomeworkError:
                        self.assertNotIn("fake-secret-payload", traceback.format_exc())
                    else:
                        self.fail("Expected HomeworkError")

    def test_only_allowlisted_error_reasons_become_user_diagnostics(self):
        for reason in ("BAD_CREDENTIAL", "DEVICE_NOT_TRUSTED", "REQUEST_TIMEOUT", "NETWORK_ERROR", "INCOMPLETE_HOMEWORK_LIST", "fake-secret-payload"):
            with self.subTest(reason=reason):
                result = subprocess.CompletedProcess([], 1, json.dumps({"reason": reason}), "fake-secret-payload")
                with patch("saved_login.subprocess.run", return_value=result):
                    with self.assertRaises(HomeworkError) as caught:
                        run_saved_reader("courses", AUTH)
                self.assertNotIn("fake-secret-payload", str(caught.exception))
                self.assertEqual(caught.exception.login_reason, reason if reason in {"BAD_CREDENTIAL", "DEVICE_NOT_TRUSTED"} else None)

    def test_incomplete_list_does_not_replace_session_or_block_credentials(self):
        response = subprocess.CompletedProcess([], 1, json.dumps({"reason": "INCOMPLETE_HOMEWORK_LIST"}), "")
        with patch("saved_login.subprocess.run", return_value=response):
            with self.assertRaisesRegex(HomeworkError, "required homework list is missing, invalid or incomplete"):
                read_saved("homeworks", "course_1")
        self.store.save.assert_not_called()

    def test_authentication_and_response_failures_keep_safe_codes_without_changing_saved_login(self):
        for reason in ("NOT_LOGGED_IN", "ERROR_FETCH_FROM_ID", "ERROR_ROAMING", "INVALID_RESPONSE", "UNEXPECTED_STATUS"):
            with self.subTest(reason=reason):
                response = subprocess.CompletedProcess([], 1, json.dumps({
                    "reason": reason, "error": "fake-secret-payload", "extra": "fake-secret-payload",
                }), "fake-secret-payload")
                with patch("saved_login.subprocess.run", return_value=response):
                    with self.assertRaises(HomeworkError) as caught:
                        read_saved("homeworks", "course_1")
                self.assertIn(reason, str(caught.exception))
                self.assertNotIn("fake-secret-payload", str(caught.exception))
                self.assertIsNone(caught.exception.login_reason)
                self.store.save.assert_not_called()

    def test_roaming_status_is_numeric_and_never_updates_or_blocks_saved_login(self):
        for status in (403, 503, None, True, "fake-secret-payload", {}, 0, 600):
            with self.subTest(status=status):
                response = subprocess.CompletedProcess([], 1, json.dumps({
                    "reason": "ERROR_ROAMING", "http_status": status, "extra": "fake-secret-payload",
                }), "fake-secret-payload")
                with patch("saved_login.subprocess.run", return_value=response):
                    with self.assertRaises(HomeworkError) as caught:
                        read_saved("courses")
                message = str(caught.exception)
                self.assertIn("ERROR_ROAMING", message)
                self.assertNotIn("fake-secret-payload", message)
                self.assertEqual("HTTP status:" in message, type(status) is int and 100 <= status <= 599)
                if type(status) is int and 100 <= status <= 599:
                    self.assertIn(f"HTTP status: {status}.", message)
                self.assertIsNone(caught.exception.login_reason)
                self.store.save.assert_not_called()

    def test_incomplete_list_diagnostics_only_use_known_endpoint_and_check_names(self):
        for check, message in (
            ("aaData", "aaData is missing or not an array"),
            ("iTotalDisplayRecords", "iTotalDisplayRecords is missing or invalid"),
            ("aaData.length", "aaData length differs from iTotalDisplayRecords"),
        ):
            with self.subTest(check=check):
                response = subprocess.CompletedProcess([], 1, json.dumps({
                    "reason": "INCOMPLETE_HOMEWORK_LIST", "homework_list": "zyListWj", "check": check,
                    "error": "fake-secret-payload", "url": "fake-secret-payload",
                }), "fake-secret-payload")
                with patch("saved_login.subprocess.run", return_value=response):
                    with self.assertRaises(HomeworkError) as caught:
                        read_saved("homeworks", "course_1")
                self.assertIn(f"zyListWj: {message}.", str(caught.exception))
                self.assertNotIn("fake-secret-payload", str(caught.exception))
                self.assertIsNone(caught.exception.login_reason)
                self.store.save.assert_not_called()

    def test_unknown_or_malformed_diagnostic_details_are_not_echoed(self):
        for list_name, check in (
            ("fake-secret-payload", "aaData"), ("zyListWj", "fake-secret-payload"),
            (None, "aaData"), ("zyListWj", []), ({}, "aaData"),
            ("zyListWj", "iDisplayStart"),
        ):
            with self.subTest(list_name=list_name, check=check):
                response = subprocess.CompletedProcess([], 1, json.dumps({
                    "reason": "INCOMPLETE_HOMEWORK_LIST", "homework_list": list_name, "check": check,
                }), "fake-secret-payload")
                with patch("saved_login.subprocess.run", return_value=response):
                    with self.assertRaises(HomeworkError) as caught:
                        run_saved_reader("homeworks", AUTH, "course_1")
                self.assertEqual(str(caught.exception),
                    "A required homework list is missing, invalid or incomplete; no snapshot was saved.")

    def test_success_validates_courses_then_persists_new_session(self):
        with patch("saved_login.run_saved_reader", return_value={"data": COURSES, "session": SESSION}) as reader:
            self.assertEqual(read_saved("courses"), COURSES)
        reader.assert_called_once_with("courses", AUTH, None)
        self.store.save.assert_called_once_with({"credential": CREDENTIAL, "session": SESSION}, overwrite=True)
        self.assertEqual(AUTH["session"]["csrf_token"], "old-token")

    def test_homework_conversion_and_invalid_data_do_not_advance_session(self):
        homework = {"baseId": "hw_1", "title": "代数", "deadline": ""}
        with patch("saved_login.run_saved_reader", return_value={"data": [homework], "session": SESSION}):
            self.assertEqual(read_saved("homeworks", "course_1"), [{
                "course_id": "course_1", "assignment_id": "hw_1", "title": "代数", "due_at": "",
            }])
        self.store.save.reset_mock()
        for operation, data in (("courses", {}), ("homeworks", [homework, homework]), ("homeworks", [None])):
            with self.subTest(operation=operation, data=data):
                with patch("saved_login.run_saved_reader", return_value={"data": data, "session": SESSION}):
                    with self.assertRaises((HomeworkError, ValueError)):
                        read_saved(operation, "course_1")
        self.store.save.assert_not_called()

    def test_no_saved_login_or_blocked_login_does_not_start_node(self):
        for auth in (None, AUTH | {"blocked_reason": "BAD_CREDENTIAL"}, AUTH | {"blocked_reason": "DEVICE_NOT_TRUSTED"}):
            with self.subTest(auth=auth is None):
                self.store.load.return_value = auth
                with patch("saved_login.run_saved_reader") as reader:
                    with self.assertRaises(HomeworkError):
                        read_saved("courses")
                reader.assert_not_called()

    def test_refused_credentials_are_blocked_but_transient_errors_preserve_state(self):
        for reason in ("BAD_CREDENTIAL", "DEVICE_NOT_TRUSTED", None):
            with self.subTest(reason=reason):
                self.store.save.reset_mock()
                error = HomeworkError("Safe login failure")
                error.login_reason = reason
                with patch("saved_login.run_saved_reader", side_effect=error):
                    with self.assertRaises(HomeworkError):
                        read_saved("courses")
                if reason:
                    self.store.save.assert_called_once_with(AUTH | {"blocked_reason": reason}, overwrite=True)
                else:
                    self.store.save.assert_not_called()

    def test_keychain_write_failure_prevents_a_success_result(self):
        self.store.save.side_effect = HomeworkError("Keychain access denied")
        with patch("saved_login.run_saved_reader", return_value={"data": COURSES, "session": SESSION}):
            with self.assertRaisesRegex(HomeworkError, "Keychain access denied"):
                read_saved("courses")

    def test_hidden_inputs_preserve_password_whitespace_and_reject_fallback(self):
        with patch("saved_login.getpass.getpass", side_effect=[" user ", " password ", " fingerprint "]):
            self.assertEqual(read_credentials(), {"username": "user", "password": " password ", "fingerPrint": "fingerprint"})
        for error in (EOFError(), KeyboardInterrupt()):
            with self.subTest(error=type(error).__name__):
                with patch("saved_login.getpass.getpass", side_effect=error):
                    with self.assertRaises(KeyboardInterrupt if isinstance(error, KeyboardInterrupt) else HomeworkError):
                        read_credentials()
        import getpass
        import warnings
        def fallback(prompt):
            warnings.warn("fake warning", getpass.GetPassWarning)
        with patch("saved_login.getpass.getpass", side_effect=fallback):
            with self.assertRaisesRegex(HomeworkError, "Hidden input"):
                read_credentials()

    @unittest.skipUnless(shutil.which("node"), "Node is required for the private pipe integration")
    def test_real_node_pipe_with_sdk_uses_only_fake_state(self):
        node = SCRIPTS.parent / "node"
        if not (node / "node_modules/@robertying/thu-learn-lib").is_dir():
            self.skipTest("Install locked Node dependencies")
        auth = deepcopy(AUTH)
        auth["session"]["cookie_jar"] = {"cookies": [{
            "key": "JSESSIONID", "value": "fake-session", "domain": "learn.tsinghua.edu.cn",
            "path": "/", "secure": True, "hostOnly": True,
        }]}
        source = """
import assert from 'node:assert/strict';
import { main } from READER_URL;
let calls = 0;
globalThis.fetch = async (input, init) => {
  const url = new URL(input);
  calls += 1;
  assert.equal(url.hostname, 'learn.tsinghua.edu.cn');
  assert.equal(url.searchParams.get('_csrf'), 'old-token');
  assert.equal(new Headers(init.headers).get('cookie'), 'JSESSIONID=fake-session');
  if (url.pathname.endsWith('/getCurrentAndNextSemester')) return Response.json({message:'success', result:{
    id:'semester_1', xnxq:'2026-2027-1', kssj:'2026-09-01', jssj:'2027-01-31'
  }});
  assert.ok(url.pathname.includes('/loadCourseBySemesterId/'));
  return Response.json({message:'success', resultList:[]});
};
process.exitCode = await main();
assert.equal(calls, 2);
""".replace("READER_URL", json.dumps((node / "saved-reader.mjs").as_uri()))
        with tempfile.TemporaryDirectory() as directory:
            script = Path(directory) / "模拟 pipe reader.mjs"
            script.write_text(source, encoding="utf-8")
            with patch("saved_login.READER", script):
                result = run_saved_reader("courses", auth)
        self.assertEqual(result["data"], {"semester_id": "semester_1", "courses": []})
        self.assertNotIn("credential", result)


class LoginActionTests(unittest.TestCase):
    def setUp(self):
        self.args = Namespace(apply=False, overwrite=False)

    def test_previews_never_access_keychain_input_or_network(self):
        for action in (login, forget_login):
            with patch.object(action, "LoginKeychain") as store, redirect_stdout(io.StringIO()):
                action.run(Namespace(), self.args)
            store.assert_not_called()

    def test_login_creates_only_after_verified_success_and_explicit_overwrite(self):
        self.args.apply = True
        for existing, overwrite, failure in ((None, False, False), (AUTH, False, False),
                                              (AUTH, True, False), (AUTH, True, True)):
            with self.subTest(existing=existing is not None, overwrite=overwrite, failure=failure):
                self.args.overwrite = overwrite
                store = Mock()
                store.load.return_value = existing
                with patch.object(login, "LoginKeychain", return_value=store), patch.object(
                    login, "read_credentials", return_value=CREDENTIAL
                ) as inputs, patch.object(login, "run_saved_reader", return_value={"data": True, "session": SESSION},
                                         side_effect=HomeworkError("Login failed") if failure else None), redirect_stdout(io.StringIO()):
                    if (existing and not overwrite) or failure:
                        with self.assertRaises(HomeworkError):
                            login.run(Namespace(), self.args)
                        store.save.assert_not_called()
                    else:
                        login.run(Namespace(), self.args)
                        store.save.assert_called_once_with({"credential": CREDENTIAL, "session": SESSION}, overwrite=overwrite)
                    if existing and not overwrite:
                        inputs.assert_not_called()

    def test_forget_login_only_deletes_our_store_on_apply(self):
        self.args.apply = True
        with patch.object(forget_login, "LoginKeychain") as store, redirect_stdout(io.StringIO()):
            forget_login.run(Namespace(), self.args)
        store.return_value.delete.assert_called_once_with()


class KeychainBindingTests(unittest.TestCase):
    def test_overlapping_operations_are_rejected_and_lock_is_released(self):
        with tempfile.TemporaryDirectory() as directory, patch("login_keychain.tempfile.gettempdir", return_value=directory):
            with login_lock():
                with self.assertRaisesRegex(HomeworkError, "Another saved-login command"):
                    with login_lock():
                        self.fail("Must not overlap")
            with login_lock():
                pass

    def fake_store(self):
        store = LoginKeychain.__new__(LoginKeychain)
        store.sec, store.cf = Mock(), Mock()
        store.query = Mock(return_value={"class": "genp", "svce": "Homework.network-learning", "acct": "default"})
        store.constant = lambda value: value
        @contextmanager
        def dictionary(values):
            yield values
        store.dictionary = dictionary
        return store

    def test_create_refuses_duplicates_and_updates_only_with_overwrite(self):
        store = self.fake_store()
        store.sec.SecItemAdd.return_value = DUPLICATE
        with self.assertRaisesRegex(HomeworkError, "already exists"):
            store.save(AUTH)
        store.sec.SecItemUpdate.assert_not_called()
        store.sec.SecItemUpdate.return_value = 0
        store.save(AUTH, overwrite=True)
        query, changes = store.sec.SecItemUpdate.call_args.args
        self.assertEqual(query, store.query())
        self.assertEqual(json.loads(changes["kSecValueData"]), AUTH)
        store.sec.SecItemDelete.assert_not_called()

    def test_delete_is_scoped_and_already_absent_is_success(self):
        store = self.fake_store()
        for status in (0, NOT_FOUND):
            store.sec.SecItemDelete.return_value = status
            store.delete()
            store.sec.SecItemDelete.assert_called_with(store.query())
        store.sec.SecItemDelete.return_value = -128
        with self.assertRaisesRegex(HomeworkError, "OSStatus -128"):
            store.delete()

    def test_read_bytes_are_decoded_and_native_result_is_released(self):
        store = self.fake_store()
        payload = json.dumps(AUTH).encode()
        buffer = C.create_string_buffer(payload)
        def copy(query, pointer):
            pointer._obj.value = 123
            return 0
        store.sec.SecItemCopyMatching.side_effect = copy
        store.cf.CFGetTypeID.return_value = store.cf.CFDataGetTypeID.return_value = 1
        store.cf.CFDataGetLength.return_value = len(payload)
        store.cf.CFDataGetBytePtr.return_value = C.addressof(buffer)
        self.assertEqual(store.load(), AUTH)
        self.assertEqual(store.cf.CFRelease.call_args.args[0].value, 123)

    def test_missing_and_denied_items_do_not_fallback_to_plaintext(self):
        store = self.fake_store()
        store.sec.SecItemCopyMatching.return_value = NOT_FOUND
        self.assertIsNone(store.load())
        store.sec.SecItemCopyMatching.return_value = -128
        with self.assertRaisesRegex(HomeworkError, "OSStatus -128"):
            store.load()

    @unittest.skipUnless(sys.platform == "darwin", "macOS native API smoke test")
    def test_native_symbols_and_dictionary_without_accessing_any_keychain_item(self):
        store = LoginKeychain()
        self.assertEqual(store.query(), {"class": "genp", "svce": "Homework.network-learning", "acct": "default"})
        with store.dictionary(store.query() | {store.constant("kSecValueData"): b"fake-bytes"}) as native:
            self.assertTrue(native)
