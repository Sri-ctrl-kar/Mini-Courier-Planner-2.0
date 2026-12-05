# Benchmark results (measured)

Generated: 2026-12-05T05:57:16 | Python 3.13.18 | 7 timed trials after 1 warm-up call(s), time.perf_counter()

**A. Sorting (custom Merge Sort vs built-in baseline)**

| Algorithm | N | Avg (ms) | Median (ms) | Space | Same order |
|---|---:|---:|---:|---|---|
| Custom Merge Sort | 100 | 0.097 | 0.090 | O(N) | Yes |
| Built-in sorted() baseline | 100 | 0.010 | 0.010 | O(N) | Yes |
| Custom Merge Sort | 500 | 0.617 | 0.620 | O(N) | Yes |
| Built-in sorted() baseline | 500 | 0.092 | 0.087 | O(N) | Yes |
| Custom Merge Sort | 1000 | 1.376 | 1.366 | O(N) | Yes |
| Built-in sorted() baseline | 1000 | 0.204 | 0.204 | O(N) | Yes |
| Custom Merge Sort | 5000 | 8.759 | 8.727 | O(N) | Yes |
| Built-in sorted() baseline | 5000 | 1.642 | 1.453 | O(N) | Yes |
| Custom Merge Sort | 10000 | 19.706 | 19.724 | O(N) | Yes |
| Built-in sorted() baseline | 10000 | 3.317 | 3.307 | O(N) | Yes |

**B. 0/1 Knapsack: 2D DP vs 1D DP**

| Algorithm | N | W | Avg (ms) | Median (ms) | Space | DP cells | Peak memory (KiB) | Optimal value |
|---|---:|---:|---:|---:|---|---:|---:|---:|
| 2D Knapsack DP | 50 | 100 | 0.362 | 0.356 | O(N*W) | 5,151 | 89.2 | 805 |
| 1D Knapsack DP | 50 | 100 | 0.183 | 0.175 | O(W) | 101 | 3.7 | 805 |
| 2D Knapsack DP | 100 | 150 | 1.056 | 1.054 | O(N*W) | 15,251 | 309.5 | 1592 |
| 1D Knapsack DP | 100 | 150 | 0.526 | 0.529 | O(W) | 151 | 5.9 | 1592 |
| 2D Knapsack DP | 250 | 150 | 2.656 | 2.655 | O(N*W) | 37,901 | 664.5 | 2500 |
| 1D Knapsack DP | 250 | 150 | 1.292 | 1.288 | O(W) | 151 | 5.9 | 2500 |
| 2D Knapsack DP | 500 | 150 | 5.536 | 5.516 | O(N*W) | 75,651 | 1118.6 | 3073 |
| 1D Knapsack DP | 500 | 150 | 2.532 | 2.532 | O(W) | 151 | 5.9 | 3073 |
| 2D Knapsack DP | 500 | 500 | 20.376 | 20.203 | O(N*W) | 251,001 | 5190.1 | 6322 |
| 1D Knapsack DP | 500 | 500 | 11.315 | 11.291 | O(W) | 501 | 19.6 | 6322 |
| 2D Knapsack DP | 1000 | 500 | 40.983 | 41.018 | O(N*W) | 501,501 | 8349.4 | 8251 |
| 1D Knapsack DP | 1000 | 500 | 21.580 | 21.578 | O(W) | 501 | 19.6 | 8251 |

**C. Routing: Nearest-Neighbor vs Nearest-Neighbor + 2-Opt** (150-node graph; Dijkstra distance matrix precomputed, not timed)

| Algorithm | Stops (K) | Avg (ms) | Median (ms) | Space | Route distance | Improvement |
|---|---:|---:|---:|---|---:|---:|
| Nearest-Neighbor | 10 | 0.007 | 0.006 | O(K) | 211 | - |
| Nearest-Neighbor + 2-Opt | 10 | 0.020 | 0.019 | O(K) | 202 | 4.3% |
| Nearest-Neighbor | 25 | 0.031 | 0.028 | O(K) | 426 | - |
| Nearest-Neighbor + 2-Opt | 25 | 0.142 | 0.135 | O(K) | 403 | 5.4% |
| Nearest-Neighbor | 50 | 0.097 | 0.094 | O(K) | 601 | - |
| Nearest-Neighbor + 2-Opt | 50 | 0.649 | 0.641 | O(K) | 533 | 11.3% |
| Nearest-Neighbor | 75 | 0.204 | 0.201 | O(K) | 836 | - |
| Nearest-Neighbor + 2-Opt | 75 | 1.157 | 1.149 | O(K) | 756 | 9.6% |
| Nearest-Neighbor | 100 | 0.356 | 0.351 | O(K) | 925 | - |
| Nearest-Neighbor + 2-Opt | 100 | 2.603 | 2.606 | O(K) | 856 | 7.5% |

**D. Dijkstra single-source shortest paths** (connected graphs, ~4V edges)

| Algorithm | V | E | Avg (ms) | Median (ms) | Space |
|---|---:|---:|---:|---:|---|
| Dijkstra (binary heap) | 50 | 199 | 0.037 | 0.036 | O(V) |
| Dijkstra (binary heap) | 100 | 399 | 0.082 | 0.079 | O(V) |
| Dijkstra (binary heap) | 200 | 799 | 0.165 | 0.165 | O(V) |
| Dijkstra (binary heap) | 400 | 1599 | 0.404 | 0.397 | O(V) |
| Dijkstra (binary heap) | 800 | 3199 | 0.887 | 0.875 | O(V) |
| Dijkstra (binary heap) | 1600 | 6399 | 1.897 | 1.893 | O(V) |
