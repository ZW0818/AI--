import tempfile
import unittest

from ai_screen_reader.detector import detect_screen
from ai_screen_reader.fixtures import create_demo_fixture
from ai_screen_reader.ocr import load_sidecar_ocr


class DetectorTest(unittest.TestCase):
    def test_detects_nav_unread_candidate_cards_and_chat_unread(self):
        with tempfile.TemporaryDirectory() as tmp:
            image_path, ocr_path = create_demo_fixture(tmp)
            result = detect_screen(image_path, load_sidecar_ocr(ocr_path))

        self.assertEqual(result["summary"]["nav_unread_count"], 204)
        self.assertEqual(result["summary"]["candidate_count"], 5)
        self.assertEqual(result["summary"]["unread_candidate_count"], 4)

        first = result["candidate_list"]["cards"][0]
        self.assertEqual(first["name"], "杨莹")
        self.assertEqual(first["unread_count"], 3)
        self.assertIn("女生比较喜欢", first["last_message_preview"])

        unread_chat_text = " ".join(message["text"] for message in result["chat"]["unread_messages"])
        self.assertIn("喜欢的", unread_chat_text)

    def test_can_run_without_ocr_sidecar(self):
        with tempfile.TemporaryDirectory() as tmp:
            image_path, _ = create_demo_fixture(tmp)
            result = detect_screen(image_path, [])

        self.assertGreaterEqual(len(result["raw"]["red_badges"]), 5)
        self.assertGreaterEqual(len(result["candidate_list"]["visual_unread_badges"]), 4)
        self.assertEqual(
            len(result["candidate_list"]["visual_unread_badges"]),
            len(result["candidate_list"]["visual_unread_candidates"]),
        )
        self.assertIsNone(result["nav"]["unread_count"])
        self.assertEqual(result["candidate_list"]["cards"], [])
        self.assertGreaterEqual(result["summary"]["visible_candidate_unread_count"], 4)
        self.assertTrue(result["quality"]["needs_manual_review"])


if __name__ == "__main__":
    unittest.main()
