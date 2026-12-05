"""Self-contained offline interactive HTML Atlas & New-Developer Tutorial generator."""

from __future__ import annotations

import html
import json

from .models import CodebaseGraph, DataFlowJourney, OnboardingTour


def render_atlas_html(
    graph: CodebaseGraph,
    journeys: list[DataFlowJourney],
    tour: OnboardingTour,
    *,
    default_tab: str = "map",
) -> str:
    """Render a zero-dependency, single-file interactive HTML Atlas."""
    payload = {
        "graph": graph.to_dict(),
        "data_flows": [j.to_dict() for j in journeys],
        "tutorial": tour.to_dict(),
        "default_tab": default_tab,
    }
    # Escape closing script tags inside JSON safely
    json_blob = json.dumps(payload).replace("</", "<\\/")
    title_escaped = html.escape(f"Where the Hell Am I? — {graph.repo_name}")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>{title_escaped}</title>
<style>
  :root {{
    --bg: #0f172a;
    --panel: #111c33;
    --panel-2: #162340;
    --border: #25365a;
    --text: #e2e8f0;
    --muted: #94a3b8;
    --accent: #38bdf8;
    --accent-2: #a78bfa;
    --danger: #f87171;
    --ok: #34d399;
    --warn: #fbbf24;
  }}
  body.light {{
    --bg: #f8fafc;
    --panel: #ffffff;
    --panel-2: #f1f5f9;
    --border: #cbd5e1;
    --text: #0f172a;
    --muted: #475569;
    --accent: #0284c7;
    --accent-2: #7c3aed;
    --danger: #dc2626;
    --ok: #059669;
    --warn: #d97706;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Inter, sans-serif;
    background: var(--bg);
    color: var(--text);
    height: 100vh;
    display: flex;
    flex-direction: column;
    overflow: hidden;
  }}
  header {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 10px 18px;
    background: var(--panel);
    border-bottom: 1px solid var(--border);
    gap: 12px;
    flex-wrap: wrap;
  }}
  .brand {{ display: flex; align-items: center; gap: 10px; }}
  .brand h1 {{ margin: 0; font-size: 16px; font-weight: 700; letter-spacing: -0.01em; }}
  .badge {{
    font-size: 11px;
    padding: 3px 8px;
    border-radius: 999px;
    background: var(--panel-2);
    border: 1px solid var(--border);
    color: var(--accent);
    font-weight: 600;
  }}
  .tabs {{ display: flex; gap: 6px; }}
  .tab-btn {{
    background: transparent;
    color: var(--muted);
    border: 1px solid var(--border);
    padding: 6px 12px;
    border-radius: 8px;
    cursor: pointer;
    font-size: 13px;
    font-weight: 600;
  }}
  .tab-btn.active {{
    background: var(--accent);
    color: #0b1220;
    border-color: var(--accent);
  }}
  .controls {{ display: flex; gap: 8px; align-items: center; }}
  .btn {{
    background: var(--panel-2);
    color: var(--text);
    border: 1px solid var(--border);
    padding: 6px 10px;
    border-radius: 7px;
    cursor: pointer;
    font-size: 12px;
    font-weight: 600;
  }}
  .btn:hover {{ border-color: var(--accent); }}
  .btn.primary {{ background: var(--accent); color: #0b1220; border-color: var(--accent); }}
  .btn.danger {{ background: rgba(248,113,113,0.16); color: var(--danger); border-color: var(--danger); }}
  main {{ flex: 1; display: flex; overflow: hidden; position: relative; }}
  .view {{ display: none; width: 100%; height: 100%; }}
  .view.active {{ display: flex; }}

  /* MAP VIEW */
  .map-layout {{ display: flex; width: 100%; height: 100%; }}
  .map-stage {{ flex: 1; display: flex; flex-direction: column; position: relative; overflow: hidden; }}
  .toolbar {{
    display: flex;
    gap: 8px;
    align-items: center;
    padding: 8px 14px;
    background: var(--panel);
    border-bottom: 1px solid var(--border);
    flex-wrap: wrap;
  }}
  .search-input {{
    background: var(--panel-2);
    color: var(--text);
    border: 1px solid var(--border);
    border-radius: 7px;
    padding: 6px 10px;
    font-size: 12px;
    min-width: 210px;
  }}
  .chip {{
    font-size: 11px;
    padding: 4px 8px;
    border-radius: 999px;
    border: 1px solid var(--border);
    background: var(--panel-2);
    color: var(--text);
    cursor: pointer;
    user-select: none;
  }}
  .chip.off {{ opacity: 0.38; }}
  #canvas-wrap {{ flex: 1; position: relative; overflow: hidden; cursor: grab; }}
  #canvas-wrap:active {{ cursor: grabbing; }}
  svg#atlas-svg {{ width: 100%; height: 100%; display: block; }}
  .inspector {{
    width: 350px;
    max-width: 42vw;
    background: var(--panel);
    border-left: 1px solid var(--border);
    padding: 16px;
    overflow-y: auto;
    display: flex;
    flex-direction: column;
    gap: 12px;
  }}
  .inspector h2 {{ margin: 0; font-size: 15px; word-break: break-all; }}
  .meta-row {{ display: flex; gap: 6px; flex-wrap: wrap; }}
  .card {{
    background: var(--panel-2);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 10px 12px;
  }}
  .card h3 {{ margin: 0 0 6px 0; font-size: 12px; text-transform: uppercase; letter-spacing: 0.05em; color: var(--muted); }}
  .list-link {{
    display: block;
    font-size: 12px;
    color: var(--accent);
    cursor: pointer;
    padding: 3px 0;
    word-break: break-all;
  }}
  .list-link:hover {{ text-decoration: underline; }}
  pre.excerpt {{
    margin: 0;
    font-size: 11px;
    line-height: 1.45;
    overflow-x: auto;
    background: var(--bg);
    padding: 8px;
    border-radius: 6px;
    border: 1px solid var(--border);
  }}

  /* FLOWS & TUTORIAL VIEWS */
  .scroll-page {{
    width: 100%;
    height: 100%;
    overflow-y: auto;
    padding: 22px 28px;
    max-width: 1120px;
    margin: 0 auto;
  }}
  .journey-card {{
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 16px;
    margin-bottom: 16px;
  }}
  .hop-row {{
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
    align-items: center;
    margin-top: 12px;
  }}
  .hop-box {{
    background: var(--panel-2);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 10px 12px;
    min-width: 190px;
    cursor: pointer;
  }}
  .hop-box:hover {{ border-color: var(--accent); }}
  .hop-arrow {{ color: var(--accent); font-weight: 700; font-size: 18px; }}
  .progress-bar-wrap {{
    height: 10px;
    background: var(--panel-2);
    border-radius: 999px;
    overflow: hidden;
    border: 1px solid var(--border);
    margin: 10px 0 20px;
  }}
  .progress-fill {{ height: 100%; background: var(--ok); width: 0%; transition: width 0.25s; }}
  .chapter-card {{
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 18px;
    margin-bottom: 16px;
  }}
  .task-item {{ display: flex; align-items: flex-start; gap: 8px; margin: 6px 0; font-size: 13px; }}
  .quiz-opt {{
    display: block;
    width: 100%;
    text-align: left;
    margin: 6px 0;
    padding: 8px 12px;
    border-radius: 8px;
    border: 1px solid var(--border);
    background: var(--panel-2);
    color: var(--text);
    cursor: pointer;
    font-size: 13px;
  }}
  .quiz-opt.correct {{ border-color: var(--ok); background: rgba(52,211,153,0.16); }}
  .quiz-opt.wrong {{ border-color: var(--danger); background: rgba(248,113,113,0.16); }}
  .muted {{ color: var(--muted); font-size: 13px; }}
</style>
</head>
<body>
<header>
  <div class="brand">
    <h1>Where the Hell Am I?</h1>
    <span class="badge" id="repo-badge"></span>
    <span class="badge" id="health-badge"></span>
  </div>
  <div class="tabs">
    <button class="tab-btn active" data-tab="map">Interactive Map</button>
    <button class="tab-btn" data-tab="flows">Data Flows</button>
    <button class="tab-btn" data-tab="tutorial">New-Dev Tutorial</button>
  </div>
  <div class="controls">
    <button class="btn" id="theme-toggle">Toggle Theme</button>
  </div>
</header>

<main>
  <section id="view-map" class="view active">
    <div class="map-layout">
      <div class="map-stage">
        <div class="toolbar">
          <input class="search-input" id="search-box" placeholder="Search files or functions..." />
          <div id="layer-chips" style="display:flex;gap:5px;flex-wrap:wrap;"></div>
          <button class="btn" id="reset-view">Reset View</button>
          <button class="btn" id="clear-highlight">Clear Highlight</button>
        </div>
        <div id="canvas-wrap">
          <svg id="atlas-svg">
            <defs>
              <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
                <path d="M 0 1 L 10 5 L 0 9 z" fill="#64748b"></path>
              </marker>
              <marker id="arrow-hi" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
                <path d="M 0 1 L 10 5 L 0 9 z" fill="#f87171"></path>
              </marker>
            </defs>
            <g id="viewport"></g>
          </svg>
        </div>
      </div>
      <aside class="inspector" id="inspector">
        <h2>Click any node on the map</h2>
        <p class="muted">Inspect its architectural layer, callers, dependencies, exported functions, and blast radius without opening 500 files.</p>
        <div class="card">
          <h3>Start Reading Here</h3>
          <div id="reading-list"></div>
        </div>
      </aside>
    </div>
  </section>

  <section id="view-flows" class="view">
    <div class="scroll-page" id="flows-container"></div>
  </section>

  <section id="view-tutorial" class="view">
    <div class="scroll-page" id="tutorial-container"></div>
  </section>
</main>

<script id="whereami-data" type="application/json">{json_blob}</script>
<script>
(function() {{
  const DATA = JSON.parse(document.getElementById("whereami-data").textContent);
  const G = DATA.graph;
  const FLOWS = DATA.data_flows || [];
  const TOUR = DATA.tutorial || {{ chapters: [], quizzes: [] }};

  const LAYER_COLORS = {{
    entrypoint: "#fbbf24",
    ui: "#38bdf8",
    api: "#818cf8",
    service: "#34d399",
    data: "#f87171",
    utility: "#94a3b8",
    config: "#c084fc",
    test: "#fb923c"
  }};
  const LAYER_ORDER = ["entrypoint", "ui", "api", "service", "data", "utility", "config", "test"];

  document.getElementById("repo-badge").textContent = `${{G.repo_name}} · ${{G.total_files}} files · ${{G.total_loc}} LOC`;
  document.getElementById("health-badge").textContent = `${{G.health_score}}/100 · ${{G.health_verdict}}`;

  // Theme toggle
  document.getElementById("theme-toggle").addEventListener("click", () => {{
    document.body.classList.toggle("light");
  }});

  // Tabs
  function switchTab(name) {{
    document.querySelectorAll(".tab-btn").forEach(b => b.classList.toggle("active", b.dataset.tab === name));
    document.querySelectorAll(".view").forEach(v => v.classList.toggle("active", v.id === "view-" + name));
  }}
  document.querySelectorAll(".tab-btn").forEach(b => b.addEventListener("click", () => switchTab(b.dataset.tab)));
  if (DATA.default_tab && DATA.default_tab !== "map") switchTab(DATA.default_tab);

  // Reading order list
  const readingList = document.getElementById("reading-list");
  (G.reading_order || []).forEach((p, i) => {{
    const el = document.createElement("span");
    el.className = "list-link";
    el.textContent = `${{i + 1}}. ${{p}}`;
    el.onclick = () => selectNode(p);
    readingList.appendChild(el);
  }});

  // Layer chips
  const activeLayers = new Set(LAYER_ORDER);
  const chipsWrap = document.getElementById("layer-chips");
  LAYER_ORDER.forEach(layer => {{
    if (!G.layer_counts || !G.layer_counts[layer]) return;
    const chip = document.createElement("span");
    chip.className = "chip";
    chip.style.borderColor = LAYER_COLORS[layer];
    chip.textContent = `${{layer}} (${{G.layer_counts[layer]}})`;
    chip.onclick = () => {{
      if (activeLayers.has(layer)) {{ activeLayers.delete(layer); chip.classList.add("off"); }}
      else {{ activeLayers.add(layer); chip.classList.remove("off"); }}
      renderGraph();
    }};
    chipsWrap.appendChild(chip);
  }});

  // Layout nodes in clean architectural swimlanes
  const positions = {{}};
  const byLayer = {{}};
  Object.values(G.files).forEach(f => {{
    if (!byLayer[f.layer]) byLayer[f.layer] = [];
    byLayer[f.layer].push(f);
  }});
  let colIdx = 0;
  LAYER_ORDER.forEach(layer => {{
    const list = byLayer[layer];
    if (!list || !list.length) return;
    list.sort((a, b) => b.fan_in - a.fan_in || a.path.localeCompare(b.path));
    list.forEach((f, rowIdx) => {{
      positions[f.path] = {{ x: 90 + colIdx * 240, y: 90 + rowIdx * 84 }};
    }});
    colIdx++;
  }});

  // Pan & zoom state
  const svg = document.getElementById("atlas-svg");
  const viewport = document.getElementById("viewport");
  let panX = 20, panY = 20, scale = 0.92;
  let dragging = false, startX = 0, startY = 0;
  let selectedPath = null;
  let blastSet = new Set();
  let searchQuery = "";

  function applyTransform() {{
    viewport.setAttribute("transform", `translate(${{panX}},${{panY}}) scale(${{scale}})`);
  }}
  document.getElementById("canvas-wrap").addEventListener("mousedown", e => {{
    if (e.target.closest(".node-group")) return;
    dragging = true; startX = e.clientX - panX; startY = e.clientY - panY;
  }});
  window.addEventListener("mousemove", e => {{
    if (!dragging) return;
    panX = e.clientX - startX; panY = e.clientY - startY;
    applyTransform();
  }});
  window.addEventListener("mouseup", () => dragging = false);
  document.getElementById("canvas-wrap").addEventListener("wheel", e => {{
    e.preventDefault();
    const factor = e.deltaY < 0 ? 1.1 : 0.9;
    scale = Math.max(0.25, Math.min(2.5, scale * factor));
    applyTransform();
  }}, {{ passive: false }});
  document.getElementById("reset-view").onclick = () => {{ panX = 20; panY = 20; scale = 0.92; applyTransform(); }};
  document.getElementById("clear-highlight").onclick = () => {{ blastSet.clear(); selectedPath = null; renderGraph(); }};
  document.getElementById("search-box").addEventListener("input", e => {{
    searchQuery = e.target.value.trim().toLowerCase();
    renderGraph();
  }});

  function computeBlastRadius(startPath) {{
    const visited = new Set([startPath]);
    const queue = [startPath];
    while (queue.length) {{
      const cur = queue.shift();
      const node = G.files[cur];
      if (!node) continue;
      (node.imported_by || []).forEach(imp => {{
        if (!visited.has(imp)) {{ visited.add(imp); queue.push(imp); }}
      }});
    }}
    return visited;
  }}

  function renderGraph() {{
    viewport.innerHTML = "";
    const NS = "http://www.w3.org/2000/svg";

    // Draw column headers
    let cIdx = 0;
    LAYER_ORDER.forEach(layer => {{
      if (!byLayer[layer] || !byLayer[layer].length || !activeLayers.has(layer)) return;
      const lbl = document.createElementNS(NS, "text");
      lbl.setAttribute("x", 90 + cIdx * 240);
      lbl.setAttribute("y", 42);
      lbl.setAttribute("fill", LAYER_COLORS[layer]);
      lbl.setAttribute("font-size", "13");
      lbl.setAttribute("font-weight", "700");
      lbl.textContent = layer.toUpperCase();
      viewport.appendChild(lbl);
      cIdx++;
    }});

    // Edges
    (G.import_edges || []).forEach(e => {{
      const s = G.files[e.source], t = G.files[e.target];
      if (!s || !t || !activeLayers.has(s.layer) || !activeLayers.has(t.layer)) return;
      const p1 = positions[e.source], p2 = positions[e.target];
      if (!p1 || !p2) return;
      const isBlast = blastSet.size > 0 && blastSet.has(e.source) && blastSet.has(e.target);
      const isDirect = selectedPath && (e.source === selectedPath || e.target === selectedPath);
      const path = document.createElementNS(NS, "path");
      const mx = (p1.x + 170 + p2.x) / 2;
      path.setAttribute("d", `M ${{p1.x + 170}} ${{p1.y + 24}} C ${{mx}} ${{p1.y + 24}}, ${{mx}} ${{p2.y + 24}}, ${{p2.x}} ${{p2.y + 24}}`);
      path.setAttribute("fill", "none");
      path.setAttribute("stroke", isBlast ? "#f87171" : (isDirect ? "#38bdf8" : "#475569"));
      path.setAttribute("stroke-width", isBlast || isDirect ? "2.4" : "1.2");
      path.setAttribute("stroke-opacity", (blastSet.size || selectedPath) && !(isBlast || isDirect) ? "0.18" : "0.75");
      path.setAttribute("marker-end", isBlast ? "url(#arrow-hi)" : "url(#arrow)");
      viewport.appendChild(path);
    }});

    // Nodes
    Object.values(G.files).forEach(f => {{
      if (!activeLayers.has(f.layer)) return;
      const pos = positions[f.path];
      if (!pos) return;
      const matchesSearch = !searchQuery || f.path.toLowerCase().includes(searchQuery) ||
        (f.symbols || []).some(s => s.name.toLowerCase().includes(searchQuery));
      const inBlast = blastSet.has(f.path);
      const isSel = selectedPath === f.path;
      const g = document.createElementNS(NS, "g");
      g.setAttribute("class", "node-group");
      g.setAttribute("transform", `translate(${{pos.x}},${{pos.y}})`);
      g.style.cursor = "pointer";
      g.style.opacity = !matchesSearch ? "0.2" : ((blastSet.size && !inBlast) ? "0.28" : "1");

      const rect = document.createElementNS(NS, "rect");
      rect.setAttribute("width", "170");
      rect.setAttribute("height", "48");
      rect.setAttribute("rx", "10");
      rect.setAttribute("fill", isSel ? "#1e3a5f" : "#162340");
      rect.setAttribute("stroke", inBlast ? "#f87171" : (isSel ? "#38bdf8" : LAYER_COLORS[f.layer]));
      rect.setAttribute("stroke-width", isSel || inBlast ? "2.8" : String(Math.min(3, 1.3 + f.fan_in * 0.25)));
      g.appendChild(rect);

      const shortName = f.path.split("/").slice(-1)[0];
      const t1 = document.createElementNS(NS, "text");
      t1.setAttribute("x", "10");
      t1.setAttribute("y", "20");
      t1.setAttribute("fill", "#f8fafc");
      t1.setAttribute("font-size", "12");
      t1.setAttribute("font-weight", "700");
      t1.textContent = shortName.length > 20 ? shortName.slice(0, 18) + "…" : shortName;
      g.appendChild(t1);

      const t2 = document.createElementNS(NS, "text");
      t2.setAttribute("x", "10");
      t2.setAttribute("y", "37");
      t2.setAttribute("fill", "#94a3b8");
      t2.setAttribute("font-size", "10");
      t2.textContent = `in:${{f.fan_in}} out:${{f.fan_out}} · ${{f.loc}} LOC`;
      g.appendChild(t2);

      g.addEventListener("click", () => selectNode(f.path));
      viewport.appendChild(g);
    }});
    applyTransform();
  }}

  function selectNode(path) {{
    const f = G.files[path];
    if (!f) return;
    selectedPath = path;
    blastSet.clear();
    renderGraph();
    const insp = document.getElementById("inspector");
    const symList = (f.symbols || []).slice(0, 15).map(s => `<div class="muted">• <code>${{s.name}}</code> (L${{s.line}})</div>`).join("") || '<div class="muted">No functions/classes extracted.</div>';
    const callers = (f.imported_by || []).map(c => `<span class="list-link" data-jump="${{c}}">← ${{c}}</span>`).join("") || '<div class="muted">None (entrypoint or leaf)</div>';
    const callees = (f.imports_resolved || []).map(c => `<span class="list-link" data-jump="${{c}}">→ ${{c}}</span>`).join("") || '<div class="muted">None (zero internal imports)</div>';
    insp.innerHTML = `
      <h2>${{f.path}}</h2>
      <div class="meta-row">
        <span class="badge">${{f.layer}}</span>
        <span class="badge">${{f.language}}</span>
        <span class="badge">${{f.loc}} LOC</span>
        <span class="badge">in:${{f.fan_in}} / out:${{f.fan_out}}</span>
      </div>
      <p class="muted" style="margin:0;">${{f.summary}}</p>
      <div style="display:flex;gap:8px;">
        <button class="btn danger" id="btn-blast">Highlight Blast Radius</button>
      </div>
      <div class="card"><h3>Imported By (Callers)</h3>${{callers}}</div>
      <div class="card"><h3>Imports (Dependencies)</h3>${{callees}}</div>
      <div class="card"><h3>Defined Symbols</h3>${{symList}}</div>
      <div class="card"><h3>Code Preview</h3><pre class="excerpt"></pre></div>
    `;
    insp.querySelector("pre.excerpt").textContent = f.excerpt || "";
    insp.querySelectorAll("[data-jump]").forEach(el => el.onclick = () => selectNode(el.dataset.jump));
    document.getElementById("btn-blast").onclick = () => {{
      blastSet = computeBlastRadius(path);
      renderGraph();
    }};
  }}

  // Render Data Flows tab
  const flowsEl = document.getElementById("flows-container");
  if (!FLOWS.length) {{
    flowsEl.innerHTML = `<div class="journey-card"><h2>No automatic data journeys detected</h2><p class="muted">Run <code>whereami trace . &lt;symbol&gt;</code> to trace from any function.</p></div>`;
  }} else {{
    flowsEl.innerHTML = `<h2>End-to-End Data Flows (${{FLOWS.length}})</h2><p class="muted">Click any hop card to jump straight to that file on the interactive map.</p>`;
    FLOWS.forEach(j => {{
      const card = document.createElement("div");
      card.className = "journey-card";
      let hopsHtml = "";
      (j.hops || []).forEach((h, i) => {{
        if (i > 0) hopsHtml += `<span class="hop-arrow">→</span>`;
        hopsHtml += `<div class="hop-box" data-jump="${{h.file_path}}">
          <div class="badge" style="display:inline-block;margin-bottom:4px;">${{h.step}}. ${{h.role.toUpperCase()}}</div>
          <div style="font-weight:700;font-size:13px;">${{h.symbol}}()</div>
          <div class="muted" style="font-size:11px;">${{h.file_path}}:${{h.line}}</div>
          <div class="muted" style="font-size:11px;margin-top:4px;">${{h.detail}}</div>
        </div>`;
      }});
      card.innerHTML = `
        <h3 style="margin:0 0 6px 0;">${{j.title}}</h3>
        <div class="muted">Trigger: <code>${{j.trigger}}</code> · Sink: <strong>${{j.sink_summary}}</strong></div>
        <div class="hop-row">${{hopsHtml}}</div>
      `;
      card.querySelectorAll("[data-jump]").forEach(el => el.onclick = () => {{
        switchTab("map");
        selectNode(el.dataset.jump);
      }});
      flowsEl.appendChild(card);
    }});
  }}

  // Render Interactive Tutorial tab
  const tutEl = document.getElementById("tutorial-container");
  const STORAGE_KEY = "whereami_progress_" + G.repo_name;
  const savedProgress = JSON.parse(localStorage.getItem(STORAGE_KEY) || "{{}}");

  function updateProgressBar() {{
    const boxes = tutEl.querySelectorAll("input[type=checkbox]");
    const checked = Array.from(boxes).filter(b => b.checked).length;
    const pct = boxes.length ? Math.round((checked / boxes.length) * 100) : 0;
    const bar = document.getElementById("tour-progress-fill");
    const lbl = document.getElementById("tour-progress-lbl");
    if (bar) bar.style.width = pct + "%";
    if (lbl) lbl.textContent = `${{checked}} / ${{boxes.length}} onboarding tasks completed (${{pct}}%)`;
  }}

  tutEl.innerHTML = `
    <h2>New-Developer Onboarding Quest: ${{TOUR.repo_name}}</h2>
    <p class="muted">${{TOUR.tagline}} (Estimated: ${{TOUR.estimated_minutes}} min)</p>
    <div id="tour-progress-lbl" class="muted"></div>
    <div class="progress-bar-wrap"><div class="progress-fill" id="tour-progress-fill"></div></div>
  `;

  (TOUR.chapters || []).forEach(ch => {{
    const card = document.createElement("div");
    card.className = "chapter-card";
    const filesHtml = (ch.key_files || []).map(kf => `
      <div class="card" style="margin:8px 0;">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;">
          <strong>${{kf.path}}</strong>
          <div>
            <span class="badge">${{kf.layer}}</span>
            <button class="btn" data-jump="${{kf.path}}">Show on Map</button>
          </div>
        </div>
        <div class="muted" style="margin-top:4px;">${{kf.reason}}</div>
      </div>
    `).join("");

    const tasksHtml = (ch.tasks || []).map((t, idx) => {{
      const tid = `${{ch.chapter_id}}_${{idx}}`;
      const isChecked = savedProgress[tid] ? "checked" : "";
      return `<label class="task-item"><input type="checkbox" data-tid="${{tid}}" ${{isChecked}} /> <span>${{t}}</span></label>`;
    }}).join("");

    card.innerHTML = `
      <h3 style="margin:0;">Chapter ${{ch.number}}: ${{ch.title}}</h3>
      <div class="muted" style="margin:4px 0 10px;">${{ch.subtitle}}</div>
      <p style="font-size:14px;line-height:1.55;">${{ch.narrative}}</p>
      ${{filesHtml}}
      <div style="margin-top:12px;">${{tasksHtml}}</div>
    `;
    card.querySelectorAll("[data-jump]").forEach(el => el.onclick = () => {{
      switchTab("map");
      selectNode(el.dataset.jump);
    }});
    card.querySelectorAll("input[type=checkbox]").forEach(cb => cb.onchange = () => {{
      savedProgress[cb.dataset.tid] = cb.checked;
      localStorage.setItem(STORAGE_KEY, JSON.stringify(savedProgress));
      updateProgressBar();
    }});
    tutEl.appendChild(card);
  }});

  if ((TOUR.quizzes || []).length) {{
    const qWrap = document.createElement("div");
    qWrap.className = "chapter-card";
    qWrap.innerHTML = `<h3>Comprehension Check</h3><p class="muted">Test your mental model of ${{G.repo_name}}.</p>`;
    TOUR.quizzes.forEach((q, qi) => {{
      const qb = document.createElement("div");
      qb.style.marginTop = "14px";
      qb.innerHTML = `<div style="font-weight:600;margin-bottom:6px;">${{qi + 1}}. ${{q.prompt}}</div>`;
      const fb = document.createElement("div");
      fb.className = "muted";
      fb.style.marginTop = "6px";
      q.options.forEach((opt, oi) => {{
        const btn = document.createElement("button");
        btn.className = "quiz-opt";
        btn.textContent = opt;
        btn.onclick = () => {{
          qb.querySelectorAll(".quiz-opt").forEach(b => b.classList.remove("correct", "wrong"));
          if (oi === q.correct_index) {{
            btn.classList.add("correct");
            fb.textContent = "Correct! " + q.explanation;
          }} else {{
            btn.classList.add("wrong");
            fb.textContent = "Not quite — " + q.explanation;
          }}
        }};
        qb.appendChild(btn);
      }});
      qb.appendChild(fb);
      qWrap.appendChild(qb);
    }});
    tutEl.appendChild(qWrap);
  }}

  updateProgressBar();
  renderGraph();
}})();
</script>
</body>
</html>
"""
