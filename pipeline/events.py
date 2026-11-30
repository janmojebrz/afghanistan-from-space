"""Documented power-supply events (data/raw/events/power_events.csv) and the
monthly outage_flag. A province-month is flagged when the province is listed
in provinces_flagged for an event whose [start, end] overlaps that month.
Every event has a source URL that was opened and checked; end dates marked
"estimated by us" are our assumption, not the source's."""

from __future__ import annotations

import pandas as pd

from .config import REPO_ROOT

EVENTS_PATH = REPO_ROOT / "data/raw/events/power_events.csv"


def load() -> pd.DataFrame:
    if not EVENTS_PATH.exists():
        return pd.DataFrame(columns=["event_id", "start", "end", "provinces_flagged"])
    d = pd.read_csv(EVENTS_PATH, dtype=str)
    d["start"], d["end"] = pd.to_datetime(d["start"]), pd.to_datetime(d["end"])
    return d


def province_months(events: pd.DataFrame) -> pd.DataFrame:
    """One row per (province, month, event_id) covered by an event."""
    rows = []
    for _, e in events.iterrows():
        provs = [p for p in str(e.get("provinces_flagged", "")).split(";") if p and p != "nan"]
        for m in pd.period_range(e["start"], e["end"], freq="M"):
            rows += [{"province": p, "month": str(m), "event_id": e["event_id"]} for p in provs]
    return pd.DataFrame(rows, columns=["province", "month", "event_id"])


def add_outage_flag(monthly: pd.DataFrame, events: pd.DataFrame | None = None) -> pd.DataFrame:
    pm = province_months(load() if events is None else events)
    g = pm.groupby(["province", "month"])["event_id"].apply(lambda s: ";".join(sorted(set(s))))
    key = list(zip(monthly["province"], monthly["month"]))
    out = monthly.copy()
    out["outage_events"] = [g.get(k, "") for k in key]
    out["outage_flag"] = out["outage_events"] != ""
    return out
