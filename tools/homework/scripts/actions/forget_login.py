"""AI-assisted removal of this program's local saved login."""
from argparse import Namespace

from common import Repository, preview
from login_keychain import LoginKeychain, login_lock


def run(repo: Repository, args: Namespace) -> None:
    """Preview or remove only the program's saved Keychain login."""
    print("Remove the Homework.network-learning/default Keychain item (credentials and cached session).")
    print("This does not log out the browser or remove any session JSON files.")
    if not preview(args):
        with login_lock():
            LoginKeychain().delete()
        print("Saved login removed.")
