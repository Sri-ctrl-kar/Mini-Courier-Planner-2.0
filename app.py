"""
Mini Courier Planner 2.0 - Smart Dispatch & Route Analytics (Streamlit dashboard).

Run with:  streamlit run app.py

The dashboard is a front-end over the project's own algorithm modules in
courier_planner/ (Merge Sort, 0/1 Knapsack DP, Dijkstra, Nearest-Neighbor TSP,
2-Opt). No routing or optimisation library is used for the algorithms.
"""

import html
import json
import math
import os
import time

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from courier_planner.knapsack import dp_cell_counts, knapsack_1d_profile, solve_knapsack_1d
from courier_planner.parcels import Parcel
from courier_planner.planner import DEPOT, DispatchResult, run_dispatch
from courier_planner.pytest_runner import DEFAULT_TIMEOUT_S, run_pytest
from courier_planner.store import DATASETS, STATUSES, Workspace
from courier_planner.validation import run_all_validations, validate_route

ROOT = os.path.dirname(os.path.abspath(__file__))
WORKSPACE_PATH = os.environ.get("MCP_WORKSPACE", os.path.join(ROOT, "workspace", "workspace.json"))
RESULTS_PATH = os.path.join(ROOT, "benchmarks", "results.json")

PAGES = ["Overview Dashboard", "Parcel Management", "Smart Dispatch", "Route Planner & 2-Opt",
         "Capacity Analytics", "Delivery Manifest", "Algorithm Analytics"]

# Categorical palette validated (CVD + contrast) against the #111c33 chart surface.
C1, C2, C3, C4, C5 = "#17a9c7", "#e76624", "#9887ef", "#d28e05", "#e24d8b"
INK, INK2, GRID, SURFACE = "#e6edf7", "#9fb0cc", "#24324f", "#111c33"

st.set_page_config(page_title="Mini Courier Planner 2.0", page_icon="📦", layout="wide",
                   initial_sidebar_state="expanded")
with open(os.path.join(ROOT, "assets", "style.css"), encoding="utf-8") as _f:
    st.markdown(f"<style>{_f.read()}</style>", unsafe_allow_html=True)


# =============================================================================
# State & persistence
# =============================================================================
def load_workspace() -> Workspace:
    if os.path.exists(WORKSPACE_PATH):
        try:
            return Workspace.load(WORKSPACE_PATH)
        except (ValueError, KeyError, json.JSONDecodeError) as exc:
            st.session_state["load_error"] = f"Saved workspace could not be loaded ({exc}); using large.json."
    return Workspace.from_dataset("large")


def save_workspace() -> None:
    ws: Workspace = st.session_state.ws
    ws.save(WORKSPACE_PATH)
    st.session_state.saved_at = time.strftime("%H:%M:%S")


if "ws" not in st.session_state:
    st.session_state.ws = load_workspace()
    st.session_state.saved_at = None
ws: Workspace = st.session_state.ws


@st.cache_data(show_spinner=False)
def compute_dispatch(parcel_rows: tuple, graph_json: str, capacity: int, use_two_opt: bool) -> DispatchResult:
    parcels = [Parcel(*row) for row in parcel_rows]
    graph = {int(u): {int(v): w for v, w in n.items()} for u, n in json.loads(graph_json).items()}
    return run_dispatch(parcels, graph, capacity, use_two_opt=use_two_opt)


@st.cache_data(show_spinner=False)
def graph_layout(graph_json: str) -> dict:
    """Deterministic force-directed (Fruchterman-Reingold) layout, for drawing only."""
    graph = {int(u): [int(v) for v in n] for u, n in json.loads(graph_json).items()}
    nodes = sorted(graph)
    index = {n: i for i, n in enumerate(nodes)}
    n = len(nodes)
    adj = np.zeros((n, n))
    for u, nbrs in graph.items():
        for v in nbrs:
            adj[index[u], index[v]] = 1.0
    rng = np.random.default_rng(7)
    pos = rng.random((n, 2))
    k = 1.0 / math.sqrt(max(n, 1))
    temp = 0.1
    for _ in range(300):
        delta = pos[:, None, :] - pos[None, :, :]
        dist = np.maximum(np.linalg.norm(delta, axis=-1), 0.01)
        force = (k * k / dist ** 2 - adj * dist / k)[..., None] * delta
        disp = force.sum(axis=1)
        length = np.maximum(np.linalg.norm(disp, axis=1), 1e-9)
        pos += disp / length[:, None] * np.minimum(length, temp)[:, None]
        temp *= 0.985
    return {node: (float(pos[index[node], 0]), float(pos[index[node], 1])) for node in nodes}


@st.cache_data(show_spinner=False)
def cached_validations():
    return run_all_validations()


def graph_json_of(graph) -> str:
    return json.dumps({str(u): {str(v): w for v, w in n.items()} for u, n in graph.items()}, sort_keys=True)


# =============================================================================
# Small UI helpers
# =============================================================================
def esc(x) -> str:
    return html.escape(str(x))


def page_header(title: str, subtitle: str, chips=()) -> None:
    chip_html = "".join(f'<span class="chip {"on" if on else ""}">{esc(t)}</span>' for t, on in chips)
    st.markdown(f'<div class="page-head"><div><div class="page-title">{esc(title)}</div>'
                f'<div class="page-sub">{esc(subtitle)}</div></div><div>{chip_html}</div></div>',
                unsafe_allow_html=True)


def kpi_grid(items, cls: str = "") -> None:
    cards = []
    for label, value, unit, sub, accent in items:
        unit_html = f"<small>{esc(unit)}</small>" if unit else ""
        cards.append(f'<div class="kpi {"accent" if accent else ""}"><div class="kpi-label">{esc(label)}</div>'
                     f'<div class="kpi-value">{esc(value)}{unit_html}</div><div class="kpi-sub">{esc(sub)}</div></div>')
    st.markdown(f'<div class="kpi-grid {cls}">{"".join(cards)}</div>', unsafe_allow_html=True)


def section(title: str, note: str = "") -> None:
    st.markdown(f'<div class="section-title">{esc(title)}</div>'
                + (f'<div class="section-note">{esc(note)}</div>' if note else ""), unsafe_allow_html=True)


def style_fig(fig: go.Figure, height: int = 320, legend: bool = True) -> go.Figure:
    fig.update_layout(height=height, margin=dict(l=10, r=10, t=10, b=10), paper_bgcolor=SURFACE,
                      plot_bgcolor=SURFACE, font=dict(color=INK, size=12), showlegend=legend,
                      legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0, bgcolor="rgba(0,0,0,0)",
                                  font=dict(color=INK2)),
                      hoverlabel=dict(bgcolor="#0b1324", bordercolor=GRID, font=dict(color=INK)),
                      bargap=0.3)
    fig.update_xaxes(gridcolor=GRID, zerolinecolor=GRID, linecolor=GRID, tickfont=dict(color=INK2),
                     title_font=dict(color=INK2))
    fig.update_yaxes(gridcolor=GRID, zerolinecolor=GRID, linecolor=GRID, tickfont=dict(color=INK2),
                     title_font=dict(color=INK2))
    return fig


def show(fig: go.Figure) -> None:
    st.plotly_chart(fig, config={"displayModeBar": False}, width="stretch")


def priority_band(value: int) -> str:
    return "High (35+)" if value >= 35 else ("Medium (20-34)" if value >= 20 else "Low (<20)")


def node_label(n: int) -> str:
    return "Depot" if n == DEPOT else f"Node {n}"


def fmt_ms(ms: float) -> str:
    return f"{ms:.2f}" if ms < 100 else f"{ms:.0f}"


# =============================================================================
# Sidebar
# =============================================================================
with st.sidebar:
    st.markdown('<div class="brand"><div class="brand-mark">MCP</div><div>'
                '<div class="brand-title">Mini Courier Planner 2.0</div>'
                '<div class="brand-sub">Smart Dispatch &amp; Route Analytics</div></div></div>',
                unsafe_allow_html=True)
    st.markdown('<div class="side-label">Navigation</div>', unsafe_allow_html=True)
    page = st.radio("Navigation", PAGES, key="page", label_visibility="collapsed")

    st.markdown('<div class="side-label">Vehicle</div>', unsafe_allow_html=True)
    cap_max = max(400, ws.capacity)
    new_cap = st.slider("Vehicle capacity (kg)", min_value=5, max_value=cap_max, value=int(ws.capacity), step=5)
    if new_cap != ws.capacity:
        ws.capacity = int(new_cap)
        save_workspace()
    use_two_opt = st.toggle("Apply 2-Opt route improvement", value=st.session_state.get("two_opt", True),
                            key="two_opt")

    st.markdown('<div class="side-label">Dataset</div>', unsafe_allow_html=True)
    with st.expander(f"Active: {ws.dataset_name}", expanded=False):
        source = st.selectbox("Source", ["large", "small", "generate"],
                              format_func=lambda s: {"large": "large.json (500 parcels, 100 nodes)",
                                                     "small": "small.json (10 parcels, 8 nodes)",
                                                     "generate": "Generate reproducible dataset"}[s])
        if source == "generate":
            g1, g2 = st.columns(2)
            gen_n = g1.number_input("Parcels", 1, 2000, 120, step=10)
            gen_v = g2.number_input("Nodes", 3, 300, 40, step=5)
            gen_w = g1.number_input("Capacity", 5, 400, 100, step=5)
            gen_seed = g2.number_input("Seed", 0, 10_000, 42)
        if st.button("Load dataset (replaces workspace)", width="stretch"):
            if source == "generate":
                st.session_state.ws = Workspace.generated(int(gen_n), int(gen_v), int(gen_w), int(gen_seed))
            else:
                st.session_state.ws = Workspace.from_dataset(source)
            st.session_state.ws.activity = ws.activity
            ws = st.session_state.ws
            save_workspace()
            st.rerun()
    st.markdown(f'<div class="side-foot">Workspace: <code>workspace/workspace.json</code><br>'
                f'{len(ws.parcels)} parcels · {len(ws.graph)} nodes · '
                f'{"saved " + st.session_state.saved_at if st.session_state.saved_at else "loaded from disk"}<br>'
                f'Srikar Rayaprolu · ETCCDA302</div>', unsafe_allow_html=True)

if st.session_state.get("load_error"):
    st.warning(st.session_state.pop("load_error"))

# =============================================================================
# Run the dispatch pipeline (cached on inputs)
# =============================================================================
graph_json = graph_json_of(ws.graph)
candidates = ws.dispatchable()
try:
    result = compute_dispatch(tuple((p.id, p.weight, p.value, p.deadline, p.dest_node) for p in candidates),
                              graph_json, int(ws.capacity), bool(use_two_opt))
except ValueError as exc:
    st.error(f"Dispatch could not be computed: {exc}")
    st.stop()

signature = [ws.dataset_name, len(candidates), ws.capacity, bool(use_two_opt), result.total_value, result.distance]
if not ws.activity or ws.activity[0].get("signature") != signature:
    ws.log_dispatch({"signature": signature, "dataset": ws.dataset_name, "considered": len(candidates),
                     "capacity": ws.capacity, "selected": len(result.selected), "priority": result.total_value,
                     "weight": result.total_weight, "stops": len(result.dest_nodes),
                     "distance": result.distance, "two_opt": bool(use_two_opt),
                     "time_ms": round(result.total_time_ms, 2)})
    save_workspace()

selected_ids = {p.id for p in result.selected}


def effective_status(pid: int) -> str:
    stored = ws.status.get(pid, "Pending")
    if stored == "Pending" and pid in selected_ids:
        return "Loaded"
    return stored


# =============================================================================
# Pages
# =============================================================================
def page_overview() -> None:
    page_header("Overview Dashboard", "Live summary of the current dispatch plan",
                [(ws.dataset_name, False), ("2-Opt on" if use_two_opt else "2-Opt off", use_two_opt)])
    kpi_grid([
        ("Total Parcels", f"{len(ws.parcels)}", "", f"{len(candidates)} awaiting dispatch", False),
        ("Selected Parcels", f"{len(result.selected)}", "", "chosen by 0/1 Knapsack DP", True),
        ("Vehicle Utilization", f"{result.utilization * 100:.1f}", "%", f"{result.total_weight} / {ws.capacity} kg",
         False),
        ("Total Route Distance", f"{result.distance}", "km", f"{len(result.dest_nodes)} delivery stops", False),
        ("Total Priority Score", f"{result.total_value}", "pts", "optimal for this capacity", False),
        ("Algorithm Execution Time", fmt_ms(result.total_time_ms), "ms", "sort + DP + Dijkstra + TSP", False),
    ])

    c1, c2 = st.columns(2)
    with c1:
        section("Parcel priority distribution", "All parcels by priority band, split by dispatch decision")
        bands = ["Low (<20)", "Medium (20-34)", "High (35+)"]
        sel = [sum(1 for p in result.selected if priority_band(p.value) == b) for b in bands]
        tot = [sum(1 for p in ws.parcels if priority_band(p.value) == b) for b in bands]
        fig = go.Figure([
            go.Bar(name="Selected for this vehicle", y=bands, x=sel, orientation="h", marker_color=C1,
                   hovertemplate="%{y}: %{x} selected<extra></extra>"),
            go.Bar(name="Not selected", y=bands, x=[t - s for t, s in zip(tot, sel)], orientation="h",
                   marker_color=C3, hovertemplate="%{y}: %{x} not selected<extra></extra>"),
        ])
        fig.update_layout(barmode="stack")
        fig.update_xaxes(title="Parcels")
        show(style_fig(fig, 260))
    with c2:
        section("Delivery status distribution", "Loaded = selected for the current vehicle")
        order = ["Loaded", "Pending", "Out for Delivery", "Delivered"]
        counts = pd.Series([effective_status(p.id) for p in ws.parcels]).value_counts()
        vals = [int(counts.get(s, 0)) for s in order]
        fig = go.Figure(go.Bar(x=order, y=vals, marker_color=[C1, C3, C4, C2], text=vals, textposition="outside",
                               textfont=dict(color=INK), hovertemplate="%{x}: %{y}<extra></extra>",
                               cliponaxis=False))
        fig.update_yaxes(title="Parcels")
        show(style_fig(fig, 260, legend=False))

    c3, c4 = st.columns([1, 1.25])
    with c3:
        section("Active dispatch summary")
        route = " → ".join(node_label(n) for n in result.tour)
        if len(route) > 150:
            route = route[:150].rsplit(" → ", 1)[0] + " → … → Depot"
        saving = (f"{result.two_opt_saving} km ({result.two_opt_saving / result.nn_distance * 100:.1f}%)"
                  if use_two_opt and result.nn_distance else ("0 km" if use_two_opt else "disabled"))
        st.markdown(
            f'<div class="card"><div class="kv">'
            f'<span>Status</span><span>Ready for dispatch</span>'
            f'<span>Parcels loaded</span><span>{len(result.selected)} of {len(candidates)}</span>'
            f'<span>Payload</span><span>{result.total_weight} / {ws.capacity} kg</span>'
            f'<span>Remaining capacity</span><span>{ws.capacity - result.total_weight} kg</span>'
            f'<span>Delivery stops</span><span>{len(result.dest_nodes)}</span>'
            f'<span>Nearest-Neighbor distance</span><span>{result.nn_distance} km</span>'
            f'<span>2-Opt saving</span><span>{saving}</span>'
            f'</div><div class="route-line">{esc(route)}</div></div>', unsafe_allow_html=True)
    with c4:
        section("Recent dispatch activity")
        rows = [{"Time": a["time"], "Dataset": a["dataset"].split(" (")[0], "Capacity (kg)": a["capacity"],
                 "Selected": a["selected"], "Priority": a["priority"], "Distance (km)": a["distance"],
                 "2-Opt": "On" if a.get("two_opt") else "Off"} for a in ws.activity[:6]]
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch", height=38 + 35 * max(1, len(rows)))


def parcel_frame(parcels) -> pd.DataFrame:
    return pd.DataFrame([{"ID": p.id, "Weight (kg)": p.weight, "Priority": p.value, "Deadline": p.deadline,
                          "Destination": p.dest_node, "Band": priority_band(p.value),
                          "Status": effective_status(p.id)} for p in parcels])


def page_parcels() -> None:
    page_header("Parcel Management", "Create, edit and delete parcels - every change is validated and saved to JSON",
                [(f"{len(ws.parcels)} parcels", False), (f"{len(ws.graph) - 1} delivery nodes", False)])
    if st.session_state.get("flash"):
        kind, msg = st.session_state.pop("flash")
        (st.success if kind == "ok" else st.error)(msg)

    tab_inv, tab_add, tab_edit = st.tabs(["Inventory", "Add parcel", "Edit / delete"])
    with tab_inv:
        f1, f2, f3, f4 = st.columns([1.2, 1.2, 1.2, 1])
        query = f1.text_input("Search by ID or destination", placeholder="e.g. 42")
        band = f2.selectbox("Priority band", ["All", "High (35+)", "Medium (20-34)", "Low (<20)"])
        status = f3.selectbox("Status", ["All", "Loaded", "Pending", "Out for Delivery", "Delivered"])
        df = parcel_frame(ws.parcels)
        if query.strip():
            q = query.strip()
            df = df[(df["ID"].astype(str) == q) | (df["Destination"].astype(str) == q)]
        if band != "All":
            df = df[df["Band"] == band]
        if status != "All":
            df = df[df["Status"] == status]
        with f4:
            st.markdown("<div style='height:1.75rem'></div>", unsafe_allow_html=True)
            st.download_button("Export CSV", ws.parcels_csv(), "parcels.csv", "text/csv", width="stretch")
        st.dataframe(df, hide_index=True, width="stretch", height=430, column_config={
            "Weight (kg)": st.column_config.ProgressColumn("Weight (kg)", min_value=0,
                                                          max_value=max([p.weight for p in ws.parcels] + [1]),
                                                          format="%d kg"),
            "Priority": st.column_config.NumberColumn("Priority", format="%d pts")})
        st.caption(f"Showing {len(df)} of {len(ws.parcels)} parcels · persisted to workspace/workspace.json")

    with tab_add:
        with st.form("add_parcel", clear_on_submit=False):
            a1, a2, a3, a4, a5 = st.columns(5)
            pid = a1.number_input("Parcel ID", min_value=1, value=ws.next_id(), step=1)
            weight = a2.number_input("Weight (kg)", min_value=1, max_value=1000, value=5, step=1)
            value = a3.number_input("Priority", min_value=0, max_value=1000, value=25, step=1)
            deadline = a4.number_input("Deadline slot", min_value=1, max_value=100, value=3, step=1)
            dest = a5.selectbox("Destination node", sorted(n for n in ws.graph if n != DEPOT))
            if st.form_submit_button("Add parcel", type="primary"):
                try:
                    ws.add_parcel(Parcel(int(pid), int(weight), int(value), int(deadline), int(dest)))
                    save_workspace()
                    st.session_state.flash = ("ok", f"Parcel {int(pid)} added and saved.")
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))

    with tab_edit:
        if not ws.parcels:
            st.info("No parcels in the workspace.")
        else:
            ids = [p.id for p in ws.parcels]
            target = st.selectbox("Parcel", ids, format_func=lambda i: f"P#{i}")
            p = ws.get(target)
            with st.form(f"edit_{target}"):
                e1, e2, e3, e4, e5 = st.columns(5)
                nid = e1.number_input("Parcel ID", min_value=1, value=p.id, step=1)
                nw = e2.number_input("Weight (kg)", min_value=1, max_value=1000, value=p.weight, step=1)
                nv = e3.number_input("Priority", min_value=0, max_value=1000, value=p.value, step=1)
                nd = e4.number_input("Deadline slot", min_value=1, max_value=100, value=p.deadline, step=1)
                nodes = sorted(n for n in ws.graph if n != DEPOT)
                nn = e5.selectbox("Destination node", nodes, index=nodes.index(p.dest_node))
                b1, b2 = st.columns([1, 6])
                save_clicked = b1.form_submit_button("Save changes", type="primary")
                delete_clicked = b2.form_submit_button("Delete parcel")
            if save_clicked:
                try:
                    ws.update_parcel(target, Parcel(int(nid), int(nw), int(nv), int(nd), int(nn)))
                    save_workspace()
                    st.session_state.flash = ("ok", f"Parcel {target} updated and saved.")
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))
            if delete_clicked:
                ws.delete_parcel(target)
                save_workspace()
                st.session_state.flash = ("ok", f"Parcel {target} deleted.")
                st.rerun()


def pipeline_steps() -> None:
    t = result.timings_ms
    steps = [("01", "Merge Sort", f"deadline ↑, priority ↓ · {fmt_ms(t['Merge Sort'])} ms", True),
             ("02", "0/1 Knapsack DP", f"{len(result.selected)} parcels · {fmt_ms(t['0/1 Knapsack (2D DP)'])} ms",
              True),
             ("03", "Dijkstra", f"{len(result.dest_nodes) + 1} sources · {fmt_ms(t['Dijkstra'])} ms", True),
             ("04", "Nearest-Neighbor", f"{result.nn_distance} km · {fmt_ms(t['Nearest-Neighbor TSP'])} ms", True),
             ("05", "2-Opt", (f"{result.distance} km · {fmt_ms(t['2-Opt'])} ms" if use_two_opt else "disabled"),
              use_two_opt)]
    st.markdown('<div class="steps">' + "".join(
        f'<div class="step {"" if on else "off"}"><div class="step-n">STAGE {n}</div><div class="step-t">{esc(a)}</div>'
        f'<div class="step-d">{esc(d)}</div></div>' for n, a, d, on in steps) + "</div>", unsafe_allow_html=True)


def page_dispatch() -> None:
    page_header("Smart Dispatch", "Merge Sort orders the queue; 0/1 Knapsack DP selects the optimal load",
                [(f"W = {ws.capacity} kg", True), (f"N = {len(candidates)}", False)])
    pipeline_steps()
    kpi_grid([
        ("Parcels considered", len(candidates), "", "status = Pending", False),
        ("Selected", len(result.selected), "", f"{len(result.rejected)} left for next vehicle", True),
        ("Priority captured", result.total_value, "pts",
         f"{result.total_value / max(1, sum(p.value for p in candidates)) * 100:.1f}% of all pending priority", False),
        ("Payload", result.total_weight, "kg", f"{result.utilization * 100:.1f}% of capacity", False),
    ], "four")

    c1, c2 = st.columns([1.05, 1])
    with c1:
        section("Merge-sorted dispatch queue", "Primary key: deadline ascending · secondary: priority descending")
        rows = [{"Rank": i, "ID": p.id, "Deadline": p.deadline, "Priority": p.value, "Weight (kg)": p.weight,
                 "Destination": p.dest_node, "Loaded": p.id in selected_ids}
                for i, p in enumerate(result.sorted_parcels, start=1)]
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch", height=360,
                     column_config={"Loaded": st.column_config.CheckboxColumn("Loaded")})
    with c2:
        section("Knapsack decision: weight vs priority", "Each dot is a parcel; jitter added for visibility")
        rng = np.random.default_rng(1)
        fig = go.Figure()
        for name, group, color in [("Not selected", result.rejected, C3), ("Selected", result.selected, C1)]:
            if not group:
                continue
            fig.add_trace(go.Scatter(
                x=[p.weight + rng.uniform(-0.18, 0.18) for p in group], y=[p.value for p in group], mode="markers",
                name=name, marker=dict(size=8, color=color, opacity=0.85, line=dict(width=1, color=SURFACE)),
                customdata=[[p.id, p.weight, p.deadline] for p in group],
                hovertemplate="P#%{customdata[0]}<br>%{customdata[1]} kg · %{y} pts · deadline %{customdata[2]}"
                              "<extra>" + name + "</extra>"))
        fig.update_xaxes(title="Weight (kg)")
        fig.update_yaxes(title="Priority (pts)")
        show(style_fig(fig, 360))

    section("Dynamic programming table DP[i][w]",
            "DP[i][w] = max(DP[i-1][w], DP[i-1][w - wᵢ] + vᵢ) · rows = parcels in sorted order, columns = capacity")
    dp = result.dp_table
    if dp is not None and len(dp) > 1:
        fig = go.Figure(go.Heatmap(z=dp, colorscale=[[0, "#0b1324"], [0.5, "#0f6f86"], [1, "#7fe3f5"]],
                                   colorbar=dict(title="pts", tickfont=dict(color=INK2)),
                                   hovertemplate="items i=%{y}, capacity w=%{x}<br>DP = %{z} pts<extra></extra>"))
        fig.update_xaxes(title="Capacity w (kg)")
        fig.update_yaxes(title="Items considered i", autorange="reversed")
        show(style_fig(fig, 300, legend=False))
        cells_2d, cells_1d = dp_cell_counts(len(candidates), ws.capacity)
        st.caption(f"Table size: {len(dp)} × {len(dp[0])} = {cells_2d:,} cells (O(N·W) memory). "
                   f"Optimal value DP[N][W] = {dp[-1][-1]} pts. A 1D rolling array would need only {cells_1d:,} cells "
                   f"but cannot reconstruct which parcels were chosen.")
    else:
        st.info("No pending parcels - the DP table is empty.")


def route_figure(tour, full_path, title_color, layout_pos, show_all_edges=True) -> go.Figure:
    fig = go.Figure()
    if show_all_edges:
        ex, ey = [], []
        for u, nbrs in ws.graph.items():
            for v in nbrs:
                if u < v:
                    ex += [layout_pos[u][0], layout_pos[v][0], None]
                    ey += [layout_pos[u][1], layout_pos[v][1], None]
        fig.add_trace(go.Scatter(x=ex, y=ey, mode="lines", line=dict(color="rgba(159,176,204,0.07)", width=1),
                                 hoverinfo="skip", name="Road network"))
    rx = [layout_pos[n][0] for n in full_path]
    ry = [layout_pos[n][1] for n in full_path]
    fig.add_trace(go.Scatter(x=rx, y=ry, mode="lines", line=dict(color=title_color, width=1.7),
                             hoverinfo="skip", name="Driven road path"))
    others = [n for n in ws.graph if n not in set(tour)]
    fig.add_trace(go.Scatter(x=[layout_pos[n][0] for n in others], y=[layout_pos[n][1] for n in others],
                             mode="markers", marker=dict(size=5, color="#3a4b6e"), name="Junction",
                             text=[f"Node {n}" for n in others], hovertemplate="%{text}<extra></extra>"))
    stops = tour[1:-1]
    fig.add_trace(go.Scatter(x=[layout_pos[n][0] for n in stops], y=[layout_pos[n][1] for n in stops],
                             mode="markers+text" if len(stops) <= 25 else "markers",
                             marker=dict(size=9, color=C4, line=dict(width=1.5, color=SURFACE)),
                             text=[str(i) for i in range(1, len(stops) + 1)], textposition="top center",
                             textfont=dict(color=INK, size=10), name="Delivery stop (visit order)",
                             customdata=[[i, n] for i, n in enumerate(stops, start=1)],
                             hovertemplate="Stop %{customdata[0]}: Node %{customdata[1]}<extra></extra>"))
    fig.add_trace(go.Scatter(x=[layout_pos[DEPOT][0]], y=[layout_pos[DEPOT][1]], mode="markers+text",
                             marker=dict(size=17, color=C2, symbol="square", line=dict(width=2, color=SURFACE)),
                             text=["Depot"], textposition="bottom center", textfont=dict(color=INK),
                             name="Depot", hovertemplate="Depot (node 0)<extra></extra>"))
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False, scaleanchor="x")
    return style_fig(fig, 430)


def page_route() -> None:
    page_header("Route Planner & 2-Opt", "Dijkstra shortest paths → Nearest-Neighbor tour → 2-Opt local search",
                [(f"{len(result.dest_nodes)} stops", False), ("2-Opt on" if use_two_opt else "2-Opt off", use_two_opt)])
    saving = result.two_opt_saving
    pct = saving / result.nn_distance * 100 if result.nn_distance else 0.0
    kpi_grid([
        ("Nearest-Neighbor", result.nn_distance, "km", "greedy construction", False),
        ("Final route", result.distance, "km", "after 2-Opt" if use_two_opt else "2-Opt disabled", True),
        ("2-Opt improvement", saving if use_two_opt else "–", "km" if use_two_opt else "",
         (f"{pct:.1f}% shorter" if saving else "no improving move found") if use_two_opt else "enable in sidebar",
         False),
        ("2-Opt moves", result.two_opt_moves if use_two_opt else "–", "", "accepted segment reversals", False),
        ("Road segments", max(0, len(result.full_path) - 1), "", "edges in the expanded path", False),
    ], "five")

    pos = graph_layout(graph_json)
    if use_two_opt:
        c1, c2 = st.columns(2)
        with c1:
            section(f"Nearest-Neighbor route · {result.nn_distance} km")
            from courier_planner.tsp import expand_route
            show(route_figure(result.nn_tour, expand_route(result.nn_tour, result.path_matrix), C3, pos))
        with c2:
            section(f"After 2-Opt · {result.distance} km")
            show(route_figure(result.tour, result.full_path, C1, pos))
    else:
        section(f"Nearest-Neighbor route · {result.nn_distance} km")
        show(route_figure(result.tour, result.full_path, C1, pos))
    st.caption("Schematic force-directed layout of the road graph (positions are for drawing only; "
               "distances come from edge weights). Numbers give the visiting order.")

    section("Leg-by-leg plan", "Each leg follows the Dijkstra shortest path between consecutive stops")
    rows, cum = [], 0
    for i, (u, v) in enumerate(zip(result.tour, result.tour[1:]), start=1):
        d = result.dist_matrix[u][v]
        cum += d
        rows.append({"Leg": i, "From": node_label(u), "To": node_label(v), "Distance (km)": d, "Cumulative (km)": cum,
                     "Road path": " → ".join(str(n) for n in result.path_matrix[u][v])})
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch", height=280)


def page_capacity() -> None:
    page_header("Capacity Analytics", "How vehicle capacity limits the achievable priority",
                [(f"W = {ws.capacity} kg", True)])
    pending_weight = sum(p.weight for p in candidates)
    kpi_grid([
        ("Utilization", f"{result.utilization * 100:.1f}", "%", f"{result.total_weight} of {ws.capacity} kg", True),
        ("Remaining capacity", ws.capacity - result.total_weight, "kg", "unused payload", False),
        ("Pending demand", pending_weight, "kg", f"{pending_weight / max(1, ws.capacity):.1f}× vehicle capacity",
         False),
        ("Priority density", f"{result.total_value / max(1, result.total_weight):.2f}", "pts/kg",
         "of the loaded cargo", False),
    ], "four")

    max_w = max(ws.capacity * 2, 50)
    profile = knapsack_1d_profile(candidates, max_w)
    c1, c2 = st.columns([1.35, 1])
    with c1:
        section("Optimal priority vs vehicle capacity",
                f"Every point is an exact optimum; one 1D-DP pass computes all capacities 0..{max_w} kg")
        fig = go.Figure(go.Scatter(x=list(range(max_w + 1)), y=profile, mode="lines", line=dict(color=C1, width=2),
                                   name="Optimal priority", hovertemplate="W=%{x} kg → %{y} pts<extra></extra>"))
        fig.add_vline(x=ws.capacity, line=dict(color=C2, width=2, dash="dash"))
        fig.add_annotation(x=ws.capacity, y=profile[ws.capacity], text=f"current W={ws.capacity} kg: "
                           f"{profile[ws.capacity]} pts", showarrow=True, arrowcolor=C2, font=dict(color=INK),
                           bgcolor="#0b1324", ax=-110, ay=-70)
        fig.update_xaxes(title="Vehicle capacity W (kg)")
        fig.update_yaxes(title="Optimal total priority (pts)")
        show(style_fig(fig, 340, legend=False))
    with c2:
        section("Payload by delivery deadline", "Weight loaded vs left behind per deadline slot")
        slots = sorted({p.deadline for p in candidates})
        fig = go.Figure([
            go.Bar(name="Loaded", x=slots, y=[sum(p.weight for p in result.selected if p.deadline == s) for s in slots],
                   marker_color=C1, hovertemplate="Deadline %{x}: %{y} kg loaded<extra></extra>"),
            go.Bar(name="Not loaded", x=slots,
                   y=[sum(p.weight for p in result.rejected if p.deadline == s) for s in slots],
                   marker_color=C3, hovertemplate="Deadline %{x}: %{y} kg not loaded<extra></extra>"),
        ])
        fig.update_layout(barmode="stack")
        fig.update_xaxes(title="Deadline slot", dtick=1)
        fig.update_yaxes(title="Weight (kg)")
        show(style_fig(fig, 340))

    section("What-if capacity table", "Marginal priority gained by adding capacity (from the same 1D-DP profile)")
    steps = sorted({max(5, ws.capacity + d) for d in (-50, -25, 0, 25, 50, 100)} & set(range(max_w + 1)))
    rows = [{"Capacity (kg)": w, "Optimal priority (pts)": profile[w],
             "Change vs current (pts)": profile[w] - profile[ws.capacity],
             "Priority per kg": round(profile[w] / w, 2)} for w in steps]
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")


def manifest_rows():
    by_node = {}
    for p in result.selected:
        by_node.setdefault(p.dest_node, []).append(p)
    rows, cum = [], 0
    for i, (u, v) in enumerate(zip(result.tour, result.tour[1:]), start=1):
        cum += result.dist_matrix[u][v]
        if v == DEPOT:
            continue
        ps = by_node.get(v, [])
        rows.append({"Stop": i, "Node": v, "Parcels": ", ".join(f"P#{p.id}" for p in ps), "Count": len(ps),
                     "Weight (kg)": sum(p.weight for p in ps), "Priority": sum(p.value for p in ps),
                     "Earliest deadline": min(p.deadline for p in ps) if ps else None,
                     "Leg (km)": result.dist_matrix[u][v], "Cumulative (km)": cum,
                     "Status": ", ".join(sorted({effective_status(p.id) for p in ps}))})
    return rows


def page_manifest() -> None:
    page_header("Delivery Manifest", "Stop-by-stop loading list for the driver, in route order",
                [(f"{len(result.selected)} parcels", False), (f"{result.distance} km", True)])
    rows = manifest_rows()
    df = pd.DataFrame(rows)
    st.dataframe(df, hide_index=True, width="stretch", height=420, column_config={
        "Weight (kg)": st.column_config.NumberColumn(format="%d kg"),
        "Priority": st.column_config.NumberColumn(format="%d pts")})
    st.caption(f"Return to depot: {result.dist_matrix[result.tour[-2]][DEPOT] if len(result.tour) > 2 else 0} km · "
               f"total {result.distance} km · {result.total_weight} kg · {result.total_value} pts")

    c1, c2 = st.columns(2)
    with c1:
        section("Update delivery status", "Statuses are saved in the workspace JSON")
        b1, b2, b3 = st.columns(3)
        if b1.button("Dispatch loaded", width="stretch", disabled=not result.selected):
            ws.set_status([p.id for p in result.selected], "Out for Delivery")
            save_workspace(); st.rerun()
        on_road = [pid for pid, s in ws.status.items() if s == "Out for Delivery"]
        if b2.button(f"Mark {len(on_road)} as Delivered", width="stretch", disabled=not on_road):
            ws.set_status(on_road, "Delivered")
            save_workspace(); st.rerun()
        if b3.button("Reset all to Pending", width="stretch"):
            ws.set_status([p.id for p in ws.parcels], "Pending")
            save_workspace(); st.rerun()
    with c2:
        section("Export", "Manifest CSV, full parcel list and the complete workspace")
        e1, e2, e3 = st.columns(3)
        e1.download_button("Manifest CSV", df.to_csv(index=False), "delivery_manifest.csv", "text/csv",
                           width="stretch")
        e2.download_button("Parcels CSV", ws.parcels_csv(), "parcels.csv", "text/csv", width="stretch")
        e3.download_button("Workspace JSON", ws.export_json(), "workspace.json", "application/json",
                           width="stretch")


COMPLEXITY = pd.DataFrame([
    ["Merge Sort", "Divide & conquer", "O(N log N)", "O(N)", "Orders parcels by deadline, then priority"],
    ["0/1 Knapsack (2D DP)", "Dynamic programming", "O(N·W)", "O(N·W)", "Optimal load + reconstruction"],
    ["0/1 Knapsack (1D DP)", "Dynamic programming", "O(N·W)", "O(W)", "Optimal value only (no reconstruction)"],
    ["Dijkstra (binary heap)", "Greedy", "O((V+E) log V)", "O(V)", "Shortest paths, run from K+1 sources"],
    ["Nearest-Neighbor TSP", "Greedy heuristic", "O(K²)", "O(K)", "Initial tour, not guaranteed optimal"],
    ["2-Opt", "Local search", "O(K²) per pass", "O(K)", "Never lengthens the tour; local optimum"],
], columns=["Algorithm", "Paradigm", "Time", "Space", "Role"])


def load_benchmarks():
    if os.path.exists(RESULTS_PATH):
        with open(RESULTS_PATH, encoding="utf-8") as f:
            return json.load(f)
    return None


def page_analytics() -> None:
    page_header("Algorithm Analytics", "Complexity, measured performance and correctness validation",
                [("time.perf_counter()", False)])
    tab_perf, tab_val = st.tabs(["Complexity & Performance", "Algorithm Validation"])
    with tab_perf:
        section("Complexity summary", "N parcels · W capacity · V nodes · E edges · K delivery stops")
        st.dataframe(COMPLEXITY, hide_index=True, width="stretch", height=250, column_config={
            "Algorithm": st.column_config.TextColumn(width="medium"),
            "Role": st.column_config.TextColumn(width="large")})
        bench = load_benchmarks()
        if bench is None:
            st.info("No stored benchmark results yet. Run `python -m courier_planner.benchmark` to create "
                    "benchmarks/results.json.")
            section("Current dispatch: stage timings", "Single measured run of the live pipeline (time.perf_counter)")
            names = list(result.timings_ms)
            vals = [result.timings_ms[n] for n in names]
            fig = go.Figure(go.Bar(y=names, x=vals, orientation="h", marker_color=C1,
                                   text=[f"{v:.2f} ms" for v in vals], textposition="outside",
                                   textfont=dict(color=INK), cliponaxis=False,
                                   hovertemplate="%{y}: %{x:.3f} ms<extra></extra>"))
            fig.update_xaxes(title="ms", range=[0, max(vals + [0.01]) * 1.25])
            fig.update_yaxes(autorange="reversed")
            show(style_fig(fig, 240, legend=False))
            return
        m = bench["methodology"]
        section("Comparative benchmarks",
                f"Measured {bench['generated_at']} · Python {bench['environment']['python']} · "
                f"{m['trials']} timed trials after {m['warmup_calls']} warm-up · dataset generation excluded "
                f"from timing · built-in sorted() is a baseline only")
        b1, b2 = st.columns(2)
        with b1:
            rows = bench["sorting"]
            fig = go.Figure()
            for name, color in [("Custom Merge Sort", C1), ("Built-in sorted() baseline", C2)]:
                rs = [r for r in rows if r["algorithm"] == name]
                fig.add_trace(go.Scatter(x=[r["n"] for r in rs], y=[r["median_ms"] for r in rs], name=name,
                                         mode="lines+markers", line=dict(color=color, width=2), marker=dict(size=8),
                                         hovertemplate="N=%{x}: %{y:.3f} ms<extra>" + name + "</extra>"))
            fig.update_xaxes(title="Parcels N"); fig.update_yaxes(title="Median time (ms)")
            st.markdown("**A. Merge Sort vs built-in baseline**")
            show(style_fig(fig, 270))
        with b2:
            rows = bench["knapsack"]
            labels = [f"{r['n']}×{r['capacity']}" for r in rows if r["algorithm"] == "2D Knapsack DP"]
            fig = go.Figure()
            for name, color in [("2D Knapsack DP", C1), ("1D Knapsack DP", C2)]:
                rs = [r for r in rows if r["algorithm"] == name]
                fig.add_trace(go.Bar(x=labels, y=[r["median_ms"] for r in rs], name=name, marker_color=color,
                                     customdata=[[r["dp_cells"], r["peak_kib"]] for r in rs],
                                     hovertemplate="%{x}: %{y:.3f} ms<br>%{customdata[0]:,} cells · "
                                                   "peak %{customdata[1]:.1f} KiB<extra>" + name + "</extra>"))
            fig.update_xaxes(title="Instance N×W"); fig.update_yaxes(title="Median time (ms)")
            st.markdown("**B. 2D vs 1D Knapsack (time; hover for memory)**")
            show(style_fig(fig, 270))
        b3, b4 = st.columns(2)
        with b3:
            rows = bench["routing"]
            fig = go.Figure()
            for name, color in [("Nearest-Neighbor", C1), ("Nearest-Neighbor + 2-Opt", C2)]:
                rs = [r for r in rows if r["algorithm"] == name]
                fig.add_trace(go.Scatter(x=[r["stops"] for r in rs], y=[r["distance"] for r in rs], name=name,
                                         mode="lines+markers", line=dict(color=color, width=2), marker=dict(size=8),
                                         hovertemplate="K=%{x}: %{y} km<extra>" + name + "</extra>"))
            fig.update_xaxes(title="Delivery stops K"); fig.update_yaxes(title="Route distance (km)")
            st.markdown("**C. Nearest-Neighbor vs NN + 2-Opt (route distance)**")
            show(style_fig(fig, 270))
        with b4:
            rows = bench["dijkstra"]
            fig = go.Figure(go.Scatter(x=[r["nodes"] for r in rows], y=[r["median_ms"] for r in rows],
                                       mode="lines+markers", line=dict(color=C1, width=2), marker=dict(size=8),
                                       customdata=[r["edges"] for r in rows], name="Dijkstra",
                                       hovertemplate="V=%{x}, E=%{customdata}: %{y:.3f} ms<extra></extra>"))
            fig.update_xaxes(title="Nodes V (E ≈ 4V)"); fig.update_yaxes(title="Median time (ms)")
            st.markdown("**D. Dijkstra across graph sizes**")
            show(style_fig(fig, 270, legend=False))
        section("Current dispatch: stage timings", "Single measured run of the live pipeline (time.perf_counter)")
        names = list(result.timings_ms)
        vals = [result.timings_ms[n] for n in names]
        fig = go.Figure(go.Bar(y=names, x=vals, orientation="h", marker_color=C1,
                               text=[f"{v:.2f} ms" for v in vals], textposition="outside",
                               textfont=dict(color=INK), cliponaxis=False,
                               hovertemplate="%{y}: %{x:.3f} ms<extra></extra>"))
        fig.update_xaxes(title="ms", range=[0, max(vals + [0.01]) * 1.25])
        fig.update_yaxes(autorange="reversed")
        show(style_fig(fig, 240, legend=False))
        with st.expander("Benchmark data table"):
            for key in ("sorting", "knapsack", "routing", "dijkstra"):
                st.dataframe(pd.DataFrame(bench[key]), hide_index=True, width="stretch")

    with tab_val:
        render_validation()


def system_header(title: str, note: str, chip: str) -> None:
    st.markdown(f'<div class="sys-head"><div><div class="sys-title">{esc(title)}</div>'
                f'<div class="section-note">{esc(note)}</div></div><span class="chip on">{esc(chip)}</span></div>',
                unsafe_allow_html=True)


def render_pytest_section() -> None:
    """Automated pytest suite: executed only when the user clicks the button."""
    system_header("Automated Pytest Results",
                  "Developer test suite in tests/, executed with pytest in a separate process. "
                  "It runs only when you click the button - never automatically on page load.",
                  "pytest · tests/")
    b1, b2 = st.columns([1, 4])
    clicked = b1.button("Run Pytest Tests", type="primary", width="stretch")
    if clicked:
        with st.spinner("Running the pytest suite…"):
            st.session_state.pytest_result = run_pytest(ROOT, "tests", timeout_s=DEFAULT_TIMEOUT_S)
    res = st.session_state.get("pytest_result")
    if res is None:
        b2.markdown('<div class="section-note" style="padding-top:0.55rem">Not run yet in this session. '
                    'Results are read from pytest\'s own report.</div>', unsafe_allow_html=True)
        return
    b2.markdown(f'<div class="section-note" style="padding-top:0.55rem">Last run: {esc(res["timestamp"])} · '
                f'<code>{esc(res.get("command", "python -m pytest tests"))}</code></div>', unsafe_allow_html=True)

    status = res["status"]
    if status == "passed":
        cls, badge, text = "", "ALL TESTS PASSED", f'{res["passed"]} of {res["total"]} pytest tests passed.'
    elif status == "failed":
        cls, badge, text = "fail", "SOME TESTS FAILED", f'{res["failed"]} of {res["total"]} pytest tests failed.'
    else:
        cls, badge, text = "fail", "TEST EXECUTION ERROR", res.get("message") or "pytest did not complete."
    if res.get("summary"):
        text += f' pytest console summary: “{res["summary"]}”'
    st.markdown(f'<div class="val-banner {cls}"><span class="badge {"pass" if status == "passed" else "fail"}">'
                f'{badge}</span><span>{esc(text)}</span></div>', unsafe_allow_html=True)

    dur = res.get("duration_s")
    kpi_grid([("Total Tests", res["total"], "", "collected by pytest", False),
              ("Passed", res["passed"], "", "this run", status == "passed"),
              ("Failed", res["failed"], "", f'incl. {res["errors"]} errors' if res["errors"] else "failures + errors",
               False),
              ("Skipped", res["skipped"], "", "marked skip / xfail", False),
              ("Execution Time", f"{dur:.2f}" if dur is not None else "–", "s",
               f'JUnit report time · {res["wall_s"]:.1f} s wall clock' if res.get("wall_s") is not None else "",
               False)], "five")

    if res["problems"]:
        section("Failed tests", "Test name and the first line of each failure or error")
        st.dataframe(pd.DataFrame([{"Test": p_["test"], "Type": p_["kind"], "Error summary": p_["message"]}
                                   for p_ in res["problems"]]), hide_index=True, width="stretch")
    with st.expander("Detailed pytest output"):
        st.code(res["output"] or "(no output captured)", language="text")


def render_validation() -> None:
    render_pytest_section()
    system_header("Application Validation Checks",
                  "Algorithm correctness checks in courier_planner/validation.py, executed by the application "
                  "itself against independent references. Separate from the pytest suite above.",
                  "validation.py · runs on tab open")
    reports = cached_validations()
    total = sum(r.total for r in reports)
    passed = sum(r.passed for r in reports)
    failed = total - passed
    t_ms = sum(r.time_ms for r in reports)
    ok = failed == 0
    st.markdown(f'<div class="val-banner {"" if ok else "fail"}"><span class="badge {"pass" if ok else "fail"}">'
                f'{"ALL PASSED" if ok else "FAILURES"}</span><span>{passed} of {total} checks passed across '
                f'{len(reports)} validation suites. Inputs are reproducible (fixed seeds); every check executes the '
                f'project\'s own implementations against an independent reference.</span></div>',
                unsafe_allow_html=True)
    kpi_grid([("Validation checks", total, "", f"{len(reports)} validation suites", False),
              ("Passed", passed, "", "verified this session", True),
              ("Failed", failed, "", "must be 0", False),
              ("Execution time", fmt_ms(t_ms), "ms", "whole suite", False)], "four")

    section("Validation suites")
    rows = [{"Validation": r.name, "Checks": r.total, "Passed": r.passed, "Failed": r.failed,
             "Time (ms)": round(r.time_ms, 2), "Status": "✅ PASS" if r.status == "PASS" else "❌ FAIL",
             "Complexity": r.complexity} for r in reports]
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch", height=38 + 35 * len(rows),
                 column_config={"Validation": st.column_config.TextColumn(width="medium"),
                                "Complexity": st.column_config.TextColumn(width="large")})

    c1, c2 = st.columns([1.1, 1])
    with c1:
        section("Current route check", "The live dispatch route, validated rule by rule")
        checks = validate_route(ws.graph, DEPOT, result.dest_nodes, result.tour, result.full_path, result.distance,
                                result.dist_matrix, result.path_matrix)
        checks["2-Opt never increases distance"] = (result.distance <= result.nn_distance,
                                                     f"{result.nn_distance} → {result.distance} km")
        st.dataframe(pd.DataFrame([{"Check": k, "Result": "✅" if v[0] else "❌", "Detail": v[1]}
                                   for k, v in checks.items()]), hide_index=True, width="stretch",
                     height=38 + 35 * len(checks))
    with c2:
        section("2D vs 1D Knapsack on the current workspace", "Same optimum, very different memory")
        t0 = time.perf_counter()
        v1 = solve_knapsack_1d(candidates, ws.capacity)
        t1 = (time.perf_counter() - t0) * 1000
        cells_2d, cells_1d = dp_cell_counts(len(candidates), ws.capacity)
        st.dataframe(pd.DataFrame([
            {"Formulation": "2D DP table", "Optimal value": result.total_value, "Cells": f"{cells_2d:,}",
             "Space": "O(N·W)", "Time (ms)": round(result.timings_ms["0/1 Knapsack (2D DP)"], 3),
             "Reconstructs": "Yes"},
            {"Formulation": "1D rolling array", "Optimal value": v1, "Cells": f"{cells_1d:,}", "Space": "O(W)",
             "Time (ms)": round(t1, 3), "Reconstructs": "No"}]), hide_index=True, width="stretch")
        st.caption(("Values match. " if v1 == result.total_value else "VALUES DIFFER. ")
                   + f"The 1D array uses {cells_2d / max(1, cells_1d):.0f}× fewer cells. The 2D time includes "
                     "item reconstruction; the 1D array cannot reconstruct the chosen parcels.")

    section("2-Opt results per test instance", "Zero improvement is reported as zero - never invented")
    two = next(r for r in reports if r.name.startswith("2-Opt"))
    st.dataframe(pd.DataFrame([{"Instance": c.case.split(":")[0], "Result": c.case.split(": ", 1)[1],
                                "Outcome": c.detail, "Valid": "✅" if c.passed else "❌"} for c in two.cases]),
                 hide_index=True, width="stretch")

    for r in reports:
        with st.expander(f"{r.name} — {r.passed}/{r.total} passed · {r.complexity}"):
            st.dataframe(pd.DataFrame([{"Case": c.case, "Result": "✅ PASS" if c.passed else "❌ FAIL",
                                        "Detail": c.detail} for c in r.cases]), hide_index=True, width="stretch")


{
    "Overview Dashboard": page_overview,
    "Parcel Management": page_parcels,
    "Smart Dispatch": page_dispatch,
    "Route Planner & 2-Opt": page_route,
    "Capacity Analytics": page_capacity,
    "Delivery Manifest": page_manifest,
    "Algorithm Analytics": page_analytics,
}[page]()
