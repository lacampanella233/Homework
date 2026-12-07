# AI-assisted tests for the platform-to-assignment data adapter.
import sys
import unittest
from copy import deepcopy
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

from learn_data import normalize_homeworks, validate_course_list


class NormalizeHomeworksTests(unittest.TestCase):
    def setUp(self):
        self.homework = {
            "id": "student_record_1",
            "baseId": "homework_1",
            "title": "第一次作业：ε-δ",
            "deadline": "2026-11-30T23:59:00+08:00",
            "submitted": False,
        }

    def test_convert_fields_using_base_id(self):
        actual = normalize_homeworks("course_1", [self.homework])

        self.assertEqual(actual, [{
            "course_id": "course_1",
            "assignment_id": "homework_1",
            "title": "第一次作业：ε-δ",
            "due_at": "2026-11-30T23:59:00+08:00",
        }])

    def test_empty_list(self):
        self.assertEqual(normalize_homeworks("course_1", []), [])

    def test_preserve_order_for_same_title_with_different_ids(self):
        other = dict(self.homework, id="student_record_2", baseId="homework_2")

        actual = normalize_homeworks("course_1", [other, self.homework])

        self.assertEqual([item["assignment_id"] for item in actual],
                         ["homework_2", "homework_1"])

    def test_preserve_input_and_create_independent_records(self):
        homeworks = [self.homework]
        original = deepcopy(homeworks)

        actual = normalize_homeworks("course_1", homeworks)

        self.assertEqual(homeworks, original)
        actual[0]["title"] = "只修改转换结果"
        self.assertEqual(homeworks, original)

    def test_repeated_base_id_is_rejected_without_changing_input(self):
        other = dict(self.homework, id="student_record_2", title="同一作业的新标题")
        homeworks = [self.homework, other]
        original = deepcopy(homeworks)

        with self.assertRaisesRegex(ValueError, "homework_1"):
            normalize_homeworks("course_1", homeworks)

        self.assertEqual(homeworks, original)


class ValidateCourseListTests(unittest.TestCase):
    def setUp(self):
        self.data = {
            "semester_id": "semester_demo",
            "courses": [{"course_id": "course_a", "english_name": "Algebra I"}],
        }

    def test_valid_input_preserves_order_names_and_extra_fields(self):
        self.data["note"] = {"source": "fake"}
        self.data["courses"].extend([
            {"course_id": "course_b", "english_name": "Algebra I", "extra": [1]},
            {"course_id": "course_c", "english_name": ""},
        ])
        original = deepcopy(self.data)

        self.assertIsNone(validate_course_list(self.data))

        self.assertEqual(self.data, original)

    def test_empty_courses_is_valid_and_keeps_semester(self):
        data = {"semester_id": "semester_demo", "courses": []}
        original = deepcopy(data)

        self.assertIsNone(validate_course_list(data))
        self.assertEqual(data, original)

    def test_non_dictionary_response_is_rejected(self):
        for data in (None, [], "semester_demo", 12, True):
            with self.subTest(data=data):
                with self.assertRaisesRegex(ValueError, "dictionary"):
                    validate_course_list(data)

    def test_missing_or_invalid_top_level_fields_are_rejected(self):
        cases = [({}, "semester_id"), ({"semester_id": "semester_demo"}, "courses")]
        for value in (None, 12, True, []):
            cases.append((dict(self.data, semester_id=value), "semester_id"))
        for value in (None, {}, "courses", (), True):
            cases.append((dict(self.data, courses=value), "courses"))
        for data, field in cases:
            with self.subTest(data=data):
                original = deepcopy(data)
                with self.assertRaisesRegex(ValueError, field):
                    validate_course_list(data)
                self.assertEqual(data, original)

    def test_non_dictionary_course_identifies_its_position(self):
        for course in (None, [], "course_b", 12, True):
            with self.subTest(course=course):
                data = deepcopy(self.data)
                data["courses"].append(course)
                original = deepcopy(data)
                with self.assertRaisesRegex(ValueError, "index 1"):
                    validate_course_list(data)
                self.assertEqual(data, original)

    def test_missing_or_invalid_course_fields_identify_position_and_field(self):
        cases = [({}, "course_id"), ({"course_id": "course_b"}, "english_name")]
        for field in ("course_id", "english_name"):
            for value in (None, 12, True, [], {}):
                course = {"course_id": "course_b", "english_name": "Physics I", field: value}
                cases.append((course, field))
        for course, field in cases:
            with self.subTest(course=course):
                data = deepcopy(self.data)
                data["courses"].append(course)
                original = deepcopy(data)
                with self.assertRaisesRegex(ValueError, f"index 1.*{field}"):
                    validate_course_list(data)
                self.assertEqual(data, original)

    def test_empty_or_whitespace_ids_are_rejected(self):
        for field in ("semester_id", "course_id"):
            for value in ("", " ", "\t\n"):
                with self.subTest(field=field, value=value):
                    data = deepcopy(self.data)
                    if field == "semester_id":
                        data[field] = value
                    else:
                        data["courses"][0][field] = value
                    original = deepcopy(data)
                    with self.assertRaisesRegex(ValueError, field):
                        validate_course_list(data)
                    self.assertEqual(data, original)

    def test_repeated_id_is_rejected_even_when_names_differ(self):
        self.data["courses"].append({"course_id": "course_a", "english_name": "Other name"})
        original = deepcopy(self.data)

        with self.assertRaisesRegex(ValueError, "course_id.*index 1"):
            validate_course_list(self.data)

        self.assertEqual(self.data, original)
