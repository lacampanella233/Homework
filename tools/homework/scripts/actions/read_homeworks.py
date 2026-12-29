from common import Repository, HomeworkError, preview
from argparse import Namespace
from session_storage import validate_session_path
from pathlib import Path
from learn_bridge import read_node_homeworks
from saved_login import read_saved
from assignment_storage import save_assignments


def run(repo: Repository, args: Namespace) -> None:
    """Read and display a course's homework, optionally saving a confirmed snapshot."""
    if not args.course_id or not args.course_id.strip():
        raise HomeworkError("Argument course-id is required.")

    output_path = None
    if args.output is not None:
        output_path = args.output.expanduser().absolute()
        if output_path.is_symlink():
            raise HomeworkError("Snapshot destination must not be a symbolic link.")
        if not output_path.parent.is_dir():
            raise HomeworkError("Snapshot parent directory must already exist.")
        exists = output_path.exists()
        if exists and not output_path.is_file():
            raise HomeworkError("Snapshot destination must be a regular file.")
        if exists and not args.overwrite:
            raise HomeworkError("Snapshot already exists; use --overwrite to replace it.")
        print(f"Course: {args.course_id}")
        print(f"Output: {output_path}")
        print(f"Operation: {'replace' if exists else 'create'} snapshot")
        if preview(args):
            return

    assignments = read_assignments(repo, args)
    if output_path is not None:
        save_assignments(output_path, assignments, overwrite=args.overwrite)


    print(f"course_id: {args.course_id}")
    print(f"assignments: {len(assignments)} in total\n")
    for assignment in assignments:
        print(f"    assignment_id: {assignment['assignment_id']}")
        print(f"    title: {assignment['title']}")
        if assignment['due_at']:
            print(f"    due_at: {assignment['due_at']}")
        else:
            print(f"    due_at: (not given)")
    if output_path is not None:
        print(f"Saved {len(assignments)} assignments to {output_path}")


def read_assignments(repo, args):
    if args.session_file:
        session_path = validate_session_path(args.session_file, repo.root)
        script_path = Path(__file__).resolve().parents[2] / "node" / "read-homeworks.mjs"
        assignments = read_node_homeworks(args.course_id, session_path, script_path)
    else:
        assignments = read_saved("homeworks", args.course_id)
    return assignments
