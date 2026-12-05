# courier_planner package

This folder contains the algorithm package of **Mini Courier Planner 2.0**.
The full project documentation (developer details, algorithms, complexity,
installation, testing, benchmarks and screenshots) is in the
[root README](../README.md).

| Module | Purpose |
|---|---|
| `parcels.py` | `Parcel` dataclass, reproducible dataset and graph generator, JSON load/save |
| `sorting.py` | Custom Merge Sort (deadline ascending, priority descending, stable) |
| `knapsack.py` | 0/1 Knapsack: 2D DP with reconstruction, 1D space-optimised DP |
| `graph.py` | Dijkstra's algorithm (binary heap) and path reconstruction |
| `tsp.py` | Nearest-Neighbor TSP, 2-Opt improvement, route expansion |
| `planner.py` | Timed end-to-end dispatch pipeline used by the dashboard |
| `store.py` | Workspace: parcel CRUD, validation, JSON persistence, CSV/JSON export |
| `validation.py` | Correctness validation suite (brute force, Floyd–Warshall, route checks) |
| `benchmark.py` | Stage benchmarks and comparative benchmark suite |
| `main.py` | Original console pipeline |
