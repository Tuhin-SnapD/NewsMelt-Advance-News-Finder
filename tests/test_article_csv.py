import csv
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from src.core import content_extractor, graph_summarizer, summarizer, topic_classifier
from src.core.content_extractor import ContentExtractor
from src.core.news_crawler import NewsCrawler
from src.core.summarizer import TopicProcessor
from src.core.topic_clusterer import TopicClusterer
from src.utils.config import Config


def data_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


class ArticleCsvTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.crawler = NewsCrawler.__new__(NewsCrawler)
        self.crawler.output_dir = self.root
        config = patch.multiple(
            Config,
            NEWS_RAW_FILE=self.root / "raw.csv",
            NEWS_WITH_CONTENT_FILE=self.root / "extracted.csv",
            NEWS_WITH_TOPICS_FILE=self.root / "classified.csv",
            TOPICS_DIR=self.root / "topics",
            MULTI_SUMMARIES_DIR=self.root / "summaries",
        )
        config.start()
        self.addCleanup(config.stop)

    def test_only_exported_csv_cells_carry_the_prefix(self):
        title = '= "Café, Zürich" + ₹7'
        description = "+5% growth in the first quarter"
        body = "-2 degrees in Zürich " * 30
        url = "https://example.test/article"
        article = [url, title, description, body]
        self.crawler.save_to_csv([article], Config.NEWS_RAW_FILE.name)
        self.assertEqual(article, [url, title, description, body])
        (raw,) = data_rows(Config.NEWS_RAW_FILE)
        self.assertEqual(raw["URL"], url)
        for field in ("Title", "Description", "Content"):
            self.assertTrue(raw[field].startswith("'"))

        extractor = ContentExtractor.__new__(ContentExtractor)
        extractor.filter_content = Mock(side_effect=lambda text: text)
        extractor.find_final_url = Mock(side_effect=AssertionError("unexpected scrape"))
        with patch.object(
            content_extractor, "ContentExtractor", return_value=extractor
        ):
            content_extractor.main()
        extractor.filter_content.assert_called_once_with(body)
        (extracted,) = data_rows(Config.NEWS_WITH_CONTENT_FILE)
        self.assertEqual({field: extracted[field] for field in raw}, raw)
        for field in ("raw_full_content", "spacy_full_content", "final_full_content"):
            self.assertTrue(extracted[field].startswith("'"))

        with patch.object(topic_classifier, "TopicClassifier") as classifier:
            classify = classifier.return_value.classify_text
            classify.return_value = "business"
            topic_classifier.main()
            classify.assert_called_once_with(f"{title} {description}")
        clusterer = TopicClusterer(Config.NEWS_WITH_TOPICS_FILE, Config.TOPICS_DIR)
        frame = clusterer.load_data()
        self.assertEqual(frame.at[0, "Title"], title)
        self.assertTrue(clusterer.create_topic_file("business", frame))
        topic = Config.TOPICS_DIR / "business.csv"
        for path in (Config.NEWS_WITH_TOPICS_FILE, topic):
            (row,) = data_rows(path)
            self.assertEqual(row, {**extracted, "topic": "business"})

        processor = TopicProcessor(Config.TOPICS_DIR, self.root)
        self.assertEqual(
            processor.extract_content(topic), [frame.at[0, "final_full_content"]]
        )
        with patch.object(summarizer, "MultiSummarizer") as model:
            model.return_value.process_batch.return_value = ["summary"]
            summarizer.main()
        result = self.briefing(["summary"])
        self.assertEqual(result["articles"][0]["title"], title)

    def briefing(self, lines):
        briefings = graph_summarizer.FileProcessor(
            Config.MULTI_SUMMARIES_DIR, self.root, self.root
        )
        with patch.object(graph_summarizer, "word_tokenize", return_value=[]):
            return briefings._write_topic_briefing_json(
                "business", "top", lines, Mock(), ""
            )

    def test_csv_limit_applies_to_decoded_content(self):
        processor = TopicProcessor(self.root, self.root)
        limit = csv.field_size_limit()
        first = "A normal article with enough text to summarize."
        for size in (limit - 1, limit, limit + 1):
            with self.subTest(size=size):
                body = "=" + "x" * (size - 1)
                self.crawler.save_to_csv(
                    [["url", "one", "desc", first], ["url", "two", "desc", body]],
                    "long.csv",
                )
                result = processor.extract_content(self.root / "long.csv")
                self.assertEqual(csv.field_size_limit(), limit)
                self.assertEqual(len(result), 2 if size <= limit else 0)
                if result:
                    self.assertEqual(result, [first, body])

    def test_reclustering_cannot_reassign_saved_summaries(self):
        Config.TOPICS_DIR.mkdir()
        self.crawler.output_dir = Config.TOPICS_DIR
        short = ["https://skip.test", "Short", "desc", "body"]
        original = ["https://first.test", "=Original", "desc", "Original text. " * 5]
        added = ["https://second.test", "NA", "desc", "Another article. " * 5]
        self.crawler.save_to_csv([short, original], "business.csv")
        with patch.object(summarizer, "MultiSummarizer") as model:
            batch = model.return_value.process_batch
            batch.return_value = ["First summary"]
            summarizer.main()
            batch.assert_called_once_with([original[3]])

        for rows in ([short, original], [added, original], [added]):
            self.crawler.save_to_csv(rows, "business.csv")
            (article,) = self.briefing(["First summary"])["articles"]
            self.assertEqual((article["url"], article["title"]), tuple(original[:2]))

        # Edited and legacy summaries have no verifiable link to the current CSV.
        self.assertEqual(self.briefing(["Edited"])["articles"][0]["url"], "")
        sources = Config.MULTI_SUMMARIES_DIR / "business.sources.json"
        sources.write_text('[{"summary":"First summary"}]', encoding="utf-8")
        self.assertEqual(self.briefing(["First summary"])["articles"][0]["url"], "")
        sources.unlink()
        self.assertEqual(self.briefing(["First summary"])["articles"][0]["url"], "")

    def test_empty_and_multiline_summaries_keep_their_source_positions(self):
        Config.TOPICS_DIR.mkdir()
        self.crawler.output_dir = Config.TOPICS_DIR
        rows = [
            [f"https://www.{name}.test", name, "desc", "Article about " + name * 10]
            for name in ("first", "second", "third")
        ]
        self.crawler.save_to_csv(rows, "business.csv")
        with patch.object(summarizer, "MultiSummarizer") as model:
            model.return_value.process_batch.return_value = ["", "Two\nlines", "Third"]
            summarizer.main()
        path = Config.MULTI_SUMMARIES_DIR / "business.txt"
        lines = path.read_text(encoding="utf-8").splitlines()
        self.assertEqual(lines, ["Two lines", "Third"])
        articles = self.briefing(lines)["articles"]
        self.assertEqual(
            [(row["domain"], row["summary"]) for row in articles],
            [("second.test", "Two lines"), ("third.test", "Third")],
        )

    def test_prefixes_whitespace_and_legacy_apostrophes(self):
        guarded = [
            "@news",
            " \t+15",
            "\r\n-20",
            "＝記事",
            "'\u2060=literal",
        ]
        fields = [*guarded, "'=quote", "'Tis", "001", "NA"]
        articles = [
            ["https://example.test", value, "R&D + 5", "Δ = 4"] for value in fields
        ]
        self.crawler.save_to_csv(articles, Config.NEWS_RAW_FILE.name)
        for row in data_rows(Config.NEWS_RAW_FILE)[: len(guarded)]:
            self.assertTrue(row["Title"].startswith("'"))
            self.assertEqual(row["Content"], "Δ = 4")
        clusterer = TopicClusterer(Config.NEWS_RAW_FILE, Config.TOPICS_DIR)
        self.assertEqual(clusterer.load_data()["Title"].tolist(), fields)

        # Files from older versions may already contain literal apostrophes.
        Config.NEWS_RAW_FILE.write_text(
            '"Title"\n"\'=literal"\n"\'Tis"\n', encoding="utf-8"
        )
        self.assertEqual(clusterer.load_data()["Title"].tolist(), ["'=literal", "'Tis"])
