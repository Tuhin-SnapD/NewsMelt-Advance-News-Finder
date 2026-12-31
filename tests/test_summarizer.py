import unittest

from src.core.summarizer import MultiSummarizer


class SummarizerPreprocessingTests(unittest.TestCase):
    def setUp(self):
        # Preprocessing needs neither Pegasus nor its tokenizer.
        self.summarizer = MultiSummarizer.__new__(MultiSummarizer)

    def test_preserves_punctuation_in_news_text(self):
        for text in (
            "Apple's U.S.-based team",
            "$3.5bn for 3,500 jobs",
            'Analysts called the 6.5% increase "unexpected".',
            "Café prices fell by €2 — a −3% change.",
        ):
            with self.subTest(text=text):
                self.assertEqual(self.summarizer.preprocess_text(text), text)

    def test_normalizes_whitespace_without_changing_words(self):
        text = "  U.S.-based\tworkers\r\n  earned\u00a0$3.5bn.  "
        self.assertEqual(
            self.summarizer.preprocess_text(text), "U.S.-based workers earned $3.5bn."
        )

    def test_missing_and_blank_text_stays_empty(self):
        for text in (None, float("nan"), "", " \n\t "):
            with self.subTest(text=text):
                self.assertEqual(self.summarizer.preprocess_text(text), "")


if __name__ == "__main__":
    unittest.main()
