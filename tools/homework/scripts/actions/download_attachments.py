"""AI-assisted confirmed attachment downloads into an existing bound homework."""

from argparse import Namespace
from pathlib import Path
from tempfile import TemporaryDirectory

from attachment_bridge import download_node_attachments, validate_downloaded_attachments
from attachment_storage import archive_attachment
from assignment_storage import load_binding_index
from common import HomeworkError, Repository, preview
from saved_login import download_saved_attachments
from session_storage import validate_session_path


def _bound_target(repo: Repository, args: Namespace) -> Path:
    target = load_binding_index(args.bindings).get((args.course_id, args.assignment_id))
    if target is None:
        raise HomeworkError("Assignment is not bound; confirm its local target with BindAssignment first.")
    course, number = target
    repo.course_path(course)
    if (repo.root / course).is_symlink() or (repo.root / course / str(number)).is_symlink():
        raise HomeworkError("Bound assignment directories must not be symbolic links.")
    path = repo.assignment(course, number)[2]
    source = path / f"{number}.tex"
    if source.is_symlink() or not source.is_file():
        raise HomeworkError("Bound assignment must have an existing regular main .tex file.")
    return path


def run(repo: Repository, args: Namespace) -> None:
    """Preview the binding or download and preserve its original teacher attachments."""
    for name in ("course_id", "assignment_id"):
        value = getattr(args, name)
        if not value or not value.strip():
            raise HomeworkError(f"DownloadAttachments requires --{name.replace('_', '-')}.")
    if not args.bindings:
        raise HomeworkError("DownloadAttachments requires --bindings.")
    target = _bound_target(repo, args)
    branch = repo.branch()
    session = validate_session_path(args.session_file, repo.root) if args.session_file else None
    repo.plan("download teacher attachments", [
        f"platform assignment: {args.course_id} / {args.assignment_id}",
        f"bound target: {target}",
        "use a manual session file" if session else "use the saved Keychain login",
        "read the selected homework's teacher attachment and download into a private temporary directory",
        "preserve filenames where safe; reuse identical copies, rename conflicts, never overwrite",
        "no binding or Git changes",
    ])
    if preview(args):
        return
    with TemporaryDirectory(prefix="homework-attachments-") as directory:
        stage = Path(directory)
        if session:
            files = download_node_attachments(args.course_id, args.assignment_id, session, stage)
        else:
            files = download_saved_attachments(args.course_id, args.assignment_id, stage)
        files = validate_downloaded_attachments(files, stage)
        if repo.branch() != branch or _bound_target(repo, args) != target:
            raise HomeworkError("Branch or bound target changed during download; rerun the preview.")
        if not files:
            print("No teacher attachment was returned by the SDK; verify the platform page if one was expected.")
        for file in files:
            saved = archive_attachment(Path(file["path"]), target)
            print(f"Attachment available: {saved} ({file['size']} bytes)")
