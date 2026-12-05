import pytest

from courier_planner.graph import compute_all_pairs_for_nodes, dijkstra, reconstruct_path
from courier_planner.parcels import generate_connected_graph, load_dataset_from_json
from courier_planner.planner import run_dispatch
from courier_planner.store import DATASETS
from courier_planner.tsp import expand_route, nearest_neighbor_tsp, tour_distance, two_opt
from courier_planner.validation import floyd_warshall, path_length, validate_route

TEXTBOOK = {0: {1: 4, 2: 2}, 1: {0: 4, 2: 1, 3: 5}, 2: {0: 2, 1: 1, 3: 8, 4: 10}, 3: {1: 5, 2: 8, 4: 2},
            4: {2: 10, 3: 2}}


def test_dijkstra_textbook():
    dist, pred = dijkstra(TEXTBOOK, 0)
    assert dist == {0: 0, 1: 3, 2: 2, 3: 8, 4: 10}
    assert reconstruct_path(pred, 0, 4) == [0, 2, 1, 3, 4]


@pytest.mark.parametrize("v,seed", [(5, 1), (20, 2), (50, 3), (100, 42)])
def test_dijkstra_matches_floyd_warshall(v, seed):
    g = generate_connected_graph(v, seed=seed)
    ref = floyd_warshall(g)
    for s in list(g)[:4]:
        dist, pred = dijkstra(g, s)
        for t in g:
            assert dist[t] == ref[s][t]
            assert path_length(g, reconstruct_path(pred, s, t)) == dist[t]


def test_dijkstra_unreachable_and_bad_start():
    dist, pred = dijkstra({0: {1: 1}, 1: {0: 1}, 2: {}}, 0)
    assert dist[2] == float("inf") and reconstruct_path(pred, 0, 2) == []
    with pytest.raises(ValueError):
        dijkstra(TEXTBOOK, 99)


def plan(name, two):
    ps, g, cap = load_dataset_from_json(DATASETS[name])
    return g, run_dispatch(ps, g, cap, use_two_opt=two)


@pytest.mark.parametrize("name", ["small", "large"])
@pytest.mark.parametrize("two", [False, True])
def test_routes_valid(name, two):
    g, r = plan(name, two)
    checks = validate_route(g, 0, r.dest_nodes, r.tour, r.full_path, r.distance, r.dist_matrix, r.path_matrix)
    assert all(ok for ok, _ in checks.values()), checks
    assert r.distance <= r.nn_distance


def test_original_distances_preserved():
    assert plan("small", False)[1].distance == 122
    assert plan("large", False)[1].distance == 259


def test_two_opt_monotonic_on_many_instances():
    for seed in range(25):
        g = generate_connected_graph(40, extra_edge_factor=0.1, seed=seed)
        stops = list(range(1, 40, 2))
        dist, paths = compute_all_pairs_for_nodes(g, [0] + stops)
        nn_tour, _, nn_d = nearest_neighbor_tsp(0, stops, dist, paths)
        tour, d, moves = two_opt(nn_tour, dist)
        assert d <= nn_d and d == tour_distance(tour, dist)
        assert tour[0] == tour[-1] == 0 and sorted(tour[1:-1]) == stops
        if moves == 0:
            assert d == nn_d  # zero improvement is reported, never invented


def test_two_opt_trivial_tours():
    dist = {0: {0: 0, 1: 5}, 1: {0: 5, 1: 0}}
    assert two_opt([0, 1, 0], dist) == ([0, 1, 0], 10, 0)


def test_validator_detects_broken_routes():
    g, r = plan("small", True)
    args = (r.dist_matrix, r.path_matrix)
    bad = validate_route(g, 0, r.dest_nodes, r.tour[:-1] + [r.tour[1]], r.full_path, r.distance, *args)
    assert not bad["Depot start and end"][0]
    bad = validate_route(g, 0, r.dest_nodes, [0] + r.tour[2:], r.full_path, r.distance, *args)
    assert not bad["Every required stop visited exactly once"][0]
    bad = validate_route(g, 0, r.dest_nodes, r.tour, r.full_path, r.distance + 1, *args)
    assert not bad["Total distance equals sum of edge weights"][0]
    broken = list(r.full_path)
    broken.insert(2, 5)
    bad = validate_route(g, 0, r.dest_nodes, r.tour, broken, r.distance, *args)
    assert not bad["Expanded road path is continuous"][0]


def test_expand_route_continuity():
    g, r = plan("large", True)
    assert expand_route(r.tour, r.path_matrix) == r.full_path
    assert path_length(g, r.full_path) == r.distance


def test_empty_dispatch():
    _, g, cap = load_dataset_from_json(DATASETS["small"])
    r = run_dispatch([], g, cap)
    assert r.selected == [] and r.tour == [0, 0] and r.distance == 0
