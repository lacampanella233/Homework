import sys
import unittest
from pathlib import Path
import json
import os
import tempfile
from copy import deepcopy
from shutil import copyfile
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

from assignment_storage import (
    _validate_assignment_fields,
    load_assignments,
    save_assignments,
    load_course_mapping,
    load_bindings,
    save_bindings,
    backup_bindings,
)
from assignment_data import compare_assignments


# AI-assisted tests for the extracted pure field validator.
class ValidateAssignmentFieldsTests(unittest.TestCase):
    def setUp(self):
        self.assignment = {
            "course_id": "course_1", "assignment_id": "hw_1",
            "title": "代数 ε-δ", "due_at": "",
        }

    def test_valid_inputs_return_none_and_preserve_all_data(self):
        for data in ([], [self.assignment], [dict(self.assignment, metadata={"tags": ["original"]})],
                     [{field: "" for field in self.assignment}]):
            with self.subTest(data=data):
                original = deepcopy(data)
                self.assertIsNone(_validate_assignment_fields(data))
                self.assertEqual(data, original)

    def test_snapshot_must_be_a_list(self):
        for data in (None, {}, True, 1, "[]", ()):
            with self.subTest(data=data):
                with self.assertRaisesRegex(ValueError, "snapshot must be a list"):
                    _validate_assignment_fields(data)

    def test_record_error_identifies_its_index_without_changing_input(self):
        for record in (None, True, 1, "record", []):
            with self.subTest(record=record):
                data = [self.assignment, record]
                original = deepcopy(data)
                with self.assertRaisesRegex(ValueError, "index 1 must be a dictionary"):
                    _validate_assignment_fields(data)
                self.assertEqual(data, original)

    def test_each_required_field_is_checked(self):
        for field in self.assignment:
            with self.subTest(field=field):
                incomplete = self.assignment.copy()
                del incomplete[field]
                with self.assertRaisesRegex(ValueError, f"index 1.*missing required field '{field}'"):
                    _validate_assignment_fields([self.assignment, incomplete])

    def test_each_field_rejects_non_strings_without_changing_input(self):
        for field in self.assignment:
            for value in (None, True, 1, 1.5, [], {}):
                with self.subTest(field=field, value=value):
                    data = [dict(self.assignment, **{field: value})]
                    original = deepcopy(data)
                    with self.assertRaisesRegex(ValueError, f"index 0.*'{field}' must be a string"):
                        _validate_assignment_fields(data)
                    self.assertEqual(data, original)

    def test_duplicate_identity_is_left_to_the_separate_identity_validator(self):
        self.assertIsNone(_validate_assignment_fields([self.assignment, self.assignment.copy()]))


class LoadAssignmentsTests(unittest.TestCase):
    def test_loading_still_rejects_duplicate_identities(self):
        assignment = {"course_id": "course_1", "assignment_id": "hw_1", "title": "代数", "due_at": ""}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "snapshot.json"
            path.write_text(json.dumps([assignment, assignment]), encoding="utf-8")
            original = path.read_bytes()
            with self.assertRaisesRegex(ValueError, "Repeated assignment identity"):
                load_assignments(path)
            self.assertEqual(path.read_bytes(), original)

    def test_loading_preserves_empty_list_and_extra_fields(self):
        assignment = {"course_id": "course_1", "assignment_id": "hw_1", "title": "代数", "due_at": "", "metadata": {"tags": ["original"]}}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "snapshot.json"
            for data in ([], [assignment]):
                with self.subTest(data=data):
                    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
                    original = path.read_bytes()
                    self.assertEqual(load_assignments(path), data)
                    self.assertEqual(path.read_bytes(), original)

    def test_load_valid_snapshot(self):
        expected = [
            {
                "course_id": "course_1",
                "assignment_id": "assignment_1",
                "title": "第一次作业",
                "due_at": "2026-11-20 23:59",
            }
        ]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "snapshot.json"
            path.write_text(
                json.dumps(expected, ensure_ascii=False),
                encoding="utf-8",
            )
            actual = load_assignments(path)
            self.assertEqual(actual, expected)

    def test_missing_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "missing.json"
            with self.assertRaises(FileNotFoundError):
                load_assignments(path)

    def test_invalid_json(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invalid.json"
            path.write_text('{"course_id":', encoding="utf-8")
            with self.assertRaises(json.JSONDecodeError):
                load_assignments(path)

    def test_snapshot_must_be_list(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "snapshot_not_list.json"
            path.write_text("{}", encoding="utf-8")
            with self.assertRaises(ValueError):
                load_assignments(path)

    def test_assignment_must_be_dictionary(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "assignment_not_dictionary.json"
            path.write_text('[1]', encoding="utf-8")
            with self.assertRaises(ValueError):
                load_assignments(path)

    def test_missing_required_field(self):
        fake_assignment = {
            "course_id": "course_1",
            "assignment_id": "assignment_1",
            "title": "第一次作业",
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "assignment_missing_field.json"
            path.write_text(
                json.dumps([fake_assignment], ensure_ascii=False),
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                load_assignments(path)

    def test_field_must_be_string(self):
        fake_assignment = {
            "course_id": "course_1",
            "assignment_id": "assignment_1",
            "title": "第一次作业",
            "due_at": 1
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "assignment_field_not_string.json"
            path.write_text(
                json.dumps([fake_assignment], ensure_ascii=False),
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                load_assignments(path)

    def test_load_and_compare_snapshots(self):
        old_assignment = {
            "course_id": "course_1",
            "assignment_id": "assignment_1",
            "title": "第一次作业",
            "due_at": "2026-11-20 23:59"
        }
        changed_assignment = {
            "course_id": "course_1",
            "assignment_id": "assignment_1",
            "title": "第一次作业",
            "due_at": "2026-11-21 23:59"
        }
        added_assignment = {
            "course_id": "course_1",
            "assignment_id": "assignment_2",
            "title": "第二次作业",
            "due_at": "2026-11-22 23:59"
        }
        with tempfile.TemporaryDirectory() as directory:
            previous_path = Path(directory) / "previous.json"
            current_path = Path(directory) / "current.json"
            previous_path.write_text(
                json.dumps([old_assignment], ensure_ascii=False),
                encoding="utf-8",
            )
            current_path.write_text(
                json.dumps([changed_assignment, added_assignment], ensure_ascii=False),
                encoding="utf-8",
            )
            previous = load_assignments(previous_path)
            current = load_assignments(current_path)
            new, updated = compare_assignments(previous, current)
            self.assertEqual(new, [added_assignment])
            self.assertEqual(updated, [changed_assignment])


# AI-assisted tests for snapshot publication without unintended overwrites.
class SaveAssignmentsTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(prefix="快照 save ")
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)
        self.path = self.directory / "课程 snapshot.json"
        self.assignment = {
            "course_id": "course_1", "assignment_id": "hw_1",
            "title": "代数 ε-δ", "due_at": "",
        }
        self.original = b"original snapshot bytes\n"

    def assert_only_target_remains(self):
        self.assertEqual(set(self.directory.iterdir()), {self.path})

    def test_new_snapshot_roundtrip_preserves_unicode_extra_fields_and_input(self):
        assignments = [dict(self.assignment, metadata={"tags": ["original"]}),
                       dict(self.assignment, assignment_id="hw_2")]
        original = deepcopy(assignments)
        self.assertIsNone(save_assignments(str(self.path), assignments))
        self.assertEqual(load_assignments(self.path), assignments)
        self.assertEqual(assignments, original)
        contents = self.path.read_text(encoding="utf-8")
        self.assertIn("代数 ε-δ", contents)
        self.assertIn('\n  {', contents)
        self.assert_only_target_remains()

    def test_empty_snapshot_is_saved(self):
        save_assignments(self.path, [])
        self.assertEqual(load_assignments(self.path), [])
        self.assert_only_target_remains()

    def test_default_refuses_existing_target_without_changing_its_bytes(self):
        self.path.write_bytes(self.original)
        with self.assertRaises(FileExistsError):
            save_assignments(self.path, [self.assignment])
        self.assertEqual(self.path.read_bytes(), self.original)
        self.assert_only_target_remains()

    def test_explicit_overwrite_replaces_or_creates_target(self):
        for existing in (False, True):
            with self.subTest(existing=existing):
                if existing:
                    self.path.write_bytes(self.original)
                save_assignments(self.path, [self.assignment], overwrite=True)
                self.assertEqual(load_assignments(self.path), [self.assignment])
                self.assert_only_target_remains()
                self.path.unlink()

    def test_invalid_fields_or_duplicate_ids_stop_before_creating_tempfile(self):
        self.path.write_bytes(self.original)
        for assignments in ({}, [None], [dict(self.assignment, title=None)],
                            [self.assignment, self.assignment.copy()]):
            with self.subTest(assignments=assignments):
                with patch("assignment_storage.NamedTemporaryFile") as temporary:
                    with self.assertRaises(ValueError):
                        save_assignments(self.path, assignments, overwrite=True)
                temporary.assert_not_called()
                self.assertEqual(self.path.read_bytes(), self.original)
                self.assert_only_target_remains()

    def test_symlinks_and_dangling_symlinks_are_rejected_in_both_modes(self):
        target = self.directory / "original.json"
        for existing in (False, True):
            if existing:
                target.write_bytes(self.original)
            self.path.symlink_to(target)
            for overwrite in (False, True):
                with self.subTest(existing=existing, overwrite=overwrite):
                    with self.assertRaisesRegex(ValueError, "symbolic link"):
                        save_assignments(self.path, [], overwrite=overwrite)
                    self.assertTrue(self.path.is_symlink())
                    self.assertEqual(target.exists(), existing)
                    if existing:
                        self.assertEqual(target.read_bytes(), self.original)
            self.path.unlink()

    def test_missing_parent_is_not_created(self):
        parent = self.directory / "missing"
        for overwrite in (False, True):
            with self.subTest(overwrite=overwrite):
                with self.assertRaises(FileNotFoundError):
                    save_assignments(parent / "snapshot.json", [], overwrite=overwrite)
                self.assertFalse(parent.exists())
        self.assertEqual(list(self.directory.iterdir()), [])

    def test_tilde_path_expands_without_changing_the_home_directory(self):
        # Use the real expansion rule with a route back to our disposable directory.
        path = Path("~") / os.path.relpath(self.path, Path.home())
        save_assignments(str(path), [self.assignment])
        self.assertEqual(load_assignments(self.path), [self.assignment])
        self.assert_only_target_remains()

    def test_partial_write_error_or_interrupt_preserves_target_and_cleans_tempfile(self):
        self.path.write_bytes(self.original)
        for failure in (OSError("Simulated write failure"), KeyboardInterrupt()):
            with self.subTest(error=type(failure).__name__):
                def fail_write(assignments, file, **options):
                    file.write("[")
                    raise failure
                with patch("assignment_storage.json.dump", side_effect=fail_write):
                    with self.assertRaises(type(failure)) as caught:
                        save_assignments(self.path, [self.assignment], overwrite=True)
                self.assertIs(caught.exception, failure)
                self.assertEqual(self.path.read_bytes(), self.original)
                self.assert_only_target_remains()

    def test_serialization_error_preserves_target_and_cleans_tempfile(self):
        self.path.write_bytes(self.original)
        assignments = [dict(self.assignment, metadata={"unsupported set"})]
        with self.assertRaises(TypeError):
            save_assignments(self.path, assignments, overwrite=True)
        self.assertEqual(self.path.read_bytes(), self.original)
        self.assert_only_target_remains()

    def test_publish_failure_preserves_target_and_cleans_tempfile(self):
        self.path.write_bytes(self.original)
        for overwrite, operation in ((False, "assignment_storage.os.link"), (True, "assignment_storage.Path.replace")):
            with self.subTest(overwrite=overwrite):
                failure = PermissionError("Simulated publication failure")
                with patch(operation, side_effect=failure):
                    with self.assertRaises(PermissionError) as caught:
                        save_assignments(self.path, [self.assignment], overwrite=overwrite)
                self.assertIs(caught.exception, failure)
                self.assertEqual(self.path.read_bytes(), self.original)
                self.assert_only_target_remains()

    def test_tempfile_creation_failure_preserves_target(self):
        self.path.write_bytes(self.original)
        with patch("assignment_storage.NamedTemporaryFile", side_effect=PermissionError("Cannot create temp")):
            with self.assertRaises(PermissionError):
                save_assignments(self.path, [], overwrite=True)
        self.assertEqual(self.path.read_bytes(), self.original)
        self.assert_only_target_remains()

    def test_target_created_during_write_is_not_overwritten(self):
        dump = json.dump
        def competing_write(assignments, file, **options):
            dump(assignments, file, **options)
            self.path.write_bytes(b"created by another writer")
        with patch("assignment_storage.json.dump", side_effect=competing_write):
            with self.assertRaises(FileExistsError):
                save_assignments(self.path, [self.assignment])
        self.assertEqual(self.path.read_bytes(), b"created by another writer")
        self.assert_only_target_remains()


# AI-assisted tests for course mapping loading.
class LoadCourseMappingTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "课程 mapping.json"

    def test_load_valid_mapping_from_path_and_string(self):
        expected = {"course_1": "Algebra-1", "course_2": "物理课程"}
        self.path.write_text(
            json.dumps(expected, ensure_ascii=False), encoding="utf-8"
        )
        original_contents = self.path.read_bytes()

        for path in (self.path, str(self.path)):
            with self.subTest(path=path):
                self.assertEqual(load_course_mapping(path), expected)
        self.assertEqual(self.path.read_bytes(), original_contents)

    def test_load_empty_mapping(self):
        self.path.write_text("{}", encoding="utf-8")

        self.assertEqual(load_course_mapping(self.path), {})

    def test_missing_file(self):
        with self.assertRaises(FileNotFoundError):
            load_course_mapping(self.path)

    def test_invalid_json(self):
        self.path.write_text('{"course_1":', encoding="utf-8")

        with self.assertRaises(json.JSONDecodeError):
            load_course_mapping(self.path)

    def test_mapping_must_be_dictionary(self):
        for data in ([], None, True, 1, "Algebra-1"):
            with self.subTest(data=data):
                self.path.write_text(json.dumps(data), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "dictionary"):
                    load_course_mapping(self.path)

    def test_local_course_must_be_string(self):
        for value in (1, 1.5, True, None, [], {}):
            with self.subTest(value=value):
                data = {"valid_course": "Algebra-1", "invalid_course": value}
                self.path.write_text(json.dumps(data), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "invalid_course.*string"):
                    load_course_mapping(self.path)


class LoadBindingsTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "bindings.json"
        self.binding = {
            "course_id": "course_1",
            "assignment_id": "assignment_1",
            "local_course": "Analysis-1",
            "local_number": 7,
        }

    def write_bindings(self, data):
        self.path.write_text(json.dumps(data), encoding="utf-8")

    def test_load_valid_bindings_in_order(self):
        other = dict(self.binding, course_id="course_2", local_course="Algebra-1")
        expected = [other, self.binding]
        self.write_bindings(expected)

        self.assertEqual(load_bindings(self.path), expected)

    def test_load_empty_bindings(self):
        self.write_bindings([])

        self.assertEqual(load_bindings(self.path), [])

    def test_missing_file(self):
        with self.assertRaises(FileNotFoundError):
            load_bindings(self.path)

    def test_invalid_json(self):
        self.path.write_text("[{", encoding="utf-8")

        with self.assertRaises(json.JSONDecodeError):
            load_bindings(self.path)

    def test_invalid_structure(self):
        for data in ({}, [1]):
            with self.subTest(data=data):
                self.write_bindings(data)
                with self.assertRaises(ValueError):
                    load_bindings(self.path)

    def test_missing_required_field(self):
        for field in self.binding:
            with self.subTest(field=field):
                incomplete = self.binding.copy()
                del incomplete[field]
                self.write_bindings([incomplete])
                with self.assertRaisesRegex(ValueError, field):
                    load_bindings(self.path)

    def test_name_fields_must_be_strings(self):
        for field in ("course_id", "assignment_id", "local_course"):
            with self.subTest(field=field):
                self.write_bindings([dict(self.binding, **{field: 1})])
                with self.assertRaisesRegex(ValueError, field):
                    load_bindings(self.path)

    def test_local_number_must_be_positive_integer(self):
        for number in (0, -1, True, False, 1.0, "7"):
            with self.subTest(number=number):
                self.write_bindings([dict(self.binding, local_number=number)])
                with self.assertRaisesRegex(ValueError, "local_number.*positive integer"):
                    load_bindings(self.path)

    def test_repeated_platform_id_is_rejected(self):
        self.write_bindings([self.binding, self.binding.copy()])

        with self.assertRaisesRegex(ValueError, "course_1.*assignment_1"):
            load_bindings(self.path)

    def test_repeated_local_position_is_rejected(self):
        other = dict(self.binding, assignment_id="assignment_2")
        self.write_bindings([self.binding, other])

        with self.assertRaisesRegex(ValueError, "Analysis-1.*7"):
            load_bindings(self.path)


# AI-assisted tests for safe binding persistence.
class SaveBindingsTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "bindings.json"
        self.original_contents = b"[]\n"
        self.path.write_bytes(self.original_contents)
        self.binding = {
            "course_id": "course_1",
            "assignment_id": "assignment_1",
            "local_course": "分析课程",
            "local_number": 7,
        }

    def test_save_new_file_using_string_path(self):
        self.path.unlink()
        other = dict(self.binding, assignment_id="assignment_2", local_number=8)
        expected = [other, self.binding]

        save_bindings(str(self.path), expected)

        self.assertEqual(load_bindings(self.path), expected)
        self.assertIn("分析课程", self.path.read_text(encoding="utf-8"))
        self.assertEqual(set(self.path.parent.iterdir()), {self.path})

    def test_replace_existing_file(self):
        save_bindings(self.path, [self.binding])

        self.assertEqual(load_bindings(self.path), [self.binding])
        self.assertEqual(set(self.path.parent.iterdir()), {self.path})

    def test_save_empty_bindings(self):
        save_bindings(self.path, [])

        self.assertEqual(load_bindings(self.path), [])
        self.assertEqual(set(self.path.parent.iterdir()), {self.path})

    def test_invalid_bindings_preserve_existing_file(self):
        invalid_cases = [
            [dict(self.binding, local_number=0)],
            [dict(self.binding, local_number=True)],
            [self.binding, self.binding.copy()],
            [self.binding, dict(self.binding, assignment_id="assignment_2")],
        ]
        for bindings in invalid_cases:
            with self.subTest(bindings=bindings):
                with self.assertRaises(ValueError):
                    save_bindings(self.path, bindings)
                self.assertEqual(self.path.read_bytes(), self.original_contents)
                self.assertEqual(set(self.path.parent.iterdir()), {self.path})

    def test_partial_write_failure_preserves_file_and_cleans_temp(self):
        failure = OSError("Simulated write failure")

        def fail_write(bindings, file, **options):
            file.write("[")
            raise failure

        with patch("assignment_storage.json.dump", side_effect=fail_write):
            with self.assertRaises(OSError) as raised:
                save_bindings(self.path, [self.binding])

        self.assertIs(raised.exception, failure)
        self.assertEqual(self.path.read_bytes(), self.original_contents)
        self.assertEqual(set(self.path.parent.iterdir()), {self.path})

    def test_replace_failure_preserves_file_and_cleans_temp(self):
        failure = PermissionError("Simulated replace failure")
        with patch.object(Path, "replace", side_effect=failure):
            with self.assertRaises(PermissionError) as raised:
                save_bindings(self.path, [self.binding])

        self.assertIs(raised.exception, failure)
        self.assertEqual(self.path.read_bytes(), self.original_contents)
        self.assertEqual(set(self.path.parent.iterdir()), {self.path})

    def test_serialization_failure_preserves_file_and_cleans_temp(self):
        binding = dict(self.binding, metadata={"unsupported set"})

        with self.assertRaises(TypeError):
            save_bindings(self.path, [binding])

        self.assertEqual(self.path.read_bytes(), self.original_contents)
        self.assertEqual(set(self.path.parent.iterdir()), {self.path})

    def test_tempfile_creation_failure_preserves_file(self):
        failure = PermissionError("Simulated temporary-file creation failure")
        with patch("assignment_storage.NamedTemporaryFile", side_effect=failure):
            with self.assertRaises(PermissionError) as raised:
                save_bindings(self.path, [self.binding])

        self.assertIs(raised.exception, failure)
        self.assertEqual(self.path.read_bytes(), self.original_contents)
        self.assertEqual(set(self.path.parent.iterdir()), {self.path})


# AI-assisted tests for a single rolling binding backup.
class BackupBindingsTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "课程 bindings.json"
        self.backup_path = self.path.with_name(self.path.name + ".bak")

    def test_copy_exact_bytes_without_parsing_json(self):
        contents = b"not JSON\r\n\x00\xff"
        self.path.write_bytes(contents)

        for path in (self.path, str(self.path)):
            with self.subTest(path=path):
                self.assertEqual(backup_bindings(path), self.backup_path)
                self.assertEqual(self.backup_path.read_bytes(), contents)
                self.assertEqual(self.path.read_bytes(), contents)

    def test_repeated_backup_replaces_previous_version(self):
        self.path.write_bytes(b"first version")
        backup_bindings(self.path)
        self.path.write_bytes(b"second version")

        self.assertEqual(backup_bindings(self.path), self.backup_path)

        self.assertEqual(self.backup_path.read_bytes(), b"second version")
        self.assertEqual(self.path.read_bytes(), b"second version")
        self.assertEqual(set(self.path.parent.iterdir()), {self.path, self.backup_path})

    def test_missing_source_raises_without_creating_backup(self):
        with self.assertRaises(FileNotFoundError):
            backup_bindings(self.path)

        self.assertEqual(list(self.path.parent.iterdir()), [])

    def test_copy_failure_propagates_and_preserves_source(self):
        contents = b"[]\n"
        self.path.write_bytes(contents)
        self.backup_path.mkdir()

        with self.assertRaises(IsADirectoryError):
            backup_bindings(self.path)

        self.assertEqual(self.path.read_bytes(), contents)
        self.assertTrue(self.backup_path.is_dir())

    def test_restore_previous_bindings_from_backup(self):
        binding = {
            "course_id": "course_1",
            "assignment_id": "assignment_1",
            "local_course": "分析课程",
            "local_number": 7,
        }
        contents = (json.dumps([binding], ensure_ascii=False, indent=4) + "\n").encode("utf-8")
        self.path.write_bytes(contents)
        backup_path = backup_bindings(self.path)
        save_bindings(self.path, [])
        self.assertEqual(load_bindings(self.path), [])

        copyfile(backup_path, self.path)

        self.assertEqual(self.path.read_bytes(), contents)
        self.assertEqual(load_bindings(self.path), [binding])
