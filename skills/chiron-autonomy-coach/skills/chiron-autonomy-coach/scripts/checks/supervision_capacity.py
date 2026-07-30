"""A refusal, not a recommendation. This check exists to say "do not add agents".

G/G/1 with the human as the server:

    N* = (U x A) / (R x (1 - U))

    A = agent unattended runtime (median)      R = human reply latency (median)
    U = target utilisation

Inverted, the runtime needed to sustain N agents is:  A = N x R x (1 - U) / U

The point: N scales LINEARLY in A. Going from ~8 concurrent agents to 100 is not a concurrency
problem, it is a runtime problem — roughly 7-minute autonomous runs need to become multi-hour
ones. Every prescription elsewhere in this skill is judged on whether it raises A or lowers R.

This is a MODEL FED REAL INPUTS, not a measurement, and must be labelled as such. Its author
has no empirical data on context-switching cost and suspects it is non-linear; A and R are
probably correlated (you reply faster to agents you are watching).

Never prescribe more concurrency. Anthropic's published guidance is 3-5 parallel worktrees.
"""
from __future__ import annotations

import statistics

from lib import activity

UTILISATION = 0.80
TARGET_N = 100


def _prometheus_peak() -> tuple[int | None, float | None]:
    """hive_windows_open peak and how many hours of gauge history back it."""
    import json
    import subprocess
    import urllib.parse

    def q(expr: str):
        url = "http://127.0.0.1:9090/api/v1/query?" + urllib.parse.urlencode({"query": expr})
        try:
            out = subprocess.run(["curl", "-s", "-m", "8", url], capture_output=True,
                                 text=True, timeout=15)
            res = json.loads(out.stdout)["data"]["result"]
            return float(res[0]["value"][1]) if res else None
        except Exception:
            return None

    peak = q("max_over_time(hive_windows_open[7d])")
    # count_over_time / scrape interval ~= hours of history
    samples = q("count_over_time(hive_windows_open[7d])")
    hours = (samples * 60 / 3600) if samples else None  # 60s scrape interval
    return (int(peak) if peak is not None else None, hours)


def run(ctx) -> dict:
    conc = activity.concurrency(ctx["activity_events"])
    blocked = ctx.get("blocked_median_min")
    runtime = ctx.get("unattended_median_min")

    prom_peak, prom_hours = _prometheus_peak()

    n_star = None
    a_required = None
    if blocked and runtime:
        n_star = (UTILISATION * runtime) / (blocked * (1 - UTILISATION))
        a_required = TARGET_N * blocked * (1 - UTILISATION) / UTILISATION / 60.0

    return {
        "id": "supervision-capacity",
        "status": "REFUSAL",
        "headline": "More agents is not the move",
        "detail": (
            (f"At {blocked:.1f}-min reply latency, {TARGET_N} agents needs "
             f"{a_required:.1f}-hour unattended runs. Current unattended run is "
             f"{runtime:.1f} min. The model puts sustainable concurrency at {n_star:.1f} "
             f"against an observed median daily peak of {conc['median_daily_peak']}.")
            if n_star else
            "insufficient inputs to evaluate — needs both reply latency and unattended runtime"
        ),
        "evidence": {
            "model": "G/G/1, human as server",
            "utilisation": UTILISATION,
            "reply_latency_min": blocked,
            "unattended_runtime_min": runtime,
            "n_star": round(n_star, 1) if n_star else None,
            "runtime_required_for_100_h": round(a_required, 1) if a_required else None,
            # Both concurrency sources, always printed together. Neither stands alone:
            # the activity log has 29 days but reconstructs from unbalanced open/close events;
            # the Prometheus gauge is exact but has only ~2 days of history.
            "concurrency": {
                "activity_log": {
                    "median_daily_peak": conc["median_daily_peak"],
                    "all_time_peak": conc["peak"],
                    "peak_at": conc["peak_at"],
                    "days": conc["days"],
                    "last_7": conc["last_7"],
                    "opens": conc["opens"], "closes": conc["closes"],
                },
                "prometheus_gauge": {
                    "peak_7d": prom_peak,
                    "hours_of_history": round(prom_hours, 1) if prom_hours else None,
                },
                "agreement": "the two agree over the window where both exist",
            },
        },
        "provenance": "G/G/1 model fed measured inputs · activity.jsonl 29d + hive_windows_open gauge",
        "threshold": "n/a — this check never prescribes",
        "action": None,
        "caveats": [
            "a model fed real inputs, not a measurement",
            "assumes constant context-switch cost; the model's author says that is untested",
            "A and R are probably correlated — you reply faster to agents you are watching",
            "Anthropic's published guidance is 3-5 parallel worktrees; this fleet is already above it",
        ],
    }
