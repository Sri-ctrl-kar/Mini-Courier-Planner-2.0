"""
validation.py - Algorithm correctness validation suite (Mini Courier Planner 2.0).

Every check here runs the project's real implementations against an
independent reference and records the outcome of each case:

1. Merge Sort         - ordering rules, stability, edge cases; compared with a
                        reference ordering produced by Python's sorted() (used
                        only as a test oracle, never inside the pipeline).
2. 2D vs 1D Knapsack  - both DP formulations must return the same optimum.
3. Brute force        - 2D DP optimum compared with exhaustive subset search on
                        small inputs only (n <= BRUTE_FORCE_LIMIT).
4. Dijkstra           - distances compared with Floyd-Warshall; reconstructed
                        paths must use real edges and add up to the distance.
5. TSP route          - depot start/end, every required stop exactly once,
                        valid and continuous road path, correct distances.
6. 2-Opt              - route stays valid and its length never increases.

All random inputs use fixed seeds, so results are reproducible.
"""

import random
import time
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Sequence, Tuple

from courier_planner.graph import compute_all_pairs_for_nodes, dijkstra, reconstruct_path
from courier_planner.knapsack import build_dp_table, reconstruct_selection, solve_knapsack, solve_knapsack_1d
from courier_planner.parcels import Parcel, generate_connected_graph, generate_dataset
from courier_planner.sorting import merge_sort
from courier_planner.tsp import expand_route, nearest_neighbor_tsp, two_opt

BRUTE_FORCE_LIMIT = 16  # 2^16 = 65,536 subsets: the largest input brute force is allowed on


# ---------------------------------------------------------------------------
# Result containers
# ---------------------------------------------------------------------------
@dataclass
class CaseResult:
    case: str
    passed: bool
    detail: str = ""


@dataclass
class ValidationReport:
    name: str
    complexity: str
    cases: List[CaseResult] = field(default_factory=list)
    time_ms: float = 0.0

    @property
    def total(self) -> int:
        return len(self.cases)

    @property
    def passed(self) -> int:
        return sum(1 for c in self.cases if c.passed)

    @property
    def failed(self) -> int:
        return self.total - self.passed

    @property
    def status(self) -> str:
        return "PASS" if self.total and self.failed == 0 else "FAIL"

    def add(self, case: str, passed: bool, detail: str = "") -> None:
        self.cases.append(CaseResult(case, bool(passed), detail))


def _timed(report: ValidationReport, fn: Callable[[ValidationReport], None]) -> ValidationReport:
    t0 = time.perf_counter()
    fn(report)
    report.time_ms = (time.perf_counter() - t0) * 1000.0
    return report


def _random_parcels(n: int, seed: int, max_weight: int = 10, num_nodes: int = 8) -> List[Parcel]:
    rng = random.Random(seed)
    return [Parcel(id=i, weight=rng.randint(1, max_weight), value=rng.randint(1, 50),
                   deadline=rng.randint(1, 10), dest_node=rng.randint(1, num_nodes - 1))
            for i in range(1, n + 1)]


def _key(p: Parcel) -> Tuple[int, int, int]:
    return (p.deadline, -p.value, p.id)


# ---------------------------------------------------------------------------
# 1. Merge Sort
# ---------------------------------------------------------------------------
def is_correctly_ordered(parcels: Sequence[Parcel]) -> bool:
    """True if deadline ascends and, for equal deadlines, priority descends."""
    for a, b in zip(parcels, parcels[1:]):
        if a.deadline > b.deadline:
            return False
        if a.deadline == b.deadline and a.value < b.value:
            return False
    return True


def validate_merge_sort() -> ValidationReport:
    def run(r: ValidationReport) -> None:
        r.add("Empty list", merge_sort([]) == [], "[] -> []")
        one = [Parcel(1, 3, 10, 4, 2)]
        r.add("Single element", merge_sort(one) == one, "1 element unchanged")

        deadlines = [Parcel(i, 1, 10, d, 1) for i, d in enumerate([5, 1, 4, 2, 3], start=1)]
        out = merge_sort(deadlines)
        r.add("Deadline ordering (ascending)", [p.deadline for p in out] == [1, 2, 3, 4, 5],
              f"deadlines -> {[p.deadline for p in out]}")

        prio = [Parcel(i, 1, v, 3, 1) for i, v in enumerate([10, 40, 25, 5], start=1)]
        out = merge_sort(prio)
        r.add("Priority ordering for equal deadlines (descending)",
              [p.value for p in out] == [40, 25, 10, 5], f"priorities -> {[p.value for p in out]}")

        dups = [Parcel(i, 2, v, d, 1) for i, (d, v) in
                enumerate([(2, 9), (1, 9), (2, 9), (1, 9), (2, 3)], start=1)]
        out = merge_sort(dups)
        r.add("Duplicate key values", [_key(p) for p in out] == sorted(_key(p) for p in dups),
              f"ids -> {[p.id for p in out]}")

        # Stability: identical (deadline, priority, id); weight records input order.
        tied = [Parcel(7, w, 20, 3, 1) for w in range(1, 9)]
        out = merge_sort(tied)
        r.add("Stability for completely equal keys", [p.weight for p in out] == list(range(1, 9)),
              f"input order {list(range(1, 9))} -> {[p.weight for p in out]}")

        r.add("Input list not mutated", [p.deadline for p in deadlines] == [5, 1, 4, 2, 3])

        for seed in range(10):
            data = _random_parcels(random.Random(seed).randint(2, 300), seed)
            out = merge_sort(data)
            ok = [_key(p) for p in out] == sorted(_key(p) for p in data) and is_correctly_ordered(out)
            r.add(f"Random list seed={seed} (n={len(data)}) vs reference", ok)

    return _timed(ValidationReport("Merge Sort correctness", "Time O(N log N), Space O(N)"), run)


# ---------------------------------------------------------------------------
# 2-3. Knapsack
# ---------------------------------------------------------------------------
def brute_force_knapsack(parcels: List[Parcel], capacity: int) -> Tuple[int, List[int]]:
    """
    Exhaustive 0/1 Knapsack: tries all 2^n subsets. Exponential - only for tiny n.

    Returns:
        (best_value, list of parcel indices in one optimal subset)
    """
    n = len(parcels)
    if n > BRUTE_FORCE_LIMIT:
        raise ValueError(f"Brute force refused for n={n} (limit {BRUTE_FORCE_LIMIT}): O(2^n) subsets")
    best_value, best_mask = 0, 0
    for mask in range(1 << n):
        weight = value = 0
        for i in range(n):
            if mask >> i & 1:
                weight += parcels[i].weight
                value += parcels[i].value
        if weight <= capacity and value > best_value:
            best_value, best_mask = value, mask
    return best_value, [i for i in range(n) if best_mask >> i & 1]


def knapsack_comparison_cases() -> List[Tuple[str, List[Parcel], int]]:
    cases = []
    for n, w, seed in [(0, 10, 1), (1, 0, 2), (5, 7, 3), (10, 25, 4), (25, 40, 5),
                       (50, 60, 6), (100, 100, 7), (200, 150, 8), (500, 150, 9)]:
        cases.append((f"n={n}, W={w}", _random_parcels(n, seed), w))
    return cases


def validate_knapsack_1d_vs_2d(extra_cases: Optional[List[Tuple[str, List[Parcel], int]]] = None
                               ) -> ValidationReport:
    def run(r: ValidationReport) -> None:
        for label, parcels, cap in knapsack_comparison_cases() + (extra_cases or []):
            _, v2, _ = solve_knapsack(parcels, cap)
            v1 = solve_knapsack_1d(parcels, cap)
            r.add(label, v1 == v2, f"2D={v2}, 1D={v1}")

    return _timed(ValidationReport("2D vs 1D Knapsack equivalence",
                                   "Both O(N*W) time; 2D O(N*W) space, 1D O(W) space"), run)


def validate_knapsack_bruteforce() -> ValidationReport:
    def run(r: ValidationReport) -> None:
        seed = 100
        for n in (0, 1, 2, 4, 6, 8, 10, 12):
            for cap in (0, 5, 12, 25):
                seed += 1
                parcels = _random_parcels(n, seed)
                dp = build_dp_table(parcels, cap)
                dp_value = dp[n][cap]
                chosen = reconstruct_selection(dp, parcels, cap)
                bf_value, _ = brute_force_knapsack(parcels, cap)
                ok = (dp_value == bf_value
                      and sum(p.weight for p in chosen) <= cap
                      and sum(p.value for p in chosen) == dp_value)
                r.add(f"n={n}, W={cap}, seed={seed}", ok,
                      f"DP={dp_value}, brute force={bf_value}, reconstructed={sum(p.value for p in chosen)}")

    return _timed(ValidationReport("Knapsack brute-force validation",
                                   f"Brute force O(2^n * n), run only for n <= {BRUTE_FORCE_LIMIT}"), run)


# ---------------------------------------------------------------------------
# 4. Dijkstra
# ---------------------------------------------------------------------------
def floyd_warshall(graph: Dict[int, Dict[int, int]]) -> Dict[int, Dict[int, float]]:
    """Independent O(V^3) all-pairs reference used only for validation."""
    nodes = list(graph)
    dist = {u: {v: (0 if u == v else float("inf")) for v in nodes} for u in nodes}
    for u in nodes:
        for v, w in graph[u].items():
            dist[u][v] = min(dist[u][v], w)
    for k in nodes:
        dk = dist[k]
        for i in nodes:
            di = dist[i]
            dik = di[k]
            if dik == float("inf"):
                continue
            for j in nodes:
                if dik + dk[j] < di[j]:
                    di[j] = dik + dk[j]
    return dist


def path_length(graph: Dict[int, Dict[int, int]], path: List[int]) -> Optional[int]:
    """Length of a node path, or None if a consecutive pair is not a graph edge."""
    total = 0
    for u, v in zip(path, path[1:]):
        if v not in graph.get(u, {}):
            return None
        total += graph[u][v]
    return total


def dijkstra_test_graphs() -> List[Tuple[str, Dict[int, Dict[int, int]]]]:
    graphs = [("Textbook 5-node graph", {0: {1: 4, 2: 2}, 1: {0: 4, 2: 1, 3: 5},
                                          2: {0: 2, 1: 1, 3: 8, 4: 10}, 3: {1: 5, 2: 8, 4: 2},
                                          4: {2: 10, 3: 2}})]
    for v, seed in [(2, 11), (8, 12), (15, 13), (30, 14), (60, 15), (100, 42)]:
        graphs.append((f"Random connected graph V={v}, seed={seed}", generate_connected_graph(v, seed=seed)))
    return graphs


def validate_dijkstra() -> ValidationReport:
    def run(r: ValidationReport) -> None:
        for label, graph in dijkstra_test_graphs():
            ref = floyd_warshall(graph)
            sources = list(graph)[:5]
            ok, bad = True, ""
            for s in sources:
                dist, pred = dijkstra(graph, s)
                for t in graph:
                    if dist[t] != ref[s][t]:
                        ok, bad = False, f"d({s},{t}) Dijkstra={dist[t]} reference={ref[s][t]}"
                        break
                    path = reconstruct_path(pred, s, t)
                    if not path or path[0] != s or path[-1] != t or path_length(graph, path) != dist[t]:
                        ok, bad = False, f"invalid path {s}->{t}: {path}"
                        break
                if not ok:
                    break
            r.add(label, ok, bad or f"{len(sources)} sources x {len(graph)} targets match Floyd-Warshall")

        disconnected = {0: {1: 3}, 1: {0: 3}, 2: {}}
        dist, pred = dijkstra(disconnected, 0)
        r.add("Unreachable node reported as infinity", dist[2] == float("inf")
              and reconstruct_path(pred, 0, 2) == [], f"d(0,2)={dist[2]}")

    return _timed(ValidationReport("Dijkstra correctness", "Time O((V+E) log V), Space O(V)"), run)


# ---------------------------------------------------------------------------
# 5-6. Route validation
# ---------------------------------------------------------------------------
def validate_route(graph: Dict[int, Dict[int, int]], depot: int, required_stops: Sequence[int],
                   tour_stops: List[int], full_path: List[int], reported_distance: float,
                   dist_matrix: Dict[int, Dict[int, int]],
                   path_matrix: Dict[int, Dict[int, List[int]]]) -> Dict[str, Tuple[bool, str]]:
    """
    Checks a delivery route against every rule a valid courier tour must satisfy.

    Returns:
        Mapping check-name -> (passed, explanation).
    """
    checks: Dict[str, Tuple[bool, str]] = {}
    required = set(required_stops) - {depot}

    checks["Depot start and end"] = (
        bool(tour_stops) and tour_stops[0] == depot and tour_stops[-1] == depot
        and bool(full_path) and full_path[0] == depot and full_path[-1] == depot,
        f"tour {tour_stops[:1]}...{tour_stops[-1:]}")

    interior = tour_stops[1:-1]
    checks["Every required stop visited exactly once"] = (
        sorted(interior) == sorted(required) and len(interior) == len(set(interior)),
        f"{len(interior)} stops visited, {len(required)} required")

    bad_edges = [(u, v) for u, v in zip(full_path, full_path[1:]) if v not in graph.get(u, {})]
    checks["All road segments are real graph edges"] = (
        not bad_edges, f"{len(full_path) - 1} segments" + (f", invalid: {bad_edges[:3]}" if bad_edges else ""))

    expanded = expand_route(tour_stops, path_matrix)
    legs_ok = all(path_matrix[u][v][:1] == [u] and path_matrix[u][v][-1:] == [v]
                  for u, v in zip(tour_stops, tour_stops[1:]))
    checks["Expanded road path is continuous"] = (
        legs_ok and expanded == full_path, "path = concatenation of leg paths, each leg joins its stops")

    leg_errors = []
    for u, v in zip(tour_stops, tour_stops[1:]):
        if path_length(graph, path_matrix[u][v]) != dist_matrix[u][v]:
            leg_errors.append((u, v))
    checks["Leg distances equal shortest-path distances"] = (
        not leg_errors, f"{len(tour_stops) - 1} legs" + (f", wrong: {leg_errors[:3]}" if leg_errors else ""))

    edge_sum = path_length(graph, full_path)
    checks["Total distance equals sum of edge weights"] = (
        edge_sum is not None and edge_sum == reported_distance,
        f"edge sum={edge_sum}, reported={reported_distance}")
    return checks


def route_instances() -> List[Tuple[str, List[Parcel], Dict[int, Dict[int, int]], int]]:
    """Reproducible routing instances: the two project datasets plus generated ones."""
    import os
    from courier_planner.parcels import load_dataset_from_json

    data_dir = os.path.join(os.path.dirname(__file__), "data")
    instances = []
    for name in ("small", "large"):
        path = os.path.join(data_dir, f"{name}.json")
        if os.path.exists(path):
            parcels, graph, cap = load_dataset_from_json(path)
            instances.append((f"{name}.json dataset", parcels, graph, cap))
    for n, v, cap, seed in [(20, 12, 40, 21), (60, 30, 80, 22), (120, 50, 120, 23), (300, 80, 200, 24)]:
        parcels, graph, cap = generate_dataset(n, v, cap, seed=seed)
        instances.append((f"Generated N={n}, V={v}, W={cap}", parcels, graph, cap))
    return instances


def _plan_routes(parcels, graph, cap):
    selected, _, _ = solve_knapsack(merge_sort(parcels), cap)
    stops = sorted({p.dest_node for p in selected})
    dist, paths = compute_all_pairs_for_nodes(graph, [0] + [s for s in stops if s != 0])
    nn_tour, nn_path, nn_dist = nearest_neighbor_tsp(0, stops, dist, paths)
    return stops, dist, paths, nn_tour, nn_path, nn_dist


def validate_tsp_routes() -> ValidationReport:
    def run(r: ValidationReport) -> None:
        for label, parcels, graph, cap in route_instances():
            stops, dist, paths, tour, full, total = _plan_routes(parcels, graph, cap)
            checks = validate_route(graph, 0, stops, tour, full, total, dist, paths)
            failed = [k for k, (ok, _) in checks.items() if not ok]
            r.add(f"{label}: NN route, {len(stops)} stops, {total} km", not failed,
                  "all 6 route checks passed" if not failed else f"failed: {failed}")
        # Edge case: no deliveries.
        tour, full, total = nearest_neighbor_tsp(0, [], {0: {0: 0}}, {0: {0: [0]}})
        r.add("No delivery stops -> depot-only route", tour == [0, 0] and full == [0] and total == 0)

    return _timed(ValidationReport("TSP route validation",
                                   "Nearest-Neighbor O(K^2); validator O(K + path length)"), run)


def validate_two_opt() -> ValidationReport:
    def run(r: ValidationReport) -> None:
        for label, parcels, graph, cap in route_instances():
            stops, dist, paths, nn_tour, _, nn_dist = _plan_routes(parcels, graph, cap)
            tour, opt_dist, moves = two_opt(nn_tour, dist)
            full = expand_route(tour, paths)
            checks = validate_route(graph, 0, stops, tour, full, opt_dist, dist, paths)
            failed = [k for k, (ok, _) in checks.items() if not ok]
            saving = nn_dist - opt_dist
            ok = not failed and opt_dist <= nn_dist
            pct = (saving / nn_dist * 100) if nn_dist else 0.0
            r.add(f"{label}: NN {nn_dist} km -> 2-Opt {opt_dist} km", ok,
                  (f"improvement {saving} km ({pct:.1f}%), {moves} moves" if saving
                   else "no improving move found: 0 km improvement")
                  + ("" if not failed else f"; failed: {failed}"))

    return _timed(ValidationReport("2-Opt improvement validation",
                                   "O(K^2) per pass; never increases route length"), run)


def run_all_validations() -> List[ValidationReport]:
    return [validate_merge_sort(), validate_knapsack_1d_vs_2d(), validate_knapsack_bruteforce(),
            validate_dijkstra(), validate_tsp_routes(), validate_two_opt()]


def main() -> None:
    reports = run_all_validations()
    print("\n" + "=" * 86)
    print("            MINI COURIER PLANNER 2.0 - ALGORITHM VALIDATION SUITE")
    print("=" * 86)
    print(f"{'Validation':<36}{'Tests':>7}{'Passed':>8}{'Failed':>8}{'Time (ms)':>12}{'Status':>9}")
    print("-" * 86)
    for rep in reports:
        print(f"{rep.name:<36}{rep.total:>7}{rep.passed:>8}{rep.failed:>8}{rep.time_ms:>12.2f}{rep.status:>9}")
    print("-" * 86)
    total = sum(r.total for r in reports)
    passed = sum(r.passed for r in reports)
    print(f"{'TOTAL':<36}{total:>7}{passed:>8}{total - passed:>8}")
    for rep in reports:
        for c in rep.cases:
            if not c.passed:
                print(f"  [FAIL] {rep.name}: {c.case} - {c.detail}")
    for rep in reports:
        if rep.name.startswith("2-Opt"):
            print("\n2-Opt results:")
            for c in rep.cases:
                print(f"  - {c.case}: {c.detail}")
    print("=" * 86 + "\n")


if __name__ == "__main__":
    main()
