"""Gradio UI for the IdiomClear live demo (Gradio Space / local)."""
from __future__ import annotations

import json
import os
import urllib.parse
import urllib.request

import gradio as gr

from demo.engine import DemoEngine

ENGINE = DemoEngine()
API_URL = os.environ.get("DEMO_API_URL")  # if set, UI calls API; else uses local engine

LANG_SL = {"EL": "el", "ES": "es", "FR": "fr", "IG": "ig", "SR": "sr"}

VARIANT_NOTES = {
    "m3_pooled_hint_s12_hint_retry": "Recommended (best bundled). M3 LoRA + idiom hint + retry. ~70.6 dev. Default.",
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
    "m3_smoke_1shot": "Smoke test only (not a real system).",
}

CSS = """
.gradio-container {max-width: 1180px !important; margin: 0 auto !important;}
#app-header {background: linear-gradient(135deg, #1f5c8e 0%, #2b7ab8 100%); color: white; padding: 20px 22px; border-radius: 14px; margin-bottom: 12px;}
#app-header h1 {margin: 0; font-size: 1.8rem; color: white;}
#app-header p {margin: 6px 0 0 0; color: rgba(255,255,255,0.92); font-size: 0.98rem;}
.pipeline {display:flex; flex-wrap:wrap; gap:8px; align-items:center; margin-top:12px;}
.pipe {background: rgba(255,255,255,0.16); border:1px solid rgba(255,255,255,0.28); color:white; padding:6px 10px; border-radius:999px; font-size:0.85rem; font-weight:600;}
.pipe-arrow {color: rgba(255,255,255,0.8); font-weight:700;}
.small-note {color:#5a6577; font-size:0.88rem;}
.card {background:#ffffff; border:1px solid #e3e8f0; border-radius:12px; padding:14px;}
.badge-row {display:flex; flex-wrap:wrap; gap:8px; margin:10px 0;}
.badge {display:inline-block; padding:5px 10px; border-radius:999px; font-size:0.8rem; font-weight:700; border:1px solid #d7deea; background:#f6f8fb; color:#334155;}
.badge.good {background:#ecf8f2; color:#1f6a4a; border-color:#bfe3cf;}
.badge.warn {background:#fff8e8; color:#8a5a00; border-color:#f0dea8;}
.badge.bad {background:#fdebec; color:#a12626; border-color:#f2c9cb;}
.badge.neutral {background:#f3f5f8; color:#475569; border-color:#d7deea;}
.result-box {background:#f8fafc; border:1px solid #dbe3ee; border-radius:10px; padding:14px; min-height:72px; font-size:1.05rem; line-height:1.5; color:#1a2233;}
.banner {padding:12px 14px; border-radius:10px; margin-bottom:10px; border:1px solid #d7deea;}
.banner.ok {background:#ecf8f2; border-color:#bfe3cf; color:#1f6a4a;}
.banner.warn {background:#fff8e8; border-color:#f0dea8; color:#7a4f00;}
.banner.err {background:#fdebec; border-color:#f2c9cb; color:#8f1f1f;}
.stats-grid {display:grid; grid-template-columns: repeat(6, minmax(0,1fr)); gap:10px;}
.stat {background:#fff; border:1px solid #e3e8f0; border-radius:10px; padding:12px;}
.stat .k {font-size:0.75rem; color:#5a6577; text-transform:uppercase; letter-spacing:0.03em;}
.stat .v {font-size:1.25rem; font-weight:700; color:#1a2233; margin-top:4px;}
@media (max-width: 900px) {.stats-grid {grid-template-columns: repeat(2, minmax(0,1fr));}}
.footer-note {color:#5a6577; font-size:0.85rem; margin-top:8px;}
"""


def _api_post(path: str, payload: dict):
    req = urllib.request.Request(
        API_URL.rstrip("/") + path,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def _api_get(path: str):
    with urllib.request.urlopen(API_URL.rstrip("/") + path, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def source_label(source: str) -> str:
    return {
        "live-precomputed": "Live precomputed model output",
        "cache": "Cache (model ON)",
        "fallback": "Fallback (model OFF)",
        "fallback-cache": "Fallback from cache (model OFF)",
        "unavailable": "Unavailable (no exact precomputed match)",
    }.get(source or "", source or "-")


def gate_label(g):
    if g is True:
        return ("Pass", "good", "Detected idiom text was removed (heuristic).")
    if g is False:
        return ("Fail", "bad", "Detected idiom text may still appear (heuristic).")
    return ("N/A", "neutral", "No idiom/hint to check (or fallback).")


def variant_note(v: str) -> str:
    note = VARIANT_NOTES.get(v, "Experiment variant. Compare with the recommended default.")
    best = "" if v == ENGINE.default_variant else f" Best bundled: {ENGINE.default_variant} (~70.6 dev)."
    return f"**{v}** — {note}{best} M2 best (76.02) is reported but not bundled here."


def build_translate_link(text: str, lang: str) -> str:
    if not text or not text.strip():
        return "No paraphrase to translate yet."
    sl = LANG_SL.get((lang or "").upper(), "auto")
    url = "https://translate.google.com/?" + urllib.parse.urlencode({"sl": sl, "tl": "en", "text": text, "op": "translate"})
    return f"[Open paraphrase in Google Translate]({url})  \n<small>Opens external Google Translate (text sent only if you click). Igbo (IG) quality may vary.</small>"


def esc(s: str) -> str:
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;"))


def render_banner(out: dict) -> str:
    src = out.get("source") or ""
    warning = out.get("warning")
    if str(src).startswith("fallback") or warning:
        msg = esc(warning or "Live model is unavailable. Showing fallback result.")
        return f'<div class="banner warn"><strong>Fallback / notice</strong><br>{msg}</div>'
    if src == "unavailable":
        return '<div class="banner err"><strong>Unavailable</strong><br>No precomputed prediction for this exact sentence/system. Use <b>Load example</b> or pick an exact dev sentence.</div>'
    return '<div class="banner ok"><strong>Result ready</strong><br>Paraphrase generated (precomputed exact-match demo). Check the gate/source evidence below.</div>'


def render_result_html(out: dict) -> str:
    src = out.get("source") or ""
    src_text = source_label(src)
    gate_text, gate_cls, gate_meaning = gate_label(out.get("gate_passed"))
    idiom = out.get("detected_idiom") or "None"
    latency = out.get("latency_s")
    model_ver = out.get("model_version") or "-"
    model_enabled = ENGINE.model_enabled
    src_cls = "warn" if str(src).startswith("fallback") else ("bad" if src == "unavailable" else "good")
    model_cls = "good" if model_enabled else "warn"
    badges = f"""
    <div class="badge-row">
      <span class="badge {src_cls}">Source: {esc(src_text)}</span>
      <span class="badge {gate_cls}">Gate: {esc(gate_text)}</span>
      <span class="badge neutral">Latency: {esc(latency)} s</span>
      <span class="badge {model_cls}">Model: {'ON' if model_enabled else 'OFF'}</span>
      <span class="badge neutral">Version: {esc(model_ver)}</span>
    </div>
    """
    details = f"""
    <div class="small-note" style="margin-top:8px;">
      <div><strong>Detected idiom (hint):</strong> {esc(idiom)}</div>
      <div><strong>Gate meaning:</strong> {esc(gate_meaning)}</div>
      <div><strong>Source meaning:</strong> {esc(src_text)} <code>({esc(src)})</code></div>
      <div><strong>Model component:</strong> {'Enabled (precomputed model output path).' if model_enabled else 'OFF — fallback path demonstrated (bonus failure test).'}</div>
    </div>
    """
    return badges + details


def render_stats_html(stats_obj: dict) -> str:
    items = [
        ("Requests", stats_obj.get("requests", 0)),
        ("Errors", stats_obj.get("errors", 0)),
        ("Cache hits", stats_obj.get("cache_hits", 0)),
        ("Cache hit rate", stats_obj.get("cache_hit_rate", 0)),
        ("p95 latency (s)", stats_obj.get("p95_latency_s", 0)),
        ("Model enabled", "ON" if stats_obj.get("model_enabled") else "OFF"),
    ]
    cards = []
    for k, v in items:
        cards.append(f'<div class="stat"><div class="k">{esc(k)}</div><div class="v">{esc(v)}</div></div>')
    return '<div class="stats-grid">' + "".join(cards) + "</div>"


def get_stats_obj() -> dict:
    if API_URL:
        try:
            return _api_get("/stats")
        except Exception:
            pass
    return ENGINE.stats()


def get_stats():
    return json.dumps(get_stats_obj(), ensure_ascii=False, indent=2)


def do_paraphrase(sentence, language, system, hint_mode, manual_hint, model_enabled):
    ENGINE.model_enabled = bool(model_enabled)
    if API_URL:
        try:
            req = urllib.request.Request(
                API_URL.rstrip("/") + "/admin/model",
                data=json.dumps({"enabled": bool(model_enabled)}).encode("utf-8"),
                headers={"Content-Type": "application/json", "x-admin-token": os.environ.get("DEMO_ADMIN_TOKEN", "demo-token")},
                method="POST",
            )
            urllib.request.urlopen(req, timeout=10).read()
        except Exception:
            pass
        out = _api_post("/paraphrase", {"sentence": sentence, "language": language, "system": system, "hint_mode": hint_mode, "manual_hint": manual_hint or None})
    else:
        out = ENGINE.paraphrase(sentence, language, system, hint_mode, manual_hint or None)

    paraphrase = out.get("paraphrase") or ""
    banner = render_banner(out)
    result_html = render_result_html(out)
    stats_obj = get_stats_obj()
    return (
        banner,
        paraphrase,
        result_html,
        build_translate_link(paraphrase, language),
        json.dumps(out, ensure_ascii=False, indent=2),
        json.dumps(stats_obj, ensure_ascii=False, indent=2),
        render_stats_html(stats_obj),
    )


def load_example(language):
    ex = ENGINE.examples(language, n=1)
    return ex[0]["text"] if ex else ""


def clear_all(language):
    stats_obj = get_stats_obj()
    return (
        "",
        "",
        '<div class="small-note">Run a paraphrase to see result evidence here.</div>',
        "No paraphrase to translate yet.",
        "",
        json.dumps(stats_obj, ensure_ascii=False, indent=2),
        render_stats_html(stats_obj),
    )


def build_demo():
    langs = ENGINE.langs or ["FR"]
    variants = ENGINE.variants or ["m3_pooled_hint_s12_hint_retry"]
    default_variant = ENGINE.default_variant or variants[0]
    default_lang = "FR" if "FR" in langs else langs[0]
    default_sentence = load_example(default_lang)
    recommended = [v for v in [default_variant, "0_organizer_baseline"] if v in variants]
    advanced = [v for v in variants if v not in recommended]
    choices = []
    choice_to_variant = {}
    for v in recommended:
        label = f"[Recommended] {v}" if v == default_variant else f"[Reference] {v} (baseline)"
        choices.append(label)
        choice_to_variant[label] = v
    for v in advanced:
        label = f"[Advanced] {v}"
        choices.append(label)
        choice_to_variant[label] = v
    default_choice = next((k for k, val in choice_to_variant.items() if val == default_variant), choices[0])

    def _map_choice(choice):
        return choice_to_variant.get(choice, default_variant)

    with gr.Blocks(title="IdiomClear Demo", css=CSS, theme=gr.themes.Soft(primary_hue="blue", neutral_hue="slate")) as demo:
        gr.HTML(
            """
            <div id="app-header">
              <h1>IdiomClear</h1>
              <p>Idiom paraphrase demo (SemEval Task 4) — rewrites a sentence so the idiom is removed while meaning is preserved.</p>
              <div class="pipeline">
                <span class="pipe">1. Input sentence</span><span class="pipe-arrow">→</span>
                <span class="pipe">2. Idiom hint</span><span class="pipe-arrow">→</span>
                <span class="pipe">3. Paraphrase model</span><span class="pipe-arrow">→</span>
                <span class="pipe">4. Gate / fallback</span><span class="pipe-arrow">→</span>
                <span class="pipe">5. Result</span>
              </div>
              <p style="margin-top:10px;font-size:0.86rem;color:rgba(255,255,255,0.88);">Model is one component. This demo uses precomputed exact-match dev predictions (no GPU). Fallback is shown when model is OFF/unavailable.</p>
            </div>
            """
        )

        with gr.Accordion("How to use / Failure test walkthrough (click to hide/show)", open=True):
            gr.Markdown(
                """**Quick steps**
1. Click **Load example** (exact dev sentence match).
2. Click **Paraphrase** (expect source `live-precomputed` or `cache`, model ON).
3. Turn **Model enabled (failure test)** OFF.
4. Click **Paraphrase** again (expect **fallback** source + warning banner).
5. Turn model ON to restore.

**Tip:** Use the recommended system. Advanced variants are experiments (some are much weaker)."""
            )

        with gr.Row():
            with gr.Column(scale=5):
                gr.Markdown("### Input")
                sentence = gr.Textbox(
                    label="Sentence (exact dev sentence for this demo)",
                    value=default_sentence,
                    lines=5,
                    placeholder="Use Load example for an exact dev match...",
                )
                with gr.Row():
                    language = gr.Dropdown(langs, value=default_lang, label="Language")
                    system_choice = gr.Dropdown(choices, value=default_choice, label="System / variant")
                variant_help = gr.Markdown(variant_note(default_variant))
                with gr.Row():
                    hint_mode = gr.Dropdown(["auto", "manual", "none"], value="auto", label="Hint mode")
                    manual_hint = gr.Textbox(label="Manual hint (optional)", placeholder="idiom expression")
                model_enabled = gr.Checkbox(value=True, label="Model enabled (turn OFF for failure-test / fallback demo)")
                with gr.Row():
                    run_btn = gr.Button("Paraphrase", variant="primary")
                    example_btn = gr.Button("Load example")
                    clear_btn = gr.Button("Clear")
                    stats_btn = gr.Button("Refresh stats")
                gr.Markdown(
                    "<span class='small-note'>Honest note: default is the best bundled M3 (<code>m3_pooled_hint_s12_hint_retry</code>, ~70.6 dev). "
                    "M2 best is reported 76.02 dev but M2 prediction files are not bundled in this checkout. "
                    "Organizer baseline (~70.0) is included as reference.</span>"
                )

            with gr.Column(scale=5):
                gr.Markdown("### Result")
                banner = gr.HTML('<div class="banner ok"><strong>Ready</strong><br>Load an example and click Paraphrase.</div>')
                output = gr.Textbox(label="Paraphrase (idiom removed)", lines=5)
                result_html = gr.HTML('<div class="small-note">Run a paraphrase to see result evidence here.</div>')
                translate = gr.Markdown("No paraphrase to translate yet.")
                with gr.Accordion("Advanced / raw evidence (JSON)", open=False):
                    raw = gr.Code(label="Last /paraphrase response", language="json")
                    stats_json = gr.Code(label="Stats / evidence (/stats)", value=get_stats(), language="json")

        gr.Markdown("### Stats / evidence")
        stats_cards = gr.HTML(render_stats_html(get_stats_obj()))
        gr.Markdown(
            "<div class='footer-note'>Notes: gate is heuristic (not the official metric). Demo uses precomputed dev predictions (exact sentence match). "
            "M3 is experimental/lower than reported M2 best (76.02). Fallback is shown explicitly when model is OFF/unavailable. "
            "This Space may run on ZeroGPU for free hosting, but the demo itself uses no GPU inference.</div>"
        )

        def run(sentence, language, system_choice, hint_mode, manual_hint, model_enabled):
            return do_paraphrase(sentence, language, _map_choice(system_choice), hint_mode, manual_hint, model_enabled)

        run_btn.click(
            run,
            [sentence, language, system_choice, hint_mode, manual_hint, model_enabled],
            [banner, output, result_html, translate, raw, stats_json, stats_cards],
        )
        example_btn.click(load_example, [language], [sentence])
        clear_btn.click(clear_all, [language], [banner, output, result_html, translate, raw, stats_json, stats_cards])
        stats_btn.click(
            lambda: (json.dumps(get_stats_obj(), ensure_ascii=False, indent=2), render_stats_html(get_stats_obj())),
            [],
            [stats_json, stats_cards],
        )
        language.change(load_example, [language], [sentence])
        system_choice.change(lambda c: variant_note(_map_choice(c)), [system_choice], [variant_help])

    return demo


if __name__ == "__main__":
    build_demo().launch(server_name="0.0.0.0", server_port=int(os.environ.get("PORT", 7860)))
