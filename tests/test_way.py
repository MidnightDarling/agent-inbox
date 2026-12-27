"""What every agent's way has in common: how its model is called."""
import os
import tempfile
import time
import unittest

os.environ.setdefault("APPDATA", tempfile.gettempdir())
import way


class Models(unittest.TestCase):
    def test_a_model_is_called_as_people_say_it_and_any_other_as_its_app_has_it(self):
        for name, said in (("claude-opus-5-6", "Opus 5.6"), ("claude-fable-5", "Fable 5"), ("anthropic/claude-fable-5.1", "Fable 5.1"), ("claude-opus-4-20250514", "Opus 4"),
                           ("gpt-6.3-astra", "GPT-6.3 Astra"), ("gpt-5.5", "GPT-5.5"), ("google/gemini-4-argon", "Gemini 4 Argon"), ("deepseek-flash", "deepseek-flash"),
                           ("anthropic/claude-3-5-sonnet", "claude-3-5-sonnet"), ("/made/up/models/q.gguf", "q.gguf"), ("C:\\models\\q.gguf", "q.gguf"), (None, ""), (5, ""), ("", "")):
            self.assertEqual(way.model_name(name), said, name)


class Counted(unittest.TestCase):
    def test_steps_an_app_only_counts_are_that_many(self):
        for plan in ([], [("Look", way.DOING)]):
            went = way.Way()
            went.began = went.last = 1
            went.listed(plan, 1)
            for count in (3, 4):
                went.end(went.begin("web", "", 1, count=count), 2)
            told = went.told()
            self.assertEqual((told["calls"], told["stages"][0]["count"]), (7, 7), plan)


class Spoken(unittest.TestCase):
    """What an agent said to the user on the way makes the stages where it wrote no list."""

    def went(self, *things):
        """A way of these things, a second apart: words, or the kind of a step in brackets."""
        went = way.Way()
        went.began = 0
        for at, thing in enumerate(things, 1):
            if isinstance(thing, list):
                went.end(went.begin(thing[0], "", at), at + 0.5)
            else:
                went.spoke(thing, at)
            went.last = at
        return went

    def told(self, *things, ended=None):
        told = self.went(*things).told(ended)
        return told["earlier"], [(stage["kind"], stage["said"], stage["count"], [deed["does"] for deed in stage["deeds"]]) for stage in told["stages"]]

    def test_the_steps_stand_under_the_words_before_them_and_the_line_bends_where_it_is_now(self):
        self.assertEqual(self.told("I look first.", ["read"], ["read"], "Now I mend it.", ["edit"], ["run"]),
                         (0, [("past", "I look first", 2, []), ("here", "Now I mend it", 2, ["edit", "run"])]))
        self.assertEqual(self.told("I look first.", ["read"], "Now I mend it.", ["edit"], ended=9),
                         (0, [("past", "I look first", 1, []), ("past", "Now I mend it", 1, [])]))

    def test_what_came_before_the_first_words_and_before_the_last_few_is_counted(self):
        earlier, stages = self.told(["run"], ["run"], *(thing for n in range(8) for thing in (f"Step {n}.", ["run"])))
        self.assertEqual((earlier, [said for _, said, *_ in stages]), (5, [f"Step {n}" for n in range(3, 8)]))

    def test_words_after_which_nothing_was_done_give_way_to_the_next(self):
        self.assertEqual(self.told("Hm.", "I look first.", ["read"], "Done soon."), (0, [("past", "I look first", 1, []), ("here", "Done soon", 0, [])]))

    def test_a_step_stands_under_the_words_it_was_begun_after_also_when_it_is_told_of_later(self):
        went = way.Way()
        went.began = 0
        went.spoke("I build it.", 2)
        went.spoke("Meanwhile I read.", 5)
        went.end(went.begin("run", "", 3), 60)
        went.end(went.begin("read", "", 6), 7)
        went.last = 60
        self.assertEqual([(stage["said"], stage["count"], stage["took"]) for stage in went.told(61)["stages"]], [("I build it", 1, 3), ("Meanwhile I read", 1, 55)])

    def test_where_nothing_was_done_after_its_words_the_steps_are_told_as_without_them(self):
        self.assertEqual([stage["does"] for stage in self.went(["run"], ["read"], "That is all.").told(9)["stages"]], ["run", "read"])

    def test_a_list_of_its_own_counts_for_more(self):
        for order in (("words", "list"), ("list", "words")):
            went = self.went(["run"])
            for thing in order:
                went.spoke("Some words.", 2) if thing == "words" else went.listed([("Look", way.DOING)], 2)
            went.begin("read", "", 3)
            self.assertEqual([stage["said"] for stage in went.told()["stages"]], ["Look"], order)

    def test_only_the_first_sentence_is_taken_and_without_its_marks(self):
        for words, said in (("**Plan:** I read `shop.py` first. Then more.", "Plan: I read shop.py first"), ("\n\n## 先看测试。然后再改。", "先看测试"), ("See [the notes](https://secret.example/x) now", "See the notes now"),
                            ("- version 2.1.0 is out", "version 2.1.0 is out"), ("1. Look at 3. Then mend", "Look at 3. Then mend"), ("2) 先看测试", "先看测试"), ("Look at https://secret.example/x?key=1 now", "Look at \u2026 now"), ("I open secret.example.com/admin?token=9 now", "I open \u2026 now"), ("www.secret.example/x?key=1 is what I open", "\u2026 is what I open"),
                            ("HTTPS://Secret.example/x now", "\u2026 now"), ("See https://made.example/Foo_(bar)/secret?x=1 now", "See \u2026 now"), ("See http://[::1]:8000/secret now", "See \u2026 now"), ("打开https://secret.example/x看看。好", "打开\u2026看看"),
                            ("I read src/shop.py and shop.py", "I read src/shop.py and shop.py"),
                            ("<think>A secret.</think>\nI look.", "I look"), ("<thinking>A secret. And so on", ""), ("A secret</think> I look.", "I look"), ("<reasoning>A secret</reasoning>", ""),
                            ("Ich sehe z. B. nach dem Laden. Dann weiter.", "Ich sehe z. B. nach dem Laden"), ("I check e.g. the shop. Then more.", "I check e.g. the shop"),
                            ("", ""), (None, ""), ("***", ""), ("x" * 500, "x" * way.WORDS)):
            self.assertEqual(way.first_words(words), said)

    def test_an_address_with_chinese_in_it_is_taken_out_whole_and_the_words_around_it_stay(self):
        for words, said in (("我在看 https://example.test/样衣/春季/123?款号=88 的资料。", "我在看 … 的资料"), ("我在看https://example.test/样衣/春季/123?款号=88的资料。", "我在看…的资料"),
                            ("看 https://example.test/s?款号=春季&色=红#尺码 再说", "看 … 再说"), ("看 example.test/样衣/123 再说", "看 … 再说"), ("看 www.example.test/样衣 再说", "看 … 再说"),
                            ("看 https://样衣.测试/春季 再说", "看 … 再说"), ("看https://example.test/a样衣b/123，再说", "看…，再说"), ("看 https://example.test/2026春季 再说", "看 … 再说"),
                            ("看 https://example.test/苹果（公司） 再说", "看 … 再说"), ("看 https://example.test/红、蓝/123 再说", "看 … 再说"), ("https://example.test/样衣 是新的", "… 是新的"),
                            ("打开https://example.test/x看看。好", "打开…看看"), ("打开https://example.test/x看看https://example.test/样衣/y。好", "打开…看看…"), ("看 https://example.test/x，再改 shop.py", "看 …，再改 shop.py"),
                            ("看（https://example.test/样衣/1）再说", "看（…）再说"), ("看“https://example.test/x”的资料", "看“…”的资料"), ("看 https://example.test/样衣。再说", "看 …"), ("https://example.test/サンプル/1 を見る", "… を見る")):
            with self.subTest(words):
                self.assertEqual(way.first_words(words), said)

    def test_no_part_of_an_address_shows_whatever_stands_around_or_in_it(self):
        for words, said in (("链接：https://example.test/2026春季", "链接：…"), ("链接：https://example.test/2026春季 的资料", "链接：… 的资料"),
                            ("（https://example.test/2026春季）再说", "（…）再说"), ("“https://example.test/a样衣”再说", "“…”再说"),
                            ("(https://example.test/a样衣) 再说", "(… 再说"), ("(https://example.test/x)再说", "(…再说"),
                            ("See https://example.test/Schindler’s_List now", "See … now"), ("打开https://example.test/x看看www.example.test/y", "打开…看看…"),
                            *((f"看 https://example.test/{path} 再说", "看 … 再说") for path in ("红、蓝", "红、蓝2/123", "分类：秘密", "《红楼梦》/章", "“春季”/1", "ＡＢＣ/1"))):
            with self.subTest(words):
                self.assertEqual(way.first_words(words), said)

    def test_a_long_line_of_addresses_and_words_is_read_at_once(self):
        for words in ("https://example.test/x看a" * 20_000, "看https://example.test/x看a" * 20_000, "看https://example.test/" + "a样" * 50_000, "看https://example.test/x" + "样a" * 50_000 + "/1",
                      "看www.a看" * 10_000, "看www.a看b" * 10_000, "a." * 30_000, "a+" * 30_000):
            before = time.perf_counter()
            way.first_words(words)
            self.assertLess(time.perf_counter() - before, 2)


if __name__ == "__main__":
    unittest.main()
