"""FastAPI demo API + simple web UI for Par-PARSEME live demo (M2-first, M3 optional)."""
from __future__ import annotations

import os
from typing import Any

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from demo.engine import DemoEngine

app = FastAPI(title="IdiomClear Demo API", version="0.1.0")
ENGINE = DemoEngine()
ADMIN_TOKEN = os.environ.get("DEMO_ADMIN_TOKEN", "demo-token")


class ParaphraseRequest(BaseModel):
    sentence: str = Field(..., min_length=1, max_length=800)
    language: str = Field(default="FR")
    system: str = Field(default="")
    hint_mode: str = Field(default="auto")
    manual_hint: str | None = None


class AdminModelRequest(BaseModel):
    enabled: bool


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/ready")
def ready() -> dict[str, Any]:
    return {
        "ready": True,
        "model_enabled": ENGINE.model_enabled,
        "default_variant": ENGINE.default_variant,
        "variants": ENGINE.variants,
        "languages": ENGINE.langs,
    }


@app.get("/stats")
def stats() -> dict[str, Any]:
    return ENGINE.stats()


@app.get("/examples")
def examples(language: str = "FR", n: int = 5) -> dict[str, Any]:
    return {"language": language, "examples": ENGINE.examples(language, n=n)}


@app.post("/paraphrase")
def paraphrase(req: ParaphraseRequest) -> dict[str, Any]:
    if ENGINE.langs and req.language not in ENGINE.langs:
        raise HTTPException(status_code=400, detail=f"Unsupported language: {req.language}")
    system = req.system or ENGINE.default_variant
    if ENGINE.variants and system not in ENGINE.variants:
        raise HTTPException(status_code=400, detail=f"Unknown system/variant: {system}")
    if req.hint_mode not in {"auto", "manual", "none"}:
        raise HTTPException(status_code=400, detail="hint_mode must be auto|manual|none")
    return ENGINE.paraphrase(req.sentence, req.language, system, req.hint_mode, req.manual_hint)


@app.post("/admin/model")
def admin_model(req: AdminModelRequest, x_admin_token: str | None = Header(default=None)) -> dict[str, Any]:
    if x_admin_token != ADMIN_TOKEN:
        raise HTTPException(status_code=401, detail="invalid admin token")
    ENGINE.model_enabled = req.enabled
    return {"model_enabled": ENGINE.model_enabled}


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    langs = ENGINE.langs or ["FR"]
    variants = ENGINE.variants or [ENGINE.default_variant]
    default_variant = ENGINE.default_variant
    default_lang = "FR" if "FR" in langs else langs[0]
    ex = ENGINE.examples(default_lang, 1)
    default_sentence = ex[0]["text"] if ex else ""
    lang_opts = "".join([f'<option value="{l}" {"selected" if l==default_lang else ""}>{l}</option>' for l in langs])
    recommended = [v for v in [default_variant, "0_organizer_baseline"] if v in variants]
    def _vlabel(v: str) -> str:
        if v == default_variant:
            return f"{v}  — recommended (best bundled)"
        if v == "0_organizer_baseline":
            return "0_organizer_baseline  — organizer baseline (reference)"
        return v
    rec_opts = "".join([
        f'<option value="{v}" {"selected" if v==default_variant else ""}>{_vlabel(v)}</option>'
        for v in recommended
    ])
    other = [v for v in variants if v not in recommended]
    other_opts = "".join([f'<option value="{v}">{v}</option>' for v in other])
    if other_opts:
        var_opts = (
            f'<optgroup label="Recommended">{rec_opts}</optgroup>'
            f'<optgroup id="advancedGroup" label="Advanced (experiment variants — usually weaker)">{other_opts}</optgroup>'
        )
    else:
        var_opts = rec_opts
    return f"""<!doctype html>
<html lang="en"><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>
<title>IdiomClear Demo</title>
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'%3E%3Crect width='100' height='100' rx='22' fill='%232563eb'/%3E%3Ctext x='50' y='68' font-size='58' text-anchor='middle' fill='white' font-family='sans-serif'%3EI%3C/text%3E%3C/svg%3E">
<style>
:root{{
  --bg:#f4f6fb; --card:#ffffff; --ink:#1a2233; --muted:#5a6577;
  --line:#e3e8f0; --accent:#2563eb; --accent-dark:#1d4ed8;
  --green:#15803d; --green-bg:#e7f6ec; --amber:#b45309; --amber-bg:#fdf3e1;
  --red:#b91c1c; --red-bg:#fdeaea; --blue-bg:#e8f0fe;
  --radius:14px; --radius-sm:9px;
  --shadow:0 1px 2px rgba(16,24,40,.06),0 8px 24px rgba(16,24,40,.06);
}}
*{{box-sizing:border-box}}
body{{margin:0;background:var(--bg);color:var(--ink);font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;line-height:1.55;-webkit-font-smoothing:antialiased}}
h1,h2,h3{{margin:0;line-height:1.2}}
code{{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:.86em;background:#eef2f8;padding:1px 5px;border-radius:5px}}
.wrap{{max-width:1120px;margin:0 auto;padding:0 20px}}
.site-header{{background:linear-gradient(180deg,#ffffff,#eef3fc);border-bottom:1px solid var(--line)}}
.header-inner{{padding-top:26px;padding-bottom:22px}}
.brand h1{{font-size:30px;letter-spacing:-.02em;color:var(--ink)}}
.tagline{{margin:4px 0 0;color:var(--muted);font-size:15px}}
.pipeline{{display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin-top:16px;font-size:13px;color:var(--muted)}}
.pipe-step{{background:var(--card);border:1px solid var(--line);border-radius:999px;padding:4px 12px;white-space:nowrap}}
.pipe-arrow{{color:var(--accent);font-weight:600}}
.component-note{{margin:12px 0 0;font-size:12.5px;color:var(--muted)}}
.layout{{display:grid;grid-template-columns:1fr 1fr;gap:20px;margin-top:22px;align-items:start}}
.col{{display:flex;flex-direction:column;gap:20px}}
.card{{background:var(--card);border:1px solid var(--line);border-radius:var(--radius);padding:20px;box-shadow:var(--shadow)}}
.card-title{{font-size:16px;font-weight:650;color:var(--ink)}}
.card-head{{display:flex;justify-content:space-between;align-items:center;gap:12px;margin-bottom:14px}}
.card-head .card-title{{margin:0}}
.field{{margin-bottom:14px}}
.field label,.field-label{{display:block;font-size:13px;font-weight:600;color:var(--ink);margin-bottom:6px}}
.grid-2{{display:grid;grid-template-columns:1fr 1fr;gap:14px}}
textarea,input[type=text],select{{width:100%;padding:10px 12px;border:1px solid #cfd8e6;border-radius:var(--radius-sm);font:inherit;color:var(--ink);background:#fff;transition:border-color .15s,box-shadow .15s}}
textarea{{resize:vertical;min-height:96px}}
textarea:focus,input[type=text]:focus,select:focus{{outline:none;border-color:var(--accent);box-shadow:0 0 0 3px rgba(37,99,235,.18)}}
.hint{{margin:6px 0 0;font-size:12.5px;color:var(--muted)}}
.button-row{{display:flex;flex-wrap:wrap;gap:10px;margin-top:6px}}
.btn{{cursor:pointer;border:1px solid transparent;border-radius:var(--radius-sm);padding:10px 16px;font:inherit;font-weight:600;font-size:14px;transition:background .15s,border-color .15s,box-shadow .15s,transform .05s;display:inline-flex;align-items:center;justify-content:center}}
.btn:focus-visible{{outline:none;box-shadow:0 0 0 3px rgba(37,99,235,.3)}}
.btn:active{{transform:translateY(1px)}}
.btn:disabled{{opacity:.55;cursor:not-allowed}}
.btn-primary{{background:var(--accent);color:#fff}}
.btn-primary:hover:not(:disabled){{background:var(--accent-dark)}}
.btn-secondary{{background:#eef2f8;color:var(--ink);border-color:#d9e2f0}}
.btn-secondary:hover:not(:disabled){{background:#e3eaf5}}
.btn-ghost{{background:transparent;color:var(--accent);border-color:#d3e0f5}}
.btn-ghost:hover:not(:disabled){{background:var(--blue-bg)}}
.btn-small{{padding:7px 12px;font-size:13px}}
.banner{{display:none;background:var(--amber-bg);border:1px solid #f0cf9a;color:#7a4a06;border-radius:var(--radius-sm);padding:11px 13px;font-size:13.5px;margin-bottom:14px}}
.paraphrase-output{{font-size:20px;line-height:1.5;color:var(--ink);background:#f7f9fd;border:1px solid var(--line);border-radius:var(--radius-sm);padding:16px;min-height:64px;white-space:pre-wrap;word-break:break-word}}
.paraphrase-output.empty{{color:var(--muted);font-size:15px;font-style:italic}}
.result-actions{{display:flex;flex-wrap:wrap;gap:10px;margin-top:12px}}
.translate-note{{margin-top:8px}}
.badge-grid{{display:grid;grid-template-columns:1fr 1fr;gap:10px 16px;margin-top:18px;padding-top:16px;border-top:1px solid var(--line)}}
.badge-item{{display:flex;flex-direction:column;gap:3px;min-width:0}}
.badge-key{{font-size:11.5px;text-transform:uppercase;letter-spacing:.04em;color:var(--muted);font-weight:600}}
.badge-value{{font-size:14px;color:var(--ink);word-break:break-word}}
.badge{{display:inline-block;font-size:13px;font-weight:600;padding:3px 10px;border-radius:999px;border:1px solid transparent;align-self:flex-start}}
.badge-good{{background:var(--green-bg);color:var(--green);border-color:#bfe4cb}}
.badge-warn{{background:var(--amber-bg);color:var(--amber);border-color:#f0cf9a}}
.badge-bad{{background:var(--red-bg);color:var(--red);border-color:#f3c0c0}}
.badge-info{{background:var(--blue-bg);color:var(--accent-dark);border-color:#c3d7fa}}
.badge-neutral{{background:#eef1f6;color:var(--muted);border-color:#dde3ec}}
.helper{{margin:16px 0 0;font-size:13px;color:var(--muted);background:#f7f9fd;border-left:3px solid var(--accent);padding:9px 12px;border-radius:0 var(--radius-sm) var(--radius-sm) 0}}
.model-control{{display:flex;justify-content:space-between;align-items:center;gap:16px;flex-wrap:wrap;margin-bottom:8px}}
.model-label{{margin:0;font-weight:600}}
.switch{{display:inline-flex;align-items:center;gap:9px;border-radius:999px;padding:6px 14px 6px 8px;font-weight:600;font-size:13.5px;border:1px solid;cursor:pointer}}
.switch .switch-knob{{width:34px;height:20px;border-radius:999px;background:#cbd5e1;position:relative;transition:background .18s}}
.switch .switch-knob::after{{content:"";position:absolute;top:2px;left:2px;width:16px;height:16px;border-radius:50%;background:#fff;transition:transform .18s;box-shadow:0 1px 2px rgba(0,0,0,.2)}}
.switch.on{{background:var(--green-bg);color:var(--green);border-color:#bfe4cb}}
.switch.on .switch-knob{{background:var(--green)}}
.switch.on .switch-knob::after{{transform:translateX(14px)}}
.switch.off{{background:var(--amber-bg);color:var(--amber);border-color:#f0cf9a}}
.switch.off .switch-knob{{background:var(--amber)}}
.switch:focus-visible{{outline:none;box-shadow:0 0 0 3px rgba(37,99,235,.3)}}
.steps{{margin:0;padding-left:22px;display:flex;flex-direction:column;gap:8px;color:var(--ink);font-size:14px}}
.steps li::marker{{color:var(--accent);font-weight:700}}
.stats-card,.evidence-card,.walkthrough-card{{margin-top:20px}}
.tiles{{display:grid;grid-template-columns:repeat(6,1fr);gap:12px}}
.tile{{background:#f7f9fd;border:1px solid var(--line);border-radius:var(--radius-sm);padding:12px}}
.tile-key{{display:block;font-size:11.5px;text-transform:uppercase;letter-spacing:.04em;color:var(--muted);font-weight:600;margin-bottom:4px}}
.tile-value{{font-size:20px;font-weight:700;color:var(--ink)}}
.tile-value.good{{color:var(--green)}}
.tile-value.warn{{color:var(--amber)}}
.sub-title{{font-size:13px;font-weight:650;color:var(--muted);text-transform:uppercase;letter-spacing:.04em;margin:16px 0 8px}}
.code-block{{white-space:pre-wrap;word-break:break-word;background:#0f172a;color:#e2e8f0;padding:14px;border-radius:var(--radius-sm);font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:12.5px;line-height:1.5;overflow:auto;max-height:340px;margin:0}}
.foot-note{{max-width:1120px;margin:22px auto 40px;padding:14px 20px;font-size:12.5px;color:var(--muted);border-top:1px solid var(--line)}}
.foot-note p{{margin:0}}
[hidden]{{display:none !important}}
@media (max-width:860px){{.layout{{grid-template-columns:1fr}}.tiles{{grid-template-columns:repeat(3,1fr)}}}}
@media (max-width:560px){{.grid-2{{grid-template-columns:1fr}}.tiles{{grid-template-columns:repeat(2,1fr)}}.header-inner{{padding-top:20px}}.brand h1{{font-size:25px}}.badge-grid{{grid-template-columns:1fr}}.button-row .btn{{flex:1 1 auto}}}}
</style></head><body>
<header class="site-header">
  <div class="wrap header-inner">
    <div class="brand">
      <h1>IdiomClear</h1>
      <p class="tagline">Idiom paraphrase demo (SemEval Task 4)</p>
    </div>
    <nav class="pipeline" aria-label="Pipeline overview">
      <span class="pipe-step">Input sentence</span>
      <span class="pipe-arrow" aria-hidden="true">&rarr;</span>
      <span class="pipe-step">Idiom hint</span>
      <span class="pipe-arrow" aria-hidden="true">&rarr;</span>
      <span class="pipe-step">Paraphrase model</span>
      <span class="pipe-arrow" aria-hidden="true">&rarr;</span>
      <span class="pipe-step">Gate / fallback</span>
      <span class="pipe-arrow" aria-hidden="true">&rarr;</span>
      <span class="pipe-step">Result</span>
    </nav>
    <p class="component-note">Model is one component; demo uses precomputed exact-match dev predictions.</p>
  </div>
</header>

<main class="wrap">
  <div class="layout">
    <section class="col">
      <div class="card">
        <h2 class="card-title">Input</h2>
        <div class="field">
          <label for="sentence">Sentence</label>
          <textarea id="sentence" rows="4" spellcheck="false">{default_sentence}</textarea>
          <p class="hint">Use <b>Load example</b> for an exact dev match &mdash; the demo only serves precomputed dev sentences.</p>
        </div>
        <div class="grid-2">
          <div class="field">
            <label for="language">Language</label>
            <select id="language" onchange="resetResultUI()">{lang_opts}</select>
          </div>
          <div class="field">
            <label for="system">System / variant</label>
            <select id="system">{var_opts}</select>
            <p class="hint" id="variantHelp">Recommended: <strong>{default_variant}</strong> (best bundled M3, ~70.6 dev). "0_organizer_baseline" is the reference baseline (~70.0). Others are experiment variants (some much weaker). M2 best (76.02) is reported but not bundled in this checkout.</p>
            <label class="hint" style="display:flex;gap:8px;align-items:center;margin:-2px 0 10px;"><input type="checkbox" id="showAllVariants" /> Show advanced variants (technical)</label>
          </div>
        </div>
        <div class="grid-2">
          <div class="field">
            <label for="hint_mode">Hint mode</label>
            <select id="hint_mode">
              <option value="auto" selected>auto (predicted hint)</option>
              <option value="manual">manual</option>
              <option value="none">none</option>
            </select>
          </div>
          <div class="field">
            <label for="manual_hint">Manual hint (optional)</label>
            <input id="manual_hint" type="text" placeholder="idiom expression" autocomplete="off">
          </div>
        </div>
        <div class="button-row">
          <button id="btn-paraphrase" class="btn btn-primary" type="button" onclick="runParaphrase()">Paraphrase</button>
          <button class="btn btn-secondary" type="button" onclick="loadExample()">Load example</button>
          <button class="btn btn-ghost" type="button" onclick="clearAll()">Clear</button>
        </div>
      </div>

      <div class="card">
        <h2 class="card-title">Demo control (failure test)</h2>
        <div class="model-control">
          <div>
            <p class="model-label">Paraphrase model</p>
            <p class="hint" id="modelStateHint">Live precomputed output is served.</p>
          </div>
          <button id="modelToggle" class="switch on" type="button" role="switch" aria-checked="true" aria-label="Toggle paraphrase model on or off" onclick="toggleModel()">
            <span class="switch-knob" aria-hidden="true"></span>
            <span class="switch-text" id="modelToggleText">Model ON</span>
          </button>
        </div>
        <p class="hint">Switch the model OFF, then paraphrase again to exercise the fallback path (failure test). State syncs from <code>/ready</code> and calls <code>/admin/model</code>.</p>
      </div>
    </section>

    <section class="col">
      <div class="card result-card">
        <h2 class="card-title">Result</h2>
        <div id="banner" class="banner" role="alert" style="display:none"></div>
        <label class="field-label">Paraphrase</label>
        <div id="output" class="paraphrase-output empty">Run a paraphrase to see the result.</div>
        <div id="result-actions" class="result-actions" style="display:none">
          <button id="btn-copy" class="btn btn-secondary btn-small" type="button" onclick="copyParaphrase()">Copy paraphrase</button>
          <button id="btn-translate" class="btn btn-secondary btn-small" type="button" onclick="translateParaphrase()">Translate to English</button>
        </div>
        <p class="hint translate-note" id="translate-note" style="display:none">Opens Google Translate (external) to verify meaning; text is sent only if you click. Igbo (IG) quality may vary.</p>
        <div class="badge-grid">
          <div class="badge-item">
            <span class="badge-key">Detected idiom / hint</span>
            <span id="badgeIdiom" class="badge-value">&mdash;</span>
          </div>
          <div class="badge-item">
            <span class="badge-key">Source</span>
            <span id="badgeSource" class="badge badge-neutral">&mdash;</span>
          </div>
          <div class="badge-item">
            <span class="badge-key">Gate</span>
            <span id="badgeGate" class="badge badge-neutral">&mdash;</span>
          </div>
          <div class="badge-item">
            <span class="badge-key">Latency</span>
            <span id="badgeLatency" class="badge-value">&mdash;</span>
          </div>
          <div class="badge-item">
            <span class="badge-key">Model version</span>
            <span id="badgeModel" class="badge-value">&mdash;</span>
          </div>
        </div>
        <p class="helper" id="result-help">Run a paraphrase to see the source, gate and latency explained here.</p>
      </div>

      <div class="card walkthrough-card">
        <div class="card-head">
          <h2 class="card-title">How to use / Failure test</h2>
          <button id="walkthroughToggle" class="btn btn-ghost btn-small" type="button" onclick="toggleWalkthrough()">Hide walkthrough</button>
        </div>
        <ol id="walkthrough-body" class="steps">
          <li><b>Load example</b> to get an exact dev sentence.</li>
          <li><b>Paraphrase</b> with the model ON &mdash; expect source <code>live-precomputed</code> or <code>cache</code>.</li>
          <li><b>Toggle model OFF</b> in Demo control.</li>
          <li><b>Paraphrase again</b> &mdash; expect source <code>fallback</code> and a warning banner.</li>
          <li><b>Toggle model ON</b> to restore the live path.</li>
        </ol>
      </div>
    </section>
  </div>

  <section class="card stats-card">
    <div class="card-head">
      <h2 class="card-title">Stats / evidence</h2>
      <button class="btn btn-ghost btn-small" type="button" onclick="loadStats()">Refresh stats</button>
    </div>
    <div class="tiles">
      <div class="tile"><span class="tile-key">Requests</span><span id="statRequests" class="tile-value">0</span></div>
      <div class="tile"><span class="tile-key">Errors</span><span id="statErrors" class="tile-value">0</span></div>
      <div class="tile"><span class="tile-key">Cache hits</span><span id="statCacheHits" class="tile-value">0</span></div>
      <div class="tile"><span class="tile-key">Cache hit rate</span><span id="statHitRate" class="tile-value">0.0%</span></div>
      <div class="tile"><span class="tile-key">p95 latency</span><span id="statP95" class="tile-value">0 ms</span></div>
      <div class="tile"><span class="tile-key">Model</span><span id="statModel" class="tile-value good">ON</span></div>
    </div>
    <p class="hint">Metrics come from <code>/stats</code> and refresh automatically after a paraphrase or model toggle.</p>
  </section>

  <section class="card evidence-card">
    <div class="card-head">
      <h2 class="card-title">Advanced / raw evidence</h2>
      <button id="evidenceToggle" class="btn btn-ghost btn-small" type="button" onclick="toggleEvidence()">Show raw evidence</button>
    </div>
    <div id="evidence-body" class="evidence-body" style="display:none">
      <p class="hint">Endpoint map: <code>GET /health</code>, <code>GET /ready</code>, <code>GET /stats</code>, <code>GET /examples</code>, <code>POST /paraphrase</code>, <code>POST /admin/model</code>.</p>
      <h3 class="sub-title">Last /paraphrase response</h3>
      <pre id="evidenceParaphrase" class="code-block">No paraphrase request yet.</pre>
      <h3 class="sub-title">Last /stats response</h3>
      <pre id="evidenceStats" class="code-block">No stats loaded yet.</pre>
    </div>
  </section>
</main>

<footer class="foot-note">
  <p><b>Model note:</b> default variant is <code>{default_variant}</code> (M3 best dev 70.60). M2 best reported 76.02 dev but M2 prediction files are not bundled in this checkout. Scores are reported, not reproduced here.</p>
</footer>

<script>
let modelEnabled = true;
let lastParaphrase = null;
let lastStats = null;
let busy = false;

function $(id){{ return document.getElementById(id); }}

function setText(id, value){{
  const el = $(id);
  if (el) el.textContent = value;
}}

function showElement(id, show){{
  const el = $(id);
  if (el) el.style.display = show ? '' : 'none';
}}

function sourceLabel(source){{
  const s = String(source || '');
  if (s === 'live-precomputed') return 'Live precomputed model output';
  if (s === 'cache') return 'Cache (repeat request)';
  if (s === 'fallback') return 'Fallback (model OFF)';
  if (s === 'fallback-cache') return 'Fallback from cache (model OFF)';
  if (s === 'unavailable') return 'Unavailable (no precomputed match)';
  return s || 'Unknown';
}}

function sourceTone(source){{
  const s = String(source || '');
  if (s.indexOf('fallback') === 0) return 'warn';
  if (s === 'unavailable') return 'bad';
  if (s === 'live-precomputed') return 'good';
  if (s === 'cache') return 'info';
  return 'neutral';
}}

function gateInfo(g){{
  if (g === true) return {{ text: 'Pass \u2014 idiom removed', tone: 'good' }};
  if (g === false) return {{ text: 'Fail \u2014 idiom still present', tone: 'bad' }};
  return {{ text: 'N/A \u2014 no idiom to check', tone: 'neutral' }};
}}

function formatLatency(v){{
  if (typeof v !== 'number' || isNaN(v)) return '\u2014';
  if (v < 1) return Math.round(v * 1000) + ' ms';
  return v.toFixed(3) + ' s';
}}

function setBadge(id, text, tone){{
  const el = $(id);
  if (!el) return;
  el.textContent = text;
  el.className = 'badge badge-' + tone;
}}

function explainSource(source){{
  if (source === 'live-precomputed') return 'Source: live. The model paraphrased this exact dev sentence from precomputed predictions.';
  if (source === 'cache') return 'Source: cache. This identical request was served from the in-memory cache, so latency is near zero.';
  if (source === 'fallback') return 'Source: fallback. The model is switched OFF, so the helper served a fallback (gold minimal when available).';
  if (source === 'fallback-cache') return 'Source: fallback (cached). The model is OFF and this request matched a cached response.';
  if (source === 'unavailable') return 'Source: unavailable. No precomputed prediction matches this sentence/system exactly.';
  return 'Run a paraphrase to see the source, gate and latency explained here.';
}}

function resetResultUI(){{
  lastParaphrase = null;
  setText('output', 'Run a paraphrase to see the result.');
  const out = $('output');
  if (out) out.className = 'paraphrase-output empty';
  const banner = $('banner');
  if (banner) {{ banner.style.display = 'none'; banner.textContent = ''; }}
  setText('badgeIdiom', '\u2014');
  setBadge('badgeSource', '\u2014', 'neutral');
  setBadge('badgeGate', '\u2014', 'neutral');
  setText('badgeLatency', '\u2014');
  setText('badgeModel', '\u2014');
  setText('result-help', 'Run a paraphrase to see the source, gate and latency explained here.');
  showElement('result-actions', false);
  showElement('translate-note', false);
  updateEvidence();
}}

function renderResult(out){{
  lastParaphrase = out;
  const para = out && out.paraphrase ? String(out.paraphrase) : '';
  const output = $('output');
  if (output) {{
    output.textContent = para || 'No paraphrase returned.';
    output.className = para ? 'paraphrase-output' : 'paraphrase-output empty';
  }}

  setText('badgeIdiom', out && out.detected_idiom ? String(out.detected_idiom) : '\u2014 (none detected)');
  const source = String((out && out.source) || '');
  setBadge('badgeSource', sourceLabel(source), sourceTone(source));
  const g = gateInfo(out && out.gate_passed);
  setBadge('badgeGate', g.text, g.tone);
  setText('badgeLatency', formatLatency(out && out.latency_s));
  setText('badgeModel', out && out.model_version ? String(out.model_version) : '\u2014');

  const banner = $('banner');
  if (banner) {{
    if (source.indexOf('fallback') === 0 || source === 'unavailable') {{
      let msg = 'Live model unavailable \u2014 showing the fallback path.';
      if (source === 'unavailable') msg = 'No precomputed prediction exists for this exact sentence/system. Load a dev example or switch system.';
      else if (out && out.warning) msg = String(out.warning);
      banner.style.display = 'block';
      banner.textContent = msg;
    }} else {{
      banner.style.display = 'none';
      banner.textContent = '';
    }}
  }}

  setText('result-help', explainSource(source) + ' Gate: ' + g.text + '.');

  const hasPara = !!para;
  showElement('result-actions', hasPara);
  showElement('translate-note', hasPara);
  updateEvidence();
}}

const LANG_TO_SL = {{ EL: 'el', ES: 'es', FR: 'fr', IG: 'ig', SR: 'sr' }};

function translateParaphrase(){{
  const para = lastParaphrase && lastParaphrase.paraphrase ? String(lastParaphrase.paraphrase) : '';
  if (!para) return;
  const lang = ($('language') && $('language').value) || 'auto';
  const sl = LANG_TO_SL[lang] || 'auto';
  const url = 'https://translate.google.com/?sl=' + encodeURIComponent(sl) + '&tl=en&text=' + encodeURIComponent(para) + '&op=translate';
  window.open(url, '_blank', 'noopener');
}}

async function copyParaphrase(){{
  const para = lastParaphrase && lastParaphrase.paraphrase ? String(lastParaphrase.paraphrase) : '';
  const btn = $('btn-copy');
  if (!para) return;
  const original = btn ? btn.textContent : 'Copy paraphrase';
  try {{
    if (navigator.clipboard && navigator.clipboard.writeText) {{
      await navigator.clipboard.writeText(para);
    }} else {{
      const ta = document.createElement('textarea');
      ta.value = para;
      document.body.appendChild(ta);
      ta.select();
      document.execCommand('copy');
      document.body.removeChild(ta);
    }}
    if (btn) btn.textContent = 'Copied!';
  }} catch (e) {{
    if (btn) btn.textContent = 'Copy failed';
  }}
  setTimeout(function(){{ if (btn) btn.textContent = original; }}, 1500);
}}

function setLoading(on){{
  const btn = $('btn-paraphrase');
  if (!btn) return;
  btn.disabled = on;
  btn.textContent = on ? 'Working\u2026' : 'Paraphrase';
}}

async function runParaphrase(){{
  if (busy) return;
  const sentence = $('sentence').value.trim();
  if (!sentence) {{
    const banner = $('banner');
    if (banner) {{ banner.style.display = 'block'; banner.textContent = 'Enter a sentence first (or click Load example).'; }}
    return;
  }}
  busy = true;
  setLoading(true);
  try {{
    const payload = {{
      sentence: sentence,
      language: $('language').value,
      system: $('system').value,
      hint_mode: $('hint_mode').value,
      manual_hint: ($('manual_hint').value || null)
    }};
    const res = await fetch('/paraphrase', {{
      method: 'POST',
      headers: {{ 'Content-Type': 'application/json' }},
      body: JSON.stringify(payload)
    }});
    if (!res.ok) {{
      let detail = 'Request failed (' + res.status + ').';
      try {{
        const err = await res.json();
        if (err && err.detail) detail = String(err.detail);
      }} catch (e) {{}}
      throw new Error(detail);
    }}
    const out = await res.json();
    renderResult(out);
    await loadStats();
  }} catch (e) {{
    resetResultUI();
    const banner = $('banner');
    if (banner) {{
      banner.style.display = 'block';
      banner.textContent = 'Could not paraphrase: ' + (e && e.message ? e.message : 'unknown error') + '.';
    }}
  }} finally {{
    busy = false;
    setLoading(false);
  }}
}}

async function loadExample(){{
  const lang = $('language').value;
  try {{
    const res = await fetch('/examples?language=' + encodeURIComponent(lang) + '&n=1');
    if (!res.ok) throw new Error('example request failed (' + res.status + ')');
    const out = await res.json();
    if (out.examples && out.examples.length) {{
      $('sentence').value = out.examples[0].text;
      if ($('hint_mode').value === 'manual') $('hint_mode').value = 'auto';
      resetResultUI();
    }} else {{
      const banner = $('banner');
      if (banner) {{ banner.style.display = 'block'; banner.textContent = 'No example available for ' + lang + '.'; }}
    }}
  }} catch (e) {{
    const banner = $('banner');
    if (banner) {{ banner.style.display = 'block'; banner.textContent = 'Could not load example: ' + (e && e.message ? e.message : 'error') + '.'; }}
  }}
}}

function clearAll(){{
  if (busy) return;
  $('sentence').value = '';
  $('manual_hint').value = '';
  $('hint_mode').value = 'auto';
  resetResultUI();
}}

function updateToggleUI(){{
  const btn = $('modelToggle');
  if (btn) {{
    btn.setAttribute('aria-checked', modelEnabled ? 'true' : 'false');
    btn.className = 'switch ' + (modelEnabled ? 'on' : 'off');
  }}
  const txt = $('modelToggleText');
  if (txt) txt.textContent = modelEnabled ? 'Model ON' : 'Model OFF';
  const hint = $('modelStateHint');
  if (hint) hint.textContent = modelEnabled
    ? 'Live precomputed output is served.'
    : 'Fallback path is active. Paraphrase again to see the fallback.';
}}

async function syncReady(){{
  try {{
    const res = await fetch('/ready');
    if (!res.ok) return;
    const out = await res.json();
    if (typeof out.model_enabled === 'boolean') modelEnabled = out.model_enabled;
    updateToggleUI();
  }} catch (e) {{}}
}}

async function toggleModel(){{
  const next = !modelEnabled;
  const btn = $('modelToggle');
  if (btn) btn.disabled = true;
  try {{
    const res = await fetch('/admin/model', {{
      method: 'POST',
      headers: {{ 'Content-Type': 'application/json', 'x-admin-token': '{ADMIN_TOKEN}' }},
      body: JSON.stringify({{ enabled: next }})
    }});
    if (!res.ok) {{
      let detail = 'toggle failed (' + res.status + ').';
      try {{
        const err = await res.json();
        if (err && err.detail) detail = String(err.detail);
      }} catch (e) {{}}
      throw new Error(detail);
    }}
    const out = await res.json();
    modelEnabled = !!out.model_enabled;
    updateToggleUI();
    await loadStats();
  }} catch (e) {{
    const banner = $('banner');
    if (banner) {{ banner.style.display = 'block'; banner.textContent = 'Could not toggle model: ' + (e && e.message ? e.message : 'error') + '.'; }}
  }} finally {{
    if (btn) btn.disabled = false;
  }}
}}

function renderStats(s){{
  setText('statRequests', String(s.requests != null ? s.requests : 0));
  setText('statErrors', String(s.errors != null ? s.errors : 0));
  setText('statCacheHits', String(s.cache_hits != null ? s.cache_hits : 0));
  const rate = typeof s.cache_hit_rate === 'number' ? s.cache_hit_rate : 0;
  setText('statHitRate', (rate * 100).toFixed(1) + '%');
  setText('statP95', formatLatency(s.p95_latency_s));
  const on = !!s.model_enabled;
  const el = $('statModel');
  if (el) {{
    el.textContent = on ? 'ON' : 'OFF';
    el.className = 'tile-value ' + (on ? 'good' : 'warn');
  }}
}}

async function loadStats(){{
  try {{
    const res = await fetch('/stats');
    if (!res.ok) return;
    const s = await res.json();
    lastStats = s;
    renderStats(s);
    updateEvidence();
  }} catch (e) {{}}
}}

function toggleEvidence(){{
  const body = $('evidence-body');
  const btn = $('evidenceToggle');
  if (!body) return;
  const open = body.style.display === 'none';
  body.style.display = open ? 'block' : 'none';
  if (btn) btn.textContent = open ? 'Hide raw evidence' : 'Show raw evidence';
}}

function toggleWalkthrough(){{
  const body = $('walkthrough-body');
  const btn = $('walkthroughToggle');
  if (!body) return;
  const open = body.style.display === 'none';
  body.style.display = open ? 'grid' : 'none';
  if (btn) btn.textContent = open ? 'Hide walkthrough' : 'Show walkthrough';
}}

const VARIANT_NOTES = {{
  "m3_pooled_hint_s12_hint_retry": "Recommended (best bundled). M3 LoRA + idiom hint + retry. ~70.6 dev score. Default.",
  "0_organizer_baseline": "Organizer baseline (reference). ~70.0 dev. Useful comparison point.",
  "m3_pooled_hint_s22_hint_retry": "M3 hint+retry, other seed (similar, ~70.5).",
  "m3_pooled_hint_langfmt_s44_hint_retry": "M3 hint+retry lang-format experiment (~68.9, not better).",
  "m3_pooled_hint_s12_hint_retry_1shot": "M3 hint+retry + 1-shot example (~69.5).",
  "m3_pooled_hint_s22_hint_retry_1shot": "M3 hint+retry + 1-shot, other seed (~70.6).",
  "m3_pooled_s11_hint_retry": "Older M3 (no hint during training) + hint+retry at eval (~67.8).",
  "m3_pooled_s22_hint_retry": "Older M3 (no hint during training) + hint+retry at eval (~65.4).",
  "m3_pooled_s33_hint_retry": "Older M3 (no hint during training) + hint+retry at eval (~67.9).",
  "m3_pooled_s11": "M3 no hint, no retry (weak, ~42.9).",
  "m3_pooled_s11_fix": "M3 no hint fixed-eval (weak, ~44.6).",
  "m3_pooled_s22": "M3 no hint, no retry (weak, ~39.9).",
  "m3_pooled_s22_fix": "M3 no hint fixed-eval (weak, ~40.3).",
  "m3_pooled_s33": "M3 no hint, no retry (weak, ~40.8).",
  "m3_pooled_s33_fix": "M3 no hint fixed-eval (weak, ~42.5).",
  "m3_check_fr5": "Tiny French-only check run (not a real system).",
  "m3_smoke_1shot": "Smoke test only (not a real system)."
}};

function toggleVariantMode(){{
  const show = $('showAllVariants') && $('showAllVariants').checked;
  const sel = $('system');
  if (!sel) return;
  sel.querySelectorAll('optgroup').forEach(g => {{
    const adv = (g.label || '').toLowerCase().includes('advanced');
    if (adv) {{ g.hidden = !show; g.disabled = !show; }}
  }});
  const opt = sel.options[sel.selectedIndex];
  if (opt && opt.disabled) sel.value = '{default_variant}';
  updateVariantHelp();
}}

function updateVariantHelp(){{
  const sel = $('system');
  const help = $('variantHelp');
  if (!sel || !help) return;
  const v = sel.value;
  const note = VARIANT_NOTES[v] || 'Experiment variant. Compare with the recommended default.';
  const best = (v === '{default_variant}') ? '' : ' Best bundled: {default_variant} (~70.6 dev).';
  help.innerHTML = '<strong>' + escapeHtml(v) + '</strong>: ' + escapeHtml(note) + escapeHtml(best) + ' M2 best (76.02) is reported but not bundled here.';
}}

function updateEvidence(){{
  const p = $('evidenceParaphrase');
  if (p) p.textContent = lastParaphrase ? JSON.stringify(lastParaphrase, null, 2) : 'No paraphrase request yet.';
  const s = $('evidenceStats');
  if (s) s.textContent = lastStats ? JSON.stringify(lastStats, null, 2) : 'No stats loaded yet.';
}}

resetResultUI();
updateToggleUI();
syncReady();
$('system').addEventListener('change', updateVariantHelp);
$('showAllVariants').addEventListener('change', toggleVariantMode);
toggleVariantMode();
updateVariantHelp();
loadStats();
</script></body></html>"""
