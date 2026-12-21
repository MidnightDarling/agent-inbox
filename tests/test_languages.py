"""Exercise language selection and translation tables."""
import unittest

from languages import LANGUAGES, TEXT, language, translate


class Translations(unittest.TestCase):
    def test_defaults_and_formatting(self):
        for invalid in (None, {}, [], "fr", "zh-TW", ""):
            self.assertEqual(language(invalid), "en")
        for lang in LANGUAGES:
            self.assertEqual(language(lang), lang)
            for source in TEXT:
                value = translate(lang, source, app="GPT", n=7)
                self.assertTrue(value)
                if lang != "zh-CN":
                    self.assertNotRegex(value, r"[\u4e00-\u9fff]")
                if "{app}" in source:
                    self.assertIn("GPT", value)
                if "{n}" in source:
                    self.assertIn("7", value)


if __name__ == "__main__":
    unittest.main()
