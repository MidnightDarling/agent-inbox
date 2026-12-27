"""Web addresses are taken out of what an agent says on its way, whole, and the words around them stay."""
import itertools
import os
import tempfile
import time
import unittest

os.environ.setdefault("APPDATA", tempfile.gettempdir())
import way


class Links(unittest.TestCase):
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
                            ("(https://example.test/a样衣) 再说", "(…) 再说"), ("(https://example.test/x)再说", "(…)再说"),
                            ("See https://example.test/Schindler’s_List now", "See … now"), ("打开https://example.test/x看看www.example.test/y", "打开…看看…"),
                            *((f"看 https://example.test/{path} 再说", "看 … 再说") for path in ("红、蓝", "红、蓝2/123", "分类：秘密", "《红楼梦》/章", "“春季”/1", "s#《红楼梦》", "ＡＢＣ/1"))):
            with self.subTest(words):
                self.assertEqual(way.first_words(words), said)

    def test_an_address_that_a_space_ends_goes_whole_whatever_its_parts_are_made_of(self):
        parts = ("2026", "春季", "看板", "的", "a", "限定88")
        values = ["".join(some) for many in (1, 2, 3) for some in itertools.product(parts, repeat=many)]
        for value in values:
            for path in (f"商品?id={value}", f"s?a=1&款号={value}#{value}", value, f"样衣/{value}"):
                for before in ("我在看", "我在看 ", "链接：", "我在看`"):
                    after = "` 的资料。" if before.endswith("`") else " 的资料。"
                    said = way.first_words(f"{before}https://example.test/{path}{after}")
                    self.assertEqual(said, before.strip("`") + "… 的资料", path)

    def test_what_marks_an_address_off_ends_it(self):
        for words, said in (("看`https://example.test/2026看板`的资料。", "看…的资料"), ("看`https://example.test/x`资料。", "看…资料"), ("看<https://example.test/2026看板>资料。", "看…资料"), ("看`curl https://example.test/x`", "看curl …"),
                            ("我在看https://example.test/2026春季。", "我在看…"), ("我在看https://example.test/2026春季限定88。", "我在看…"), ("我在看https://example.test/x?id=88的资料。", "我在看…的资料"), ("打开https://example.test/x看看，再说", "打开…看看，再说")):
            with self.subTest(words):
                self.assertEqual(way.first_words(words), said)

    def test_brackets_and_marks_in_a_name_belong_to_it(self):
        for path in ("报告(2)最终版.pdf", "2026（终稿）.pdf", "report（终稿）.pdf", "2026《红楼梦》.pdf", "a《红楼梦》", "春～夏", "s?q=2026、春季", "为什么？/123", "红，蓝/123", "春季（红，蓝）", "[2]最终版", "a的《红楼梦》", "a的苹果（公司）.pdf", "it’s-春季"):
            for before, after in (("我在看 ", " 的资料"), ("我在看", " 的资料"), ("我在看“", "”的资料"), ("我在看（", "）的资料"), ("I read ", " now")):
                with self.subTest(before + path):
                    self.assertEqual(way.first_words(f"{before}https://example.test/{path}{after}"), f"{before}…{after}")

    def test_what_is_marked_as_bold_as_a_link_or_as_an_image_ends_there(self):
        for words, said in (("我在看**https://example.test/2026看板**的资料。", "我在看…的资料"), ("我在看 **https://example.test/x**资料。", "我在看 …资料"), ('say "https://example.test/x" now', 'say "…" now'), ("say 'https://example.test/x' now", "say '…' now"),
                            ("看[维基](https://example.test/Swift_(程式語言)#历史)。", "看维基"), ('看[维基](https://example.test/x "说明")。', "看维基"), ("![图](data:image/png;base64," + "A" * 9000 + ") 我在看图。", "图 我在看图"),
                            ("看`git clone https://example.test/a.git`的结果。", "看git clone …的结果"), ("I read https://example.test/x. Then more.", "I read …"), ("[https://example.test/看板](https://example.test/看板) 再说", "… 再说")):
            with self.subTest(words[:60]):
                self.assertEqual(way.first_words(words), said)

    def test_the_sentence_that_goes_on_right_behind_an_address_stays(self):
        for words, said in (("我在看 https://example.test/x的资料。", "我在看 …的资料"), ("我看了https://example.test/x的说明：需要先登录。", "我看了…的说明：需要先登录"), ("我在看https://example.test/x的3个文件。", "我在看…的3个文件"), ("打开https://example.test/x看看（很快）。", "打开…看看（很快）"),
                            ("打开https://example.test/x看看……", "打开…看看……"), ("看https://example.test/x里的内容，再改", "看…里的内容，再改"), ("詳細はhttps://example.test/xを確認します。", "詳細は…を確認します"), ("今https://example.test/xから取得します。", "今…から取得します"),
                            ("我在看https://example.test/2026看板。", "我在看…"), ("我在看https://example.test/s?款号=2026在售。", "我在看…"), ("看`打开https://example.test/2026看板`。", "看打开…")):
            with self.subTest(words):
                self.assertEqual(way.first_words(words), said)

    def test_nothing_of_it_shows_wherever_it_stands_in_what_is_marked_off(self):
        for path in ("wiki/C的历史", "s?q=2026的春季", "iPhone的历史.html", "2026看看", "s?q=红色，蓝色2&p=1", "s?q=2026，春季&p=1"):
            for before, after in (("我在看`curl ", "` 的结果"), ("我运行了 `curl ", "`，再说"), ("I ran `open -a Safari ", "` now"), ("我在看（见 ", "）的资料"), ("我在看（见", "）的资料"), ("I read (see ", ") now"), ("I read ", ", then more"),
                                  ("我在看**文档 ", "**的资料"), ('我在看"GET ', '"的资料'), ("我在看“文档 ", "”的资料"), ("看'", "'的资料"), ("看*", "*的资料"), ("I read '", "' now")):
                with self.subTest(before + path):
                    said = way.first_words(f"{before}https://example.test/{path}{after}")
                    self.assertEqual(said, f"{before}…{after}".replace("`", "").replace("**", ""))

    def test_a_pair_of_marks_around_it_counts_for_more_than_a_comma_inside(self):
        paths = ("商品?q=红色，蓝色2", "商品?q=红色，蓝色2&p=1", "商品?q=2026，春季", "红，蓝2", "红；蓝", "春季。夏季", "为什么？因为", "s?q=红，蓝，绿", "2026春季限定88", "报告(2)，终稿")
        for path in paths:
            for before, after in (("“", "”"), ("‘", "’"), ("`", "`"), ('"', '"'), ("'", "'"), ("**", "**"), ("*", "*"), ("（", "）"), ("(", ")"), ("「", "」"), ("《", "》"), ("【", "】"), ("`curl ", "`"), ("`curl -s “", "”`")):
                for behind in (" 的资料", "的资料"):
                    with self.subTest(before + path + after + behind):
                        said = way.first_words(f"我在看{before}https://example.test/{path}{after}{behind}。")
                        self.assertEqual(said, f"我在看{before}…{after}{behind}".replace("`", "").replace("**", ""))

    def test_without_such_a_pair_a_comma_in_a_name_or_a_query_belongs_to_it_up_to_a_space(self):
        for path in ("商品?q=红色，蓝色2", "s?q=2026，春季", "红，蓝2", "s?q=红，蓝，绿"):
            for before, after in (("我在看 ", " 的资料"), ("我在看", " 的资料"), ("我在看（见 ", "）的资料"), ("我在看“文档 ", "”的资料"), ("我运行 `curl ", " -o x`")):
                with self.subTest(before + path):
                    self.assertEqual(way.first_words(f"{before}https://example.test/{path}{after}"), f"{before}…{after}".replace("`", ""))
        for words, said in (("看 https://example.test/x，再改 shop.py", "看 …，再改 shop.py"), ("看 https://example.test/样衣，再改。", "看 …，再改"), ("“https://example.test/x，我看过 了”。好", "“…，我看过 了”")):
            with self.subTest(words):
                self.assertEqual(way.first_words(words), said)

    def test_a_long_line_of_addresses_and_words_is_read_at_once(self):
        for words in ("https://example.test/x看a" * 20_000, "看https://example.test/x看a" * 20_000, "看https://example.test/" + "a样" * 50_000, "看https://example.test/x" + "样a" * 50_000 + "/1",
                      "看www.a看" * 10_000, "看www.a看b" * 10_000, "a." * 30_000, "a+" * 30_000, "`" * 60_000, "`a." * 30_000, "\u770bhttps://example.test/" + "1\u770b\u770b" * 30_000, "\u770bhttps://example.test/" + "1\u7684" * 50_000 + "/", ("`" * 4000 + "\n") * 50, "“https://example.test/x" * 5_000, "看https://example.test/?q=" + "红，" * 50_000, "https://example.test/" + "(" * 60_000 + ")" * 60_000):
            with self.subTest(words[:30]):
                before = time.process_time()
                way.first_words(words)
                self.assertLess(time.process_time() - before, 2)


if __name__ == "__main__":
    unittest.main()
