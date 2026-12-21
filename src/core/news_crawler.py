"""
News crawling module with progress bars and improved error handling
"""

import csv
import re
import sys
from pathlib import Path
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
import time
import logging

from tavily import TavilyClient

from ..utils.progress import ProgressManager, display_section_header, display_success, display_error, display_info, display_warning
from ..utils.config import Config

class NewsCrawler:
    """Enhanced news article crawler powered by Tavily"""
    
    def __init__(self):
        """Initialize the NewsCrawler"""
        self.api_key = Config.TAVILY_API_KEY
        if not self.api_key:
            raise ValueError("TAVILY_API_KEY not found in environment variables")
        
        self.client = TavilyClient(api_key=self.api_key)
        self.output_dir = Config.RAW_DIR
        self.output_dir.mkdir(parents=True, exist_ok=True)
    
    def clean_text(self, text: Optional[str]) -> str:
        """
        Clean text by removing newlines, extra spaces, and symbols
        
        Args:
            text: Input text to clean
            
        Returns:
            Cleaned text string
        """
        if not text:
            return ''
        
        # Replace newlines with spaces
        text = text.replace("\n", " ")
        # Remove extra whitespace
        text = re.sub(r'\s+', ' ', text).strip()
        # Remove non-alphanumeric characters except standard editorial punctuation
        text = re.sub(r"[^0-9a-zA-Z\s.,!?;:()'\"%$\-/]+", '', text)
        return text
    
    def _is_article_url(self, url: str) -> bool:
        """Filter out root homepages, section hubs, and social/non-article pages."""
        if not url:
            return False
        from urllib.parse import urlparse
        parsed = urlparse(url)
        host = (parsed.hostname or "").lower().rstrip(".")
        path = parsed.path.strip("/")
        if not path:
            return False
        blocked_hosts = (
            "facebook.com", "instagram.com", "twitter.com", "x.com",
            "youtube.com", "tiktok.com", "reddit.com", "tavily.com"
        )
        if host.startswith("guides.") or any(
            host == blocked or host.endswith(f".{blocked}")
            for blocked in blocked_hosts
        ):
            return False
        segments = [seg for seg in path.split("/") if seg]
        shallow_hubs = {
            "news", "world", "sports", "outkick", "business", "technology",
            "tech", "health", "science", "politics", "entertainment", "home",
            "live", "video", "videos", "opinion", "markets", "finance"
        }
        if len(segments) == 1 and segments[0].lower() in shallow_hubs and "-" not in segments[0]:
            return False
        if segments[-1].lower() in {"home", "news"} and len(segments) <= 3 and "-" not in segments[-1]:
            return False
        if "/quote/" in parsed.path.lower():
            return False
        return True

    def fetch_articles(self, config: Dict[str, Any]) -> List[List[str]]:
        """
        Fetch and extract news articles from Tavily with retry logic and progress tracking
        
        Args:
            config: Configuration dictionary with query parameters
            
        Returns:
            List of article data lists [URL, Title, Description, Content]
        """
        display_info("Fetching and extracting news articles from Tavily...")
        
        queries = config.get('queries') or [config['query']]
        topic = config.get('topic', 'news')
        days = config.get('days', 15)
        max_results = config.get('max_results', 10)
        search_depth = config.get('search_depth', 'basic')
        include_raw_content = config.get('include_raw_content', True)
        
        seen_urls = set()
        raw_results: List[Dict[str, Any]] = []
        
        for query in queries:
            for attempt in range(config['max_retries']):
                try:
                    logging.info(f"Fetching Tavily news for '{query}' (attempt {attempt + 1}/{config['max_retries']})")
                    
                    response = self.client.search(
                        query=query,
                        topic=topic,
                        days=days,
                        max_results=max_results,
                        search_depth=search_depth,
                        include_raw_content=include_raw_content
                    )
                    
                    for item in response.get("results", []):
                        url = item.get("url", "")
                        if not self._is_article_url(url):
                            continue
                        raw_body = item.get("raw_content") or item.get("content") or ""
                        if len(raw_body.split()) < 30:
                            continue
                        if url not in seen_urls:
                            seen_urls.add(url)
                            raw_results.append(item)
                    break
                    
                except Exception as e:
                    logging.error(f"Attempt {attempt + 1} failed for query '{query}': {str(e)}")
                    if attempt < config['max_retries'] - 1:
                        display_warning(f"Retrying in {config['retry_delay']} seconds...")
                        time.sleep(config['retry_delay'])
                    else:
                        raise
        
        processed_articles = []
        with ProgressManager("Processing articles", len(raw_results)) as progress:
            for i, article in enumerate(raw_results):
                snippet = self.clean_text(article.get("content", ""))
                full_text = self.clean_text(article.get("raw_content") or article.get("content") or "")
                processed_articles.append([
                    article.get("url", ""),
                    self.clean_text(article.get("title", "")),
                    snippet,
                    full_text
                ])
                progress.update(1, f"Processing article {i+1}/{len(raw_results)}")
        
        display_success(f"Successfully fetched {len(processed_articles)} unique articles")
        return processed_articles
    
    def save_to_csv(self, articles: List[List[str]], filename: str) -> None:
        """
        Save articles to CSV file with progress tracking
        
        Args:
            articles: List of article data
            filename: Output filename
        """
        output_path = self.output_dir / filename
        
        display_info(f"Saving {len(articles)} articles to {output_path}")
        
        with open(output_path, "w", newline="", encoding="utf-8-sig") as file:
            writer = csv.writer(file)
            writer.writerow(["URL", "Title", "Description", "Content"])
            
            with ProgressManager("Writing to CSV", len(articles)) as progress:
                for i, article in enumerate(articles):
                    writer.writerow(article)
                    progress.update(1, f"Writing article {i+1}/{len(articles)}")
        
        display_success(f"Articles saved to {output_path}")

def validate_api_key() -> str:
    """Validate and return the Tavily API key"""
    api_key = Config.TAVILY_API_KEY
    if not api_key:
        display_error("TAVILY_API_KEY environment variable not found")
        display_info("Please create a .env file with your Tavily API key:")
        display_info("Example: TAVILY_API_KEY=tvly-your_api_key_here")
        sys.exit(1)
    return api_key

def main() -> None:
    """Main execution function with enhanced progress tracking"""
    display_section_header("News Crawler", "Fetching and extracting articles with Tavily")
    
    # Validate API key
    validate_api_key()
    
    # Initialize crawler
    crawler = NewsCrawler()
    
    # Update configuration with current lookback window
    Config.update_dates(days_back=15)
    config = Config.TAVILY_CONFIG.copy()
    
    # Display configuration
    display_info("Search Configuration:")
    display_info(f"Queries: {config.get('queries') or [config['query']]}")
    display_info(f"Lookback window: Last {config.get('days', 15)} days")
    display_info(f"Topic: {config.get('topic', 'news')}")
    display_info(f"Max results per query: {config.get('max_results', 10)}")
    
    try:
        # Fetch articles
        articles = crawler.fetch_articles(config)
        
        if articles:
            # Save to CSV
            crawler.save_to_csv(articles, "news_1.csv")
            display_success(f"{len(articles)} articles retrieved and saved to {Config.NEWS_RAW_FILE}")
        else:
            display_error("No articles retrieved. Possible reasons:")
            display_error("1. No articles match the search criteria")
            display_error("2. API rate limit exceeded")
            display_error("3. Date range issues")
            
    except Exception as e:
        error_msg = str(e)
        display_error(f"Failed to retrieve articles: {error_msg}")
        
        if "rateLimited" in error_msg:
            display_error("API rate limit exceeded. Please try again later.")
        elif "apiKeyDisabled" in error_msg:
            display_error("API key is disabled or invalid.")
        elif "quotaExceeded" in error_msg:
            display_error("API quota exceeded. Please upgrade your plan.")
        else:
            display_error("Please check your internet connection and API key.")
        
        logging.error(f"News crawling failed: {error_msg}")
        sys.exit(1)

if __name__ == "__main__":
    main() 