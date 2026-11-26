import os
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from engine import brain, db, features, voice


class ZaraAIFullFormTests(unittest.TestCase):
    def test_clean_text_for_speech(self):
        raw = "Check **this** out: [Google](https://google.com) and `python run.py`!"
        cleaned = voice.clean_text_for_speech(raw)
        self.assertEqual(cleaned, "Check this out: Google and python run.py !")

    def test_safe_calculator_and_code_injection_block(self):
        self.assertEqual(features.calculateMath("25 * 4 + sqrt(144)"), "The result is 112.")
        blocked = features.calculateMath("__import__('os').system('echo pwned')")
        self.assertTrue(blocked.startswith("Could not calculate"))

    def test_datetime_and_system_status(self):
        dt = features.getCurrentDatetime()
        self.assertIn("Today is", dt)
        status = features.getSystemStatus()
        self.assertIn("OS:", status)
        self.assertIn("Disk free:", status)

    def test_memory_and_settings_persistence(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_file = os.path.join(tmpdir, "mem.db")
            db.save_message("user", "Hello Zara", db_path=db_file)
            db.save_message("assistant", "Hello! How can I help?", db_path=db_file)

            history = db.get_recent_history(limit=10, db_path=db_file)
            self.assertEqual(len(history), 2)
            self.assertEqual(history[0]["role"], "user")
            self.assertEqual(history[1]["content"], "Hello! How can I help?")

            db.set_setting("ai_provider", "gemini", db_path=db_file)
            db.set_setting("edge_voice", "en-US-AriaNeural", db_path=db_file)
            settings = db.get_all_settings(db_path=db_file)
            self.assertEqual(settings["ai_provider"], "gemini")
            self.assertEqual(settings["edge_voice"], "en-US-AriaNeural")

            db.clear_history(db_path=db_file)
            self.assertEqual(db.get_recent_history(db_path=db_file), [])

    def test_local_fallback_intents(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_file = os.path.join(tmpdir, "local.db")
            resp1 = brain.local_intent_fallback("calculate 15 * 6", db_path=db_file)
            self.assertEqual(resp1, "The result is 90.")

            resp2 = brain.local_intent_fallback("remember Priya's number is 9876501234", db_path=db_file)
            self.assertIn("Saved Priya", resp2)

            num, name = features.findContact("call Priya", db_path=db_file)
            self.assertEqual(name, "Priya")
            self.assertTrue(num.endswith("9876501234"))

    def test_weather_and_knowledge_tools_mocked(self):
        geo_resp = MagicMock()
        geo_resp.json.return_value = {"results": [{"latitude": 28.61, "longitude": 77.21, "name": "New Delhi"}]}
        weather_resp = MagicMock()
        weather_resp.json.return_value = {
            "current": {
                "temperature_2m": 27.5,
                "apparent_temperature": 28.0,
                "relative_humidity_2m": 40,
                "weather_code": 0,
                "wind_speed_10m": 7.2,
            }
        }
        with patch("engine.features.requests.get", side_effect=[geo_resp, weather_resp]):
            report = features.getWeather("New Delhi")
        self.assertIn("New Delhi", report)
        self.assertIn("27.5°C", report)
        self.assertIn("clear sky", report)

        ddg_resp = MagicMock()
        ddg_resp.json.return_value = {"AbstractText": "Python is a high-level programming language."}
        with patch("engine.features.requests.get", return_value=ddg_resp):
            info = features.searchKnowledge("what is Python")
        self.assertEqual(info, "Python is a high-level programming language.")

    def test_gemini_tool_calling_loop_mocked(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_file = os.path.join(tmpdir, "gemini.db")
            db.set_setting("ai_provider", "gemini", db_path=db_file)
            db.set_setting("gemini_api_key", "fake-gemini-key", db_path=db_file)

            resp_tool = MagicMock()
            resp_tool.json.return_value = {
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {"functionCall": {"name": "calculate", "args": {"expression": "12 * 12"}}}
                            ]
                        }
                    }
                ]
            }
            resp_final = MagicMock()
            resp_final.json.return_value = {
                "candidates": [
                    {"content": {"parts": [{"text": "12 times 12 is 144."}]}}
                ]
            }

            with patch("engine.brain.requests.post", side_effect=[resp_tool, resp_final]) as mock_post:
                reply = brain.ask_zara("What is twelve times twelve?", db_path=db_file)

            self.assertEqual(reply, "12 times 12 is 144.")
            self.assertEqual(mock_post.call_count, 2)
            # Verify functionResponse with 144 was sent back to Gemini
            second_payload = mock_post.call_args_list[1].kwargs["json"]
            fn_resp = second_payload["contents"][-1]["parts"][0]["functionResponse"]
            self.assertEqual(fn_resp["name"], "calculate")
            self.assertIn("144", fn_resp["response"]["result"])

            history = db.get_recent_history(db_path=db_file)
            self.assertEqual(len(history), 2)
            self.assertEqual(history[1]["content"], "12 times 12 is 144.")

    def test_openai_compatible_tool_calling_loop_mocked(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_file = os.path.join(tmpdir, "openai.db")
            db.set_setting("ai_provider", "groq", db_path=db_file)
            db.set_setting("groq_api_key", "fake-groq-key", db_path=db_file)

            resp_tool = MagicMock()
            resp_tool.json.return_value = {
                "choices": [
                    {
                        "message": {
                            "role": "assistant",
                            "content": None,
                            "tool_calls": [
                                {
                                    "id": "call_1",
                                    "type": "function",
                                    "function": {"name": "get_current_datetime", "arguments": "{}"},
                                }
                            ],
                        }
                    }
                ]
            }
            resp_final = MagicMock()
            resp_final.json.return_value = {
                "choices": [
                    {"message": {"role": "assistant", "content": "Here is the current date and time."}}
                ]
            }

            with patch("engine.brain.requests.post", side_effect=[resp_tool, resp_final]) as mock_post:
                reply = brain.ask_zara("What day is it?", db_path=db_file)

            self.assertEqual(reply, "Here is the current date and time.")
            self.assertEqual(mock_post.call_count, 2)
            second_messages = mock_post.call_args_list[1].kwargs["json"]["messages"]
            self.assertEqual(second_messages[-1]["role"], "tool")
            self.assertIn("Today is", second_messages[-1]["content"])


if __name__ == "__main__":
    unittest.main()
