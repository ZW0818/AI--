import json
import subprocess
import sys
import tempfile
import unittest

from ai_screen_reader.fixtures import create_demo_fixture


class CliTest(unittest.TestCase):
    def test_detect_outputs_valid_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            image_path, ocr_path = create_demo_fixture(tmp)
            completed = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "ai_screen_reader.cli",
                    "detect",
                    str(image_path),
                    "--ocr-json",
                    str(ocr_path),
                ],
                capture_output=True,
                text=True,
                check=False,
            )

        self.assertEqual(completed.returncode, 0, completed.stderr)
        data = json.loads(completed.stdout)
        self.assertEqual(data["page_type"], "recruitment_chat")
        self.assertEqual(data["summary"]["nav_unread_count"], 204)
        self.assertEqual(data["candidate_list"]["cards"][0]["name"], "杨莹")

    def test_missing_image_exits_nonzero_without_partial_json(self):
        completed = subprocess.run(
            [
                sys.executable,
                "-m",
                "ai_screen_reader.cli",
                "detect",
                "not-exist.png",
            ],
            capture_output=True,
            text=True,
            check=False,
        )

        self.assertNotEqual(completed.returncode, 0)
        self.assertEqual(completed.stdout, "")
        self.assertIn("not-exist.png", completed.stderr)


if __name__ == "__main__":
    unittest.main()
