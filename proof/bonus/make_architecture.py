"""Draw the IdiomClear architecture diagram for the bonus design document.

Solid, coloured boxes run today on the Hugging Face Space; dashed grey boxes are the
production design that is not deployed yet.
Usage: python proof/bonus/make_architecture.py   (writes proof/bonus/fig_architecture.png)
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402

OUT = Path(__file__).resolve().parent / "fig_architecture.png"
DARK, MID = "#191919", "#666666"
LIVE_FC, LIVE_EC = "#e9f2fc", "#257de0"
PLAN_FC, PLAN_EC = "#f6f6f6", "#9a9a9a"
plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "DejaVu Serif"]})

fig, ax = plt.subplots(figsize=(7.2, 4.2))
ax.set_xlim(-0.1, 16.3); ax.set_ylim(0, 9.4); ax.axis("off")


def box(x, y, w, h, text, live, bold=False):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.1",
                                fc=LIVE_FC if live else PLAN_FC, ec=LIVE_EC if live else PLAN_EC,
                                lw=1.1, ls="-" if live else (0, (4, 2))))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=6.4, color=DARK,
            fontweight="bold" if bold else "normal")


def arrow(x1, y1, x2, y2, label=None, dx=0.0, dy=0.18):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1), arrowprops=dict(arrowstyle="-|>", color=MID, lw=0.9))
    if label:
        ax.text((x1 + x2) / 2 + dx, (y1 + y2) / 2 + dy, label, ha="center", fontsize=5.8, color=MID)


box(0.0, 4.0, 2.0, 1.3, "Users\nweb UI, API clients", True)
box(2.6, 4.0, 2.4, 1.3, "HTTPS front end\n(HF proxy today; WAF,\nrate limits planned)", True)
box(5.6, 6.6, 3.2, 1.6, "App service (Gradio, FastAPI)\n1 replica on HF Space today;\nautoscaled replicas in 2 zones\nplanned", True, bold=True)
box(5.6, 4.1, 3.2, 1.2, "Response cache\n(in-memory, key = sentence)", True)
box(5.6, 1.4, 3.2, 1.6, "Request queue\nGradio event queue today;\nbatch job queue planned", True)
box(9.6, 6.6, 3.0, 1.6, "Model serving (planned)\nXLM-R finder on CPU,\nQwen2.5-7B 4-bit on GPU,\nhealth checks", False)
box(9.6, 4.1, 3.0, 1.2, "Fallback path\nstored result + warning\nbanner (model OFF)", True)
box(9.6, 1.4, 3.0, 1.6, "Precomputed predictions\nand dev data (files\nshipped with the Space)", True)
box(13.3, 6.6, 2.7, 1.6, "Database (planned)\nrequests, outputs,\nuser feedback", False)
box(13.3, 3.9, 2.7, 1.6, "Monitoring, alerts\n(planned) p95 latency,\nerrors, GPU, budget", False)

arrow(2.0, 4.65, 2.6, 4.65)
arrow(5.0, 4.9, 5.6, 7.0, "interactive", dx=-0.55)
arrow(5.0, 4.4, 5.6, 2.4, "slow / batch", dx=-0.6)
arrow(7.2, 6.6, 7.2, 5.3, "lookup", dx=0.45, dy=0)
arrow(8.8, 7.6, 9.6, 7.6, "live call")
arrow(8.8, 7.0, 9.6, 4.9, "model OFF\nor timeout", dx=-0.75, dy=-0.35)
arrow(8.8, 2.2, 9.6, 2.2)
arrow(11.1, 4.1, 11.1, 3.0, "read", dx=0.35, dy=0)
arrow(12.6, 7.4, 13.3, 7.4)
arrow(12.6, 4.7, 13.3, 4.7)

ax.add_patch(FancyBboxPatch((0.2, 0.15), 0.5, 0.35, boxstyle="round,pad=0.02", fc=LIVE_FC, ec=LIVE_EC, lw=1.1))
ax.text(0.85, 0.32, "deployed today on the Hugging Face Space", fontsize=6.4, va="center", color=DARK)
ax.add_patch(FancyBboxPatch((6.6, 0.15), 0.5, 0.35, boxstyle="round,pad=0.02", fc=PLAN_FC, ec=PLAN_EC, lw=1.1,
                            ls=(0, (4, 2))))
ax.text(7.25, 0.32, "planned production component (not deployed)", fontsize=6.4, va="center", color=DARK)
fig.tight_layout()
fig.savefig(OUT, dpi=220)
print("wrote", OUT)
