import json
from pathlib import Path
import subprocess
from typing import Union

from assignment_data import Assignment
from common import HomeworkError
from learn_data import normalize_homeworks, validate_course_list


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
    try:
        result = subprocess.run(
            ["node", str(Path(script_path).expanduser().resolve()),
             str(Path(session_file).expanduser().resolve())],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=30,
        )
    except OSError:
        raise HomeworkError("Cannot start Node; check its installation and PATH.") from None
    except subprocess.TimeoutExpired:
        raise HomeworkError("Node course reader timed out after 30 seconds.") from None
    except UnicodeError:
        raise HomeworkError("Node course reader output must be UTF-8.") from None

    if result.returncode != 0:
        raise HomeworkError(f"Node course reader failed with exit code {result.returncode}.")

    try:
        data = json.loads(result.stdout)
    except json.JSONDecodeError:
        raise HomeworkError("Node course reader did not return valid JSON.") from None

    validate_course_list(data)
    return data
