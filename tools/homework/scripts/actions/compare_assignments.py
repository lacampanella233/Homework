"""Present snapshot changes and, when bindings are supplied, all unbound assignments.

Shared record formats and comparison rules are documented in assignment_data;
UTF-8 JSON loading and validation are handled by assignment_storage.
"""

from argparse import Namespace
import sys
from common import HomeworkError, Repository
from assignment_data import compare_assignments, find_unbound_assignments
from assignment_storage import load_assignments, load_binding_index, load_course_mapping


def run(repo: Repository, args: Namespace) -> None:
    if not args.previous:
        raise HomeworkError("CompareAssignments requires --previous.")
    if not args.current:
        raise HomeworkError("CompareAssignments requires --current.")
    pre_assignments = load_assignments(args.previous)
    cur_assignments = load_assignments(args.current)
    new_assignments, updated_assignments = compare_assignments(pre_assignments, cur_assignments)
    course_mapping = load_course_mapping(args.course_mapping) if args.course_mapping else None
    bindings = load_binding_index(args.bindings) if args.bindings else None
    if bindings is not None:
        unbound_assignments = find_unbound_assignments(cur_assignments, bindings)

    if course_mapping is not None and bindings is not None:
        for assignment in new_assignments + updated_assignments:
            platform_id = (assignment["course_id"], assignment["assignment_id"])
            if (platform_id in bindings) and (assignment["course_id"] in course_mapping) and (bindings[platform_id][0] != course_mapping[assignment["course_id"]]):
                print(f"WARNING: [{assignment['course_id']} / {assignment['assignment_id']}] Default course {course_mapping[assignment['course_id']]} differs from bound course {bindings[platform_id][0]}", file=sys.stderr)

    for heading, assignments in (("New", new_assignments), ("\nUpdated", updated_assignments)):
        print(f"{heading} assignments ({len(assignments)})")
        for assignment in assignments:
            course_id, assignment_id = assignment["course_id"], assignment["assignment_id"]
            print(f"  [{course_id} / {assignment_id}] {assignment['title']}")
            if course_mapping is not None:
                print(f"    Local course: {course_mapping.get(course_id, '(unmapped)')}")
            if bindings is not None:
                target = bindings.get((course_id, assignment_id))
                if target is None:
                    print("    Local assignment: (unbound)")
                else:
                    print(f"    Local assignment: {target[0]}/{target[1]}")
            print(f"    Due: {assignment['due_at']}")

    if bindings is not None:
        print(f"\nUnbound assignments ({len(unbound_assignments)})")
        for assignment in unbound_assignments:
            print(f"  [{assignment['course_id']} / {assignment['assignment_id']}] {assignment['title']}")
            if course_mapping is not None:
                local_course = course_mapping.get(assignment["course_id"], "(unmapped)")
                print(f"    Local course: {local_course}")
            print(f"    Due: {assignment['due_at']}")
