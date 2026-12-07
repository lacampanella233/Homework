"""AI-assisted access to one Homework item in the macOS login keychain."""
from __future__ import annotations

from contextlib import contextmanager
import ctypes as C
import fcntl
import json
import os
from pathlib import Path
import plistlib
import sys
import tempfile

from common import HomeworkError

SERVICE = "Homework.network-learning"
ACCOUNT = "default"
NOT_FOUND = -25300
DUPLICATE = -25299


@contextmanager
def login_lock():
    """Reject overlapping saved-login operations that could replace each other's session."""
    path = Path(tempfile.gettempdir()) / "homework-network-login.lock"
    descriptor = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise HomeworkError("Another saved-login command is running; retry after it finishes.") from None
        yield
    finally:
        os.close(descriptor)


class LoginKeychain:
    """Store the login and session in one dedicated generic-password item."""

    def __init__(self):
        if sys.platform != "darwin":
            raise HomeworkError("Saved login requires macOS Keychain.")
        self.cf = C.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
        self.sec = C.CDLL("/System/Library/Frameworks/Security.framework/Security")
        signatures = {
            "CFDataCreate": ([C.c_void_p, C.c_void_p, C.c_long], C.c_void_p),
            "CFPropertyListCreateWithData": ([C.c_void_p, C.c_void_p, C.c_ulong, C.c_void_p, C.c_void_p], C.c_void_p),
            "CFStringGetCString": ([C.c_void_p, C.c_void_p, C.c_long, C.c_uint32], C.c_bool),
            "CFDataGetLength": ([C.c_void_p], C.c_long),
            "CFDataGetBytePtr": ([C.c_void_p], C.c_void_p),
            "CFGetTypeID": ([C.c_void_p], C.c_ulong),
            "CFDataGetTypeID": ([], C.c_ulong),
            "CFRelease": ([C.c_void_p], None),
        }
        for name, (args, result) in signatures.items():
            function = getattr(self.cf, name)
            function.argtypes, function.restype = args, result
        for name, args in {
            "SecItemCopyMatching": [C.c_void_p, C.POINTER(C.c_void_p)],
            "SecItemAdd": [C.c_void_p, C.c_void_p],
            "SecItemUpdate": [C.c_void_p, C.c_void_p],
            "SecItemDelete": [C.c_void_p],
        }.items():
            function = getattr(self.sec, name)
            function.argtypes, function.restype = args, C.c_int32

    def constant(self, name: str) -> str:
        """Read a public Security framework string constant."""
        value = C.c_void_p.in_dll(self.sec, name)
        buffer = C.create_string_buffer(256)
        if not self.cf.CFStringGetCString(value, buffer, len(buffer), 0x08000100):
            raise HomeworkError("Cannot read a Keychain API constant.")
        return buffer.value.decode("utf-8")

    @contextmanager
    def dictionary(self, values: dict):
        """Convert a Python property list to a temporary Core Foundation dictionary."""
        payload = plistlib.dumps(values, fmt=plistlib.FMT_BINARY)
        buffer = C.create_string_buffer(payload)
        data = self.cf.CFDataCreate(None, buffer, len(payload))
        if not data:
            raise HomeworkError("Cannot allocate Keychain query data.")
        try:
            query = self.cf.CFPropertyListCreateWithData(None, data, 0, None, None)
        finally:
            self.cf.CFRelease(data)
        if not query:
            raise HomeworkError("Cannot construct Keychain query.")
        try:
            yield query
        finally:
            self.cf.CFRelease(query)

    def query(self) -> dict:
        """Identify only this program's dedicated local login item."""
        return {
            self.constant("kSecClass"): self.constant("kSecClassGenericPassword"),
            self.constant("kSecAttrService"): SERVICE,
            self.constant("kSecAttrAccount"): ACCOUNT,
        }

    def check(self, status: int) -> None:
        if status:
            raise HomeworkError(f"Keychain operation failed (OSStatus {status}); check access permission.")

    def load(self) -> dict | None:
        """Return the saved login, or None when our item is absent."""
        query = self.query()
        query[self.constant("kSecReturnData")] = True
        query[self.constant("kSecMatchLimit")] = self.constant("kSecMatchLimitOne")
        result = C.c_void_p()
        with self.dictionary(query) as native:
            status = self.sec.SecItemCopyMatching(native, C.byref(result))
        if status == NOT_FOUND:
            return None
        self.check(status)
        try:
            if not result or self.cf.CFGetTypeID(result) != self.cf.CFDataGetTypeID():
                raise HomeworkError("Saved login has an unexpected Keychain data type.")
            payload = C.string_at(self.cf.CFDataGetBytePtr(result), self.cf.CFDataGetLength(result))
            value = json.loads(payload)
            if not isinstance(value, dict):
                raise ValueError
            return value
        except (ValueError, UnicodeError):
            raise HomeworkError("Saved login is invalid; run Login --apply --overwrite.") from None
        finally:
            if result:
                self.cf.CFRelease(result)

    def save(self, value: dict, *, overwrite: bool = False) -> None:
        """Create our item, updating it only when explicitly allowed."""
        query = self.query()
        attributes = {self.constant("kSecValueData"): json.dumps(value, ensure_ascii=False).encode("utf-8")}
        with self.dictionary(query | attributes) as native:
            status = self.sec.SecItemAdd(native, None)
        if status == DUPLICATE:
            if not overwrite:
                raise HomeworkError("Saved login already exists; use --overwrite to replace it.")
            with self.dictionary(query) as native, self.dictionary(attributes) as changes:
                status = self.sec.SecItemUpdate(native, changes)
        self.check(status)

    def delete(self) -> None:
        """Delete only our saved login, allowing an already absent item."""
        with self.dictionary(self.query()) as native:
            status = self.sec.SecItemDelete(native)
        if status != NOT_FOUND:
            self.check(status)
