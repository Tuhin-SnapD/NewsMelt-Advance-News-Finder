const VIZ_META = {
  network: {
    suffix: '.png',
    caption: 'Sentence similarity network (TF-IDF cosine + LCS). Node size shows shared connections; thicker edges mean stronger overlap.'
  },
  heatmap: {
    suffix: '_heatmap.png',
    caption: 'Pairwise cosine + LCS similarity matrix (0.00 to 1.00) across summarized topic sentences.'
  },
  keywords: {
    suffix: '_wordcloud.png',
    caption: 'Most frequent non-stopword terms appearing across this topic’s Pegasus summaries.'
  }
};

const TOPIC_ICONS = {
  business: 'fa-briefcase',
  technology: 'fa-microchip',
  health: 'fa-heart-pulse',
  science: 'fa-flask',
  world: 'fa-globe',
  politics: 'fa-landmark',
  sports: 'fa-trophy',
  entertainment: 'fa-film',
  general: 'fa-newspaper'
};

const state = {
  topics: [],
  activeTopic: null,
  activeData: null,
  activeViz: 'network',
  activeKeyword: null,
  currentChartUrl: null
};

const el = {
  topicBar: document.getElementById('topicBar'),
  runTimestamp: document.getElementById('runTimestamp'),
  exportBtn: document.getElementById('exportBtn'),
  aboutBtn: document.getElementById('aboutBtn'),
  aboutModal: document.getElementById('aboutModal'),
  closeModal: document.getElementById('closeModal'),
  chartModal: document.getElementById('chartModal'),
  chartModalTitle: document.getElementById('chartModalTitle'),
  chartModalBody: document.getElementById('chartModalBody'),
  closeChartModal: document.getElementById('closeChartModal'),
  metricArticles: document.getElementById('metricArticles'),
  metricSources: document.getElementById('metricSources'),
  metricWords: document.getElementById('metricWords'),
  metricTopKeyword: document.getElementById('metricTopKeyword'),
  topicKicker: document.getElementById('topicKicker'),
  topicTitle: document.getElementById('topicTitle'),
  leadQuote: document.getElementById('leadQuote'),
  keywordsRow: document.getElementById('keywordsRow'),
  keywordChips: document.getElementById('keywordChips'),
  filterStatus: document.getElementById('filterStatus'),
  filterLabel: document.getElementById('filterLabel'),
  clearFilterBtn: document.getElementById('clearFilterBtn'),
  feedCount: document.getElementById('feedCount'),
  articleFeed: document.getElementById('articleFeed'),
  vizCaption: document.getElementById('vizCaption'),
  vizStage: document.getElementById('vizStage'),
  vizZoomHint: document.getElementById('vizZoomHint'),
  zoomBtn: document.getElementById('zoomBtn')
};

function escapeHtml(str) {
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function titleCase(slug) {
  return slug.charAt(0).toUpperCase() + slug.slice(1);
}

async function init() {
  bindEvents();
  try {
    const res = await fetch(`../dataset/final/manifest.json?t=${Date.now()}`);
    if (!res.ok) throw new Error('manifest not found');
    const manifest = await res.json();
    state.topics = (manifest.topics || []).filter(t => t.article_count > 0);

    if (manifest.updated_at && el.runTimestamp) {
      const dt = new Date(manifest.updated_at);
      el.runTimestamp.innerHTML = `<i class="fas fa-circle-check"></i><span>Updated ${dt.toLocaleString()}</span>`;
    }

    renderTopicBar();
    if (state.topics.length > 0) {
      await selectTopic(state.topics[0].topic);
    } else {
      el.topicBar.innerHTML = '<span class="topic-loading">No summarized topics found. Run python main.py first.</span>';
      el.articleFeed.innerHTML = '<div class="empty-state">No articles available yet.</div>';
    }
  } catch (err) {
    el.topicBar.innerHTML = '<span class="topic-loading">Unable to load dataset/final/manifest.json</span>';
    el.articleFeed.innerHTML = '<div class="empty-state">Run <code>python main.py</code> to generate topic briefings.</div>';
  }
}

function bindEvents() {
  document.querySelectorAll('.viz-tab').forEach(tab => {
    tab.addEventListener('click', () => {
      const viz = tab.dataset.viz;
      if (viz && viz !== state.activeViz) {
        switchViz(viz);
      }
    });
  });

  el.clearFilterBtn.addEventListener('click', () => {
    state.activeKeyword = null;
    renderKeywords();
    renderArticles();
  });

  el.exportBtn.addEventListener('click', exportBriefing);
  el.aboutBtn.addEventListener('click', () => el.aboutModal.classList.add('show'));
  el.closeModal.addEventListener('click', () => el.aboutModal.classList.remove('show'));
  el.aboutModal.addEventListener('click', (e) => {
    if (e.target === el.aboutModal) el.aboutModal.classList.remove('show');
  });

  el.zoomBtn.addEventListener('click', openChartLightbox);
  el.closeChartModal.addEventListener('click', () => el.chartModal.classList.remove('show'));
  el.chartModal.addEventListener('click', (e) => {
    if (e.target === el.chartModal) el.chartModal.classList.remove('show');
  });

  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
      el.aboutModal.classList.remove('show');
      el.chartModal.classList.remove('show');
    }
  });
}

function renderTopicBar() {
  el.topicBar.innerHTML = state.topics.map(t => {
    const icon = TOPIC_ICONS[t.topic] || 'fa-newspaper';
    const isActive = t.topic === state.activeTopic ? 'active' : '';
    return `
      <button type="button" class="topic-pill ${isActive}" data-topic="${escapeHtml(t.topic)}">
        <i class="fas ${icon}"></i>
        <span>${escapeHtml(titleCase(t.topic))}</span>
        <span class="pill-count">${t.article_count}</span>
      </button>
    `;
  }).join('');

  el.topicBar.querySelectorAll('.topic-pill').forEach(btn => {
    btn.addEventListener('click', () => selectTopic(btn.dataset.topic));
  });
}

async function selectTopic(topicSlug) {
  state.activeTopic = topicSlug;
  state.activeKeyword = null;
  el.topicBar.querySelectorAll('.topic-pill').forEach(btn => {
    btn.classList.toggle('active', btn.dataset.topic === topicSlug);
  });

  el.topicKicker.textContent = `${topicSlug.toUpperCase()} BRIEFING`;
  el.topicTitle.textContent = `${titleCase(topicSlug)} News Intelligence`;
  el.exportBtn.disabled = true;

  try {
    const res = await fetch(`../dataset/final/${topicSlug}.json?t=${Date.now()}`);
    if (!res.ok) throw new Error('Topic JSON not found');
    const data = await res.json();
    state.activeData = data;

    const articles = data.articles || [];
    const uniqueDomains = new Set(articles.map(a => a.domain).filter(Boolean));
    const totalWords = articles
      .map(a => a.summary || '')
      .join(' ')
      .trim()
      .split(/\s+/)
      .filter(Boolean).length;
    const topKw = (data.top_keywords || [])[0];

    el.metricArticles.textContent = String(articles.length);
    el.metricSources.textContent = String(uniqueDomains.size || articles.length);
    el.metricWords.textContent = String(totalWords);
    el.metricTopKeyword.textContent = topKw ? `${topKw.word} (${topKw.count})` : '—';

    const highlight = (data.top_highlight || '').trim();
    el.leadQuote.textContent =
      highlight && !highlight.includes('Insufficient content')
        ? highlight
        : (articles[0]?.summary || 'No summary highlight available.');

    el.exportBtn.disabled = articles.length === 0;
    renderKeywords();
    renderArticles();
    await switchViz(state.activeViz);
  } catch (err) {
    el.articleFeed.innerHTML = `<div class="empty-state">Unable to load briefing for ${escapeHtml(topicSlug)}.</div>`;
  }
}

function renderKeywords() {
  const kws = state.activeData?.top_keywords || [];
  if (kws.length === 0) {
    el.keywordsRow.hidden = true;
    el.filterStatus.hidden = true;
    el.filterLabel.textContent = '';
    return;
  }

  el.keywordsRow.hidden = false;
  el.keywordChips.innerHTML = kws.map(k => {
    const activeClass = state.activeKeyword === k.word ? 'active' : '';
    return `
      <button type="button" class="keyword-chip ${activeClass}" data-kw="${escapeHtml(k.word)}">
        <span>${escapeHtml(k.word)}</span>
        <span>(${k.count})</span>
      </button>
    `;
  }).join('');

  el.keywordChips.querySelectorAll('.keyword-chip').forEach(chip => {
    chip.addEventListener('click', () => {
      const kw = chip.dataset.kw;
      state.activeKeyword = state.activeKeyword === kw ? null : kw;
      renderKeywords();
      renderArticles();
    });
  });

  if (state.activeKeyword) {
    el.filterStatus.hidden = false;
    el.filterLabel.textContent = `Filtered by "${state.activeKeyword}"`;
  } else {
    el.filterStatus.hidden = true;
    el.filterLabel.textContent = '';
  }
}

function renderArticles() {
  const articles = state.activeData?.articles || [];
  const kw = state.activeKeyword?.toLowerCase();
  const filtered = kw
    ? articles.filter(a =>
        `${a.title} ${a.summary}`.toLowerCase().includes(kw)
      )
    : articles;

  el.feedCount.textContent = kw
    ? `${filtered.length} of ${articles.length} articles`
    : `${articles.length} ${articles.length === 1 ? 'article' : 'articles'}`;

  if (filtered.length === 0) {
    el.articleFeed.innerHTML = '<div class="empty-state">No articles match that keyword filter.</div>';
    return;
  }

  el.articleFeed.innerHTML = filtered.map(article => {
    const domain = article.domain || 'source';
    const hasUrl = article.url && article.url.startsWith('http');
    const titleMarkup = hasUrl
      ? `<a href="${escapeHtml(article.url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(article.title)}</a>`
      : escapeHtml(article.title);
    const linkMarkup = hasUrl
      ? `<a class="source-link" href="${escapeHtml(article.url)}" target="_blank" rel="noopener noreferrer">Read source <i class="fas fa-arrow-up-right-from-square"></i></a>`
      : '';

    return `
      <article class="article-card">
        <div class="article-meta">
          <span class="source-badge">
            <i class="fas fa-globe"></i>
            <span>${escapeHtml(domain)}</span>
          </span>
          ${linkMarkup}
        </div>
        <h4 class="article-title">${titleMarkup}</h4>
        <p class="article-summary">${escapeHtml(article.summary)}</p>
      </article>
    `;
  }).join('');
}

async function switchViz(vizType) {
  state.activeViz = vizType;
  document.querySelectorAll('.viz-tab').forEach(tab => {
    const active = tab.dataset.viz === vizType;
    tab.classList.toggle('active', active);
    tab.setAttribute('aria-selected', active ? 'true' : 'false');
  });

  const meta = VIZ_META[vizType];
  el.vizCaption.textContent = meta.caption;

  if (!state.activeTopic) return;
  const available = state.activeData?.visualizations?.[vizType];
  if (available === false) {
    state.currentChartUrl = null;
    el.vizStage.innerHTML = `
      <div class="empty-state">
        Not enough multi-sentence articles in <strong>${escapeHtml(titleCase(state.activeTopic))}</strong> to build a similarity ${escapeHtml(vizType)} chart.
      </div>
    `;
    el.vizZoomHint.hidden = true;
    return;
  }

  el.vizStage.innerHTML = '<div class="empty-state">Loading visualization…</div>';
  el.vizZoomHint.hidden = true;
  const imgUrl = `../dataset/graphs/${state.activeTopic}${meta.suffix}?t=${Date.now()}`;

  try {
    const res = await fetch(imgUrl);
    if (!res.ok) throw new Error('Image not found');
    const blob = await res.blob();
    if (state.currentChartUrl) {
      URL.revokeObjectURL(state.currentChartUrl);
    }
    const objUrl = URL.createObjectURL(blob);
    state.currentChartUrl = objUrl;

    el.vizStage.innerHTML = `<img src="${objUrl}" alt="${escapeHtml(state.activeTopic)} ${escapeHtml(vizType)} chart" />`;
    el.vizStage.querySelector('img').addEventListener('click', openChartLightbox);
    el.vizZoomHint.hidden = false;
  } catch {
    state.currentChartUrl = null;
    el.vizStage.innerHTML = `
      <div class="empty-state">
        Not enough multi-sentence articles in <strong>${escapeHtml(titleCase(state.activeTopic))}</strong> to build a similarity ${escapeHtml(vizType)} chart.
      </div>
    `;
    el.vizZoomHint.hidden = true;
  }
}

function openChartLightbox() {
  if (!state.currentChartUrl) return;
  el.chartModalTitle.textContent = `${titleCase(state.activeTopic)} — ${titleCase(state.activeViz)} View`;
  el.chartModalBody.innerHTML = `<img src="${state.currentChartUrl}" alt="Full-size chart preview" />`;
  el.chartModal.classList.add('show');
}

function exportBriefing() {
  if (!state.activeData) return;
  const blob = new Blob([JSON.stringify(state.activeData, null, 2)], { type: 'application/json' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `newsmelt_${state.activeTopic}_briefing.json`;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}

document.addEventListener('DOMContentLoaded', init);
