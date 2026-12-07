from common import Repository, HomeworkError
from argparse import Namespace
from session_storage import validate_session_path
from learn_bridge import read_node_courses
from saved_login import read_saved
from pathlib import Path

def run(repo: Repository, args: Namespace) -> None:
    if args.session_file:
        session_path = validate_session_path(args.session_file, repo.root)
        script_path = Path(__file__).resolve().parents[2] / "node" / "read-courses.mjs"
        courses = read_node_courses(session_path, script_path)
    else:
        courses = read_saved("courses")

    print(f"semester_id: {courses['semester_id']}")
    print(f"courses: {len(courses['courses'])} in total\n")
    for course in courses['courses']:
        print(f"course_id: {course['course_id']}")
        if course['english_name']:
            print(f"name: {course['english_name']}\n")
        else:
            print("name: (not given)\n")
