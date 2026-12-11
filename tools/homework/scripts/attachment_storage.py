"""Save original attachments in their homework directory (AI-assisted).

Layout: <course>/<number>/<original_name>, preserving the name when safe.
Conflicts use numbered filenames; matching content reuses an existing copy.
Homework sources, compiler output names and configuration names are reserved.
The caller resolves the confirmed local assignment and creates it through
NewHomework when needed. This module copies bytes only, without downloading,
creating directories, changing bindings or validating PDF/network responses.
"""

from hashlib import sha256
import os
from pathlib import Path
from shutil import copyfileobj
from tempfile import NamedTemporaryFile
from typing import Union


def _file_sha256(path: Path) -> str:
    """Return a file's SHA-256 digest without loading the whole file into memory."""
    digest = sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def archive_attachment(
    source: Union[str, Path], assignment_dir: Union[str, Path]
) -> Path:
    """Copy an attachment into its homework directory without overwriting existing files."""
    source = Path(source).expanduser()
    assignment_dir = Path(assignment_dir).expanduser()
    if source.is_symlink() or not source.is_file():
        raise ValueError("Attachment source must be a regular file, not a symbolic link.")
    if assignment_dir.is_symlink() or not assignment_dir.is_dir():
        raise ValueError("Assignment directory must already exist and must not be a symbolic link.")

    name = source.name
    if (
        any(char in '<>:"/\\|?*' or ord(char) < 32 or ord(char) == 127 for char in name)
        or name.endswith((".", " "))
    ):
        raise ValueError("Attachment filename contains unsafe characters or an unsafe ending.")
    if name.startswith("."):
        name = "source" + name
    elif (
        name.casefold().startswith(assignment_dir.name.casefold() + ".")
        or name.casefold() in {"homework.sty", "latexmkrc"}
    ):
        name = "source-" + name
    filename = Path(name)

    temp_path = None
    try:
        with source.open("rb") as original, NamedTemporaryFile(
            mode="wb", dir=assignment_dir, delete=False
        ) as temporary:
            temp_path = Path(temporary.name)
            copyfileobj(original, temporary)

        digest = _file_sha256(temp_path)
        number = 1
        while True:
            target_name = name if number == 1 else f"{filename.stem}-{number}{filename.suffix}"
            target = assignment_dir / target_name
            try:
                os.link(temp_path, target)
                return target
            except FileExistsError:
                if not target.is_symlink() and target.is_file() and _file_sha256(target) == digest:
                    return target
                number += 1
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)
