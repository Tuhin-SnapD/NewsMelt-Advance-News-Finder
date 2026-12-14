"""NewsMelt web demo.

Runs the NewsMelt pipeline steps in the browser and brings your own Tavily key:
the key is typed by the visitor, held in memory for the session only, and never
written to disk, logged, or put in an environment variable.

Without a key the app shows a bundled sample run of steps 2-3 (content
extraction and topic classification) over a fixed set of public articles.
"""

import json
import tempfile
from pathlib import Path

import pandas as pd
import streamlit as st

REPO_ROOT = Path(__file__).parent
import sys

sys.path.insert(0, str(REPO_ROOT))

from src.utils.config import Config  # noqa: E402  (light module, no heavy imports)

SAMPLE_PATH = REPO_ROOT / "sample" / "sample_run.json"
TOPIC_ORDER = [
    "business",
    "technology",
    "health",
    "science",
    "politics",
    "sports",
    "entertainment",
]

st.set_page_config(page_title="NewsMelt", page_icon="📰", layout="wide")


def session_workdir() -> Path:
    """Per-session scratch directory, so concurrent visitors never share files."""
    if "workdir" not in st.session_state:
        st.session_state.workdir = Path(tempfile.mkdtemp(prefix="newsmelt-"))
    return st.session_state.workdir


def load_sample() -> dict:
    with open(SAMPLE_PATH, encoding="utf-8") as fh:
        return json.load(fh)


def results_frame(rows: list) -> pd.DataFrame:
    df = pd.DataFrame(rows)
    if not df.empty:
        df = df.sort_values(["topic", "title"]).reset_index(drop=True)
    return df


def render_results(rows: list) -> None:
    df = results_frame(rows)
    if df.empty:
        st.warning("No articles came back for that query.")
        return

    counts = df["topic"].value_counts()
    left, right = st.columns([1, 2])
    with left:
        st.metric("Articles", len(df))
        st.caption("Articles per topic")
        st.bar_chart(counts)
    with right:
        topic = st.selectbox("Topic", ["all topics"] + list(counts.index))
        view = df if topic == "all topics" else df[df["topic"] == topic]
        for _, row in view.iterrows():
            st.markdown(f"**[{row['title']}]({row['url']})**")
            st.caption(f"{row['source']} · {row['topic']} · {int(row['word_count'])} words")
            st.write(row["summary"])


# ---------------------------------------------------------------- sidebar
with st.sidebar:
    st.subheader("Your Tavily key")
    key_input = st.text_input(
        "Tavily API key",
        type="password",
        placeholder="tvly-...",
        help=(
            "Free key at tavily.com. It is kept in this browser session only: "
            "never written to the repo, never logged, never set as a server env var."
        ),
    )
    if st.button("Clear key"):
        st.session_state["tavily_key"] = ""
        st.rerun()

    if "tavily_key" not in st.session_state:
        st.session_state["tavily_key"] = ""
    if key_input:
        st.session_state["tavily_key"] = key_input
    elif "tavily_key" in st.session_state and key_input == "":
        st.session_state["tavily_key"] = ""

    api_key = st.session_state.get("tavily_key") or None
    Config.set_tavily_api_key(api_key)

    if api_key:
        st.success("Key set for this session.")
    else:
        st.info("No key yet. The bundled sample below works without one.")

# ---------------------------------------------------------------- header
st.title("NewsMelt")
st.caption(
    "A seven-step news pipeline: crawl → extract → classify → cluster → summarise "
    "→ graph → dashboard. This page runs the first three steps live on your own "
    "Tavily key, plus optional summarisation."
)

live_tab, sample_tab = st.tabs(["Live run (needs your key)", "Bundled sample"])

# ---------------------------------------------------------------- live run
with live_tab:
    if not api_key:
        st.markdown(
            "**This tab crawls today's news, which needs a Tavily API key.**\n\n"
            "Tavily's free tier is enough: create a key at "
            "[tavily.com](https://www.tavily.com/), paste it in the sidebar, and "
            "this page will crawl, extract and classify articles for you. The key "
            "stays in your browser session and is only used to call Tavily as you."
        )
        st.markdown(
            "The **Bundled sample** tab shows real output from the same pipeline "
            "without a key."
        )
    else:
        col1, col2, col3 = st.columns([3, 1, 1])
        with col1:
            query = st.text_input(
                "Search query", value="Federal Reserve inflation earnings report"
            )
        with col2:
            days = st.number_input("Days back", min_value=1, max_value=30, value=7)
        with col3:
            max_results = st.number_input(
                "Articles per query", min_value=1, max_value=20, value=8
            )
        summarise = st.toggle(
            "Summarise the top topic too (slow on a free instance: loads a Pegasus "
            "model, can take a few minutes)",
            value=False,
        )

        if st.button("Run pipeline", type="primary"):
            from src.core.content_extractor import ContentExtractor
            from src.core.news_crawler import NewsCrawler
            from src.core.topic_classifier import TopicClassifier

            Config.RAW_DIR = session_workdir() / "raw"
            cfg = Config.TAVILY_CONFIG.copy()
            cfg.update(
                {
                    "query": query,
                    "queries": [query],
                    "days": int(days),
                    "max_results": int(max_results),
                    "max_retries": 2,
                    "retry_delay": 1,
                }
            )

            with st.status("Crawling with Tavily...", expanded=True) as status:
                try:
                    crawler = NewsCrawler()
                except ValueError:
                    st.error(
                        "No Tavily key in this session. Paste one in the sidebar "
                        "and run again."
                    )
                    st.stop()
                try:
                    rows = crawler.fetch_articles(cfg)
                except Exception as exc:  # noqa: BLE001 - surface the real error
                    message = str(exc).replace(api_key, "***")
                    st.error(f"Tavily rejected the request: {message}")
                    st.stop()
                st.write(f"Tavily returned {len(rows)} articles.")
                if not rows:
                    status.update(label="Nothing came back", state="error")
                    st.stop()

                st.write("Extracting content...")
                extractor = ContentExtractor()
                classifier = TopicClassifier()
                records = []
                for url, title, description, content in rows:
                    processed = extractor.process_single_article(
                        {
                            "URL": url,
                            "Title": title,
                            "Description": description,
                            "Content": content,
                        }
                    )
                    text = processed["final_full_content"]
                    records.append(
                        {
                            "url": url,
                            "title": title or url,
                            "source": url.split("/")[2].replace("www.", ""),
                            "topic": classifier.classify_text(text),
                            "summary": processed["spacy_full_content"][:600],
                            "word_count": len(text.split()),
                            "_text": text,
                        }
                    )
                status.update(
                    label=f"Done: {len(records)} articles crawled, extracted and classified",
                    state="complete",
                )

            render_results(records)

            if summarise:
                from src.core.summarizer import MultiSummarizer

                top_topic = pd.Series([r["topic"] for r in records]).value_counts().index[0]
                pool = [r["_text"] for r in records if r["topic"] == top_topic]
                st.subheader(f"Summary of the {top_topic} coverage")
                st.caption(
                    f"Pegasus over {len(pool)} articles. First run downloads the "
                    "model, so expect minutes on a free instance."
                )
                try:
                    with st.spinner("Loading Pegasus and summarising..."):
                        summarizer = MultiSummarizer()
                        st.write(summarizer.summarize_text(" ".join(pool)))
                except (Exception, SystemExit) as exc:  # noqa: BLE001
                    st.error(
                        "Summarisation failed on this instance: "
                        f"{str(exc).replace(api_key, '***') or 'the model could not be loaded'}. "
                        "The crawl, extraction and classification above are unaffected."
                    )

# ---------------------------------------------------------------- sample
with sample_tab:
    sample = load_sample()
    st.info(
        "**Bundled sample, not a live crawl.** Steps 2 and 3 of the pipeline "
        f"(content extraction and topic classification) were run over {len(sample['articles'])} "
        f"public articles on {sample['generated_at']}. The crawl step needs your own "
        "Tavily key. Articles used are listed under each headline."
    )
    render_results(sample["articles"])
