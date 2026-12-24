"""Exercise language selection and translation tables."""
import unittest
from unittest.mock import patch

import languages
from languages import LANGUAGES, TEXT, language, translate


class Spoken(unittest.TestCase):
    """The language the interface speaks: the one the user chose and, until there is one, the system's."""

    def on(self, *preferred):
        """A computer whose user prefers these languages, the first one most."""
        return patch.object(languages.system, "preferred_languages", return_value=list(preferred))

    def test_until_one_is_chosen_it_is_the_systems(self):
        for tag, ours in {"zh-Hans-CN": "zh-CN", "zh-Hans-US": "zh-CN", "zh-CN": "zh-CN", "de-AT": "de", "de": "de", "en-GB": "en"}.items():
            with self.subTest(tag), self.on(tag):
                self.assertEqual(language(None), ours)

    def test_who_reads_traditional_chinese_gets_the_simplified_words_for_now(self):
        for tag in ("zh-Hant-TW", "zh-Hant-HK", "zh-TW"):
            with self.subTest(tag), self.on(tag):
                self.assertEqual(language(None), "zh-CN")

    def test_a_system_in_any_other_language_or_one_that_does_not_say_gets_english(self):
        for preferred in (["fr-FR"], ["ja-JP", "ko-KR"], ["den-CA"], [""], []):
            with self.subTest(preferred), self.on(*preferred):
                self.assertEqual(language(None), "en")

    def test_where_the_first_is_none_of_ours_the_next_one_counts(self):
        # So Apple promises it in System Settings, and so every other app does it.
        for preferred, ours in ((("fr-CH", "de-CH", "en-CH"), "de"), (("yue-Hant-HK", "zh-Hant-HK", "en-HK"), "zh-CN"), (("en-US", "zh-Hans-US"), "en")):
            with self.subTest(preferred), self.on(*preferred):
                self.assertEqual(language(None), ours)

    def test_a_chosen_one_stands_whatever_the_system_speaks(self):
        for chosen in LANGUAGES:
            for preferred in (["zh-Hans-CN"], ["de-AT"], ["en-GB"], ["fr-FR"], []):
                with self.subTest(chosen=chosen, preferred=preferred), self.on(*preferred) as asked:
                    self.assertEqual(language(chosen), chosen)
                    asked.assert_not_called()

    def test_what_is_none_of_ours_counts_as_no_choice(self):
        for invalid in ({}, [], 3, "fr", "zh-TW", ""):
            with self.subTest(invalid), self.on("de-AT"):
                self.assertEqual(language(invalid), "de")


class Translations(unittest.TestCase):
    def test_every_text_is_there_in_every_language_with_its_values_in_place(self):
        for lang in LANGUAGES:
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
