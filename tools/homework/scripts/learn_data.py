from typing import TypedDict
from assignment_data import Assignment, validate_assignment_ids


class LearnHomework(TypedDict):
    baseId: str
    title: str
    deadline: str


def normalize_homeworks(
    course_id: str, homeworks: list[LearnHomework]
) -> list[Assignment]:
    """Normalize homeworks from thu-learn-lib, and check the assignments."""
    assignments = [{
        "course_id": course_id,
        "assignment_id": homework["baseId"],
        "title": homework["title"],
        "due_at": homework["deadline"],
    } for homework in homeworks]

    validate_assignment_ids(assignments)
    return assignments


# AI-assisted validation of the agreed course-list response.
def validate_course_list(data: object) -> None:
    """Validate a semester course list, raising ValueError for invalid data."""
    if not isinstance(data, dict):
        raise ValueError("Course list must be a dictionary.")
    for field in ("semester_id", "courses"):
        if field not in data:
            raise ValueError(f"Course list is missing required field '{field}'.")
    if not isinstance(data["semester_id"], str) or not data["semester_id"].strip():
        raise ValueError("Field 'semester_id' must be a non-empty string.")
    if not isinstance(data["courses"], list):
        raise ValueError("Field 'courses' must be a list.")

    course_ids = set()
    for index, course in enumerate(data["courses"]):
        if not isinstance(course, dict):
            raise ValueError(f"Course at index {index} must be a dictionary.")
        for field in ("course_id", "english_name"):
            if field not in course:
                raise ValueError(f"Course at index {index} is missing required field '{field}'.")
            if not isinstance(course[field], str):
                raise ValueError(f"Course at index {index} field '{field}' must be a string.")
        course_id = course["course_id"]
        if not course_id.strip():
            raise ValueError(f"Course at index {index} field 'course_id' must be non-empty.")
        if course_id in course_ids:
            raise ValueError(f"Repeated course_id at course index {index}.")
        course_ids.add(course_id)
