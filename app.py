"""Interactive, offline supplier capacity planning demonstration."""
from pathlib import Path
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from planning_model import load_data, run_scenario, summarize, weekly_summary

st.set_page_config(page_title="Supplier Demand & Capacity Planner", layout="wide")
NAVY = "#25405B"
TEAL = "#087F80"
CORAL = "#C45138"
SLATE = "#97A5B5"

try:
    records = load_data(Path(__file__).resolve().parent / "capacity_data.csv")
except (OSError, ValueError) as exc:
    st.error(f"Cannot load the planning dataset: {exc}")
    st.stop()

st.title("Supplier Demand & Capacity Planner")
st.caption("AUTOMOTIVE ELECTRONICS  ·  12-WEEK PLANNING SIMULATION  ·  JAN–MAR 2027")

supplier_names = records.drop_duplicates("supplier_id").set_index("supplier_id")["supplier"].to_dict()
all_suppliers = sorted(supplier_names)
with st.sidebar:
    st.header("Scenario settings")
    selected = st.multiselect("Suppliers", all_suppliers, default=all_suppliers,
                              format_func=lambda s: f"{s} | {supplier_names[s]}")
    scoped = records[records["supplier_id"].isin(selected)]
    parts = st.multiselect("Part numbers (optional)", sorted(scoped["part_number"].unique()),
                           help="Leave empty to include all parts of the selected suppliers.")
    if parts:
        scoped = scoped[scoped["part_number"].isin(parts)]
    st.divider()
    d_change = st.slider("Demand adjustment (%)", -20, 40, 0, step=5)
    c_change = st.slider("Capacity adjustment (%)", -25, 30, 0, step=5)
    st.divider()
    st.subheader("Supply disruption")
    affected = sorted(scoped["supplier_id"].unique())
    outage = st.selectbox("Affected supplier", [None] + affected,
                          format_func=lambda s: "No disruption" if s is None else supplier_names[s])
    if outage is not None:
        outage_week = st.selectbox("Disruption week", sorted(scoped["week"].unique()),
                                   format_func=lambda w: pd.Timestamp(w).strftime("%d %b %Y"))
        outage_pct = st.slider("One-week capacity loss (%)", 0, 100, 25, step=5)
    else:
        outage_week, outage_pct = None, 0
    st.caption("Scenario changes apply to the selected supplier-part pairs. Data are fictional.")

if scoped.empty:
    st.info("Select at least one supplier and part to begin planning.")
    st.stop()

base = run_scenario(scoped)
plan = run_scenario(scoped, d_change, c_change, outage, outage_week, outage_pct)
baseline = summarize(base).iloc[0]
current = summarize(plan).iloc[0]
wbase = weekly_summary(base)
wplan = weekly_summary(plan)
suppliers = summarize(plan, ["supplier_id", "supplier"])
part_summary = summarize(plan, ["supplier_id", "supplier", "part_number", "component", "criticality"])
part_summary["priority"] = part_summary.apply(
    lambda r: "Review capacity gap" if r["closing_backlog"] > 0 else (
        "Review delivery timing" if r["newly_late"] > 0 else "Monitor"), axis=1)

st.markdown("#### Planning outlook")
st.caption(f"{len(affected)} suppliers • {scoped['part_number'].nunique()} parts • {scoped['week'].nunique()} weeks | Baseline: unchanged demand and capacity")
cols = st.columns(5)
cols[0].metric("Demand (units)", f"{current.demand:,.0f}", f"{current.demand-baseline.demand:+,.0f}", delta_color="off", border=True)
cols[1].metric("Capacity (units)", f"{current.capacity:,.0f}", f"{current.capacity-baseline.capacity:+,.0f}", delta_color="off", border=True)
cols[2].metric("On-time fill", f"{current.on_time_fill_pct:.1f}%", f"{current.on_time_fill_pct-baseline.on_time_fill_pct:+.1f} pp", border=True)
cols[3].metric("Closing backlog", f"{current.closing_backlog:,.0f}", f"{current.closing_backlog-baseline.closing_backlog:+,.0f}", delta_color="inverse", border=True)
cols[4].metric("Capacity used", f"{current.capacity_used_pct:.1f}%", border=True)

if current.closing_backlog > 0:
    worst = suppliers.sort_values("closing_backlog", ascending=False).iloc[0]
    st.warning(f"Capacity review: {int(current.pairs_with_backlog)} supplier-part pairs end the horizon with outstanding demand. "
               f"{worst.supplier} has the largest closing backlog ({worst.closing_backlog:,.0f} units).")
elif current.newly_late > 0:
    st.info("All outstanding demand clears by the final week, but some units were shipped late during the horizon.")
else:
    st.success("All selected demand can be met in its requested week.")

def chart_style(fig, height=315, unit="Units"):
    fig.update_layout(height=height, margin=dict(l=12, r=12, t=12, b=12),
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      font=dict(color=NAVY), legend=dict(orientation="h", x=0, y=1.12),
                      hovermode="x unified")
    fig.update_yaxes(title=unit, tickformat=",", gridcolor="#E2E8EE", rangemode="tozero")
    fig.update_xaxes(showgrid=False)
    return fig

def show(fig):
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})

def line(fig, frame, col, label, color, dash="solid"):
    fig.add_trace(go.Scatter(x=frame["week"], y=frame[col], name=label,
                             mode="lines+markers", line=dict(color=color, width=2.5, dash=dash),
                             marker=dict(size=5), hovertemplate="%{y:,.0f}<extra>%{fullData.name}</extra>"))

def readable_summary(df, keys):
    labels = {"supplier_id": "Supplier ID", "supplier": "Supplier", "part_number": "Part",
              "component": "Component", "criticality": "Criticality", "demand": "Demand",
              "capacity": "Capacity", "shipped": "Shipped", "on_time_fill_pct": "On-time fill (%)",
              "newly_late": "Newly late units", "closing_backlog": "Closing backlog",
              "capacity_used_pct": "Capacity used (%)", "priority": "Review action"}
    fields = keys + ["demand", "capacity", "shipped", "on_time_fill_pct",
                     "newly_late", "closing_backlog", "capacity_used_pct"]
    if "priority" in df.columns:
        fields.append("priority")
    view = df[fields].rename(columns=labels).copy()
    for c in ["On-time fill (%)", "Capacity used (%)"]:
        view[c] = view[c].round(1)
    return view

overview, risk_tab, data_tab = st.tabs(["Overview", "Part-level risk", "Scenario data"])

with overview:
    left, right = st.columns(2)
    with left:
        st.subheader("Weekly demand vs capacity")
        fig = go.Figure()
        line(fig, wplan, "demand", "Demand", NAVY)
        line(fig, wplan, "capacity", "Capacity", TEAL)
        line(fig, wplan, "shipped", "Shipped", SLATE, "dot")
        fig.update_xaxes(tickformat="%d %b")
        show(chart_style(fig))
    with right:
        st.subheader("Backlog development")
        fig = go.Figure()
        line(fig, wbase, "closing_backlog", "Baseline", SLATE, "dash")
        line(fig, wplan, "closing_backlog", "Scenario", CORAL)
        fig.update_xaxes(tickformat="%d %b")
        show(chart_style(fig))
    st.subheader("Supplier capacity exposure")
    order = suppliers.sort_values("closing_backlog")
    fig = go.Figure(go.Bar(x=order["closing_backlog"], y=order["supplier"], orientation="h",
                           marker_color=[CORAL if n > 0 else TEAL for n in order["closing_backlog"]],
                           text=order["closing_backlog"].map(lambda n: f"{n:,.0f}"),
                           textposition="auto", hovertemplate="%{y}: %{x:,.0f} units<extra></extra>"))
    fig.update_layout(height=270, margin=dict(l=10, r=20, t=8, b=10),
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      font=dict(color=NAVY))
    fig.update_xaxes(title="Closing backlog (units)", tickformat=",", gridcolor="#E2E8EE")
    show(fig)
    st.dataframe(readable_summary(suppliers.sort_values("closing_backlog", ascending=False),
                                  ["supplier_id", "supplier"]),
                 hide_index=True, width="stretch")

with risk_tab:
    st.subheader("Weekly backlog by supplier and part")
    heat = plan.assign(pair=plan["supplier_id"] + " · " + plan["part_number"]).pivot(
        index="pair", columns="week", values="ending_backlog").sort_index()
    fig = go.Figure(go.Heatmap(z=heat.to_numpy(), y=heat.index.tolist(),
                              x=[pd.Timestamp(w).strftime("%d %b") for w in heat.columns],
                              colorscale=[[0, "#EDF5F4"], [.35, "#F6CE9F"], [1, "#B23E2D"]],
                              zmin=0, zmax=max(1, int(heat.max().max())),
                              colorbar=dict(title="Units"),
                              hovertemplate="%{y}<br>Week %{x}<br>Backlog: %{z:,.0f}<extra></extra>"))
    fig.update_layout(height=max(300, len(heat)*28+75), margin=dict(l=10, r=10, t=10, b=10),
                      paper_bgcolor="rgba(0,0,0,0)", font=dict(color=NAVY))
    fig.update_yaxes(autorange="reversed")
    show(fig)
    st.subheader("Part-level review priorities")
    st.dataframe(readable_summary(part_summary.sort_values(["closing_backlog", "newly_late"], ascending=False),
                                  ["supplier_id", "part_number", "component", "criticality"]),
                 hide_index=True, width="stretch")

with data_tab:
    st.subheader("Export scenario results")
    st.caption("CSV files include the current filters and scenario adjustments.")
    a,b,c = st.columns(3)
    a.download_button("Download weekly detail", plan.to_csv(index=False, date_format="%Y-%m-%d").encode("utf-8"),
                      "scenario_detail.csv", "text/csv", width="stretch")
    b.download_button("Download supplier summary", suppliers.to_csv(index=False).encode("utf-8"),
                      "supplier_summary.csv", "text/csv", width="stretch")
    comparison = pd.concat([summarize(base).assign(scenario="Baseline"),
                            summarize(plan).assign(scenario="Selected scenario")], ignore_index=True)
    c.download_button("Download baseline comparison", comparison.to_csv(index=False).encode("utf-8"),
                      "scenario_comparison.csv", "text/csv", width="stretch")
    display = plan.copy()
    display["week"] = display["week"].dt.strftime("%Y-%m-%d")
    st.dataframe(display, hide_index=True, width="stretch")

with st.expander("Model assumptions and KPI definitions"):
    st.markdown("""
- **On-time fill:** units fulfilled in the requested week / demand units. Earlier backlog is served first.
- **Closing backlog:** outstanding units at the end of the last week, not the sum of weekly backlog.
- **Capacity used:** total shipped units / total scenario capacity. Zero denominators display 0%.
- **Newly late:** current-week demand not fulfilled in that week, even if delivered later.
- Demand and capacity are dedicated to each supplier-part pair. No advance production, safety stock, capacity sharing, transport delays or opening backlog are modeled.
- The disruption applies after the general capacity adjustment for one supplier and week. Demand rounds to the nearest unit (half up); capacity rounds down.
- Fictional data and illustrative scenarios only; not a live operational or optimization system.
""")
