"""Summarise the stepped Space load test and draw its graphs.

Reads raw/space_stats_history.csv (Locust --csv-full-history) and writes
  loadtest_steps.csv          one row per load step (users, requests, errors, p50/p95, throughput)
  fig_loadtest_latency.png    p50 and p95 end-to-end latency per step
  fig_loadtest_throughput.png throughput and error rate per step (two panels)
Usage: python proof/bonus/cloud_loadtest/make_loadtest_charts.py
"""
from __future__ import annotations

import csv
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
NAME = "paraphrase (end-to-end)"
BLUE, ORANGE, MID = "#257de0", "#f47230", "#666666"
plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "DejaVu Serif"], "font.size": 9,
                     "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": "#e6e6e6"})

import sys

PREFIX = sys.argv[1] if len(sys.argv) > 1 else "space"
rows = [r for r in csv.DictReader(open(HERE / "raw" / f"{PREFIX}_stats_history.csv", encoding="utf-8")) if r["Name"] == NAME]
# cumulative counters per user level: take the change from the first to the last row of each step
by_users: dict[int, list[dict]] = defaultdict(list)
for r in rows:
    by_users[int(r["User Count"])].append(r)

steps = []
prev_req = prev_fail = 0
for users in sorted(by_users):
    grp = by_users[users]
    last = grp[-1]
    req, fail = int(last["Total Request Count"]), int(last["Total Failure Count"])
    n, f = req - prev_req, fail - prev_fail
    prev_req, prev_fail = req, fail
    dur = max(1, int(grp[-1]["Timestamp"]) - int(grp[0]["Timestamp"]))
    # Locust's per-row percentiles are over a sliding window; use the median of the step's window values
    def med(col):
        vals = sorted(float(x[col]) for x in grp if x[col] not in ("N/A", "", "0"))
        return vals[len(vals) // 2] if vals else float("nan")
    steps.append({"users": users, "requests": n, "failures": f, "error_rate_pct": round(100 * f / n, 2) if n else 0.0,
                  "throughput_rps": round((n - f) / dur, 2), "p50_ms": med("50%"), "p95_ms": med("95%")})

with open(HERE / f"loadtest_steps_{PREFIX}.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=list(steps[0]))
    w.writeheader()
    w.writerows(steps)
for s in steps:
    print(s)

u = [s["users"] for s in steps]
fig, ax = plt.subplots(figsize=(5.2, 2.6))
ax.plot(u, [s["p50_ms"] / 1000 for s in steps], "-o", color=BLUE, lw=2, ms=4, label="p50")
ax.plot(u, [s["p95_ms"] / 1000 for s in steps], "-o", color=ORANGE, lw=2, ms=4, label="p95")
ax.set_xlabel("Concurrent users")
ax.set_ylabel("End-to-end latency (s)")
ax.legend(frameon=False)
fig.tight_layout()
fig.savefig(HERE / f"fig_loadtest_latency_{PREFIX}.png", dpi=220)

fig, (ax, ax2) = plt.subplots(1, 2, figsize=(6.2, 2.5))
ax.plot(u, [s["throughput_rps"] for s in steps], "-o", color=BLUE, lw=2, ms=4)
ax.set_xlabel("Concurrent users")
ax.set_ylabel("Successful requests / s")
ax2.plot(u, [s["error_rate_pct"] for s in steps], "-o", color=ORANGE, lw=2, ms=4)
ax2.axhline(1, color=MID, ls="--", lw=0.8)
ax2.text(u[0], 1.3, "1% error limit", fontsize=7, color=MID)
ax2.set_xlabel("Concurrent users")
ax2.set_ylabel("Error rate (%)")
fig.tight_layout()
fig.savefig(HERE / f"fig_loadtest_throughput_{PREFIX}.png", dpi=220)
print("wrote charts")
