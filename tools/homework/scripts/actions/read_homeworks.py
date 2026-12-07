from common import Repository, HomeworkError
from argparse import Namespace
from session_storage import validate_session_path
from pathlib import Path
from learn_bridge import read_node_homeworks
from saved_login import read_saved


def run(repo: Repository, args: Namespace) -> None:
    """Read and display a course's homework list using the selected session."""
    if not args.course_id or not args.course_id.strip():
        raise HomeworkError("Argument course-id is required.")
    if args.session_file:
        session_path = validate_session_path(args.session_file, repo.root)
        script_path = Path(__file__).resolve().parents[2] / "node" / "read-homeworks.mjs"
        assignments = read_node_homeworks(args.course_id, session_path, script_path)
    else:
        assignments = read_saved("homeworks", args.course_id)



    print(f"course_id: {args.course_id}")
    print(f"assignments: {len(assignments)} in total\n")
    for assignment in assignments:
        print(f"    assignment_id: {assignment['assignment_id']}")
        print(f"    title: {assignment['title']}")
        if assignment['due_at']:
            print(f"    due_at: {assignment['due_at']}")
        else:
            print(f"    due_at: (not given)")
