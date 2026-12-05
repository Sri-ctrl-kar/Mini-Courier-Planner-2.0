# 📦 Mini Courier Planner 2.0

### Smart Dispatch & Route Analytics

Mini Courier Planner 2.0 is a courier dispatch planner built around classical algorithms from
*Design and Analysis of Algorithms*. It decides **which parcels to load** onto a vehicle of limited
capacity and **in which order to deliver them**, then shows the whole process in an interactive
Streamlit dashboard with performance benchmarks, a pytest suite and application validation checks.

All core algorithms (Merge Sort, 0/1 Knapsack DP, Dijkstra, Nearest-Neighbor TSP and 2-Opt) are
implemented by hand in Python. No sorting, optimisation or graph library is used inside the pipeline.

---

## 👤 Developer Information

| | |
|---|---|
| **Developer** | Srikar Rayaprolu |
| **University** | K.R. Mangalam University |
| **Programme** | B.Tech CSE |
| **Course** | Design and Analysis of Algorithms |
| **Course Code** | ETCCDA302 |
| **Project** | Mini Courier Planner 2.0 |
| **Project Type** | Individual Capstone Project |

---

## 🎯 Problem Statement

A courier depot has many pending parcels, each with a weight, a priority score, a delivery deadline
and a destination in a road network. A single vehicle with a fixed weight capacity must be loaded and
sent out. The planner must:

1. order the pending parcels by urgency,
2. choose the subset of parcels with the **maximum total priority** that fits the vehicle capacity,
3. compute shortest road distances between the depot and the chosen destinations, and
4. build a short round trip that starts and ends at the depot and visits every chosen destination.

## 🧭 Project Objectives

- Apply four algorithm paradigms (divide & conquer, dynamic programming, greedy, local search) to one realistic problem.
- Keep every required algorithm as a custom implementation.
- Compare the 2D and the space-optimised 1D Knapsack formulations.
- Prove correctness with reproducible validation (brute force, independent references, route checks).
- Measure performance with a consistent benchmarking method.
- Present the results in a clean dashboard suitable for a viva demonstration.

---

## ✨ Features

**Algorithm pipeline**
- Custom stable Merge Sort: deadline ascending, then priority descending, then parcel ID.
- 0/1 Knapsack with a 2D DP table and backtracking reconstruction of the chosen parcels.
- 1D (rolling-array) Knapsack DP that returns the same optimal value in O(W) memory.
- Dijkstra's shortest paths with a binary heap and full path reconstruction.
- Nearest-Neighbor TSP tour plus optional 2-Opt improvement.
- The original console pipeline (`python -m courier_planner.main`) still works; `--two-opt` is an optional new flag.

**Streamlit dashboard: seven pages**
| Page | What it shows |
|---|---|
| Overview Dashboard | Six KPIs (total parcels, selected parcels, vehicle utilisation, route distance, priority score, algorithm execution time), priority distribution, delivery status distribution, active dispatch summary, recent dispatch activity |
| Parcel Management | Inventory with search and filters; add, edit and delete parcels with validation; CSV export |
| Smart Dispatch | Pipeline stage timings, the Merge-sorted queue, the Knapsack decision scatter plot and a heatmap of the DP table |
| Route Planner & 2-Opt | Nearest-Neighbor route and 2-Opt route drawn side by side on the road graph, distance improvement and a leg-by-leg plan |
| Capacity Analytics | Utilisation, an optimal-priority vs capacity curve (one 1D-DP pass), payload by deadline, a what-if capacity table |
| Delivery Manifest | Stop-by-stop manifest in route order, delivery status updates, manifest CSV, parcel CSV and workspace JSON export |
| Algorithm Analytics | Complexity table, live stage timings, the four comparative benchmarks and an **Algorithm Validation** tab that shows both testing systems: on-demand **Automated Pytest Results** (*Run Pytest Tests* button) and the live **Application Validation Checks** |

**Data handling**
- Workspace persisted as JSON (`workspace/workspace.json`, created on first run; the original `data/*.json` files are never modified).
- Input validation: unique positive IDs, positive integer weights, non-negative priorities, deadline ≥ 1, destination must be a non-depot node of the graph.
- Sidebar dataset controls: `large.json`, `small.json`, or a reproducible generated dataset (parcels, nodes, capacity, seed).
- Sidebar vehicle capacity slider and 2-Opt toggle.

---

## 🧮 Algorithms Implemented

| # | Algorithm | File | Role in the pipeline |
|---|---|---|---|
| 1 | Merge Sort | `courier_planner/sorting.py` | Orders parcels by deadline (asc), priority (desc), ID (asc) |
| 2 | 0/1 Knapsack, 2D DP | `courier_planner/knapsack.py` | Selects the optimal parcel set and reconstructs it |
| 3 | 0/1 Knapsack, 1D DP | `courier_planner/knapsack.py` | Same optimal value with O(W) memory; capacity-curve analytics |
| 4 | Dijkstra (binary heap) | `courier_planner/graph.py` | Shortest distances and paths from the depot and every stop |
| 5 | Nearest-Neighbor TSP | `courier_planner/tsp.py` | Greedy initial delivery tour |
| 6 | 2-Opt | `courier_planner/tsp.py` | Local search that shortens the tour |

**Knapsack recurrence**

```
DP[i][w] = DP[i-1][w]                                   if wᵢ > w
DP[i][w] = max(DP[i-1][w], DP[i-1][w - wᵢ] + vᵢ)        otherwise
```

**2D vs 1D Knapsack.** The 2D table keeps every row, so after filling it the program can walk back
from `DP[N][W]` and find exactly which parcels were chosen. The 1D version keeps a single array
`best[0..W]` and updates it for each parcel with capacities in **descending** order, so that
`best[w - wᵢ]` still holds the previous row's value and no parcel is used twice. Both take O(N·W)
time, but the 1D array needs only W+1 cells instead of (N+1)(W+1). The price is that earlier rows are
overwritten, so the 1D version **does not reconstruct the chosen parcels**. The project therefore keeps
the 2D DP for dispatch and the DP-table visualisation, and uses the 1D DP for value comparison and the
capacity curve.

**2-Opt.** A move removes legs (a→b) and (c→e) and reconnects them as (a→c) and (b→e) by reversing the
segment between them. A move is accepted only when it makes the tour strictly shorter, so 2-Opt can never
increase the route length. It stops at a *local* optimum. Neither Nearest-Neighbor nor 2-Opt guarantees the
globally shortest tour.

## ⏱️ Time and Space Complexity

N = parcels, W = vehicle capacity, V = road nodes, E = road edges, K = delivery stops.

| Algorithm | Paradigm | Time | Space |
|---|---|---|---|
| Merge Sort | Divide & conquer | O(N log N) | O(N) |
| 0/1 Knapsack (2D DP) + reconstruction | Dynamic programming | O(N·W) | O(N·W) |
| 0/1 Knapsack (1D DP) | Dynamic programming | O(N·W) | O(W) |
| Dijkstra (binary heap), one source | Greedy | O((V+E) log V) | O(V) |
| Dijkstra from depot + K stops | Greedy | O(K·(V+E) log V) | O(V + K²) |
| Nearest-Neighbor TSP | Greedy heuristic | O(K²) | O(K) |
| 2-Opt | Local search | O(K²) per pass | O(K) |
| Brute-force Knapsack (validation only) | Exhaustive search | O(2ⁿ·n) | O(n) |

---

## 🛠️ Technology Stack

| Layer | Technology |
|---|---|
| Language | Python 3 (developed and tested on Python 3.13) |
| Algorithms | Python standard library only (`heapq` as the priority queue for Dijkstra) |
| Dashboard | Streamlit, Plotly, pandas, NumPy (NumPy only draws the graph layout) |
| Charts for benchmarks | Matplotlib |
| Testing | pytest, Streamlit `AppTest` |
| Screenshots | Playwright + Chromium |

## 🏗️ Project Architecture

```text
Mini-Courier-Planner-2.0/
├── app.py                         # Streamlit dashboard (7 pages)
├── assets/style.css               # Dark navy + cyan theme
├── .streamlit/config.toml         # Streamlit theme settings
├── courier_planner/
│   ├── __init__.py
│   ├── parcels.py                 # Parcel model, dataset/graph generator, JSON I/O
│   ├── sorting.py                 # Custom stable Merge Sort
│   ├── knapsack.py                # 2D DP + reconstruction, 1D DP
│   ├── graph.py                   # Dijkstra + path reconstruction
│   ├── tsp.py                     # Nearest-Neighbor, 2-Opt, route expansion
│   ├── planner.py                 # Timed dispatch pipeline used by the dashboard
│   ├── store.py                   # Workspace: CRUD, validation, JSON persistence, exports
│   ├── validation.py              # Application validation checks (79)
│   ├── pytest_runner.py           # Runs pytest on demand for the dashboard
│   ├── benchmark.py               # Stage benchmarks + comparative suite
│   ├── main.py                    # Original console pipeline
│   ├── data/
│   │   ├── small.json             # 10 parcels, 8 nodes, W = 25 kg
│   │   └── large.json             # 500 parcels, 100 nodes, W = 150 kg
│   ├── README.md, SUMMARY.md, report.md, runtime.png
├── benchmarks/
│   ├── results.json, results.md   # Measured comparative results
│   ├── benchmark_run.log          # Console output of the benchmark run
│   ├── benchmark_comparison.png   # Charts A–D
│   └── knapsack_2d_vs_1d.png      # 2D vs 1D memory chart
├── tests/                         # pytest suite (77 tests)
├── screenshots/                   # Real screenshots of the running app
├── report.md, runtime.png         # Original report and stage-runtime chart
├── requirements.txt
└── README.md
```

## 🔄 Application Workflow

```text
Workspace JSON / dataset (parcels + road graph + capacity)
        │  only parcels with status "Pending" are dispatched
        ▼
1. Merge Sort ............ deadline ↑, priority ↓           O(N log N)
        ▼
2. 0/1 Knapsack (2D DP) .. optimal load + reconstruction    O(N·W)
        ▼
3. Dijkstra .............. from depot and each stop         O(K·(V+E) log V)
        ▼
4. Nearest-Neighbor TSP .. greedy closed tour               O(K²)
        ▼
5. 2-Opt (optional) ...... shorten tour, never lengthen     O(K²) per pass
        ▼
Dashboard: KPIs · route maps · manifest · analytics · validation
```

---

## ⚙️ Installation

```bash
git clone https://github.com/Sri-ctrl-kar/Mini-Courier-Planner-2.0.git
```

```bash
cd Mini-Courier-Planner-2.0
```

```bash
pip install -r requirements.txt
```

## ▶️ Execution

Streamlit dashboard (opens at http://localhost:8501):

```bash
streamlit run app.py
```

Original console pipeline, small dataset:

```bash
python -m courier_planner.main
```

Large dataset, with the optional 2-Opt stage:

```bash
python -m courier_planner.main --dataset large --two-opt
```

Validation suite:

```bash
python -m courier_planner.validation
```

Benchmarks (writes `benchmarks/` and refreshes `runtime.png`):

```bash
python -m courier_planner.benchmark
```

## 🧪 Testing

The project has **two separate testing systems**. They measure different things, so their counts are
different and should not be added together.

| | Automated pytest tests | Application validation checks |
|---|---|---|
| **What** | Developer test suite in `tests/` | Algorithm correctness checks in `courier_planner/validation.py` |
| **Checks** | Algorithms, edge cases, data store, JSON persistence, CLI pipeline, benchmarks and the dashboard itself | The algorithms only, against independent references (brute force, Floyd–Warshall, route rules) |
| **Run from the terminal** | `python -m pytest -v` | `python -m courier_planner.validation` |
| **In the dashboard** | *Algorithm Validation* tab → **Automated Pytest Results** → **Run Pytest Tests** button. Runs pytest in a separate process with the current Python interpreter (5-minute timeout), only when clicked | *Algorithm Validation* tab → **Application Validation Checks**. Runs automatically when the tab opens |
| **Count** | 77 tests in 8 files | 79 checks in 6 suites |

In the dashboard, the pytest counts (total, passed, failed, skipped) and time are read from pytest's own
JUnit XML report for that run; nothing is stored or hardcoded. Failed tests are listed with the first line of
their error, and the full pytest output is available in an expandable panel.

### Automated pytest tests

```bash
python -m pytest -v
```

The suite has **77 tests** in eight files. All 77 passed in the recorded runs, both from the terminal
(`77 passed in 7.68s`) and through the dashboard's runner (`77 passed in 7.75s`). Run time varies
slightly from run to run:

| File | Tests | Covers |
|---|---:|---|
| `test_sorting.py` | 6 | Empty and single-element input, deadline/priority order, duplicates, stability, no mutation, project datasets |
| `test_knapsack.py` | 30 | Textbook case, empty input, invalid weights and capacity, capacity limit, reconstruction, 1D = 2D (15 cases), brute-force agreement, original dataset results unchanged |
| `test_graph_routes.py` | 16 | Dijkstra vs Floyd–Warshall, unreachable nodes, route validity with and without 2-Opt, original distances preserved, 2-Opt monotonicity (25 instances), validator detects broken routes, route continuity, empty dispatch |
| `test_store.py` | 9 | Parcel CRUD, duplicate IDs, invalid weights/deadline/destination, JSON round trip, rejecting duplicate IDs on load, CSV/JSON export |
| `test_validation_benchmark_pipeline.py` | 4 | Full application validation run, quick benchmark run, original CLI pipeline (small, large, `--two-opt`), validation CLI |
| `test_app.py` | 3 | All seven dashboard pages render without exceptions; 2-Opt toggle and capacity slider; the pytest section waits for its button and is labelled separately from the validation checks |
| `test_greedy_claim.py` | 4 | Reproduces the greedy vs optimal Knapsack ratio documented in `report.md` (124 / 129 on `small.json`) and shows plain density greedy has no constant-factor guarantee |
| `test_pytest_runner.py` | 5 | The dashboard's pytest runner, run against temporary test folders: all passed; failures, errors and skips counted and named; no tests collected; timeout; missing interpreter |

### Application validation checks

Output of `python -m courier_planner.validation` (also shown in the dashboard under *Application Validation Checks*):

| Validation suite | Checks | Passed | Failed | Reference used |
|---|---:|---:|---:|---|
| Merge Sort correctness | 17 | 17 | 0 | Hand-checked orderings, stability check, `sorted()` as a test oracle |
| 2D vs 1D Knapsack equivalence | 9 | 9 | 0 | The two DP formulations (n = 0…500) |
| Knapsack brute-force validation | 32 | 32 | 0 | Exhaustive search over all subsets, n ≤ 12, W ∈ {0, 5, 12, 25} |
| Dijkstra correctness | 8 | 8 | 0 | Floyd–Warshall on 7 graphs (up to 100 nodes) + unreachable case |
| TSP route validation | 7 | 7 | 0 | Six route rules on both datasets and 4 generated instances |
| 2-Opt improvement validation | 6 | 6 | 0 | Same rules + distance never increases |
| **Total** | **79** | **79** | **0** | |

Each route is checked for: depot start and end, every required stop exactly once, every road segment
is a real graph edge, the expanded road path is continuous, each leg equals its shortest-path distance,
and the reported total equals the sum of edge weights. Brute force refuses inputs above 16 parcels
(`BRUTE_FORCE_LIMIT`) so it never runs exponentially on large data.

2-Opt results from the validation run (zero improvement is reported as zero):

| Instance | Nearest-Neighbor | After 2-Opt | Improvement |
|---|---:|---:|---|
| `small.json` | 122 km | 122 km | 0 km (no improving move) |
| `large.json` | 259 km | 235 km | 24 km (9.3%), 15 moves |
| Generated N=20, V=12, W=40 | 89 km | 89 km | 0 km (no improving move) |
| Generated N=60, V=30, W=80 | 160 km | 156 km | 4 km (2.5%) |
| Generated N=120, V=50, W=120 | 230 km | 200 km | 30 km (13.0%) |
| Generated N=300, V=80, W=200 | 259 km | 236 km | 23 km (8.9%) |

---

## 📏 Benchmarking Methodology

- **Timer:** `time.perf_counter()`.
- **Reproducible inputs:** every dataset and graph comes from a fixed random seed.
- **Generation is not timed:** inputs (and, for routing, the Dijkstra distance matrix) are built before the timer starts.
- **Trials:** one warm-up call, then 7 timed calls per measurement; the **average and median** are reported. (The original per-stage benchmark keeps its 5-trial average and now also records the median.)
- **Memory:** peak Python allocation is measured with `tracemalloc` in a **separate, untimed** call, because tracing slows the code down.
- **Comparisons:** A. custom Merge Sort vs built-in `sorted()`; B. 2D vs 1D Knapsack; C. Nearest-Neighbor vs Nearest-Neighbor + 2-Opt on a 150-node graph; D. Dijkstra on connected graphs with V = 50…1600 and E ≈ 4V.
- **Baseline note:** built-in `sorted()` (Timsort, written in C) is used **only as a comparison baseline**. The pipeline always uses the custom Merge Sort. Both produced identical orderings in every run.

Results depend on the machine. Re-running `python -m courier_planner.benchmark` replaces the numbers below.

## 📊 Actual Performance Results

Measured on 2026-12-05 in a Linux container (4 vCPUs, Intel Xeon processor) with Python 3.13.18. Full data: [`benchmarks/results.md`](benchmarks/results.md),
[`benchmarks/results.json`](benchmarks/results.json) and [`benchmarks/benchmark_run.log`](benchmarks/benchmark_run.log).

**Dispatch results on the project datasets** (deterministic outputs of the pipeline)

| Dataset | Parcels | Selected | Load | Priority | Nearest-Neighbor | With 2-Opt |
|---|---:|---:|---:|---:|---:|---:|
| `small.json` | 10 | 7 | 25 / 25 kg | 129 | 122 km | 122 km |
| `large.json` | 500 | 85 | 150 / 150 kg | 2914 | 259 km | 235 km |

Original 4-stage pipeline on `large.json` (500 parcels, 100 nodes, W = 150 kg; mean of 5 trials, `time.perf_counter()`): Merge Sort 0.62 ms, Knapsack 5.67 ms,
Dijkstra 9.85 ms, Nearest-Neighbor 0.14 ms, **total 16.27 ms**.

**A. Custom Merge Sort vs built-in baseline** (median ms)

| N | 100 | 500 | 1,000 | 5,000 | 10,000 |
|---|---:|---:|---:|---:|---:|
| Custom Merge Sort | 0.090 | 0.620 | 1.366 | 8.727 | 19.724 |
| Built-in `sorted()` baseline | 0.010 | 0.087 | 0.204 | 1.453 | 3.307 |

**B. 2D vs 1D Knapsack**

| N × W | 2D median (ms) | 1D median (ms) | 2D cells | 1D cells | 2D peak (KiB) | 1D peak (KiB) | Same optimum |
|---|---:|---:|---:|---:|---:|---:|---|
| 50 × 100 | 0.356 | 0.175 | 5,151 | 101 | 89.2 | 3.7 | ✅ 805 |
| 100 × 150 | 1.054 | 0.529 | 15,251 | 151 | 309.5 | 5.9 | ✅ 1592 |
| 250 × 150 | 2.655 | 1.288 | 37,901 | 151 | 664.5 | 5.9 | ✅ 2500 |
| 500 × 150 | 5.516 | 2.532 | 75,651 | 151 | 1,118.6 | 5.9 | ✅ 3073 |
| 500 × 500 | 20.203 | 11.291 | 251,001 | 501 | 5,190.1 | 19.6 | ✅ 6322 |
| 1000 × 500 | 41.018 | 21.578 | 501,501 | 501 | 8,349.4 | 19.6 | ✅ 8251 |

The 2D time includes reconstructing the chosen parcels; the 1D DP returns the value only.

**C. Nearest-Neighbor vs Nearest-Neighbor + 2-Opt** (150-node graph)

| Stops K | NN distance | NN + 2-Opt distance | Improvement | NN median (ms) | NN + 2-Opt median (ms) |
|---:|---:|---:|---:|---:|---:|
| 10 | 211 | 202 | 4.3% | 0.006 | 0.019 |
| 25 | 426 | 403 | 5.4% | 0.028 | 0.135 |
| 50 | 601 | 533 | 11.3% | 0.094 | 0.641 |
| 75 | 836 | 756 | 9.6% | 0.201 | 1.149 |
| 100 | 925 | 856 | 7.5% | 0.351 | 2.606 |

**D. Dijkstra across graph sizes** (single source, E ≈ 4V)

| V | 50 | 100 | 200 | 400 | 800 | 1,600 |
|---|---:|---:|---:|---:|---:|---:|
| E | 199 | 399 | 799 | 1,599 | 3,199 | 6,399 |
| Median (ms) | 0.036 | 0.079 | 0.165 | 0.397 | 0.875 | 1.893 |

![Comparative benchmarks](benchmarks/benchmark_comparison.png)

![2D vs 1D Knapsack memory](benchmarks/knapsack_2d_vs_1d.png)

---

## 🖼️ Application Screenshots

Captured from the running Streamlit app with Playwright (Chromium, 1440 × 1000 viewport, 2× pixel density)
using the project's `large.json` dataset (500 parcels, 100 nodes, 150 kg vehicle, 2-Opt on).
The *Recent dispatch activity* entries were created by changing the capacity slider and the 2-Opt toggle in the
browser before capturing.

**1. Overview Dashboard**
![Overview Dashboard](screenshots/01_overview_dashboard.png)

**2. Parcel Management**
![Parcel Management](screenshots/02_parcel_management.png)

**3. Smart Dispatch**
![Smart Dispatch](screenshots/03_smart_dispatch.png)

**4. Route Planner & 2-Opt**
![Route Planner & 2-Opt](screenshots/04_route_planner.png)

**5. Capacity Analytics**
![Capacity Analytics](screenshots/05_capacity_analytics.png)

**6. Delivery Manifest**
![Delivery Manifest](screenshots/06_delivery_manifest.png)

**7. Algorithm Analytics**
![Algorithm Analytics](screenshots/07_algorithm_analytics.png)

**8. Algorithm Validation**
![Algorithm Validation](screenshots/08_algorithm_validation.png)

---

## 🔮 Future Enhancements

- Several vehicles (multiple knapsack / vehicle routing).
- Hard delivery time windows instead of deadline-based ordering only.
- Or-Opt or 3-Opt moves after 2-Opt.
- Real road data and map coordinates instead of a generated graph.
- Live traffic-dependent edge weights.

## 🙏 Acknowledgement

This project **extends an existing starting repository**:
[rahulmldevai-cyber/Mini-Courier-Planner](https://github.com/rahulmldevai-cyber/Mini-Courier-Planner).
That repository supplied the original academic foundation, which is kept intact here: the `Parcel` model and
dataset generator, the custom Merge Sort, the 2D 0/1 Knapsack DP with its DP-table printout, Dijkstra's
algorithm, the Nearest-Neighbor TSP, the console pipeline in `main.py`, the stage benchmark, the
`small.json` / `large.json` datasets, and the algorithm analysis that `report.md` is adapted from.

The ideas of comparing a 1D Knapsack, validating against brute force and the benchmarking approach were
inspired by the academic reference
[manpreetkaur292006-design/Mini-Courier-Planner-DAA](https://github.com/manpreetkaur292006-design/Mini-Courier-Planner-DAA).
No code was copied from it.

**My modifications in version 2.0 (Srikar Rayaprolu):**
- Streamlit dashboard with seven pages, dark navy/cyan theme and branding (`app.py`, `assets/`, `.streamlit/`).
- 1D space-optimised Knapsack DP, refactor of the 2D DP into table-building and reconstruction steps, input validation.
- 2-Opt route improvement, route expansion and an optional `--two-opt` flag in the console pipeline.
- Stability fix in Merge Sort: the merge step now takes the left element when keys are completely equal (the original took the right one). Outputs on the project datasets are unchanged.
- Dijkstra now raises a clear error for an unknown start node.
- Timed reusable pipeline (`planner.py`), parcel workspace with CRUD, JSON persistence and exports (`store.py`).
- Application validation checks (`validation.py`, 79 checks in 6 suites): brute force, Floyd–Warshall reference, route validator, 2-Opt monotonicity.
- Comparative benchmark suite with averages, medians and `tracemalloc` memory (`benchmark.py`).
- pytest suite (77 tests) with an on-demand pytest runner in the dashboard, real application screenshots and this documentation.

## 📄 License

No license file is included in this repository yet, so default copyright applies and reuse is not
granted. To allow reuse, add a `LICENSE` file (for example MIT) and update this section. Please also
check the license terms of the original starting repository before redistributing.
