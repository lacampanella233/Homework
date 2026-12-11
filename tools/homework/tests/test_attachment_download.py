"""AI-assisted SDK-to-Python handoff tests using fake network and temporary homework."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

PROGRAM = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROGRAM / "scripts"))

from attachment_storage import archive_attachment


@unittest.skipUnless(shutil.which("node"), "Node.js is required for the SDK handoff")
class AttachmentDownloadTests(unittest.TestCase):
    def test_fake_sdk_download_is_saved_in_the_correct_homework_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            stage = base / "download"
            stage.mkdir(mode=0o700)
            assignment = base / "Algebra-1" / "7"
            assignment.mkdir(parents=True)
            original = {"7.tex": b"keep source", "7.pdf": b"keep compiled", "homework.sty": b"keep style"}
            for name, content in original.items():
                (assignment / name).write_bytes(content)
            result = subprocess.run(
                ["node", str(PROGRAM / "tests/fixtures/mock_attachment.mjs"), str(stage)],
                capture_output=True, text=True, encoding="utf-8", timeout=15,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn("fake-private", result.stdout + result.stderr)
            downloaded = json.loads(result.stdout)
            self.assertEqual(downloaded["filename"], "7.pdf")
            source = Path(downloaded["path"])
            self.assertEqual(source.parent.resolve(), stage.resolve())
            self.assertEqual(source.stat().st_size, downloaded["size"])
            target = archive_attachment(source, assignment)
            self.assertEqual(target, assignment / "source-7.pdf")
            self.assertEqual(target.read_bytes(), source.read_bytes())
            self.assertEqual(archive_attachment(source, assignment), target)
            for name, content in original.items():
                self.assertEqual((assignment / name).read_bytes(), content)
            self.assertEqual({path.name for path in assignment.iterdir()}, set(original) | {"source-7.pdf"})

    def test_invalid_download_does_not_reach_the_homework_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            stage = Path(directory) / "download"
            stage.mkdir()
            result = subprocess.run(
                ["node", str(PROGRAM / "tests/fixtures/mock_attachment.mjs"), str(stage), "invalid"],
                capture_output=True, text=True, encoding="utf-8", timeout=15,
            )
            self.assertEqual(result.returncode, 1)
            self.assertEqual(result.stdout, "")
            self.assertIn("Cannot download a complete attachment", result.stderr)
            self.assertEqual(list(stage.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
