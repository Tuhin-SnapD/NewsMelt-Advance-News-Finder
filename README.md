# NewsMelt — AI News Extraction, Summarization & Graph Briefing Platform

![NewsMelt Editorial Briefing Dashboard](landing.png)

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](requirements.txt)
[![Demo](https://img.shields.io/badge/demo-streamlit%20app-yellow.svg)](https://newsmelt-byok.streamlit.app/)

**NewsMelt** is an end-to-end news intelligence pipeline and editorial web dashboard. It fetches and extracts full-text news articles via **Tavily**, classifies stories across topics, summarizes each article with **Google Pegasus-XSum**, ranks central themes using a **LexRank-style TF-IDF cosine + LCS similarity graph**, and presents source-attributed briefings alongside network, heatmap, and keyword visualizations.

> **Status:** a working pipeline and dashboard, run locally with your own Tavily key (the hosted demo is BYOK and sleeps when idle). Extraction, classification, Pegasus summarization, LexRank-style graph ranking and the Streamlit dashboard are implemented. A small test suite covers article cleaning, CSV export and summarizer wiring; `run.py` validates the environment before a pipeline run.

---

## Key Capabilities

### News Extraction & Filtering
- **Tavily News Search & Full-Text Extraction (`tavily-python`)**: Fetches recent news across Business, Technology, Health, Science, World, Politics, Sports, and Entertainment with pre-extracted `raw_content`.
- **Article-Only URL Hygiene**: Filters out bare domain homepages, shallow section hubs, and social walls before extraction.
- **`newspaper3k` + spaCy Fallback**: Uses Tavily's extracted text directly when available (`>= 80` words) and falls back to `newspaper3k` + `en_core_web_sm` sentence filtering when needed.

### NLP Summarization & Graph Intelligence
- **Topic Classification & Clustering**: Categorizes articles using `Title + Description` (`T5` checkpoint when available locally in `cache_dir/`, with keyword-based fallback across 8 categories).
- **Multi-Document Abstractive Summarization**: Uses **`google/pegasus-xsum`** (with `hf_xet` fast Hugging Face Hub transfers) to summarize each article cleanly.
- **LexRank Central Thread Selection**: Computes combined **TF-IDF cosine + Longest Common Subsequence (LCS)** sentence similarity, runs the power method over the normalized graph, and surfaces the most representative lead thread per topic.
- **Structured JSON Briefings**: Writes `dataset/final/manifest.json` and per-topic `<topic>.json` files linking every AI summary back to its original headline, publisher domain, and source URL.

### Editorial Web Dashboard (`app/`)
- **Dynamic Topic Strip**: Auto-discovers populated topics and article counts from `dataset/final/manifest.json`.
- **Source-Attributed Briefing Feed**: Displays the **LexRank Central Thread** highlight, interactive **keyword filter chips**, and article cards with publisher badges, clickable headlines, Pegasus summaries, and direct source links.
- **Visualization Inspector & Lightbox**: Switch between **Network**, **Matrix**, and **Keywords** charts with click-to-zoom previews and JSON briefing export.

---

## Screenshots & Generated Visualizations

### Editorial Briefing Workspace
| Health Briefing & Similarity Network | Science Briefing & Top Keywords |
| :---: | :---: |
| ![Health News Intelligence Dashboard](docs/images/dashboard-health.png) | ![Science News Intelligence & Keywords](docs/images/dashboard-science-keywords.png) |

### NLP & Graph Visualizations (`dataset/graphs/`)
| Sentence Similarity Network | Pairwise Similarity Matrix | Top Keywords by Frequency |
| :---: | :---: | :---: |
| ![Sentence Similarity Network](docs/images/similarity-network.png) | ![Pairwise Sentence Similarity Heatmap](docs/images/similarity-heatmap.png) | ![Top Keywords by Frequency](docs/images/top-keywords.png) |

---

## The short version

**Problem.** A morning of news is forty tabs. Reading them tells you what happened; it does not tell you which story is the thread the others are versions of, and a summary you cannot trace back to its publisher is not something you can quote.

**Number.** **Zero model spend per run.** Summarization runs locally on CPU with `google/pegasus-xsum`; the only metered call is Tavily, whose free tier is 1,000 credits a month. A run covers 8 topic categories and returns one lead thread per topic, with every summary card carrying its publisher, headline and source URL. Reproduce the pipeline on the committed sample:

```bash
pip install -r requirements.txt
python run.py --validate          # checks Python, key, model cache
```

**For.** Anyone who reads a news cycle for a living or a decision: analysts, writers, researchers, and engineers who want to see how the ranking actually works rather than trust a black box.

**Demo.** [newsmelt-byok.streamlit.app](https://newsmelt-byok.streamlit.app/), bring your own Tavily key so the shared one does not run dry. The dashboard in the screenshot above is the same one you get locally.

### Instead of

| Instead of | Use it when | This is for |
|---|---|---|
| A feed reader (Feedly, NewsBlur) | You want to skim headlines and save articles | Finding the shared story across publishers, by sentence similarity rather than by engagement |
| Pasting headlines into a chat model | It is one question, once | A repeatable run that keeps source attribution, writes structured JSON, and shows its ranking |
| A news API's own clustering | You want vendor-ranked topics with no access to the method | TF-IDF cosine plus LCS similarity, LexRank selection, and the graph views that show why a sentence won |

---

## Pipeline Architecture

```mermaid
flowchart LR
    A["1. News Crawler<br/>(Tavily News Search)"] --> B["2. Content Extractor<br/>(Tavily raw_content + newspaper3k + spaCy)"]
    B --> C["3. Topic Classifier<br/>(T5 / Keyword Fallback)"]
    C --> D["4. Topic Clusterer<br/>(Per-Topic CSVs)"]
    D --> E["5. Multi-Summarizer<br/>(google/pegasus-xsum)"]
    E --> F["6. Graph Summarizer<br/>(LexRank + Plotly Charts + JSON)"]
    F --> G["7. Web Dashboard<br/>(app/index.html)"]
```

---

## Installation & Setup

### Prerequisites
- **Python 3.10+** (tested with Python 3.11)
- **Tavily API key** ([tavily.com](https://tavily.com/) — free tier includes 1,000 monthly credits, no credit card required)
- **4GB+ RAM** and **~5GB free disk space** (for `google/pegasus-xsum` and PyTorch)

### 1. Clone the Repository
```bash
git clone https://github.com/Tuhin-SnapD/NewsMelt-Advance-News-Finder.git
cd NewsMelt-Advance-News-Finder
```

### 2. Create a Virtual Environment & Install Dependencies
```bash
# Windows
python -m venv .venv
.venv\Scripts\activate

# macOS / Linux
python3 -m venv .venv
source .venv/bin/activate

pip install -r requirements.txt
```
*(Or with `uv`: `uv venv .venv && uv pip install -r requirements.txt`)*

### 3. Configure Environment Variables
Copy `.env.example` to `.env` in the project root and add your Tavily API key:
```env
TAVILY_API_KEY=tvly-your_tavily_api_key_here
```

### 4. Validate Setup & Run the Pipeline
```bash
# Validate environment and API key
python run.py --validate

# Run the complete pipeline
python main.py

# Or use the CLI runner with options
python run.py --no-prompt
python run.py --query "artificial intelligence startups" --step news_crawler content_extractor
python run.py --list-steps
```
On first run, `google/pegasus-xsum` and NLTK corpora (`stopwords`, `punkt`, `punkt_tab`) are downloaded automatically.

### 5. Launch the Web Dashboard
Serve the repository root with a local HTTP server (required so `app/script.js` can fetch `../dataset/final/` and `../dataset/graphs/`):
```bash
python -m http.server 8000
```
Then open **`http://localhost:8000/app/`** in your browser.

---

## Project Structure

```text
NewsMelt-Advance-News-Finder/
├── app/                         # Editorial web briefing UI
│   ├── index.html               # Dashboard layout & modals
│   ├── script.js                # Dynamic manifest loader, keyword filtering & chart lightbox
│   └── style.css                # Responsive editorial styles
├── docs/
│   └── images/                  # Screenshots and sample generated charts
├── src/
│   ├── core/
│   │   ├── news_crawler.py      # Tavily news search & article URL filtering
│   │   ├── content_extractor.py # Full-text extraction + spaCy sentence cleaning
│   │   ├── topic_classifier.py  # 8-category classification (T5 / keyword fallback)
│   │   ├── topic_clusterer.py   # Topic-wise CSV clustering
│   │   ├── summarizer.py        # Pegasus-XSum abstractive summarization
│   │   ├── graph_summarizer.py  # LexRank ranking, Plotly PNG charts & JSON briefings
│   │   └── result_display.py    # Terminal/image result summary viewer
│   ├── utils/
│   │   ├── config.py            # Centralized config & TAVILY_API_KEY validation
│   │   └── progress.py          # Rich console progress & status formatting
│   └── pipeline.py              # PipelineOrchestrator coordinating all steps
├── dataset/                     # Generated CSVs, summaries, JSON briefings & PNGs (gitignored)
├── cache_dir/                   # Model cache directory (gitignored)
├── main.py                      # One-command pipeline entrypoint
├── run.py                       # CLI runner (--validate, --step, --query, --no-prompt)
├── setup.py                     # Automated environment setup script
├── requirements.txt             # Python dependencies
├── .env.example                 # Environment variable template
└── landing.png                  # Dashboard preview image
```

---

## Generated Outputs (`dataset/`)
- `dataset/raw/` — Raw Tavily results (`news_1.csv`), full extracted content (`news_with_full_content_2.csv`), and classified articles (`news_with_full_content_with_topic_3.csv`).
- `dataset/topics/` — Per-topic CSV clusters (`business.csv`, `technology.csv`, `health.csv`, `science.csv`, etc.).
- `dataset/multi-summaries/` — Per-article Pegasus summaries (`.txt`) and the source for each summary (`.sources.json`), grouped by topic.
- `dataset/final/` — LexRank top highlights (`.txt`), source-attributed JSON briefings (`<topic>.json`), and `manifest.json`.
- `dataset/graphs/` — Generated `*.png` (Sentence Similarity Network), `*_heatmap.png` (Pairwise Similarity Matrix), and `*_wordcloud.png` (Top Keywords Bar Chart).

The CSV files in `dataset/raw/` and `dataset/topics/` contain text from external articles. NewsMelt prefixes cells that could be interpreted as formulas with an apostrophe and a word joiner (U+2060). The pipeline removes this prefix when reading the files so the original text reaches the models and dashboard.

Spreadsheet import behavior varies. Use the import dialog and set all columns to Text before loading the CSV, especially for files generated by older versions. The dashboard exports briefings as JSON.

After reclustering, rerun summarization and graph summarization together. The briefing uses the headlines and URLs saved with the summaries. If the source file is missing or does not match the summary text, the briefing omits source links. Rerun both steps to add links to older summaries.

Before upgrading, back up the entire `dataset/` directory. Older versions cannot decode the CSV prefix. If you downgrade, restore the matching backup or start a fresh crawl with an empty `dataset/` directory. Reusing the directory can leave topic files and summaries from the newer version behind.

---

## License

This project is licensed under the MIT License — see the [LICENSE](LICENSE) file for details.
