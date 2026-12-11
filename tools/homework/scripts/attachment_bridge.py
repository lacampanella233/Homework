"""AI-assisted attachment process communication and private staging-path validation."""

import json
from pathlib import Path
import subprocess
from typing import Union

from common import HomeworkError

READER = Path(__file__).resolve().parents[1] / "node" / "download-attachments.mjs"


def validate_downloaded_attachments(data: object, temporary_dir: Union[str, Path]) -> list[dict]:
    """Validate downloaded metadata and require each file to remain inside our staging directory."""
    directory = Path(temporary_dir).resolve()
    if not isinstance(data, list):
        raise HomeworkError("Attachment reader must return a list.")
    seen = set()
    for row in data:
        if not isinstance(row, dict) or any(
            not isinstance(row.get(key), str) for key in ("attachment_id", "filename", "path")
        ) or type(row.get("size")) is not int or row["size"] <= 0:
            raise HomeworkError("Attachment reader returned invalid file metadata.")
        path = Path(row["path"])
        if (
            not row["filename"] or path.name != row["filename"]
            or path.is_symlink() or not path.is_file()
            or path.resolve().parent != directory or path.stat().st_size != row["size"]
            or path.resolve() in seen
        ):
            raise HomeworkError("Attachment reader returned an invalid staging file or path.")
        seen.add(path.resolve())
    return data


def download_node_attachments(
    course_id: str, assignment_id: str, session_file: Union[str, Path], temporary_dir: Union[str, Path]
) -> list[dict]:
    """Download with a manual session, returning only validated private staging files."""
    try:
        result = subprocess.run(
            ["node", str(READER), str(Path(session_file).expanduser().resolve()), course_id,
             assignment_id, str(Path(temporary_dir).resolve())],
            stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", timeout=120,
        )
    except (OSError, UnicodeError, subprocess.TimeoutExpired):
        raise HomeworkError("Attachment reader failed to start, decode or finish within 120 seconds.") from None
    if result.returncode:
        raise HomeworkError("Attachment download failed; check the session and connection.")
    try:
        data = json.loads(result.stdout)
    except ValueError:
        raise HomeworkError("Attachment reader returned invalid JSON.") from None
    return validate_downloaded_attachments(data, temporary_dir)
