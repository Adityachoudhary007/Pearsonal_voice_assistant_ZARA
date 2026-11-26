import os
import tempfile
import unittest

from engine import config
from engine.db import get_connection, import_contacts_from_csv, init_db
from engine.helper import extract_yt_term, remove_words, replace_spaces_with_percent_s


class ZaraCoreTests(unittest.TestCase):
    def test_extract_yt_term_with_play_prefix(self):
        self.assertEqual(extract_yt_term("play shape of you on youtube"), "shape of you")

    def test_extract_yt_term_without_play_prefix(self):
        self.assertEqual(extract_yt_term("search lo-fi beats on youtube"), "lo-fi beats")
        self.assertIsNone(extract_yt_term("open chrome"))

    def test_remove_words_case_insensitive(self):
        cleaned = remove_words("Send WhatsApp Message to Rahul", ["send", "whatsapp", "message", "to"])
        self.assertEqual(cleaned, "Rahul")

    def test_replace_spaces(self):
        self.assertEqual(replace_spaces_with_percent_s("hello world"), "hello%sworld")

    def test_init_db_and_import_csv(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_file = os.path.join(tmpdir, "test_zara.db")
            csv_file = os.path.join(tmpdir, "contacts.csv")

            init_db(db_file)
            with get_connection(db_file) as con:
                urls = con.execute("SELECT name, url FROM web_command").fetchall()
                self.assertGreaterEqual(len(urls), 3)

            with open(csv_file, "w", encoding="utf-8") as f:
                f.write("Name,Phone\nAlice,9876543210\nBob,+911234567890\n")

            inserted = import_contacts_from_csv(csv_file, db_file)
            self.assertEqual(inserted, 2)

            with get_connection(db_file) as con:
                rows = con.execute("SELECT name, mobile_no FROM contacts ORDER BY id").fetchall()
                self.assertEqual(rows, [("Alice", "9876543210"), ("Bob", "+911234567890")])

    def test_config_defaults(self):
        self.assertEqual(config.ASSISTANT_NAME, "zara")
        self.assertGreater(config.FACE_CONFIDENCE_THRESHOLD, 0)

    def test_all_modules_import_and_opencv_models_load(self):
        import cv2
        import main
        import run
        from engine import command, features
        from engine.auth import recoganize, sample, trainer

        self.assertTrue(callable(main.start))
        self.assertTrue(callable(run.startZara))
        self.assertTrue(callable(command.allCommands))
        self.assertTrue(callable(features.openCommand))
        self.assertTrue(callable(recoganize.AuthenticateFace))
        self.assertTrue(callable(sample.capture_samples))
        self.assertTrue(callable(trainer.train_model))

        self.assertTrue(hasattr(cv2, "face"))
        recognizer = cv2.face.LBPHFaceRecognizer_create()
        recognizer.read(os.path.join("engine", "auth", "trainer", "trainer.yml"))
        cascade = cv2.CascadeClassifier(os.path.join("engine", "auth", "haarcascade_frontalface_default.xml"))
        self.assertFalse(cascade.empty())


if __name__ == "__main__":
    unittest.main()
