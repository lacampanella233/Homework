import json
from pathlib import Path
import subprocess
from typing import Union

from assignment_data import Assignment
from common import HomeworkError
from learn_data import normalize_homeworks, validate_course_files, validate_course_list


def read_node_homeworks(
    course_id: str, session_file: Union[str, Path], script_path: Union[str, Path]
) -> list[Assignment]:
    """Run a Node script and convert its JSON homework list to assignments."""
    try:
        result = subprocess.run(
            ["node", str(Path(script_path).expanduser().resolve()), str(Path(session_file).expanduser().resolve()), course_id],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=30,
        )
    except OSError:
        raise HomeworkError("Cannot start Node; check its installation and PATH.") from None
    except subprocess.TimeoutExpired:
        raise HomeworkError("Node homework reader timed out after 30 seconds.") from None
    except UnicodeError:
        raise HomeworkError("Node homework reader output must be UTF-8.") from None

    # Do not parse failed output or include potentially sensitive diagnostics.
    if result.returncode != 0:
        raise HomeworkError(
            f"Node homework reader failed with exit code {result.returncode}."
        )

    try:
        homeworks = json.loads(result.stdout)
    except json.JSONDecodeError:
        raise HomeworkError("Node homework reader did not return valid JSON.") from None

    if not isinstance(homeworks, list):
        raise HomeworkError("Node homework reader must return a JSON list.")
    for index, homework in enumerate(homeworks, start=1):
        if not isinstance(homework, dict):
            raise HomeworkError(f"Node homework record {index} must be an object.")
        for field in ("baseId", "title", "deadline"):
            if not isinstance(homework.get(field), str):
                raise HomeworkError(
                    f"Node homework record {index}: {field} must be a string."
                )

    return normalize_homeworks(course_id, homeworks)


# AI-assisted course bridge; the homework reader above keeps its existing contract.
def read_node_courses(
    session_file: Union[str, Path], script_path: Union[str, Path]
) -> dict:
    """Run a Node reader and return its validated semester course list."""
    data = _read_node_json("course", session_file, script_path)
    validate_course_list(data)
    return data


def read_node_course_files(course_id: str, session_file: Path) -> list[dict]:
    """Read one course's file metadata through the manual session client."""
    script = Path(__file__).resolve().parents[1] / "node" / "read-course-files.mjs"
    data = _read_node_json("course file", session_file, script, course_id)
    validate_course_files(data)
    return data


def _read_node_json(label, session_file, script_path, *args):
    try:
        result = subprocess.run(
            ["node", str(Path(script_path).expanduser().resolve()),
             str(Path(session_file).expanduser().resolve()), *args],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=30,
        )
    except OSError:
        raise HomeworkError("Cannot start Node; check its installation and PATH.") from None
    except subprocess.TimeoutExpired:
        raise HomeworkError(f"Node {label} reader timed out after 30 seconds.") from None
    except UnicodeError:
        raise HomeworkError(f"Node {label} reader output must be UTF-8.") from None

    if result.returncode != 0:
        raise HomeworkError(f"Node {label} reader failed with exit code {result.returncode}.")

    try:
        data = json.loads(result.stdout)
    except json.JSONDecodeError:
        raise HomeworkError(f"Node {label} reader did not return valid JSON.") from None
    return data
