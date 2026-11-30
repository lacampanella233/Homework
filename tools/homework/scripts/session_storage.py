"""AI-assisted session path checks; this module does not save session data yet."""

import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

def validate_session_path(path: Path, repo_root: Path) -> Path:
    """Return a normalized session path outside the repository, rejecting unsuitable targets."""
    path = path.expanduser()
    if path.is_symlink():
        raise ValueError("Session destination must not be a symbolic link.")

    path = path.resolve()
    repo_root = repo_root.expanduser().resolve()
    if path.is_relative_to(repo_root):
        raise ValueError("Session destination must be outside the homework repository.")
    if path.exists() and not path.is_file():
        raise ValueError("Session destination must be a regular file.")
    return path


def save_session(
    path: Path,
    session: dict[str, str],
    repo_root: Path,
    *,
    overwrite: bool = False,
) -> None:
    path = validate_session_path(path, repo_root)
    if path.exists() and not overwrite:
        raise FileExistsError("Session file already exists.")
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    temp_path = None
    try:
        with NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            delete=False
        ) as file:
            temp_path = Path(file.name)
            json.dump(session, file, ensure_ascii=False, indent=2)
        if overwrite:
            temp_path.replace(path)
        else:
            os.link(temp_path, path)
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)