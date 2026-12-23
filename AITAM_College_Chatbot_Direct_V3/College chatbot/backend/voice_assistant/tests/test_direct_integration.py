"""Hardware-free regression tests; no network calls."""
import sys
import types
import unittest
from unittest.mock import Mock, patch
from pathlib import Path

from config import BACKEND_DIR, WELCOME_MESSAGE, THINKING_MESSAGE
from src.query_router import is_exit_command
from src.chatbot_engine import ChatbotEngine
from main import conversation

class DirectTests(unittest.TestCase):
    def test_adapter(self):
        generate = Mock(return_value="College answer")
        fake_chat = types.ModuleType("chat")
        fake_chat.generate_answer = generate
        fake_chat.classify_question = Mock(return_value="college")
        fake_chat.get_date_or_time = Mock(return_value=None)
        with patch.dict(sys.modules, {"chat": fake_chat}):
            engine = ChatbotEngine()
            self.assertEqual(engine.answer("AITAM college"), "College answer")
            generate.assert_called_once_with("AITAM college", allow_web=False)
            engine.answer("Who is that director?")
            generate.assert_called_with("Who is the director of AITAM?", allow_web=False)
            engine.answer("What about the principal?")
            generate.assert_called_with("Who is the principal of AITAM?", allow_web=False)
            engine.answer("Who is the director of Titanic?")
            generate.assert_called_with("Who is the director of Titanic?", allow_web=False)

    def test_exit(self):
        self.assertTrue(is_exit_command("Goodbye!"))
        self.assertFalse(is_exit_command("What is stop assistant?"))

    def test_conversation(self):
        events = []
        mic = Mock()
        mic.record.side_effect = [None, Path("rejected.wav"), Path("q.wav"), Path("exit.wav")]
        recognizer = Mock()
        recognizer.transcribe.side_effect = [
            {"text": "", "reason": "quiet"},
            {"text": "What is AI?"},
            {"text": "exit"},
        ]
        speaker = Mock()
        speaker.speak.side_effect = lambda t: events.append(("speak", t))
        chatbot = Mock()
        chatbot.answer.side_effect = lambda t: events.append(("answer", t)) or "AI answer."
        conversation(mic, recognizer, speaker, chatbot)
        self.assertEqual(events, [
            ("speak", WELCOME_MESSAGE),
            ("speak", THINKING_MESSAGE),
            ("answer", "What is AI?"),
            ("speak", "AI answer."),
            ("speak", "Goodbye. Have a nice day."),
        ])
        mic.calibrate.assert_called_once()

    def test_backend_routing(self):
        import importlib.util
        db = Mock()
        collection = db.PersistentClient.return_value.get_collection.return_value
        collection.count.return_value = 14
        collection.query.return_value = {"documents": [["college evidence"]]}
        emb = types.ModuleType("embeddings")
        emb.create_embedding = Mock(return_value=[0.0] * 768)
        fake_requests = types.ModuleType("requests")
        with patch.dict(sys.modules, {"chromadb": db, "embeddings": emb, "requests": fake_requests}):
            spec = importlib.util.spec_from_file_location("tested_backend_chat", BACKEND_DIR / "chat.py")
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            module.ask_ollama = Mock(return_value="Grounded answer")
            self.assertEqual(module.classify_question("Who is the Director of Aditya Institute of Technology and Management?"), "college")
            self.assertEqual(module.classify_question("Who is the director of Titanic?"), "general")
            self.assertEqual(module.classify_question("Who is the director of A I T A M?"), "college")
            module.search_internet = Mock(side_effect=AssertionError("Unexpected online search"))
            self.assertEqual(module.generate_answer("AITAM admission date", allow_web=False), "Grounded answer")
            self.assertIn("college evidence", module.ask_ollama.call_args.args[0])
            collection.query.assert_called_once()
            self.assertEqual(module.generate_answer("What is artificial intelligence?", allow_web=False), "Grounded answer")
            self.assertTrue(module.generate_answer("What is today's date?", allow_web=False).startswith("Today is "))
            self.assertIn("local-only", module.generate_answer("What is today's weather?", allow_web=False))
            self.assertIsNone(module.get_date_or_time("Explain time complexity"))
            module.search_internet.assert_not_called()

if __name__ == "__main__":
    unittest.main()
