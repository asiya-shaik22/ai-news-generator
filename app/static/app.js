
const API_BASE = "/api/v1";

const $ = (id) => document.getElementById(id);

let discoveredArticles = [];
let selectedArticles = [];
let latestIdeas = [];


// ==================================================
// API HELPER
// ==================================================

async function apiRequest(endpoint, options = {}) {
    const response = await fetch(`${API_BASE}${endpoint}`, {
        ...options,
        headers: {
            "Content-Type": "application/json",
            ...(options.headers || {})
        }
    });

    let data;

    try {
        data = await response.json();
    } catch {
        data = {};
    }

    if (!response.ok) {
        throw new Error(
            data.detail || data.message || `Request failed (${response.status})`
        );
    }

    return data;
}


// ==================================================
// NAVIGATION
// ==================================================

function showView(viewName) {
    document.querySelectorAll(".page").forEach(page => {
        page.classList.toggle("active", page.id === viewName);
    });

    document.querySelectorAll(".nav-item").forEach(button => {
        button.classList.toggle(
            "active",
            button.dataset.view === viewName
        );
    });

    const titles = {
        dashboard: "Dashboard",
        discover: "News Discovery",
        research: "AI Research",
        content: "Content Studio"
    };

    $("pageTitle").textContent = titles[viewName] || "Dashboard";
    $("breadcrumbCurrent").textContent = titles[viewName] || "Dashboard";

    if (viewName === "dashboard") {
        loadDashboard();
    }
}

document.querySelectorAll("[data-view]").forEach(button => {
    button.addEventListener("click", () => {
        showView(button.dataset.view);
    });
});

document.querySelectorAll("[data-go]").forEach(button => {
    button.addEventListener("click", () => {
        showView(button.dataset.go);
    });
});


// ==================================================
// LOADING
// ==================================================

function showLoading(title, message) {
    $("loadingTitle").textContent = title;
    $("loadingText").textContent = message;
    $("loadingOverlay").classList.remove("hidden");
}

function hideLoading() {
    $("loadingOverlay").classList.add("hidden");
}


// ==================================================
// SAFE HTML HELPERS
// ==================================================

function escapeHTML(value) {
    return String(value ?? "").replace(/[&<>"']/g, char => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;"
    })[char]);
}

function safeURL(value) {
    try {
        const url = new URL(value);

        if (!["http:", "https:"].includes(url.protocol)) {
            return "#";
        }

        return url.href;
    } catch {
        return "#";
    }
}

function renderSources(sources = []) {
    if (!sources.length) {
        return "";
    }

    return `
        <div class="source-list">
            <h4>Supporting sources</h4>

            ${sources.map(source => `
                <a
                    class="source-item"
                    href="${escapeHTML(safeURL(source.url))}"
                    target="_blank"
                    rel="noopener noreferrer"
                >
                    <strong>
                        [Source ${escapeHTML(source.source_id)}]
                        ${escapeHTML(source.title)}
                    </strong>
                    <span>${escapeHTML(source.source_name || "Publisher")} ↗</span>
                </a>
            `).join("")}
        </div>
    `;
}


// ==================================================
// DASHBOARD
// ==================================================

async function loadDashboard() {
    try {
        const data = await apiRequest("/dashboard");

        const articles = data.recent_articles || [];

        $("articleCount").textContent = articles.length;

        renderDashboardArticles(articles);
        renderNewsTicker(articles);

    } catch (error) {
        console.error("Dashboard loading failed:", error);

        $("dashboardArticles").innerHTML = `
            <div class="empty-state">
                <h3>Unable to load dashboard</h3>
                <p>${escapeHTML(error.message)}</p>
            </div>
        `;

        $("newsTicker").innerHTML = `
            <span class="ticker-placeholder">
                Unable to load your news library.
            </span>
        `;
    }
}

function renderDashboardArticles(articles) {
    if (!articles.length) {
        $("dashboardArticles").innerHTML = `
            <div class="empty-state">
                <div class="empty-icon">◉</div>
                <h3>Your news library is waiting</h3>
                <p>Discover and ingest articles to see them here.</p>
                <button class="primary-btn" data-go="discover">
                    Discover news
                </button>
            </div>
        `;

        $("dashboardArticles")
            .querySelector("[data-go]")
            .addEventListener("click", () => showView("discover"));

        return;
    }

    $("dashboardArticles").innerHTML = articles.map(article => `
        <article class="dashboard-article">
            <div class="article-meta">
                ${escapeHTML(article.source_name || "News source")}
            </div>

            <h4>${escapeHTML(article.title)}</h4>

            <a
                class="article-link"
                href="${escapeHTML(safeURL(article.url))}"
                target="_blank"
                rel="noopener noreferrer"
            >
                Read original article ↗
            </a>
        </article>
    `).join("");
}

function renderNewsTicker(articles) {
    if (!articles.length) {
        $("newsTicker").innerHTML = `
            <span class="ticker-placeholder">
                Your ingested news headlines will appear here.
            </span>
        `;
        return;
    }

    const tickerItems = articles.map(article => `
        <a
            class="ticker-item"
            href="${escapeHTML(safeURL(article.url))}"
            target="_blank"
            rel="noopener noreferrer"
        >
            <span class="ticker-separator">✳</span>
            ${escapeHTML(article.title)}
            <span>· ${escapeHTML(article.source_name || "News source")}</span>
        </a>
    `).join("");

    $("newsTicker").innerHTML = tickerItems + tickerItems;
}


// ==================================================
// NEWS DISCOVERY
// ==================================================

$("discoverBtn").addEventListener("click", discoverNews);

$("keyword").addEventListener("keydown", event => {
    if (event.key === "Enter") {
        discoverNews();
    }
});

async function discoverNews() {
    const keyword = $("keyword").value.trim();

    if (keyword.length < 2) {
        showStatus("discoverStatus", "Enter at least two characters.", "error");
        return;
    }

    $("discoverBtn").disabled = true;
    $("articlesList").innerHTML = "";
    $("ingestBar").classList.add("hidden");
    $("ingestResult").classList.add("hidden");

    showLoading(
        "Discovering news",
        "Searching relevant news articles..."
    );

    try {
        const data = await apiRequest("/news/discover", {
            method: "POST",
            body: JSON.stringify({ keyword })
        });

        discoveredArticles = data.articles || [];
        selectedArticles = [];

        renderDiscoveredArticles(discoveredArticles);

        showStatus(
            "discoverStatus",
            `${discoveredArticles.length} articles found.`,
            "success"
        );

    } catch (error) {
        showStatus("discoverStatus", error.message, "error");

    } finally {
        hideLoading();
        $("discoverBtn").disabled = false;
    }
}

function renderDiscoveredArticles(articles) {
    if (!articles.length) {
        $("articlesList").innerHTML = `
            <div class="empty-state">
                <h3>No relevant articles found</h3>
                <p>Try a different keyword.</p>
            </div>
        `;
        return;
    }

    $("articlesList").innerHTML = articles.map((article, index) => `
        <article class="article-card">
            <input
                type="checkbox"
                class="article-checkbox"
                data-index="${index}"
            >

            <div class="article-card-content">
                <div class="article-meta">
                    ${escapeHTML(article.source_name || "News source")}
                    ·
                    ${escapeHTML(article.provider || "")}
                </div>

                <h3>${escapeHTML(article.title)}</h3>

                <p>${escapeHTML(article.snippet || "")}</p>

                <a
                    href="${escapeHTML(safeURL(article.url))}"
                    target="_blank"
                    rel="noopener noreferrer"
                >
                    Read original article ↗
                </a>
            </div>
        </article>
    `).join("");

    document.querySelectorAll(".article-checkbox").forEach(checkbox => {
        checkbox.addEventListener("change", updateSelectedArticles);
    });
}

function updateSelectedArticles() {
    selectedArticles = [];

    document.querySelectorAll(".article-checkbox:checked").forEach(box => {
        selectedArticles.push(
            discoveredArticles[Number(box.dataset.index)]
        );
    });

    $("selectedCount").textContent =
        `${selectedArticles.length} articles selected`;

    $("ingestBar").classList.toggle(
        "hidden",
        selectedArticles.length === 0
    );
}


// ==================================================
// INGESTION
// ==================================================

$("ingestBtn").addEventListener("click", ingestSelectedArticles);

async function ingestSelectedArticles() {
    if (!selectedArticles.length) {
        return;
    }

    $("ingestBtn").disabled = true;

    showLoading(
        "Ingesting selected articles",
        "Extracting article content, creating chunks and generating embeddings..."
    );

    try {
        const data = await apiRequest("/news/ingest", {
            method: "POST",
            body: JSON.stringify({
                articles: selectedArticles
            })
        });

        $("ingestResult").classList.remove("hidden");

        $("ingestResult").innerHTML = `
            <h3>✓ ${escapeHTML(data.message || "Ingestion completed")}</h3>

            <p>
                Saved: ${Number(data.saved_count || 0)}
                · Skipped: ${Number(data.skipped_count || 0)}
                · Failed: ${Number(data.failed_count || 0)}
            </p>

            <button class="primary-btn" id="goToResearch">
                Go to AI Research ↗
            </button>
        `;

        $("goToResearch").addEventListener("click", () => {
            showView("research");
        });

        selectedArticles = [];
        $("ingestBar").classList.add("hidden");

        document.querySelectorAll(".article-checkbox").forEach(box => {
            box.checked = false;
        });

        await loadDashboard();

    } catch (error) {
        $("ingestResult").classList.remove("hidden");

        $("ingestResult").innerHTML = `
            <h3>Ingestion failed</h3>
            <p>${escapeHTML(error.message)}</p>
        `;

    } finally {
        hideLoading();
        $("ingestBtn").disabled = false;
    }
}


// ==================================================
// AI RESEARCH
// ==================================================

$("researchBtn").addEventListener("click", researchTopic);

async function researchTopic() {
    const query = $("researchQuery").value.trim();

    if (query.length < 3) {
        $("researchResult").innerHTML =
            `<p class="status-message error">Enter a valid research question.</p>`;
        return;
    }

    $("researchBtn").disabled = true;

    showLoading(
        "Researching your topic",
        "Retrieving relevant article passages and generating an evidence-based answer..."
    );

    try {
        const data = await apiRequest("/research", {
            method: "POST",
            body: JSON.stringify({ query })
        });

        $("researchResult").innerHTML = `
            <div class="result-card">
                <h3>Research findings</h3>

                <div class="answer-content">
                    ${escapeHTML(data.answer)}
                </div>

                ${renderSources(data.sources)}
            </div>
        `;

    } catch (error) {
        $("researchResult").innerHTML = `
            <div class="result-card">
                <p class="status-message error">${escapeHTML(error.message)}</p>
            </div>
        `;

    } finally {
        hideLoading();
        $("researchBtn").disabled = false;
    }
}


// ==================================================
// CONTENT STUDIO TABS
// ==================================================

function showStudioTab(tab) {
    document.querySelectorAll(".studio-tab").forEach(button => {
        button.classList.toggle(
            "active",
            button.dataset.tab === tab
        );
    });

    $("ideasTab").classList.toggle("active", tab === "ideas");
    $("draftsTab").classList.toggle("active", tab === "drafts");
}

document.querySelectorAll(".studio-tab").forEach(button => {
    button.addEventListener("click", () => {
        showStudioTab(button.dataset.tab);
    });
});


// ==================================================
// CONTENT IDEAS
// ==================================================

$("ideasBtn").addEventListener("click", generateIdeas);

async function generateIdeas() {
    const topic = $("ideasTopic").value.trim();

    if (topic.length < 3) {
        $("ideasResult").innerHTML =
            `<p class="status-message error">Enter a topic with at least three characters.</p>`;
        return;
    }

    $("ideasBtn").disabled = true;

    showLoading(
        "Finding content opportunities",
        "Analyzing retrieved articles and developing distinct editorial angles..."
    );

    try {
        const data = await apiRequest("/content/ideas", {
            method: "POST",
            body: JSON.stringify({ topic })
        });

        latestIdeas = data.ideas || [];

        renderIdeas(data);

    } catch (error) {
        $("ideasResult").innerHTML = `
            <div class="result-card">
                <p class="status-message error">${escapeHTML(error.message)}</p>
            </div>
        `;

    } finally {
        hideLoading();
        $("ideasBtn").disabled = false;
    }
}

function renderIdeas(data) {
    if (!data.ideas || !data.ideas.length) {
        $("ideasResult").innerHTML = `
            <div class="result-card">
                <h3>No evidence-backed ideas found</h3>
                <p>Try another topic or ingest more relevant articles.</p>
            </div>
        `;
        return;
    }

    $("ideasResult").innerHTML = `
        <div class="section-heading">
            <div>
                <span class="eyebrow">EDITORIAL OPPORTUNITIES</span>
                <h3>Generated story ideas</h3>
            </div>
        </div>

        ${data.ideas.map((idea, index) => `
            <article class="idea-card">
                <span class="idea-format">${escapeHTML(idea.format)}</span>

                <h3>${index + 1}. ${escapeHTML(idea.title)}</h3>

                <p><strong>Angle:</strong> ${escapeHTML(idea.angle)}</p>
                <p><strong>Audience:</strong> ${escapeHTML(idea.audience)}</p>
                <p><strong>Why it matters:</strong> ${escapeHTML(idea.reason)}</p>

                <div class="idea-sources">
                    Supporting references:
                    ${idea.source_ids.map(id => `[Source ${escapeHTML(id)}]`).join(", ")}
                </div>

                <button
                    class="primary-btn use-idea-btn"
                    data-index="${index}"
                >
                    Use this idea ↗
                </button>
            </article>
        `).join("")}

        ${renderSources(data.sources)}
    `;

    document.querySelectorAll(".use-idea-btn").forEach(button => {
        button.addEventListener("click", () => {
            useIdea(Number(button.dataset.index));
        });
    });
}

function useIdea(index) {
    const idea = latestIdeas[index];

    if (!idea) {
        return;
    }

    $("contentTopic").value = idea.title;

    $("contentAngle").value = [
        idea.angle,
        `Target audience: ${idea.audience}`,
        `Editorial rationale: ${idea.reason}`
    ].join("\n\n");

    $("contentFormat").value = idea.format;

    showStudioTab("drafts");
}


// ==================================================
// CONTENT GENERATION
// ==================================================

$("generateContentBtn").addEventListener("click", generateContent);

async function generateContent() {
    const topic = $("contentTopic").value.trim();

    if (topic.length < 3) {
        $("contentResult").innerHTML =
            `<p class="status-message error">Enter a valid content topic.</p>`;
        return;
    }

    const angle = $("contentAngle").value.trim();
    const additionalInstructions = $("contentInstructions").value.trim();

    const instructions = [
        angle ? `Content angle:\n${angle}` : "",
        additionalInstructions
    ].filter(Boolean).join("\n\n");

    $("generateContentBtn").disabled = true;

    showLoading(
        "Creating your content",
        "Generating a draft using relevant news research..."
    );

    try {
        const data = await apiRequest("/content/generate", {
            method: "POST",
            body: JSON.stringify({
                topic,
                format: $("contentFormat").value,
                tone: $("contentTone").value,
                instructions: instructions || null
            })
        });

        $("contentResult").innerHTML = `
            <div class="result-card">
                <div class="section-heading">
                    <h3>Your generated draft</h3>

                    <button id="copyDraftBtn" class="text-btn">
                        Copy draft
                    </button>
                </div>

                <div id="draftText" class="answer-content">${escapeHTML(data.draft)}</div>

                ${renderSources(data.sources)}
            </div>
        `;

        $("copyDraftBtn").addEventListener("click", async () => {
            try {
                await navigator.clipboard.writeText(data.draft);
                $("copyDraftBtn").textContent = "Copied ✓";
            } catch {
                $("copyDraftBtn").textContent = "Copy unavailable";
            }
        });

    } catch (error) {
        $("contentResult").innerHTML = `
            <div class="result-card">
                <p class="status-message error">${escapeHTML(error.message)}</p>
            </div>
        `;

    } finally {
        hideLoading();
        $("generateContentBtn").disabled = false;
    }
}


// ==================================================
// STATUS HELPER
// ==================================================

function showStatus(elementId, message, type) {
    const element = $(elementId);

    element.textContent = message;
    element.className = `status-message ${type}`;
}


// ==================================================
// INITIALIZATION
// ==================================================

loadDashboard();
