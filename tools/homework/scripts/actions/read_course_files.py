"""AI-assisted selection and archiving of a course file."""

from __future__ import annotations

from argparse import Namespace
from datetime import datetime
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from attachment_bridge import download_node_course_file, validate_downloaded_attachments
from attachment_storage import archive_attachment
from common import HomeworkError, Repository
from learn_bridge import read_node_course_files
from saved_login import download_saved_course_file, read_saved
from session_storage import validate_session_path


def _course_pattern(repo: Repository, course: str) -> re.Pattern | None:
    settings = repo.config()["courses"].get(course, {})
    field = "homeworkFilePattern"
    if field not in settings:
        return None
    label = f"courses.{course}.{field}"
    value = settings[field]
    if not isinstance(value, str) or not value.strip():
        raise HomeworkError(f"{label} must be a non-empty regular expression.")
    try:
        return re.compile(value)
    except re.error as error:
        raise HomeworkError(f"{label} is an invalid regular expression: {error}") from None


def _recommend(files: list[dict], pattern: re.Pattern | None) -> int | None:
    """Return the one-based index of the uniquely latest matching upload."""
    if pattern is None:
        return None
    matches = []
    for index, row in enumerate(files, start=1):
        if not pattern.search(row["title"]):
            continue
        value = row["uploaded_at"]
        try:
            date = datetime.fromisoformat(value[:-1] + "+00:00" if value.endswith("Z") else value)
        except ValueError:
            return None
        if date.utcoffset() is None:
            return None
        matches.append((date, index))
    matches.sort(reverse=True)
    if not matches or (len(matches) > 1 and matches[0][0] == matches[1][0]):
        return None
    return matches[0][1]


def _select(count: int, recommended: int | None) -> int | None:
    default = f", Enter for [{recommended}]" if recommended is not None else ""
    choice = input(f"Choose a file (1–{count}{default}, q to cancel): ").strip()
    if choice.lower() == "q":
        return None
    if not choice and recommended is not None:
        return recommended
    if choice not in {str(index) for index in range(1, count + 1)}:
        raise HomeworkError("Choose a number from the displayed list.")
    return int(choice)


def run(repo: Repository, args: Namespace) -> None:
    """List and recommend course files, then archive a confirmed selection with --apply."""
    target = repo.attachment_target(args.course, args.number) if args.number is not None else None
    branch = repo.branch() if args.apply else None
    files, recommended, session = list_files(repo, args)
    if not args.apply or not files:
        return
    try:
        choice = _select(len(files), recommended)
        if choice is None:
            return
        row = files[choice - 1]
        print(f"Download [{choice}] {row['title']} ({row['uploaded_at'] or 'time not given'}) into {target}")
        if input("Confirm download [y/N]: ").strip().lower() != "y":
            return
    except EOFError:
        print("Download canceled: input ended.")
        return
    archive_course_file(repo, args, row, target, branch, session)


def list_files(repo, args):
    pattern = _course_pattern(repo, args.course) if args.course else None
    session = None
    if args.session_file:
        session = validate_session_path(args.session_file, repo.root)
        if not session.is_file():
            raise ValueError("Session file does not exist.")
        files = read_node_course_files(args.course_id, session)
    else:
        files = read_saved("course-files", args.course_id)

    print(f"course_id: {args.course_id}")
    print(f"files: {len(files)} in total")
    for number, row in enumerate(files, start=1):
        print(f"\n[{number}] {row['title']}")
        print(f"category: {row['category'] or '(not given)'}")
        print(f"uploaded_at: {row['uploaded_at'] or '(not given)'}")
        print(f"type: {row['file_type'] or '(not given)'} | size: {row['size_bytes']} bytes")
        print(f"entry_id: {row['entry_id']} | file_id: {row['file_id']}")

    recommended = _recommend(files, pattern)
    if recommended is not None:
        print(f"Recommended: [{recommended}] {files[recommended - 1]['title']}")
    elif pattern is not None:
        print("No unique latest match. Choose from the full list.")
    return files, recommended, session


def archive_course_file(repo, args, row, target, branch, session):
    def check_target():
        if repo.branch() != branch or repo.attachment_target(args.course, args.number) != target:
            raise HomeworkError("Branch or target changed; rerun the command.")

    check_target()
    with TemporaryDirectory(prefix="homework-course-file-") as directory:
        stage = Path(directory)
        ids = (args.course_id, row["entry_id"], row["file_id"])
        if session:
            data = download_node_course_file(*ids, session, stage)
        else:
            data = download_saved_course_file(*ids, stage)
        staged = validate_downloaded_attachments(data, stage)
        if len(staged) != 1 or staged[0]["attachment_id"] != row["file_id"]:
            raise HomeworkError("Download did not return the selected course file.")
        check_target()
        saved = archive_attachment(Path(staged[0]["path"]), target)
        print(f"Course file available: {saved} ({staged[0]['size']} bytes)")
        return saved
