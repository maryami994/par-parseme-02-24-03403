"""Paper figures, drawn only from results/log.csv and results/error_analysis/m1_error_counts.md.

  python paper/figures/make_figures.py [--log results/log.csv] [--out paper/figures]

Every value plotted is a dev-split row of the log (last row wins when a run was logged twice).
"""
import argparse
import csv
import os
import re
from collections import defaultdict

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--log", default="results/log.csv")
ap.add_argument("--errors", default="results/error_analysis/m1_error_counts.md")
ap.add_argument("--out", default="paper/figures")
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)

LANGS = ["FR", "KA", "EL", "HE", "JA", "LV", "FA", "PL", "PT", "RO", "SL", "SV", "UK"]
# Reference categorical palette (light mode), fixed order; grey for context marks.
BLUE, ORANGE, AQUA, VIOLET, MAGENTA = "#257de0", "#f47230", "#00b894", "#6a4ce2", "#ee7fac"
GREY, DARK, MID = "#b8b8b8", "#191919", "#666666"

plt.rcParams.update({
    "font.family": "serif", "font.serif": ["Times New Roman", "DejaVu Serif"], "font.size": 8,
    "axes.edgecolor": MID, "axes.labelcolor": DARK, "xtick.color": MID, "ytick.color": MID,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": "#e6e6e6",
    "grid.linewidth": 0.6, "axes.axisbelow": True, "legend.frameon": False, "savefig.dpi": 300,
})

val = {}
for r in csv.DictReader(open(a.log, encoding="utf-8")):
    if r["split"] == "dev":
        val[(r["variant"], r["language"], r["metric"])] = float(r["value"])


def lang(v, m="auto_bertscore"):
    return [val[(v, l, m)] for l in LANGS]


def macro(v, m="auto_bertscore"):
    xs = lang(v, m)
    return sum(xs) / len(xs)


def save(fig, name):
    fig.savefig(os.path.join(a.out, name), bbox_inches="tight")
    plt.close(fig)
    print("wrote", name)


# ---- Figure 1: hint ablation per language (rows 0, 1, 3, 4) -----------------------------------
series = [("Organizers' baseline (row 0)", "0_organizer_baseline", GREY),
          ("Zero-shot, no hint (row 1)", "2_zs_prompt_v2", ORANGE),
          ("+ predicted idiom (row 3)", "3_v2_predhint", BLUE),
          ("+ gold idiom, upper bound (row 4)", "8_v2_goldhint", AQUA)]
fig, ax = plt.subplots(figsize=(6.3, 2.3))
w = 0.2
for i, (name, v, c) in enumerate(series):
    xs = [k + (i - 1.5) * w for k in range(len(LANGS))]
    ax.bar(xs, lang(v), width=w * 0.9, color=c, label=f"{name}: {macro(v):.2f}")
ax.set_xticks(range(len(LANGS)), LANGS)
ax.set_ylim(0, 100)
ax.set_ylabel("MWE-gated BERTScore")
ax.legend(ncol=2, loc="upper center", bbox_to_anchor=(0.5, 1.28), fontsize=7)
save(fig, "fig_hint_ablation_lang.png")

# ---- Figure 2: M1 systems, macro --------------------------------------------------------------
sysm = [("Lexicon baseline (row c)", "c_lexicon", GREY),
        ("Qwen-7B, organizers' prompt", "9_zs_org_prompt", GREY),
        ("Qwen-7B, prompt v2 (row 1)", "2_zs_prompt_v2", ORANGE),
        ("Organizers' baseline (row 0)", "0_organizer_baseline", MID),
        ("+ predicted idiom (row 3)", "3_v2_predhint", BLUE),
        ("+ gold idiom (row 4, upper bound)", "8_v2_goldhint", AQUA)]
fig, ax = plt.subplots(figsize=(3.1, 2.0))
ys = range(len(sysm))
vals = [macro(v) for _, v, _ in sysm]
ax.barh(list(ys), vals, color=[c for *_, c in sysm], height=0.62)
for y, x in zip(ys, vals):
    ax.text(x + 1, y, f"{x:.2f}", va="center", fontsize=7, color=DARK)
ax.set_yticks(list(ys), [n for n, *_ in sysm])
ax.set_xlim(0, 100)
ax.set_xlabel("Dev macro MWE-gated BERTScore")
ax.grid(axis="y", visible=False)
save(fig, "fig_m1_systems.png")

# ---- Figure 3: idiom finders, span F1 ---------------------------------------------------------
seeds = [macro(v, "span_f1") for v in ("finder_xlmr_base", "finder_xlmr_base_s22", "finder_xlmr_base_s33")]
mean = sum(seeds) / 3
sd = (sum((s - mean) ** 2 for s in seeds) / 2) ** 0.5
fnd = [("Lexicon of train idioms", macro("finder_lexicon", "span_f1"), 0, GREY),
       ("Prompted Qwen-7B, 0-shot", macro("finder_prompted_zs_v3", "span_f1"), 0, ORANGE),
       ("Prompted Qwen-7B, 3-shot", macro("finder_prompted_fs3_v3", "span_f1"), 0, ORANGE),
       ("XLM-R tagger (3 seeds)", mean, sd, BLUE)]
fig, ax = plt.subplots(figsize=(3.1, 1.55))
ys = range(len(fnd))
ax.barh(list(ys), [f[1] for f in fnd], color=[f[3] for f in fnd], height=0.6)
ax.errorbar([fnd[-1][1]], [len(fnd) - 1], xerr=[fnd[-1][2]], fmt="none", ecolor=DARK, lw=0.8, capsize=2)
for y, f in zip(ys, fnd):
    ax.text(f[1] + 2, y, f"{f[1]:.2f} ± {f[2]:.2f}" if f[2] else f"{f[1]:.1f}", va="center", fontsize=7)
ax.set_yticks(list(ys), [f[0] for f in fnd])
ax.set_xlim(0, 100)
ax.set_xlabel("Dev macro span F1")
ax.grid(axis="y", visible=False)
save(fig, "fig_finders.png")

# ---- Figure 4: prompt development on French dev -----------------------------------------------
fr = [("v1", "1_zero_shot"), ("v2", "2_zs_prompt_v2"), ("v2\nretry", "3_zs_v2_retry"), ("v3", "4_zs_v3"),
      ("v3\nverify", "5_zs_v3_verify"), ("v3 3-shot\nverify", "6_fs3_v3_verify"), ("v2\ngold", "8_v2_goldhint")]
fig, ax = plt.subplots(figsize=(3.1, 1.8))
xs = range(len(fr))
fv = [val[(v, "FR", "auto_bertscore")] for _, v in fr]
cols = [GREY, ORANGE, ORANGE, GREY, GREY, GREY, AQUA]
ax.bar(list(xs), fv, color=cols, width=0.62)
ax.axhline(val[("0_organizer_baseline", "FR", "auto_bertscore")], color=DARK, lw=0.8, ls="--")
ax.text(-0.4, val[("0_organizer_baseline", "FR", "auto_bertscore")] + 2.5, "organizers' baseline 62.32", ha="left", fontsize=6.5)
for x, y in zip(xs, fv):
    ax.text(x, y + 1.5, f"{y:.1f}", ha="center", fontsize=6.5)
ax.set_xticks(list(xs), [n for n, _ in fr], fontsize=6.5)
ax.set_ylim(0, 100)
ax.set_ylabel("FR dev score")
ax.grid(axis="x", visible=False)
save(fig, "fig_prompt_dev_fr.png")

# ---- Figure 5: row-3 outcome per language (error analysis) ------------------------------------
txt = open(a.errors, encoding="utf-8").read()
block = txt.split("## Row 3 outcome per language")[1].split("##")[0]
counts = {}
for line in block.splitlines():
    m = re.match(r"\|\s*(pass|finder_miss|finder_partial|generator_kept)\b[^|]*\|(.*)\|\s*$", line)
    if m:
        counts[m.group(1)] = [int(x) for x in m.group(2).split("|")][: len(LANGS)]
cats = [("passes the gate", "pass", BLUE), ("finder missed idiom", "finder_miss", ORANGE),
        ("finder found part", "finder_partial", VIOLET), ("generator kept idiom", "generator_kept", MAGENTA)]
fig, ax = plt.subplots(figsize=(6.3, 1.9))
bottom = [0] * len(LANGS)
for name, k, c in cats:
    ax.bar(range(len(LANGS)), counts[k], bottom=bottom, color=c, width=0.65, edgecolor="white", linewidth=0.8,
           label=f"{name} ({sum(counts[k])})")
    bottom = [b + x for b, x in zip(bottom, counts[k])]
ax.set_xticks(range(len(LANGS)), LANGS)
ax.set_ylabel("Dev sentences")
ax.grid(axis="x", visible=False)
ax.legend(ncol=4, loc="upper center", bbox_to_anchor=(0.5, 1.2), fontsize=7)
save(fig, "fig_row3_errors.png")

# ---- Figure 6: whole team on one axis ---------------------------------------------------------
def mean_of(vs):
    return sum(macro(v) for v in vs) / len(vs)


team = [("M1 zero-shot, no hint (row 1)", macro("2_zs_prompt_v2"), ORANGE),
        ("M3 LoRA, hint + retry (row 5)", mean_of(["m3_pooled_hint_s12_hint_retry", "m3_pooled_hint_s22_hint_retry"]), BLUE),
        ("Organizers' baseline (row 0)", macro("0_organizer_baseline"), MID),
        ("M1 0-shot + predicted idiom + retry (row 3)", macro("3_v2_predhint"), BLUE),
        ("M2 1-shot + hint + retry (row 3d)", macro("m2_fs1_hint_retry"), BLUE),
        ("M4 filter + repair (row 7)", mean_of(["m4_repair_s11", "m4_repair_s22", "m4_repair_s33"]), BLUE),
        ("M1 + gold idiom (row 4, upper bound)", macro("8_v2_goldhint"), AQUA)]
team.sort(key=lambda t: t[1])  # bars in score order, lowest at the bottom
fig, ax = plt.subplots(figsize=(3.1, 2.1))
ys = range(len(team))
ax.barh(list(ys), [t[1] for t in team], color=[t[2] for t in team], height=0.62)
for y, t in zip(ys, team):
    ax.text(t[1] + 1, y, f"{t[1]:.2f}", va="center", fontsize=7)
ax.set_yticks(list(ys), [t[0] for t in team])
ax.set_xlim(0, 100)
ax.set_xlabel("Dev macro MWE-gated BERTScore")
ax.grid(axis="y", visible=False)
save(fig, "fig_team_systems.png")


# ---- Diagram (no data): system pipeline ---------------------------------
from matplotlib.patches import FancyBboxPatch  # noqa: E402


def box(ax, x, y, w, h, text, fc="#ffffff", ec=MID, bold=False, fs=7):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08", fc=fc, ec=ec, lw=0.9))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs, color=DARK,
            fontweight="bold" if bold else "normal", wrap=True)


def arrow(ax, x1, y1, x2, y2, text=None):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1), arrowprops=dict(arrowstyle="-|>", color=MID, lw=0.9))
    if text:
        ax.text((x1 + x2) / 2, (y1 + y2) / 2 + 0.12, text, ha="center", fontsize=6, color=MID)


fig, ax = plt.subplots(figsize=(6.3, 1.6))
ax.set_xlim(0, 13.4); ax.set_ylim(0, 3.4); ax.axis("off")
B = [(0.0, 1.8, "Plain sentence\n(raw_text only)", "#ffffff", MID, False),
     (2.4, 2.3, "Idiom finder (M1)\nXLM-R token tagger", "#e9f2fc", BLUE, True),
     (5.3, 2.6, "Generator: Qwen2.5-7B\nprompt (M1, M2) or\nQLoRA adapter (M3)", "#fff1ea", ORANGE, False),
     (8.5, 2.7, "Verify, repair, select (M4)\ngate check, repair round,\nLaBSE + fluency rerank", "#e6f8f4", AQUA, False),
     (11.8, 1.6, "Paraphrase,\nofficial format\ncheck", "#ffffff", MID, False)]
for x, w, t, fc, ec, b in B:
    box(ax, x, 1.1, w, 1.2, t, fc=fc, ec=ec, bold=b, fs=5.6)
for (x1, w1, *_), (x2, *_), lab in zip(B, B[1:], [None, "hint", "N\ncandidates", None]):
    ax.annotate("", xy=(x2, 1.7), xytext=(x1 + w1, 1.7), arrowprops=dict(arrowstyle="-|>", color=MID, lw=0.9))
    if lab:
        ax.text((x1 + w1 + x2) / 2, 1.3, lab, ha="center", va="top", fontsize=5.3, color=MID)
ax.annotate("", xy=(9.85, 2.3), xytext=(3.55, 2.3), arrowprops=dict(arrowstyle="-|>", color=BLUE, lw=0.8,
            connectionstyle="arc3,rad=-0.22", ls="--"))
ax.text(6.7, 3.2, "the predicted expression is also used by the verifier", ha="center", fontsize=6, color=MID)
ax.text(6.7, 0.45, "Gold expression: training labels only (finder, M3 training) and a dev-only upper bound (row 4); "
        "never read at test time.", ha="center", fontsize=6, color=MID)
save(fig, "fig_pipeline.png")

