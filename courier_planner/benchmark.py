"""
benchmark.py - Performance Benchmarking and Runtime Analysis.

Measures the execution time of each algorithmic stage:
1. Merge Sort
2. 0/1 Knapsack Dynamic Programming
3. Dijkstra's Shortest Paths
4. Nearest-Neighbor TSP Approximation

Runs across varying problem sizes (10, 50, 100, 200, 500 parcels),
prints formatted comparison tables, and plots runtime scaling curves to 'runtime.png'.

Version 2.0 adds a comparative suite (see run_comparison_suite):
A. Custom Merge Sort vs Python's built-in sorted() (baseline only)
B. 2D Knapsack DP vs 1D (space-optimised) Knapsack DP
C. Nearest-Neighbor TSP vs Nearest-Neighbor + 2-Opt
D. Dijkstra across graph sizes

Methodology: inputs come from fixed random seeds and are generated BEFORE the
timer starts; each measurement is one warm-up call followed by `trials` timed
calls using time.perf_counter(); average and median are reported. Peak memory
is measured in a separate, untimed run with tracemalloc (tracing slows code
down, so it is never mixed with timing).
"""

import argparse
import json
import platform
import random
import statistics
import tracemalloc
from datetime import datetime

import os
import sys
import time
from typing import Dict, List, Tuple

# Ensure module imports work
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import matplotlib.pyplot as plt
from courier_planner.parcels import (
    load_dataset_from_json,
    generate_dataset,
    create_default_datasets,
    Parcel
)
from courier_planner.sorting import merge_sort
from courier_planner.knapsack import solve_knapsack, solve_knapsack_1d, dp_cell_counts
from courier_planner.graph import compute_all_pairs_for_nodes, dijkstra
from courier_planner.parcels import generate_connected_graph
from courier_planner.tsp import nearest_neighbor_tsp, two_opt


def benchmark_single_instance(parcels: List[Parcel],
                              graph: Dict[int, Dict[int, int]],
                              capacity: int,
                              num_trials: int = 5) -> Dict[str, float]:
    """
    Measures the runtime of each pipeline stage using time.perf_counter().

    Repeats execution across multiple trials to compute a stable average.

    Args:
        parcels: Inventory of parcels.
        graph: Road network adjacency dict.
        capacity: Vehicle weight capacity.
        num_trials: Repetitions for timing stability.

    Returns:
        Dictionary of mean execution times in milliseconds.
    """
    sort_times: List[float] = []
    knap_times: List[float] = []
    dijk_times: List[float] = []
    tsp_times: List[float] = []

    for _ in range(num_trials):
        # 1. Benchmark Merge Sort
        t0 = time.perf_counter()
        sorted_parcels = merge_sort(parcels)
        t1 = time.perf_counter()
        sort_times.append((t1 - t0) * 1000.0)

        # 2. Benchmark 0/1 Knapsack DP
        t0 = time.perf_counter()
        selected_parcels, _, _ = solve_knapsack(sorted_parcels, capacity, print_table=False)
        t1 = time.perf_counter()
        knap_times.append((t1 - t0) * 1000.0)

        # Prepare nodes of interest
        depot = 0
        dest_nodes = sorted(list({p.dest_node for p in selected_parcels}))
        nodes_of_interest = [depot] + [n for n in dest_nodes if n != depot]

        # 3. Benchmark Dijkstra Shortest Paths
        t0 = time.perf_counter()
        dist_matrix, path_matrix = compute_all_pairs_for_nodes(graph, nodes_of_interest)
        t1 = time.perf_counter()
        dijk_times.append((t1 - t0) * 1000.0)

        # 4. Benchmark Nearest-Neighbor TSP
        t0 = time.perf_counter()
        _ = nearest_neighbor_tsp(depot, dest_nodes, dist_matrix, path_matrix)
        t1 = time.perf_counter()
        tsp_times.append((t1 - t0) * 1000.0)

    # Calculate average (and median) runtime in ms
    avg = lambda lst: sum(lst) / len(lst)
    return {
        "sort_ms": avg(sort_times),
        "knapsack_ms": avg(knap_times),
        "dijkstra_ms": avg(dijk_times),
        "tsp_ms": avg(tsp_times),
        "total_ms": avg(sort_times) + avg(knap_times) + avg(dijk_times) + avg(tsp_times),
        "sort_median_ms": statistics.median(sort_times),
        "knapsack_median_ms": statistics.median(knap_times),
        "dijkstra_median_ms": statistics.median(dijk_times),
        "tsp_median_ms": statistics.median(tsp_times),
    }


def run_benchmarks(sizes: List[int] = None) -> List[dict]:
    """
    Executes benchmark evaluations across predefined parcel inventory sizes.

    Returns:
        List of result dictionaries.
    """
    if sizes is None:
        sizes = [10, 50, 100, 200, 500]
    results = []

    print("\n" + "=" * 90)
    print("                MINI-COURIER PLANNER: ALGORITHM RUNTIME BENCHMARK")
    print("=" * 90)
    print(f"Timing {len(sizes)} problem scales with 5 iterations each using time.perf_counter()...\n")

    for size in sizes:
        # Scale nodes and vehicle capacity proportionally to problem size
        nodes = max(8, size // 5)
        capacity = min(200, max(25, size // 3))

        parcels, graph, cap = generate_dataset(
            num_parcels=size,
            num_nodes=nodes,
            vehicle_capacity=capacity,
            seed=42 + size
        )

        timings = benchmark_single_instance(parcels, graph, cap, num_trials=5)
        timings.update({
            "size": size,
            "nodes": nodes,
            "capacity": cap
        })
        results.append(timings)

    # Print ASCII Comparison Table
    print(f"{'Size (N)':<10}{'Nodes (V)':<11}{'Cap (W)':<10}{'Sort (ms)':<14}{'Knapsack (ms)':<16}{'Dijkstra (ms)':<16}{'TSP (ms)':<12}{'Total (ms)':<12}")
    print("-" * 101)
    for r in results:
        print(f"{r['size']:<10}{r['nodes']:<11}{r['capacity']:<10}"
              f"{r['sort_ms']:<14.4f}{r['knapsack_ms']:<16.4f}"
              f"{r['dijkstra_ms']:<16.4f}{r['tsp_ms']:<12.4f}{r['total_ms']:<12.4f}")
    print("=" * 101 + "\n")

    return results


def run_dataset_benchmarks() -> None:
    """Benchmarks the saved small.json and large.json files."""
    data_dir = os.path.join(os.path.dirname(__file__), "data")
    small_path = os.path.join(data_dir, "small.json")
    large_path = os.path.join(data_dir, "large.json")

    if not os.path.exists(small_path) or not os.path.exists(large_path):
        create_default_datasets()

    print("\n" + "=" * 80)
    print("           BENCHMARK ON STANDARD DATASETS (data/small & data/large)")
    print("=" * 80)

    for name, path in [("Small Dataset (10 Parcels, 8 Nodes)", small_path),
                       ("Large Dataset (500 Parcels, 100 Nodes)", large_path)]:
        parcels, graph, cap = load_dataset_from_json(path)
        t = benchmark_single_instance(parcels, graph, cap, num_trials=5)
        print(f"\n--- {name} ---")
        print(f"  Parcels: {len(parcels)}, Nodes: {len(graph)}, Capacity: {cap} kg")
        print(f"  Merge Sort:    {t['sort_ms']:8.4f} ms")
        print(f"  0/1 Knapsack:  {t['knapsack_ms']:8.4f} ms")
        print(f"  Dijkstra:      {t['dijkstra_ms']:8.4f} ms")
        print(f"  TSP (NN):      {t['tsp_ms']:8.4f} ms")
        print(f"  Total Runtime: {t['total_ms']:8.4f} ms  (averages of 5 trials)")
    print("=" * 80 + "\n")


def plot_runtime_chart(results: List[dict], output_paths: List[str]) -> None:
    """
    Generates a high-quality visualization of algorithmic scaling and saves it to PNG.

    Args:
        results: Benchmark records across sizes.
        output_paths: Destination file paths for the saved chart.
    """
    sizes = [r["size"] for r in results]
    sort_ms = [r["sort_ms"] for r in results]
    knap_ms = [r["knapsack_ms"] for r in results]
    dijk_ms = [r["dijkstra_ms"] for r in results]
    tsp_ms = [r["tsp_ms"] for r in results]

    # Create 2-panel figure: Line chart (log-scale) and Stacked Bar chart
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15, 6))
    fig.patch.set_facecolor("#FAFAFA")

    # Colors
    c_sort = "#1f77b4"      # Blue
    c_knap = "#ff7f0e"      # Orange
    c_dijk = "#2ca02c"      # Green
    c_tsp = "#d62728"       # Red

    # -------------------------------------------------------------
    # Subplot 1: Algorithm Runtime Curves
    # -------------------------------------------------------------
    ax1.set_facecolor("#FFFFFF")
    ax1.plot(sizes, sort_ms, marker="o", linewidth=2.2, color=c_sort, label="Merge Sort (O(N log N))")
    ax1.plot(sizes, knap_ms, marker="s", linewidth=2.2, color=c_knap, label="0/1 Knapsack DP (O(N * W))")
    ax1.plot(sizes, dijk_ms, marker="^", linewidth=2.2, color=c_dijk, label="Dijkstra Shortest Paths (K * O((V+E)log V))")
    ax1.plot(sizes, tsp_ms, marker="d", linewidth=2.2, color=c_tsp, label="Nearest-Neighbor TSP (O(K^2))")

    ax1.set_title("Algorithm Execution Time vs. Input Size", fontsize=13, fontweight="bold", pad=12)
    ax1.set_xlabel("Number of Parcels (N)", fontsize=11, fontweight="bold")
    ax1.set_ylabel("Execution Time (milliseconds)", fontsize=11, fontweight="bold")
    ax1.set_xticks(sizes)
    ax1.grid(True, linestyle="--", alpha=0.6)
    ax1.legend(loc="upper left", frameon=True, fontsize=10)

    # -------------------------------------------------------------
    # Subplot 2: Stage Proportion Stacked Bar Chart
    # -------------------------------------------------------------
    ax2.set_facecolor("#FFFFFF")
    bar_width = 0.5
    indices = range(len(sizes))

    ax2.bar(indices, sort_ms, width=bar_width, color=c_sort, label="Merge Sort")
    ax2.bar(indices, knap_ms, width=bar_width, bottom=sort_ms, color=c_knap, label="0/1 Knapsack")
    bottom_dijk = [sort_ms[i] + knap_ms[i] for i in range(len(sizes))]
    ax2.bar(indices, dijk_ms, width=bar_width, bottom=bottom_dijk, color=c_dijk, label="Dijkstra")
    bottom_tsp = [bottom_dijk[i] + dijk_ms[i] for i in range(len(sizes))]
    ax2.bar(indices, tsp_ms, width=bar_width, bottom=bottom_tsp, color=c_tsp, label="TSP (NN)")

    ax2.set_title("Total Pipeline Latency Breakdown", fontsize=13, fontweight="bold", pad=12)
    ax2.set_xlabel("Problem Instance Scale (N Parcels)", fontsize=11, fontweight="bold")
    ax2.set_ylabel("Stacked Execution Time (ms)", fontsize=11, fontweight="bold")
    ax2.set_xticks(indices)
    ax2.set_xticklabels([f"N={s}" for s in sizes])
    ax2.grid(True, linestyle="--", alpha=0.5, axis="y")
    ax2.legend(loc="upper left", frameon=True, fontsize=10)

    plt.suptitle("Mini-Courier Planner: Empirical Algorithmic Complexity Benchmark",
                 fontsize=15, fontweight="bold", y=1.02)
    plt.tight_layout()

    for path in output_paths:
        plt.savefig(path, dpi=300, bbox_inches="tight")
        print(f"[+] Saved benchmark chart to: {path}")

    plt.close()


# =============================================================================
# Version 2.0 comparative benchmark suite
# =============================================================================
def time_callable(fn, trials: int = 7, warmup: int = 1) -> Dict[str, float]:
    """Times fn() with time.perf_counter(); returns avg/median/min in milliseconds."""
    for _ in range(warmup):
        fn()
    samples = []
    for _ in range(trials):
        t0 = time.perf_counter()
        fn()
        samples.append((time.perf_counter() - t0) * 1000.0)
    return {"avg_ms": sum(samples) / len(samples), "median_ms": statistics.median(samples),
            "min_ms": min(samples), "trials": trials}


def peak_memory_kib(fn) -> float:
    """Peak Python heap allocation (KiB) during one untimed call, via tracemalloc."""
    tracemalloc.start()
    try:
        fn()
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    return peak / 1024.0


def _sparse_graph(num_nodes: int, seed: int) -> Dict[int, Dict[int, int]]:
    """Connected graph with roughly 4 * V edges (constant average degree ~8)."""
    max_extra = (num_nodes * (num_nodes - 1)) // 2 - (num_nodes - 1)
    factor = min(1.0, (3 * num_nodes) / max_extra) if max_extra > 0 else 0.0
    return generate_connected_graph(num_nodes, extra_edge_factor=factor, seed=seed)


def bench_sorting(sizes: List[int], trials: int) -> List[dict]:
    rows = []
    for n in sizes:
        parcels, _, _ = generate_dataset(n, 10, 10, seed=1000 + n)  # generated before timing
        custom = time_callable(lambda: merge_sort(parcels), trials)
        builtin = time_callable(lambda: sorted(parcels, key=lambda p: (p.deadline, -p.value, p.id)), trials)
        same = [p.id for p in merge_sort(parcels)] == \
               [p.id for p in sorted(parcels, key=lambda p: (p.deadline, -p.value, p.id))]
        rows.append({"algorithm": "Custom Merge Sort", "n": n, **custom, "space": "O(N)", "same_order": same})
        rows.append({"algorithm": "Built-in sorted() baseline", "n": n, **builtin, "space": "O(N)",
                     "same_order": same})
    return rows


def bench_knapsack(cases: List[tuple], trials: int) -> List[dict]:
    rows = []
    for n, w in cases:
        parcels, _, _ = generate_dataset(n, 10, w, seed=2000 + n + w)
        t2 = time_callable(lambda: solve_knapsack(parcels, w), trials)
        t1 = time_callable(lambda: solve_knapsack_1d(parcels, w), trials)
        cells_2d, cells_1d = dp_cell_counts(n, w)
        v2 = solve_knapsack(parcels, w)[1]
        v1 = solve_knapsack_1d(parcels, w)
        rows.append({"algorithm": "2D Knapsack DP", "n": n, "capacity": w, **t2, "space": "O(N*W)",
                     "dp_cells": cells_2d, "peak_kib": peak_memory_kib(lambda: solve_knapsack(parcels, w)),
                     "optimal_value": v2, "values_match": v1 == v2})
        rows.append({"algorithm": "1D Knapsack DP", "n": n, "capacity": w, **t1, "space": "O(W)",
                     "dp_cells": cells_1d, "peak_kib": peak_memory_kib(lambda: solve_knapsack_1d(parcels, w)),
                     "optimal_value": v1, "values_match": v1 == v2})
    return rows


def bench_routing(stop_counts: List[int], trials: int, num_nodes: int = 150) -> List[dict]:
    rows = []
    graph = _sparse_graph(num_nodes, seed=3000)
    for k in stop_counts:
        stops = sorted(random.Random(3000 + k).sample(range(1, num_nodes), k))
        dist, paths = compute_all_pairs_for_nodes(graph, [0] + stops)  # precomputed, not timed
        nn_tour, _, nn_dist = nearest_neighbor_tsp(0, stops, dist, paths)
        t_nn = time_callable(lambda: nearest_neighbor_tsp(0, stops, dist, paths), trials)
        t_2opt = time_callable(lambda: two_opt(nearest_neighbor_tsp(0, stops, dist, paths)[0], dist), trials)
        _, opt_dist, moves = two_opt(nn_tour, dist)
        rows.append({"algorithm": "Nearest-Neighbor", "stops": k, "nodes": num_nodes, **t_nn,
                     "space": "O(K)", "distance": nn_dist})
        rows.append({"algorithm": "Nearest-Neighbor + 2-Opt", "stops": k, "nodes": num_nodes, **t_2opt,
                     "space": "O(K)", "distance": opt_dist, "two_opt_moves": moves,
                     "improvement_pct": (nn_dist - opt_dist) / nn_dist * 100 if nn_dist else 0.0})
    return rows


def bench_dijkstra(node_counts: List[int], trials: int) -> List[dict]:
    rows = []
    for v in node_counts:
        graph = _sparse_graph(v, seed=4000 + v)
        edges = sum(len(n) for n in graph.values()) // 2
        t = time_callable(lambda: dijkstra(graph, 0), trials)
        rows.append({"algorithm": "Dijkstra (binary heap)", "nodes": v, "edges": edges, **t,
                     "space": "O(V)"})
    return rows


def run_comparison_suite(quick: bool = False) -> dict:
    """Runs comparisons A-D and returns a JSON-serialisable result document."""
    trials = 3 if quick else 7
    sort_sizes = [100, 500, 1000] if quick else [100, 500, 1000, 5000, 10000]
    knap_cases = [(50, 50), (100, 100)] if quick else [(50, 100), (100, 150), (250, 150), (500, 150),
                                                       (500, 500), (1000, 500)]
    stop_counts = [10, 20] if quick else [10, 25, 50, 75, 100]
    node_counts = [50, 100] if quick else [50, 100, 200, 400, 800, 1600]
    return {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "environment": {"python": platform.python_version(), "platform": platform.platform()},
        "methodology": {"timer": "time.perf_counter", "trials": trials, "warmup_calls": 1,
                        "dataset_generation_timed": False, "memory": "tracemalloc peak, separate untimed run",
                        "quick_mode": quick},
        "sorting": bench_sorting(sort_sizes, trials),
        "knapsack": bench_knapsack(knap_cases, trials),
        "routing": bench_routing(stop_counts, trials),
        "dijkstra": bench_dijkstra(node_counts, trials),
    }


def results_markdown(res: dict) -> str:
    """Formats a result document as Markdown tables (used for README / report)."""
    m = res["methodology"]
    out = [f"Generated: {res['generated_at']} | Python {res['environment']['python']} | "
           f"{m['trials']} timed trials after {m['warmup_calls']} warm-up call(s), time.perf_counter()\n"]
    out.append("**A. Sorting (custom Merge Sort vs built-in baseline)**\n")
    out.append("| Algorithm | N | Avg (ms) | Median (ms) | Space | Same order |")
    out.append("|---|---:|---:|---:|---|---|")
    for r in res["sorting"]:
        out.append(f"| {r['algorithm']} | {r['n']} | {r['avg_ms']:.3f} | {r['median_ms']:.3f} | "
                   f"{r['space']} | {'Yes' if r['same_order'] else 'No'} |")
    out.append("\n**B. 0/1 Knapsack: 2D DP vs 1D DP**\n")
    out.append("| Algorithm | N | W | Avg (ms) | Median (ms) | Space | DP cells | Peak memory (KiB) | Optimal value |")
    out.append("|---|---:|---:|---:|---:|---|---:|---:|---:|")
    for r in res["knapsack"]:
        out.append(f"| {r['algorithm']} | {r['n']} | {r['capacity']} | {r['avg_ms']:.3f} | {r['median_ms']:.3f} | "
                   f"{r['space']} | {r['dp_cells']:,} | {r['peak_kib']:.1f} | {r['optimal_value']} |")
    out.append("\n**C. Routing: Nearest-Neighbor vs Nearest-Neighbor + 2-Opt** "
               "(150-node graph; Dijkstra distance matrix precomputed, not timed)\n")
    out.append("| Algorithm | Stops (K) | Avg (ms) | Median (ms) | Space | Route distance | Improvement |")
    out.append("|---|---:|---:|---:|---|---:|---:|")
    for r in res["routing"]:
        imp = f"{r['improvement_pct']:.1f}%" if "improvement_pct" in r else "-"
        out.append(f"| {r['algorithm']} | {r['stops']} | {r['avg_ms']:.3f} | {r['median_ms']:.3f} | "
                   f"{r['space']} | {r['distance']} | {imp} |")
    out.append("\n**D. Dijkstra single-source shortest paths** (connected graphs, ~4V edges)\n")
    out.append("| Algorithm | V | E | Avg (ms) | Median (ms) | Space |")
    out.append("|---|---:|---:|---:|---:|---|")
    for r in res["dijkstra"]:
        out.append(f"| {r['algorithm']} | {r['nodes']} | {r['edges']} | {r['avg_ms']:.3f} | "
                   f"{r['median_ms']:.3f} | {r['space']} |")
    return "\n".join(out) + "\n"


def plot_comparison_charts(res: dict, out_dir: str) -> List[str]:
    """Saves the comparison charts (dark theme matching the dashboard)."""
    navy, panel, grid, ink, muted = "#0b1324", "#111c33", "#24324f", "#e6edf7", "#9fb0cc"
    c1, c2 = "#17a9c7", "#e76624"
    plt.rcParams.update({"axes.facecolor": panel, "figure.facecolor": navy, "axes.edgecolor": grid,
                         "axes.labelcolor": ink, "xtick.color": muted, "ytick.color": muted,
                         "text.color": ink, "grid.color": grid, "font.size": 10})
    paths = []

    def pairs(rows, xkey, a, b):
        xa = [r[xkey] for r in rows if r["algorithm"] == a]
        return xa, [r["avg_ms"] for r in rows if r["algorithm"] == a], \
            [r["avg_ms"] for r in rows if r["algorithm"] == b]

    fig, axes = plt.subplots(2, 2, figsize=(13, 9))
    # A
    ax = axes[0][0]
    x, ya, yb = pairs(res["sorting"], "n", "Custom Merge Sort", "Built-in sorted() baseline")
    ax.plot(x, ya, marker="o", lw=2, color=c1, label="Custom Merge Sort")
    ax.plot(x, yb, marker="s", lw=2, color=c2, label="Built-in sorted() (baseline)")
    ax.set_title("A. Sorting time vs N", fontweight="bold"); ax.set_xlabel("Parcels (N)"); ax.set_ylabel("Avg time (ms)")
    # B
    ax = axes[0][1]
    kn = [r for r in res["knapsack"] if r["algorithm"] == "2D Knapsack DP"]
    labels = [f"{r['n']}x{r['capacity']}" for r in kn]
    idx = range(len(labels))
    ax.bar([i - 0.2 for i in idx], [r["avg_ms"] for r in kn], 0.38, color=c1, label="2D DP")
    ax.bar([i + 0.2 for i in idx], [r["avg_ms"] for r in res["knapsack"] if r["algorithm"] == "1D Knapsack DP"],
           0.38, color=c2, label="1D DP")
    ax.set_xticks(list(idx)); ax.set_xticklabels(labels)
    ax.set_title("B. Knapsack time (N x W)", fontweight="bold"); ax.set_ylabel("Avg time (ms)")
    # C
    ax = axes[1][0]
    rt = res["routing"]
    ks = [r["stops"] for r in rt if r["algorithm"] == "Nearest-Neighbor"]
    ax.plot(ks, [r["distance"] for r in rt if r["algorithm"] == "Nearest-Neighbor"], marker="o", lw=2, color=c1,
            label="Nearest-Neighbor")
    ax.plot(ks, [r["distance"] for r in rt if r["algorithm"] != "Nearest-Neighbor"], marker="s", lw=2, color=c2,
            label="NN + 2-Opt")
    ax.set_title("C. Route distance vs stops", fontweight="bold"); ax.set_xlabel("Delivery stops (K)")
    ax.set_ylabel("Route distance (km)")
    # D
    ax = axes[1][1]
    dj = res["dijkstra"]
    ax.plot([r["nodes"] for r in dj], [r["avg_ms"] for r in dj], marker="o", lw=2, color=c1, label="Dijkstra")
    ax.set_title("D. Dijkstra time vs graph size", fontweight="bold"); ax.set_xlabel("Nodes (V), E ~ 4V")
    ax.set_ylabel("Avg time (ms)")
    for row in axes:
        for a in row:
            a.grid(True, linestyle="--", alpha=0.6)
            a.legend(frameon=False)
    fig.suptitle("Mini Courier Planner 2.0 - Comparative Benchmarks (measured)", fontsize=14, fontweight="bold")
    fig.tight_layout()
    p = os.path.join(out_dir, "benchmark_comparison.png")
    fig.savefig(p, dpi=150); plt.close(fig); paths.append(p)

    # Dedicated 2D vs 1D memory chart
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 4.8))
    k1 = [r for r in res["knapsack"] if r["algorithm"] == "1D Knapsack DP"]
    ax1.bar([i - 0.2 for i in idx], [r["dp_cells"] for r in kn], 0.38, color=c1, label="2D DP: (N+1)(W+1) cells")
    ax1.bar([i + 0.2 for i in idx], [r["dp_cells"] for r in k1], 0.38, color=c2, label="1D DP: (W+1) cells")
    ax1.set_yscale("log"); ax1.set_title("DP table size (log scale)", fontweight="bold")
    ax2.bar([i - 0.2 for i in idx], [r["peak_kib"] for r in kn], 0.38, color=c1, label="2D DP")
    ax2.bar([i + 0.2 for i in idx], [r["peak_kib"] for r in k1], 0.38, color=c2, label="1D DP")
    ax2.set_yscale("log"); ax2.set_title("Measured peak memory, KiB (tracemalloc, log scale)", fontweight="bold")
    for a in (ax1, ax2):
        a.set_xticks(list(idx)); a.set_xticklabels(labels); a.set_xlabel("Instance (N x W)")
        a.grid(True, linestyle="--", alpha=0.6, axis="y"); a.legend(frameon=False)
    fig.suptitle("0/1 Knapsack: 2D vs 1D Dynamic Programming memory", fontsize=13, fontweight="bold")
    fig.tight_layout()
    p = os.path.join(out_dir, "knapsack_2d_vs_1d.png")
    fig.savefig(p, dpi=150); plt.close(fig); paths.append(p)
    plt.rcParams.update(plt.rcParamsDefault)
    return paths


def save_comparison_results(res: dict, out_dir: str, charts: bool = True) -> None:
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "results.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, indent=2)
    with open(os.path.join(out_dir, "results.md"), "w", encoding="utf-8") as f:
        f.write("# Benchmark results (measured)\n\n" + results_markdown(res))
    if charts:
        for p in plot_comparison_charts(res, out_dir):
            print(f"[+] Saved chart: {p}")
    print(f"[+] Saved results to: {out_dir}/results.json and results.md")


DEFAULT_RESULTS_DIR = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "benchmarks"))


def main():
    parser = argparse.ArgumentParser(description="Mini Courier Planner benchmarks")
    parser.add_argument("--quick", action="store_true", help="Small sizes and 3 trials (smoke test).")
    parser.add_argument("--skip-legacy", action="store_true",
                        help="Skip the original per-stage benchmark and runtime.png chart.")
    parser.add_argument("--out", default=DEFAULT_RESULTS_DIR, help="Output folder for comparison results.")
    args = parser.parse_args()

    if not args.skip_legacy:
        run_legacy_benchmarks()

    print("\n" + "=" * 90)
    print("        COMPARATIVE BENCHMARK SUITE (A: sorting, B: knapsack, C: routing, D: Dijkstra)")
    print("=" * 90)
    res = run_comparison_suite(quick=args.quick)
    print(results_markdown(res))
    save_comparison_results(res, args.out)


def run_legacy_benchmarks():
    # 1. Run benchmarks on standard datasets
    run_dataset_benchmarks()

    # 2. Run scaling benchmarks across sizes: 10, 50, 100, 200, 500
    results = run_benchmarks(sizes=[10, 50, 100, 200, 500])

    # 3. Save plot to both courier_planner/runtime.png and ./runtime.png
    base_dir = os.path.dirname(os.path.abspath(__file__))
    workspace_dir = os.path.abspath(os.path.join(base_dir, ".."))
    chart_paths = [
        os.path.join(base_dir, "runtime.png"),
        os.path.join(workspace_dir, "runtime.png")
    ]
    plot_runtime_chart(results, chart_paths)


if __name__ == "__main__":
    main()

