"""
planner.py - Reusable dispatch pipeline (added in Mini Courier Planner 2.0).

Runs the same four stages as main.py (Merge Sort -> 0/1 Knapsack DP ->
Dijkstra -> Nearest-Neighbor TSP) plus the optional 2-Opt improvement, and
returns every intermediate result together with per-stage timings measured with
time.perf_counter(). The Streamlit dashboard and the validators use this module;
main.py keeps its original console pipeline.
"""

import math
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from courier_planner.graph import compute_all_pairs_for_nodes
from courier_planner.knapsack import build_dp_table, reconstruct_selection
from courier_planner.parcels import Parcel
from courier_planner.sorting import merge_sort
from courier_planner.tsp import expand_route, nearest_neighbor_tsp, two_opt

DEPOT = 0


@dataclass
class DispatchResult:
    """Everything produced by one run of the dispatch pipeline."""
    capacity: int
    sorted_parcels: List[Parcel]
    selected: List[Parcel]
    rejected: List[Parcel]
    total_value: int
    total_weight: int
    dest_nodes: List[int]
    nn_tour: List[int]
    nn_distance: int
    tour: List[int]
    distance: int
    full_path: List[int]
    two_opt_enabled: bool
    two_opt_moves: int
    dist_matrix: Dict[int, Dict[int, int]]
    path_matrix: Dict[int, Dict[int, List[int]]]
    dp_table: Optional[List[List[int]]] = None
    timings_ms: Dict[str, float] = field(default_factory=dict)

    @property
    def utilization(self) -> float:
        """Fraction of vehicle capacity used (0..1)."""
        return self.total_weight / self.capacity if self.capacity else 0.0

    @property
    def total_time_ms(self) -> float:
        return sum(self.timings_ms.values())

    @property
    def two_opt_saving(self) -> int:
        return self.nn_distance - self.distance


def run_dispatch(parcels: List[Parcel], graph: Dict[int, Dict[int, int]],
                 capacity: int, use_two_opt: bool = True,
                 keep_dp_table: bool = True) -> DispatchResult:
    """
    Executes the full dispatch pipeline and times every algorithmic stage.

    Raises:
        ValueError: on invalid knapsack input or an unreachable destination.
    """
    timings: Dict[str, float] = {}

    t0 = time.perf_counter()
    sorted_parcels = merge_sort(parcels)
    timings["Merge Sort"] = (time.perf_counter() - t0) * 1000.0

    t0 = time.perf_counter()
    dp = build_dp_table(sorted_parcels, capacity)
    selected = reconstruct_selection(dp, sorted_parcels, capacity)
    timings["0/1 Knapsack (2D DP)"] = (time.perf_counter() - t0) * 1000.0
    total_value = dp[len(sorted_parcels)][capacity]
    total_weight = sum(p.weight for p in selected)
    selected_ids = {id(p) for p in selected}
    rejected = [p for p in sorted_parcels if id(p) not in selected_ids]

    dest_nodes = sorted({p.dest_node for p in selected})
    nodes_of_interest = [DEPOT] + [n for n in dest_nodes if n != DEPOT]

    t0 = time.perf_counter()
    dist_matrix, path_matrix = compute_all_pairs_for_nodes(graph, nodes_of_interest)
    timings["Dijkstra"] = (time.perf_counter() - t0) * 1000.0

    for u in nodes_of_interest:
        for v in nodes_of_interest:
            if math.isinf(dist_matrix[u][v]):
                raise ValueError(f"Node {v} is unreachable from node {u}")

    t0 = time.perf_counter()
    nn_tour, nn_path, nn_distance = nearest_neighbor_tsp(DEPOT, dest_nodes, dist_matrix, path_matrix)
    timings["Nearest-Neighbor TSP"] = (time.perf_counter() - t0) * 1000.0

    tour, distance, full_path, moves = nn_tour, nn_distance, nn_path, 0
    if use_two_opt:
        t0 = time.perf_counter()
        tour, distance, moves = two_opt(nn_tour, dist_matrix)
        full_path = expand_route(tour, path_matrix)
        timings["2-Opt"] = (time.perf_counter() - t0) * 1000.0

    return DispatchResult(
        capacity=capacity,
        sorted_parcels=sorted_parcels,
        selected=selected,
        rejected=rejected,
        total_value=total_value,
        total_weight=total_weight,
        dest_nodes=dest_nodes,
        nn_tour=nn_tour,
        nn_distance=nn_distance,
        tour=tour,
        distance=distance,
        full_path=full_path,
        two_opt_enabled=use_two_opt,
        two_opt_moves=moves,
        dist_matrix=dist_matrix,
        path_matrix=path_matrix,
        dp_table=dp if keep_dp_table else None,
        timings_ms=timings,
    )
