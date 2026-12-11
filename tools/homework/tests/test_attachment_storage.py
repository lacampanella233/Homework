"""AI-assisted attachment tests using fake files and isolated homework directories."""

import os
from pathlib import Path
from shutil import copyfile
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

from attachment_storage import archive_attachment


class ArchiveAttachmentTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name)
        self.assignment = self.base / "Algebra-1" / "7"
        self.assignment.mkdir(parents=True)
        self.protected = {
            "7.tex": b"existing homework source",
            "7.pdf": b"existing compiled PDF",
            "homework.sty": b"existing template",
            ".gitignore": b"!/7.pdf\n",
        }
        for name, content in self.protected.items():
            (self.assignment / name).write_bytes(content)
        self.source = self.base / "题目.pdf"
        self.content = b"fake attachment\x00\xff\n"
        self.source.write_bytes(self.content)

    def assert_homework_preserved(self, *attachments):
        self.assertEqual(
            set(self.assignment.iterdir()),
            {self.assignment / name for name in self.protected} | set(attachments),
        )
        for name, content in self.protected.items():
            self.assertEqual((self.assignment / name).read_bytes(), content)

    def test_copy_preserves_original_name_bytes_and_homework(self):
        target = archive_attachment(self.source, self.assignment)
        self.assertEqual(target, self.assignment / self.source.name)
        self.assertEqual(target.read_bytes(), self.content)
        self.assertEqual(self.source.read_bytes(), self.content)
        self.assertFalse(os.path.samefile(target, self.source))
        self.assert_homework_preserved(target)

    def test_repeating_identical_attachment_reuses_existing_file(self):
        first = archive_attachment(self.source, self.assignment)
        original_stat = first.stat()
        self.assertEqual(archive_attachment(self.source, self.assignment), first)
        self.assertEqual(first.stat().st_ino, original_stat.st_ino)
        self.assertEqual(first.stat().st_mtime_ns, original_stat.st_mtime_ns)
        self.assertEqual(first.read_bytes(), self.content)
        self.assert_homework_preserved(first)

    def test_different_original_names_remain_identifiable(self):
        first = archive_attachment(self.source, self.assignment)
        renamed = self.base / "another name.pdf"
        renamed.write_bytes(self.content)
        second = archive_attachment(renamed, self.assignment)
        self.assertEqual(second.name, renamed.name)
        self.assertNotEqual(first, second)
        self.assertEqual(second.read_bytes(), self.content)
        self.assert_homework_preserved(first, second)

    def test_same_name_versions_are_preserved_and_retries_reuse_the_matching_version(self):
        first = archive_attachment(self.source, self.assignment)
        self.source.write_bytes(b"second version")
        second = archive_attachment(self.source, self.assignment)
        self.source.write_bytes(b"third version")
        third = archive_attachment(self.source, self.assignment)
        self.source.write_bytes(b"second version")
        self.assertEqual(archive_attachment(self.source, self.assignment), second)
        self.assertEqual(
            [path.name for path in (first, second, third)],
            ["题目.pdf", "题目-2.pdf", "题目-3.pdf"],
        )
        self.assertEqual(first.read_bytes(), self.content)
        self.assertEqual(second.read_bytes(), b"second version")
        self.assertEqual(third.read_bytes(), b"third version")
        self.assert_homework_preserved(first, second, third)

    def test_homework_and_configuration_names_are_reserved(self):
        expected = {
            "7.tex": "source-7.tex",
            "7.pdf": "source-7.pdf",
            "7.PDF": "source-7.PDF",
            "7.log": "source-7.log",
            "7.synctex.gz": "source-7.synctex.gz",
            "homework.sty": "source-homework.sty",
            "latexmkrc": "source-latexmkrc",
            ".gitignore": "source.gitignore",
            ".latexmkrc": "source.latexmkrc",
        }
        for name, saved_name in expected.items():
            with self.subTest(name=name):
                source = self.base / name
                source.write_bytes(self.content)
                target = archive_attachment(source, self.assignment)
                self.assertEqual(target.name, saved_name)
                self.assertEqual(target.read_bytes(), self.content)
                self.assert_homework_preserved(target)
                target.unlink()

    def test_main_pdf_name_is_reserved_even_before_the_first_compile(self):
        (self.assignment / "7.pdf").unlink()
        del self.protected["7.pdf"]
        source = self.base / "7.pdf"
        source.write_bytes(self.content)
        target = archive_attachment(source, self.assignment)
        self.assertEqual(target.name, "source-7.pdf")
        self.assertFalse((self.assignment / "7.pdf").exists())
        self.assert_homework_preserved(target)

    def test_empty_and_large_binary_files_are_preserved(self):
        attachments = set()
        for content in (b"", bytes(range(256)) * 10000):
            with self.subTest(size=len(content)):
                self.source.write_bytes(content)
                target = archive_attachment(self.source, self.assignment)
                self.assertEqual(target.read_bytes(), content)
                attachments.add(target)
                self.assert_homework_preserved(*attachments)

    def test_unsafe_filenames_are_rejected_without_writing(self):
        for name in ("..\\escape.pdf", "<odd>:name?.pdf", "line\nbreak.pdf", "trailing.pdf."):
            with self.subTest(name=name):
                source = self.base / name
                source.write_bytes(self.content)
                with self.assertRaisesRegex(ValueError, "filename contains unsafe"):
                    archive_attachment(source, self.assignment)
                self.assertEqual(source.read_bytes(), self.content)
                self.assert_homework_preserved()

    def test_unsuitable_sources_fail_without_writing(self):
        link = self.base / "source-link"
        link.symlink_to(self.source)
        dangling = self.base / "missing-link"
        dangling.symlink_to(self.base / "missing")
        for source in (self.base / "missing", self.base, link, dangling):
            with self.subTest(source=source):
                with self.assertRaisesRegex(ValueError, "source must be a regular file"):
                    archive_attachment(source, self.assignment)
                self.assert_homework_preserved()

    def test_missing_or_unsuitable_assignment_directory_is_not_created_or_replaced(self):
        link = self.base / "assignment-link"
        link.symlink_to(self.assignment, target_is_directory=True)
        missing = self.base / "missing-course" / "8"
        dangling = self.base / "assignment-missing-link"
        dangling.symlink_to(missing, target_is_directory=True)
        for directory in (missing, self.source, link, dangling):
            with self.subTest(directory=directory):
                with self.assertRaisesRegex(ValueError, "Assignment directory must already exist"):
                    archive_attachment(self.source, directory)
                self.assertFalse(missing.parent.exists())
                self.assertEqual(self.source.read_bytes(), self.content)
                self.assert_homework_preserved()

    def test_string_and_relative_paths_are_supported(self):
        target = archive_attachment(os.path.relpath(self.source), os.path.relpath(self.assignment))
        expected = self.assignment / self.source.name
        self.assertEqual(target.resolve(), expected.resolve())
        self.assertEqual(archive_attachment(str(self.source), str(self.assignment)), expected)
        self.assert_homework_preserved(expected)

    def test_conflicting_directory_or_symlink_is_skipped_without_following_it(self):
        conflict = self.assignment / self.source.name
        for kind in ("directory", "symlink", "dangling symlink"):
            with self.subTest(kind=kind):
                if kind == "directory":
                    conflict.mkdir()
                else:
                    conflict.symlink_to(self.source if kind == "symlink" else self.base / "missing")
                try:
                    target = archive_attachment(self.source, self.assignment)
                    self.assertEqual(target.name, "题目-2.pdf")
                    self.assertEqual(target.read_bytes(), self.content)
                    self.assert_homework_preserved(conflict, target)
                    self.assertEqual(self.source.read_bytes(), self.content)
                    target.unlink()
                finally:
                    if kind == "directory":
                        conflict.rmdir()
                    else:
                        conflict.unlink()

    def test_copy_failure_or_interrupt_removes_only_the_temporary_file(self):
        for error in (OSError("copy failed"), KeyboardInterrupt()):
            with self.subTest(error=type(error).__name__):
                def interrupted_copy(source, destination):
                    destination.write(source.read(3))
                    raise error

                with patch("attachment_storage.copyfileobj", side_effect=interrupted_copy):
                    with self.assertRaises(type(error)):
                        archive_attachment(self.source, self.assignment)
                self.assertEqual(self.source.read_bytes(), self.content)
                self.assert_homework_preserved()

    def test_publish_failure_leaves_no_partial_attachment(self):
        with patch("attachment_storage.os.link", side_effect=OSError("publish failed")):
            with self.assertRaisesRegex(OSError, "publish failed"):
                archive_attachment(self.source, self.assignment)
        self.assert_homework_preserved()

    def test_object_appearing_during_publication_is_never_overwritten(self):
        real_link = os.link
        first = self.assignment / self.source.name
        for competing_content in (self.content, b"different content"):
            with self.subTest(content=competing_content):
                def competing_link(source, destination):
                    if Path(destination) == first:
                        first.write_bytes(competing_content)
                    real_link(source, destination)

                with patch("attachment_storage.os.link", side_effect=competing_link):
                    target = archive_attachment(self.source, self.assignment)
                self.assertEqual(first.read_bytes(), competing_content)
                self.assertEqual(target.read_bytes(), self.content)
                if competing_content == self.content:
                    self.assertEqual(target, first)
                else:
                    self.assertEqual(target.name, "题目-2.pdf")
                self.assert_homework_preserved(first, target)
                if target != first:
                    target.unlink()
                first.unlink()

    def test_copy_can_restore_a_missing_download(self):
        target = archive_attachment(self.source, self.assignment)
        self.source.unlink()
        restored = self.base / "恢复的题目.pdf"
        copyfile(target, restored)
        self.assertEqual(restored.read_bytes(), self.content)
        self.assert_homework_preserved(target)

    def test_each_assignment_keeps_its_own_attachment(self):
        other = self.base / "Physics-1" / "8"
        other.mkdir(parents=True)
        first = archive_attachment(self.source, self.assignment)
        second = archive_attachment(self.source, other)
        self.assertEqual(first.parent, self.assignment)
        self.assertEqual(second.parent, other)
        self.assertEqual(second.name, self.source.name)
        self.assertEqual(second.read_bytes(), self.content)
        self.assert_homework_preserved(first)

    def test_original_named_like_main_pdf_remains_ignored_by_git(self):
        subprocess.run(["git", "init", "-q", str(self.base)], check=True, capture_output=True)
        (self.base / ".gitignore").write_text("*.[pP][dD][fF]\n", encoding="utf-8")
        source = self.base / "7.pdf"
        source.write_bytes(self.content)
        target = archive_attachment(source, self.assignment)
        self.assertEqual(target.name, "source-7.pdf")
        for file, expected_code in ((target, 0), (self.assignment / "7.pdf", 1)):
            result = subprocess.run(
                ["git", "-C", str(self.base), "check-ignore", "--", str(file)],
                capture_output=True,
            )
            self.assertEqual(result.returncode, expected_code, result.stderr.decode())
        self.assert_homework_preserved(target)


if __name__ == "__main__":
    unittest.main()
