"""What every agent's way has in common: how its model is called."""
import os
import tempfile
import unittest

os.environ.setdefault("APPDATA", tempfile.gettempdir())
import way


class Models(unittest.TestCase):
    def test_a_model_is_called_as_people_say_it_and_any_other_as_its_app_has_it(self):
        for name, said in (("claude-opus-5-6", "Opus 5.6"), ("claude-fable-5", "Fable 5"), ("anthropic/claude-fable-5.1", "Fable 5.1"), ("claude-opus-4-20250514", "Opus 4"),
                           ("gpt-6.3-astra", "GPT-6.3 Astra"), ("gpt-5.5", "GPT-5.5"), ("google/gemini-4-argon", "Gemini 4 Argon"), ("deepseek-flash", "deepseek-flash"),
                           ("anthropic/claude-3-5-sonnet", "claude-3-5-sonnet"), ("/made/up/models/q.gguf", "q.gguf"), ("C:\\models\\q.gguf", "q.gguf"), (None, ""), (5, ""), ("", "")):
            self.assertEqual(way.model_name(name), said, name)


if __name__ == "__main__":
    unittest.main()
