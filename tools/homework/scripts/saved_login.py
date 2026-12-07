"""AI-assisted saved-login orchestration; secrets travel only through memory and pipes."""
from __future__ import annotations

import getpass
import json
from pathlib import Path
import subprocess
import warnings

from common import HomeworkError
from assignment_data import Assignment
from learn_data import normalize_homeworks, validate_course_list
from login_keychain import LoginKeychain, login_lock

BLOCKED = {"BAD_CREDENTIAL", "DEVICE_NOT_TRUSTED"}
READER = Path(__file__).resolve().parents[1] / "node" / "saved-reader.mjs"


def read_credentials() -> dict[str, str]:
    """Read credentials locally without echo or plaintext fallback."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            username = getpass.getpass("University account: ").strip()
            password = getpass.getpass("Password: ")
            fingerprint = getpass.getpass("Trusted browser fingerPrint: ").strip()
        if not username or not password or not fingerprint:
            raise HomeworkError("Account, password and fingerPrint are required.")
        return {"username": username, "password": password, "fingerPrint": fingerprint}
    except (getpass.GetPassWarning, EOFError):
        raise HomeworkError("Hidden input is unavailable or ended; use your local terminal.") from None


def run_saved_reader(operation: str, auth: dict, course_id: str | None = None) -> dict:
    """Call the private Node reader with secrets on stdin, never in arguments."""
    command = ["node", str(READER), operation]
    if course_id is not None:
        command.append(course_id)
    try:
        result = subprocess.run(
            command, input=json.dumps(auth, ensure_ascii=False), capture_output=True,
            encoding="utf-8", timeout=120,
        )
    except (OSError, UnicodeError, subprocess.TimeoutExpired):
        raise HomeworkError("Saved-login reader failed to start, decode or finish within 120 seconds.") from None
    try:
        response = json.loads(result.stdout)
        if not isinstance(response, dict):
            raise ValueError
    except (ValueError, UnicodeError):
        raise HomeworkError("Saved-login reader returned an invalid response.") from None
    if result.returncode:
        reason = response.get("reason")
        messages = {
            "INCOMPLETE_HOMEWORK_LIST": "A required homework list is missing, invalid or incomplete; no snapshot was saved.",
            "BAD_CREDENTIAL": "Login refused: check your account/password; run Login --apply --overwrite.",
            "DEVICE_NOT_TRUSTED": "Device trust expired: log in and trust this browser, then run Login --apply --overwrite.",
            "REQUEST_TIMEOUT": "Saved-login request timed out.",
            "NETWORK_ERROR": "Cannot connect to the platform; check your connection.",
        }
        message = messages.get(reason, "Saved-login request failed; check login setup and connection.")
        if reason == "INCOMPLETE_HOMEWORK_LIST":
            list_name, check = response.get("homework_list"), response.get("check")
            checks = {
                "aaData": "aaData is missing or not an array",
                "iTotalDisplayRecords": "iTotalDisplayRecords is missing or invalid",
                "aaData.length": "aaData length differs from iTotalDisplayRecords",
            }
            if (isinstance(list_name, str) and list_name in ("zyListWj", "zyListYjwg", "zyListYpg")
                    and isinstance(check, str) and check in checks):
                message += f" {list_name}: {checks[check]}."
        error = HomeworkError(message)
        error.login_reason = reason if reason in BLOCKED else None
        raise error
    if not isinstance(response.get("session"), dict) or "data" not in response:
        raise HomeworkError("Saved-login reader returned incomplete data.")
    return response


def read_saved(operation: str, course_id: str | None = None) -> dict | list[Assignment]:
    """Use the saved login and persist a refreshed session after validated success."""
    with login_lock():
        return _read_saved(operation, course_id)


def _read_saved(operation: str, course_id: str | None):
    store = LoginKeychain()
    auth = store.load()
    if auth is None:
        raise HomeworkError("No saved login; run Login --apply or supply --session-file.")
    if auth.get("blocked_reason") in BLOCKED:
        raise HomeworkError("Automatic login is blocked after a refused login; run Login --apply --overwrite.")
    try:
        response = run_saved_reader(operation, auth, course_id)
    except HomeworkError as error:
        reason = getattr(error, "login_reason", None)
        if reason in BLOCKED:
            store.save(auth | {"blocked_reason": reason}, overwrite=True)
        raise
    data = response["data"]
    if operation == "courses":
        validate_course_list(data)
    else:
        if not isinstance(data, list) or any(
            not isinstance(row, dict) or any(not isinstance(row.get(key), str) for key in ("baseId", "title", "deadline"))
            for row in data
        ):
            raise HomeworkError("Saved-login reader returned invalid homework records.")
        data = normalize_homeworks(course_id, data)
    store.save({"credential": auth["credential"], "session": response["session"]}, overwrite=True)
    return data
