"""
tsp.py - Traveling Salesperson Problem (TSP) Nearest-Neighbor Approximation.

Finds an efficient delivery tour starting from depot (node 0), visiting all
destinations of selected parcels, and returning to the depot. Uses the Greedy
Nearest-Neighbor heuristic over the shortest-path metric graph computed by Dijkstra.
"""

from typing import Dict, List, Tuple


def nearest_neighbor_tsp(depot: int, delivery_nodes: List[int],
                         dist_matrix: Dict[int, Dict[int, int]],
                         path_matrix: Dict[int, Dict[int, List[int]]]) -> Tuple[List[int], List[int], int]:
    """
    Computes a delivery tour using the Nearest-Neighbor heuristic.

    Algorithm:
    1. Start at depot (node 0).
    2. Among all unvisited delivery destinations, greedily choose the one with
       the smallest shortest-path distance from the current node.
    3. Move to that destination, mark it visited, and append to the tour.
    4. Repeat until all destinations are visited.
    5. Return from the last destination back to the depot.

    Complexity:
        For K delivery stops:
        - Tour construction: O(K^2) comparisons.
        - Approximation ratio: O(log K) for metric TSP; widely used in real-time dispatch.

    Args:
        depot: Index of the central depot (node 0).
        delivery_nodes: List of destination node indices for loaded parcels.
        dist_matrix: Pairwise shortest distances from Dijkstra.
        path_matrix: Pairwise node-by-node shortest paths from Dijkstra.

    Returns:
        Tuple of:
        - tour_stops: Sequence of delivery stops visited [depot, stop_1, ..., depot].
        - full_path: Complete node-by-node path through the road network.
        - total_distance: Total distance units of the closed round-trip tour.
    """
    # Filter out duplicate destinations and exclude depot from unvisited set
    unvisited = set(delivery_nodes)
    unvisited.discard(depot)

    if not unvisited:
        # Trivial case: no parcels or all at depot
        return [depot, depot], [depot], 0

    tour_stops: List[int] = [depot]
    full_path: List[int] = [depot]
    total_distance: int = 0
    current_node = depot

    while unvisited:
        # Find the nearest unvisited delivery location
        # Tie-break by node index for deterministic routing
        next_node = min(
            unvisited,
            key=lambda candidate: (dist_matrix[current_node][candidate], candidate)
        )

        leg_distance = dist_matrix[current_node][next_node]
        total_distance += leg_distance

        # Append intermediate road nodes (excluding the first since it's current_node)
        leg_path = path_matrix[current_node][next_node]
        if len(leg_path) > 1:
            full_path.extend(leg_path[1:])

        tour_stops.append(next_node)
        unvisited.remove(next_node)
        current_node = next_node

    # Return leg: from the last delivery stop back to the depot
    return_dist = dist_matrix[current_node][depot]
    total_distance += return_dist
    return_path = path_matrix[current_node][depot]
    if len(return_path) > 1:
        full_path.extend(return_path[1:])
    tour_stops.append(depot)

    return tour_stops, full_path, total_distance


def tour_distance(tour_stops: List[int], dist_matrix: Dict[int, Dict[int, int]]) -> int:
    """Sum of shortest-path leg distances along a closed tour of stops. O(K)."""
    return sum(dist_matrix[tour_stops[i]][tour_stops[i + 1]] for i in range(len(tour_stops) - 1))


def expand_route(tour_stops: List[int],
                 path_matrix: Dict[int, Dict[int, List[int]]]) -> List[int]:
    """
    Expands a sequence of delivery stops into the full junction-by-junction road
    path by concatenating the Dijkstra shortest path of every leg.
    """
    if not tour_stops:
        return []
    full_path: List[int] = [tour_stops[0]]
    for i in range(len(tour_stops) - 1):
        leg_path = path_matrix[tour_stops[i]][tour_stops[i + 1]]
        if len(leg_path) > 1:
            full_path.extend(leg_path[1:])
    return full_path


def two_opt(tour_stops: List[int],
            dist_matrix: Dict[int, Dict[int, int]],
            max_passes: int = 1000) -> Tuple[List[int], int, int]:
    """
    Improves a closed tour with the 2-Opt local-search heuristic.

    A 2-Opt move removes two legs (a->b) and (c->e) and reconnects the tour as
    (a->c) and (b->e) by reversing the segment b..c. The move is applied only when

        delta = d(a,c) + d(b,e) - d(a,b) - d(c,e) < 0

    so the tour length strictly decreases with every accepted move and can never
    increase. The depot stays fixed at both ends. The search stops when a full pass
    finds no improving move (a 2-optimal tour) - this is a LOCAL optimum, not a
    guaranteed global optimum.

    The distances are Dijkstra shortest-path distances on an undirected road
    network, so d(u, v) == d(v, u) and reversing a segment does not change the
    length of the legs inside it.

    Complexity:
        O(K^2) per pass for K stops; the number of passes is input dependent.
        Space: O(K).

    Args:
        tour_stops: Closed tour [depot, s1, ..., sk, depot].
        dist_matrix: Pairwise shortest distances.
        max_passes: Safety cap on full improvement passes.

    Returns:
        Tuple of (improved_tour, improved_distance, accepted_moves).
    """
    tour = list(tour_stops)
    accepted_moves = 0
    n = len(tour)
    if n < 5:
        # Fewer than 3 interior stops: every ordering is equivalent or a reversal.
        return tour, tour_distance(tour, dist_matrix), 0

    passes = 0
    improved = True
    while improved and passes < max_passes:
        improved = False
        passes += 1
        for i in range(1, n - 2):
            for k in range(i + 1, n - 1):
                a, b = tour[i - 1], tour[i]
                c, e = tour[k], tour[k + 1]
                delta = (dist_matrix[a][c] + dist_matrix[b][e]
                         - dist_matrix[a][b] - dist_matrix[c][e])
                if delta < 0:
                    tour[i:k + 1] = reversed(tour[i:k + 1])
                    accepted_moves += 1
                    improved = True

    return tour, tour_distance(tour, dist_matrix), accepted_moves


def print_route_summary(tour_stops: List[int], full_path: List[int],
                        total_distance: int,
                        dist_matrix: Dict[int, Dict[int, int]]) -> None:
    """
    Prints a clear, formatted summary of the courier's delivery route.

    Args:
        tour_stops: Main stops in delivery order.
        full_path: Complete sequence of vertices traversed.
        total_distance: Cumulative travel distance.
        dist_matrix: Pairwise distance matrix for leg details.
    """
    print("\n" + "=" * 70)
    print("COURIER DELIVERY ROUTE PLAN (Nearest-Neighbor TSP)")
    print("=" * 70)

    # 1. Delivery Stops
    stops_display = " -> ".join(
        f"Depot({s})" if s == 0 else f"Node {s}" for s in tour_stops
    )
    print(f"Delivery Stop Sequence ({len(tour_stops) - 1} legs):")
    print(f"  {stops_display}\n")

    # 2. Leg-by-leg breakdown
    print("Leg-by-Leg Details:")
    cum_dist = 0
    for i in range(len(tour_stops) - 1):
        u = tour_stops[i]
        v = tour_stops[i + 1]
        leg_len = dist_matrix[u][v]
        cum_dist += leg_len
        u_label = f"Depot(0)" if u == 0 else f"Node {u}"
        v_label = f"Depot(0)" if v == 0 else f"Node {v}"
        print(f"  Leg {i + 1:2d}: {u_label:<10} --> {v_label:<10} | Distance: {leg_len:3d} km | Cum: {cum_dist:3d} km")

    # 3. Full road network navigation
    print("\nDetailed Road-Network Navigation (All Junctions Traversed):")
    nav_str = " -> ".join(str(n) for n in full_path)
    print(f"  {nav_str}")

    print(f"\nTotal Round-Trip Distance: {total_distance} km")
    print("=" * 70 + "\n")


if __name__ == "__main__":
    # Self-test with simulated pairwise distances
    sample_depot = 0
    sample_deliveries = [2, 4, 1]

    # Symmetric distance matrix
    sample_dist = {
        0: {0: 0, 1: 10, 2: 15, 4: 20},
        1: {0: 10, 1: 0, 2: 35, 4: 25},
        2: {0: 15, 1: 35, 2: 0, 4: 30},
        4: {0: 20, 1: 25, 2: 30, 4: 0}
    }

    sample_paths = {
        u: {v: [u, v] for v in sample_dist[u]}
        for u in sample_dist
    }

    stops, full, total_dist = nearest_neighbor_tsp(
        sample_depot, sample_deliveries, sample_dist, sample_paths
    )
    print_route_summary(stops, full, total_dist, sample_dist)

