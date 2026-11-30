# AI-assisted tests; all destinations and files are disposable fixtures.
import json
import os
from pathlib import Path
import stat
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

from session_storage import save_session, validate_session_path


class ValidateSessionPathTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="会话 paths ")
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name).resolve()
        self.repo = self.base / "Homework"
        self.repo.mkdir()

    def test_missing_external_target_is_normalized_without_creating_directories(self):
        target = self.base / "private data" / "session.json"
        relative = Path(os.path.relpath(target))

        actual = validate_session_path(relative, Path(os.path.relpath(self.repo)))

        self.assertEqual(actual, target)
        self.assertTrue(actual.is_absolute())
        self.assertFalse(target.parent.exists())

    def test_expand_home_for_both_paths(self):
        # Use ~ while keeping all inspected destinations inside the temporary fixture.
        base_from_home = Path("~") / os.path.relpath(self.base, Path.home())
        actual = validate_session_path(base_from_home / "private/session.json", base_from_home / "Homework")
        self.assertEqual(actual, self.base / "private" / "session.json")
        with self.assertRaises(ValueError):
            validate_session_path(base_from_home / "Homework/session.json", base_from_home / "Homework")
        self.assertEqual(list(self.repo.iterdir()), [])

    def test_existing_external_file_is_preserved(self):
        target = self.base / "session.json"
        target.write_bytes(b"fake existing content")

        self.assertEqual(validate_session_path(target, self.repo), target)

        self.assertEqual(target.read_bytes(), b"fake existing content")

    def test_repository_root_and_descendants_are_rejected(self):
        existing = self.repo / "existing.json"
        existing.write_bytes(b"keep this fixture")
        for target in (self.repo, existing, self.repo / "session.json", self.repo / ".hidden/session.json"):
            with self.subTest(target=target):
                with self.assertRaisesRegex(ValueError, "outside"):
                    validate_session_path(target, self.repo)
        self.assertEqual(list(self.repo.iterdir()), [existing])
        self.assertEqual(existing.read_bytes(), b"keep this fixture")

    def test_dot_dot_cannot_disguise_a_repository_target(self):
        target = self.base / "not-created" / ".." / "Homework" / "session.json"
        with self.assertRaisesRegex(ValueError, "outside"):
            validate_session_path(target, self.repo)
        self.assertFalse((self.base / "not-created").exists())
        self.assertEqual(list(self.repo.iterdir()), [])

    def test_similar_prefix_is_not_mistaken_for_the_repository(self):
        target = self.base / "Homework-other" / "session.json"
        self.assertEqual(validate_session_path(target, self.repo), target)
        self.assertFalse(target.parent.exists())

    def test_parent_symlink_into_repository_is_rejected(self):
        alias = self.base / "alias"
        alias.symlink_to(self.repo, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "outside"):
            validate_session_path(alias / "session.json", self.repo)
        self.assertEqual(list(self.repo.iterdir()), [])

    def test_repository_symlink_is_resolved_before_comparison(self):
        alias = self.base / "repo-alias"
        alias.symlink_to(self.repo, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "outside"):
            validate_session_path(self.repo / "session.json", alias)

    def test_parent_symlink_to_external_directory_is_allowed(self):
        external = self.base / "private"
        external.mkdir()
        alias = self.base / "private-alias"
        alias.symlink_to(external, target_is_directory=True)

        actual = validate_session_path(alias / "session.json", self.repo)

        self.assertEqual(actual, external / "session.json")
        self.assertEqual(list(external.iterdir()), [])

    def test_target_symlinks_are_rejected_including_dangling_links(self):
        existing = self.base / "existing.json"
        existing.write_bytes(b"keep this fixture")
        for name, destination in (("linked", existing), ("dangling", self.base / "missing.json")):
            with self.subTest(name=name):
                target = self.base / name
                target.symlink_to(destination)
                with self.assertRaisesRegex(ValueError, "symbolic link"):
                    validate_session_path(target, self.repo)
                self.assertTrue(target.is_symlink())
        self.assertEqual(existing.read_bytes(), b"keep this fixture")
        self.assertFalse((self.base / "missing.json").exists())

    def test_existing_external_directory_is_rejected(self):
        target = self.base / "private"
        target.mkdir()
        with self.assertRaisesRegex(ValueError, "regular file"):
            validate_session_path(target, self.repo)
        self.assertEqual(list(target.iterdir()), [])

    @unittest.skipUnless(hasattr(os, "mkfifo"), "Requires POSIX named pipes")
    def test_existing_special_file_is_rejected(self):
        target = self.base / "session-pipe"
        os.mkfifo(target)
        with self.assertRaisesRegex(ValueError, "regular file"):
            validate_session_path(target, self.repo)
        self.assertTrue(target.exists())


class SaveSessionTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="会话 save ")
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name).resolve()
        self.repo = self.base / "Homework"
        self.repo.mkdir()
        self.path = self.base / "private data" / "session.json"
        self.session = {
            "cookie_header": "JSESSIONID=fake-session; lang=zh",
            "csrf_token": "fake-token",
        }

    def test_create_private_json_without_leaving_temporary_files(self):
        previous_umask = os.umask(0)
        try:
            result = save_session(self.path, self.session, self.repo)
        finally:
            os.umask(previous_umask)
        self.assertIsNone(result)
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8")), self.session)
        self.assertEqual(stat.S_IMODE(self.path.stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(self.path.parent.stat().st_mode), 0o700)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_tilde_path_is_saved_to_the_validated_location(self):
        fake_home = self.base / "fake home"
        expected = fake_home / "private" / "session.json"

        def expand_user_path(value):
            if value.parts and value.parts[0] == "~":
                return fake_home.joinpath(*value.parts[1:])
            return value

        previous_cwd = Path.cwd()
        try:
            # Both the intended home and any mistaken literal ~ directory are fixtures.
            os.chdir(self.repo)
            with patch("session_storage.Path.expanduser", autospec=True, side_effect=expand_user_path):
                save_session(Path("~/private/session.json"), self.session, self.repo)
        finally:
            os.chdir(previous_cwd)

        self.assertTrue(expected.is_file(), "Save must use the expanded, validated destination.")
        self.assertEqual(json.loads(expected.read_text(encoding="utf-8")), self.session)
        self.assertEqual(list(self.repo.iterdir()), [])

    def test_default_preserves_existing_file(self):
        self.path.parent.mkdir()
        self.path.write_bytes(b"old fake session")
        with self.assertRaises(FileExistsError):
            save_session(self.path, self.session, self.repo)
        self.assertEqual(self.path.read_bytes(), b"old fake session")
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_explicit_overwrite_preserves_directory_permissions_and_leaves_no_backup(self):
        self.path.parent.mkdir(mode=0o755)
        original_mode = stat.S_IMODE(self.path.parent.stat().st_mode)
        self.path.write_bytes(b"old fake session")
        self.path.chmod(0o644)

        save_session(self.path, self.session, self.repo, overwrite=True)

        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8")), self.session)
        self.assertEqual(stat.S_IMODE(self.path.stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(self.path.parent.stat().st_mode), original_mode)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_rejected_paths_are_not_written_even_with_overwrite(self):
        target = self.base / "existing.json"
        target.write_bytes(b"keep this fixture")
        link = self.base / "session-link"
        link.symlink_to(target)
        for path in (self.repo / "session.json", link):
            with self.subTest(path=path):
                with self.assertRaises(ValueError):
                    save_session(path, self.session, self.repo, overwrite=True)
        self.assertEqual(target.read_bytes(), b"keep this fixture")
        self.assertTrue(link.is_symlink())
        self.assertEqual(list(self.repo.iterdir()), [])

    def test_write_failure_preserves_old_file_and_cleans_temporary_file(self):
        self.path.parent.mkdir()
        self.path.write_bytes(b"old fake session")

        def fail_dump(data, file, **kwargs):
            file.write("partial fake data")
            raise OSError("simulated write failure")

        with patch("session_storage.json.dump", side_effect=fail_dump):
            with self.assertRaises(OSError):
                save_session(self.path, self.session, self.repo, overwrite=True)
        self.assertEqual(self.path.read_bytes(), b"old fake session")
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_keyboard_interrupt_during_write_cleans_temporary_file(self):
        with patch("session_storage.json.dump", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                save_session(self.path, self.session, self.repo)
        self.assertEqual(list(self.path.parent.iterdir()), [])

    def test_link_failure_cleans_temporary_file(self):
        with patch("session_storage.os.link", side_effect=PermissionError("simulated")):
            with self.assertRaises(PermissionError):
                save_session(self.path, self.session, self.repo)
        self.assertEqual(list(self.path.parent.iterdir()), [])

    def test_replace_failure_preserves_old_file_and_cleans_temporary_file(self):
        self.path.parent.mkdir()
        self.path.write_bytes(b"old fake session")
        with patch("session_storage.Path.replace", side_effect=PermissionError("simulated")):
            with self.assertRaises(PermissionError):
                save_session(self.path, self.session, self.repo, overwrite=True)
        self.assertEqual(self.path.read_bytes(), b"old fake session")
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_default_does_not_overwrite_a_file_created_during_save(self):
        original_link = os.link

        def link_after_other_writer(source, destination):
            Path(destination).write_bytes(b"late arrival")
            original_link(source, destination)

        with patch("session_storage.os.link", side_effect=link_after_other_writer):
            with self.assertRaises(FileExistsError):
                save_session(self.path, self.session, self.repo)
        self.assertEqual(self.path.read_bytes(), b"late arrival")
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])
