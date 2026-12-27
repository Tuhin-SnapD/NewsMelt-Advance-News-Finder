import unittest
from unittest.mock import Mock

from src.core.content_extractor import ContentExtractor
from src.core.news_crawler import NewsCrawler


class ArticleTextCleaningTests(unittest.TestCase):
    def setUp(self):
        # The cleaners don't need a Tavily key or a downloaded spaCy model.
        self.crawler = NewsCrawler.__new__(NewsCrawler)
        self.extractor = ContentExtractor.__new__(ContentExtractor)

    def test_both_cleaners_preserve_unicode_text(self):
        cases = (
            ("Café owners in Zürich protest", "Café owners in Zürich protest"),
            ("हिंदी में खबर", "हिंदी में खबर"),
            ("Cafe\u0301", "Cafe\u0301"),
            ("قیمت ۱۲۳", "قیمت ۱۲۳"),
            ("می\u200cروم", "می\u200cروم"),
            ("क्\u200dष", "क्\u200dष"),
            (
                "RBI holds rates at 6.5% — analysts react",
                "RBI holds rates at 6.5% — analysts react",
            ),
            ("“C’est l’été”", "“C’est l’été”"),
            ("left\u202eright", "leftright"),
        )
        for cleaner in (self.crawler.clean_text, self.extractor.clean_text):
            for source, expected in cases:
                with self.subTest(cleaner=cleaner.__qualname__, source=source):
                    self.assertEqual(cleaner(source), expected)

    def test_comparisons_and_symbols_in_extracted_text(self):
        source = "Demand was <forecast but >last year: £5, €6, ₹7, ¥8; −2 ≤ 0 ± 1."
        self.assertEqual(self.crawler.clean_text(source), source)
        self.assertEqual(self.extractor.clean_text(source), source[:-1])

    def test_explicit_html_keeps_inline_words_and_block_boundaries(self):
        cases = (
            ("<b>Café</b>\x00\n   owners", "Café owners"),
            ("<p>Ca<em>fé</em></p><p>in<br/>Zürich</p>", "Café in Zürich"),
            ('<p title="1 > 0">€5 &lt; £6</p>', "€5 < £6"),
            ("<SCRIPT>unrelated()</SCRIPT><style>body {color:red}</style>Hi", "Hi"),
            (
                "<dl><dt>Cost</dt><dd>₹7</dd><dt>Change</dt><dd>±2</dd></dl>",
                "Cost ₹7 Change ±2",
            ),
        )
        for cleaner in (self.crawler.clean_text, self.extractor.clean_text):
            for source, expected in cases:
                with self.subTest(cleaner=cleaner.__qualname__, source=source):
                    self.assertEqual(cleaner(source, is_html=True), expected)

    def test_existing_ascii_punctuation_rules(self):
        source = "  Look: $5.50 (50% off)!  "
        self.assertEqual(self.crawler.clean_text(source), "Look: $5.50 (50% off)!")
        self.assertEqual(self.extractor.clean_text(source), "Look: $5.50 (50% off")
        self.assertEqual(self.crawler.clean_text(None), "")
        self.assertEqual(self.extractor.clean_text(""), "")

    def test_crawl_and_extract_preserve_international_article(self):
        headline = "Café owners in Zürich — हिंदी में खबर: €5 <forecast but >last year"
        body = " ".join(["हिंदी में खबर ₹7 ± 1"] * 30)
        self.crawler.client = Mock()
        self.crawler.client.search.return_value = {
            "results": [
                {
                    "url": "https://example.test/news/article",
                    "title": headline,
                    "content": headline,
                    "raw_content": body,
                }
            ],
        }
        [article] = self.crawler.fetch_articles({"query": "news", "max_retries": 1})
        self.assertEqual(article[1:], [headline, headline, body])

        self.extractor.filter_content = Mock(side_effect=lambda text: text)
        self.extractor.find_final_url = Mock(
            side_effect=AssertionError("unexpected scrape")
        )
        row = dict(zip(("URL", "Title", "Description", "Content"), article))
        result = self.extractor.process_single_article(row)
        self.assertEqual(result["raw_full_content"], body)
        self.assertIn(headline, result["final_full_content"])
        self.assertIn(body, result["final_full_content"])


if __name__ == "__main__":
    unittest.main()
