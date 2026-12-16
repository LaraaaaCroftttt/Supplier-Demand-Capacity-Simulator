"""Deterministic, part-level demand/capacity and FIFO backlog model.

Capacity is dedicated to a supplier-part pair. There is no opening inventory,
cross-supplier reallocation, capacity sharing, or early production. Older
unmet demand is fulfilled before the current week's demand.
"""
from pathlib import Path
import math
import pandas as pd

REQUIRED = ["week", "supplier_id", "supplier", "part_number", "component",
            "criticality", "demand_units", "capacity_units"]
KEY = ["supplier_id", "part_number"]
LABELS = ["supplier", "component", "criticality"]


def load_data(path):
    return validate_data(pd.read_csv(Path(path), dtype={
        "supplier_id": str, "part_number": str, "week": str}))


def validate_data(data):
    missing = set(REQUIRED) - set(data.columns)
    if missing:
        raise ValueError(f"Missing columns: {', '.join(sorted(missing))}")
    d = data[REQUIRED].copy()
    if d.empty or d.isna().any().any():
        raise ValueError("The dataset must contain complete records.")
    for col in ["supplier_id", "supplier", "part_number", "component", "criticality"]:
        d[col] = d[col].astype(str).str.strip()
        if d[col].eq("").any():
            raise ValueError(f"Blank values in {col}.")
    d["week"] = pd.to_datetime(d["week"], format="%Y-%m-%d", errors="raise")
    if (d["week"].dt.day_of_week != 0).any():
        raise ValueError("Each week must be represented by its Monday date.")
    if d.duplicated(KEY + ["week"]).any():
        raise ValueError("Duplicate supplier-part-week records.")
    if d.groupby("supplier_id")["supplier"].nunique().gt(1).any():
        raise ValueError("Each supplier ID must have a consistent name.")
    for col in LABELS:
        if d.groupby(KEY)[col].nunique().gt(1).any():
            raise ValueError(f"{col} must stay consistent for each planning pair.")
    if not d["criticality"].isin(["High", "Standard"]).all():
        raise ValueError("Criticality must be High or Standard.")
    for col in ["demand_units", "capacity_units"]:
        val = pd.to_numeric(d[col], errors="raise")
        if (val.lt(0) | val.gt(1_000_000_000) | val.mod(1).ne(0)).any():
            raise ValueError(f"{col} must contain nonnegative whole units (max 1 billion).")
        d[col] = val.astype("int64")
    weeks = sorted(d["week"].unique())
    if len(weeks) > 1 and not all((pd.Timestamp(b)-pd.Timestamp(a)).days == 7
                                  for a, b in zip(weeks, weeks[1:])):
        raise ValueError("The planning weeks must be consecutive.")
    if not d.groupby(KEY)["week"].nunique().eq(len(weeks)).all():
        raise ValueError("Each planning pair needs one row for every week.")
    return d.sort_values(KEY + ["week"]).reset_index(drop=True)


def pct(n, d):
    return 100 * n / d if d else 0.0


def run_scenario(data, demand_change=0, capacity_change=0,
                 disruption_supplier=None, disruption_week=None, disruption_pct=0):
    """Apply changes as percentages (e.g. 20 = +20%), then roll backlog forward."""
    d = validate_data(data)
    for name, value in [("Demand change", demand_change), ("Capacity change", capacity_change)]:
        if not math.isfinite(value) or not -100 <= value <= 100:
            raise ValueError(f"{name} must be between -100% and +100%.")
    if not math.isfinite(disruption_pct) or not 0 <= disruption_pct <= 100:
        raise ValueError("Disruption must be between 0% and 100%.")
    if disruption_supplier is not None and disruption_supplier not in set(d["supplier_id"]):
        raise ValueError("Unknown disruption supplier.")
    outage_week = pd.Timestamp(disruption_week) if disruption_week is not None else None
    if disruption_supplier is not None and outage_week not in set(d["week"]):
        raise ValueError("Choose a valid disruption week.")

    rows = []
    for _, group in d.groupby(KEY, sort=False):
        backlog = 0
        for r in group.itertuples(index=False):
            # Integer arithmetic for whole-percent sliders: demand rounds half up,
            # capacity rounds down. Floor is conservative for available capacity.
            demand = math.floor(r.demand_units * (100 + demand_change) / 100 + 0.5)
            capacity = math.floor(r.capacity_units * (100 + capacity_change) / 100)
            if r.supplier_id == disruption_supplier and r.week == outage_week:
                capacity = math.floor(capacity * (100 - disruption_pct) / 100)
            opening = backlog
            backlog_shipped = min(opening, capacity)
            on_time = min(demand, capacity - backlog_shipped)
            shipped = backlog_shipped + on_time
            backlog = opening + demand - shipped
            rows.append({
                **r._asdict(),
                "scenario_demand": demand, "scenario_capacity": capacity,
                "opening_backlog": opening, "total_due": opening + demand,
                "backlog_shipped": backlog_shipped, "on_time_units": on_time,
                "newly_late": demand - on_time, "shipped_units": shipped,
                "ending_backlog": backlog, "unused_capacity": capacity - shipped,
                "capacity_used_pct": pct(shipped, capacity),
                "on_time_fill_pct": pct(on_time, demand),
            })
    return pd.DataFrame(rows)


def summarize(data, group_cols=None):
    """Aggregate flows over the horizon; closing backlog is a snapshot, not a sum over weeks."""
    if data.empty:
        raise ValueError("At least one planning pair must be selected.")
    group_cols = group_cols or []
    iterator = (data.groupby(group_cols, sort=True) if group_cols
                else [((), data)])
    results = []
    for key, g in iterator:
        if not isinstance(key, tuple):
            key = (key,)
        last = g.sort_values("week").groupby(KEY, sort=False).tail(1)
        demand = int(g["scenario_demand"].sum())
        capacity = int(g["scenario_capacity"].sum())
        shipped = int(g["shipped_units"].sum())
        on_time = int(g["on_time_units"].sum())
        closing = int(last["ending_backlog"].sum())
        results.append({
            **dict(zip(group_cols, key)),
            "demand": demand, "capacity": capacity, "shipped": shipped,
            "on_time_units": on_time, "newly_late": int(g["newly_late"].sum()),
            "closing_backlog": closing, "unused_capacity": int(g["unused_capacity"].sum()),
            "capacity_used_pct": pct(shipped, capacity),
            "on_time_fill_pct": pct(on_time, demand),
            "pairs_with_backlog": int(last["ending_backlog"].gt(0).sum()),
            "pair_weeks_at_risk": int(g["ending_backlog"].gt(0).sum()),
        })
    return pd.DataFrame(results)


def weekly_summary(data):
    return summarize(data, ["week"]).sort_values("week").reset_index(drop=True)
