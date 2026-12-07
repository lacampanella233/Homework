"""AI-assisted initial setup of a trusted local login."""
from argparse import Namespace

from common import HomeworkError, Repository, preview
from login_keychain import LoginKeychain, login_lock
from saved_login import read_credentials, run_saved_reader


def run(repo: Repository, args: Namespace) -> None:
    """Preview or verify and save credentials in macOS Keychain."""
    print("Store account, password, trusted device fingerprint and session in macOS Keychain.")
    print("Verify login with the platform; replace our existing item only with --overwrite.")
    if preview(args):
        return
    with login_lock():
        store = LoginKeychain()
        if store.load() is not None and not args.overwrite:
            raise HomeworkError("Saved login already exists; use --overwrite to replace it.")
        credential = read_credentials()
        response = run_saved_reader("login", {"credential": credential})
        if response["data"] is not True:
            raise HomeworkError("Login was not verified; saved login was not changed.")
        store.save({"credential": credential, "session": response["session"]}, overwrite=args.overwrite)
    print("Login verified and saved in Keychain. ReadCourses and ReadHomeworks can now omit --session-file.")
