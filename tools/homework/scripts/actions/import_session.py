import getpass, warnings
from common import HomeworkError, Repository, preview
from argparse import Namespace
from session_storage import validate_session_path, save_session


def read_session_input() -> dict[str, str]:
    """Read Cookie and CSRF token inputs, rejecting empty values."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            cookie_header = getpass.getpass("Cookie header value: ").strip()
            csrf_token = getpass.getpass("CSRF token (_csrf): ").strip()
            if not cookie_header:
                raise ValueError("Cookie header value cannot be empty.")
            if not csrf_token:
                raise ValueError("CSRF token cannot be empty.")
            return {
                "cookie_header": cookie_header,
                "csrf_token": csrf_token,
            }
    except getpass.GetPassWarning as error:
        raise HomeworkError("Hidden input is unavailable.") from error
    except EOFError as error:
        raise HomeworkError("Session input ended before completion.") from error

def run(repo: Repository, args: Namespace) -> None:
    """Preview or save a browser session locally without displaying its values."""
    if not args.session_file:
        raise HomeworkError("ImportSession requires --session-file.")
    path = validate_session_path(args.session_file, repo.root)
    if path.exists() and not args.overwrite:
        raise HomeworkError("The given file already exists, and --overwrite is not enabled.")
    print(f"Target path: {path}.")
    operation = "replace" if path.exists() else "create"
    print(f"Operation: {operation} session file")
    if preview(args):
        return None
    else:
        save_session(path, read_session_input(), repo.root, overwrite=args.overwrite)
        print("Session saved locally successfully.")
