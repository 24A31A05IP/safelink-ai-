const $ = (id) => document.getElementById(id);
const esc = (value) => String(value).replace(/[&<>"']/g, (char) => `&#${char.charCodeAt(0)};`);
let historyData = [];
let previewUrl;

async function api(url, options) {
  const response = await fetch(url, options);
  let data;
  try {
    data = await response.json();
  } catch {
    throw new Error("The server returned an unexpected response.");
  }
  if (!response.ok) throw new Error(data.error || "Request failed.");
  return data;
}

function setStatus(message, type = "") {
  const status = $("scan-status");
  status.textContent = message;
  status.className = `status ${type}`.trim();
}

function setLoading(loading) {
  const button = $("scan-button");
  button.disabled = loading;
  button.classList.toggle("loading", loading);
  button.querySelector(".button-label").textContent = loading ? "Scanning..." : "Scan Link";
}

function riskClass(level) {
  const value = String(level).toLowerCase();
  if (value === "critical" || value === "high") return "high";
  if (value === "medium" || value === "incomplete") return "medium";
  return "low";
}

function showResult(data) {
  const panel = $("result-panel");
  panel.hidden = false;
  const risk = riskClass(data.level);
  panel.innerHTML = `
    <div class="result-head">
      <div>
        <h2>${esc(data.level === "Incomplete" ? "Incomplete scan, not verified safe" : `${data.level} risk`)}</h2>
        <div class="result-meta">${esc(data.url)}<br>Final URL: ${esc(data.final_url)}</div>
      </div>
      <div class="result-score ${risk}">${esc(data.score)}</div>
    </div>
    <p class="result-explanation"><strong>${esc(data.source)}:</strong> ${esc(data.explanation)}</p>
    <ul class="check-list">
      ${data.checks.map((check) => `<li><strong>${esc(check.name)}:</strong> ${esc(check.status)} (+${esc(check.points)}). ${esc(check.detail)}</li>`).join("")}
    </ul>
    <p class="result-meta">${esc(data.advice)}</p>
    ${data.screenshot ? `<img class="result-screenshot" src="/shot/${encodeURIComponent(data.id)}" alt="Sandbox screenshot">` : ""}
    <details class="sandbox-log">
      <summary>Sandbox log</summary>
      <pre>${esc(JSON.stringify(data.sandbox, null, 2))}</pre>
    </details>
    <div class="result-actions">
      <a class="small-btn" href="/report/${encodeURIComponent(data.id)}.pdf">Download PDF report</a>
      <button class="small-btn" id="copy-result" type="button">Copy results</button>
    </div>`;

  $("copy-result").onclick = async () => {
    try {
      await navigator.clipboard.writeText(`${data.url}\n${data.score}/100 ${data.level}\n${data.explanation}`);
      setStatus("Results copied to your clipboard.", "success");
    } catch {
      setStatus("Clipboard access is unavailable.", "error");
    }
  };

  renderRiskAnalysis(data);
  panel.scrollIntoView({ behavior: "smooth", block: "nearest" });
}

function renderRiskAnalysis(data) {
  const panel = $("risk-analysis-content");
  if (!data) {
    panel.innerHTML = `
      <div class="risk-empty">
        <span class="risk-empty-icon"><svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10Z"/><path d="M12 8v5M12 17h.01"/></svg></span>
        <h3>Run a scan to see risk analysis</h3>
        <p>Your latest URL or QR scan will appear here with a score and detailed threat indicators.</p>
      </div>`;
    return;
  }

  const risk = riskClass(data.level);
  const flagged = data.checks.filter((check) => check.status === "flag").length;
  const unknown = data.checks.filter((check) => check.status === "unknown").length;
  const passed = data.checks.filter((check) => check.status === "pass").length;
  panel.innerHTML = `
    <div class="risk-result-head">
      <div class="result-score ${risk}">${esc(data.score)}</div>
      <div>
        <span class="risk-kicker">Latest scan</span>
        <h3>${esc(data.level)} risk</h3>
        <p>${esc(data.url)}</p>
      </div>
    </div>
    <div class="risk-metrics">
      <div><strong>${flagged}</strong><span>Threat indicators</span></div>
      <div><strong>${passed}</strong><span>Checks passed</span></div>
      <div><strong>${unknown}</strong><span>Unverified checks</span></div>
    </div>
    <p class="risk-explanation">${esc(data.explanation)}</p>
    <div class="risk-check-summary">
      ${data.checks.map((check) => `<span class="${esc(check.status)}">${esc(check.name)} · ${esc(check.status)}</span>`).join("")}
    </div>
    <button class="small-btn" id="risk-view-details" type="button">View full scan details</button>`;
  $("risk-view-details").onclick = () => showResult(data);
}

function renderHistory() {
  const query = $("history-search").value.trim().toLowerCase();
  const filtered = historyData.filter((item) => item.url.toLowerCase().includes(query));
  $("history-list").innerHTML = filtered.length
    ? filtered.map((item) => `
      <li class="history-item">
        <button type="button" data-history-id="${esc(item.id)}">${esc(item.score)} / 100</button>
        <span class="history-url">${esc(item.url)}</span>
        <span class="history-risk">${esc(item.level)} risk</span>
      </li>`).join("")
    : '<li class="empty-history">No matching scans yet.</li>';

  const levels = ["Low", "Medium", "High", "Critical", "Incomplete"];
  $("history-stats").innerHTML = levels.map((level) => {
    const count = historyData.filter((item) => item.level === level).length;
    return `<div class="stat"><strong>${count}</strong><span>${level}</span></div>`;
  }).join("");
  $("history-total").textContent = `${historyData.length} scan${historyData.length === 1 ? "" : "s"} recorded`;
}

async function loadHistory() {
  try {
    historyData = await api("/api/history");
    renderHistory();
    renderRiskAnalysis(historyData[0] || null);
  } catch (error) {
    setStatus(error.message, "error");
  }
}

async function scanUrl(url) {
  const normalized = String(url || "").trim();
  if (!normalized) {
    setStatus("Enter a URL to analyze.", "error");
    $("url-input").focus();
    return;
  }

  setLoading(true);
  setStatus("Analyzing in the isolated sandbox. This can take up to a minute...");
  try {
    const data = await api("/api/scan", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url: normalized })
    });
    showResult(data);
    setStatus("Scan complete.", "success");
    await loadHistory();
  } catch (error) {
    setStatus(error.message, "error");
  } finally {
    setLoading(false);
  }
}

function switchTab(tabName) {
  document.querySelectorAll(".tab").forEach((tab) => {
    const active = tab.dataset.tab === tabName;
    tab.classList.toggle("active", active);
    tab.setAttribute("aria-selected", String(active));
  });
  document.querySelectorAll(".tab-panel").forEach((panel) => {
    panel.classList.toggle("active", panel.id === `${tabName}-panel`);
  });
}

async function decodeQr(file) {
  if (!file) return;
  if (!["image/png", "image/jpeg"].includes(file.type)) {
    setStatus("Choose a PNG, JPG or JPEG image.", "error");
    return;
  }

  if (previewUrl) URL.revokeObjectURL(previewUrl);
  previewUrl = URL.createObjectURL(file);
  $("qr-preview").src = previewUrl;
  $("qr-preview").classList.add("visible");
  setStatus("Reading QR code...");

  const form = new FormData();
  form.append("image", file);
  try {
    const data = await api("/api/qr", { method: "POST", body: form });
    $("url-input").value = data.url;
    setStatus(`QR decoded: ${data.url}`, "success");
    switchTab("url");
    await scanUrl(data.url);
  } catch (error) {
    setStatus(error.message, "error");
  }
}

function setupNavigation() {
  const toggle = $("menu-toggle");
  const links = $("nav-links");
  toggle.onclick = () => {
    const open = links.classList.toggle("open");
    toggle.setAttribute("aria-expanded", String(open));
  };
  links.onclick = (event) => {
    if (event.target.matches(".nav-link")) {
      links.classList.remove("open");
      toggle.setAttribute("aria-expanded", "false");
    }
  };

  const sections = [...document.querySelectorAll("main section[id]")];
  const navItems = [...document.querySelectorAll(".nav-link")];
  const observer = new IntersectionObserver((entries) => {
    const visible = entries.filter((entry) => entry.isIntersecting).sort((a, b) => b.intersectionRatio - a.intersectionRatio)[0];
    if (!visible) return;
    navItems.forEach((link) => link.classList.toggle("active", link.getAttribute("href") === `#${visible.target.id}`));
  }, { rootMargin: "-25% 0px -55%", threshold: [0.1, .35, .6] });
  sections.forEach((section) => observer.observe(section));
}

function setupRevealAnimations() {
  const items = document.querySelectorAll(".reveal");
  if (!("IntersectionObserver" in window)) {
    items.forEach((item) => item.classList.add("visible"));
    return;
  }
  const observer = new IntersectionObserver((entries) => {
    entries.forEach((entry) => {
      if (entry.isIntersecting) {
        entry.target.classList.add("visible");
        observer.unobserve(entry.target);
      }
    });
  }, { threshold: .12 });
  items.forEach((item) => observer.observe(item));
}

document.querySelectorAll(".tab").forEach((tab) => {
  tab.onclick = () => switchTab(tab.dataset.tab);
});

$("scan-form").onsubmit = (event) => {
  event.preventDefault();
  scanUrl($("url-input").value);
};

$("history-search").oninput = renderHistory;
$("history-list").onclick = (event) => {
  const button = event.target.closest("[data-history-id]");
  if (!button) return;
  const item = historyData.find((entry) => entry.id === button.dataset.historyId);
  if (item) showResult(item);
};

$("qr-upload").onchange = (event) => decodeQr(event.target.files[0]);
$("qr-camera").onchange = (event) => decodeQr(event.target.files[0]);
$("camera-button").onclick = () => $("qr-camera").click();

setupNavigation();
setupRevealAnimations();
loadHistory();
