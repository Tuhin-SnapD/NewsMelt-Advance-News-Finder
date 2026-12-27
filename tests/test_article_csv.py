import csv
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from src.core import content_extractor, graph_summarizer, topic_classifier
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
        briefings = graph_summarizer.FileProcessor(self.root, self.root, self.root)
        with patch.object(graph_summarizer, "word_tokenize", return_value=[]):
            result = briefings._write_topic_briefing_json(
                "business", "top", ["summary"], Mock(), ""
            )
        self.assertEqual(result["articles"][0]["title"], title)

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
