import random

import pytest

from courier_planner.knapsack import (build_dp_table, dp_cell_counts, knapsack_1d_profile, solve_knapsack,
                                      solve_knapsack_1d)
from courier_planner.parcels import Parcel, load_dataset_from_json
from courier_planner.sorting import merge_sort
from courier_planner.store import DATASETS
from courier_planner.validation import BRUTE_FORCE_LIMIT, brute_force_knapsack


def rand_parcels(n, seed):
    rng = random.Random(seed)
    return [Parcel(i, rng.randint(1, 10), rng.randint(1, 50), rng.randint(1, 10), 1) for i in range(1, n + 1)]


def test_textbook_example():
    ps = [Parcel(1, 3, 25, 1, 2), Parcel(2, 2, 20, 2, 3), Parcel(3, 4, 30, 3, 1), Parcel(4, 1, 15, 4, 5),
          Parcel(5, 5, 40, 5, 4)]
    chosen, value, weight = solve_knapsack(ps, 8)
    assert value == 75 and weight == 8 and [p.id for p in chosen] == [2, 4, 5]


def test_empty_inputs():
    assert solve_knapsack([], 10) == ([], 0, 0)
    assert solve_knapsack_1d([], 10) == 0
    assert solve_knapsack(rand_parcels(5, 1), 0) == ([], 0, 0)


@pytest.mark.parametrize("bad", [0, -3])
def test_invalid_weight_rejected(bad):
    with pytest.raises(ValueError):
        solve_knapsack([Parcel(1, bad, 10, 1, 1)], 10)
    with pytest.raises(ValueError):
        solve_knapsack_1d([Parcel(1, bad, 10, 1, 1)], 10)


def test_invalid_capacity_rejected():
    with pytest.raises(ValueError):
        solve_knapsack(rand_parcels(3, 1), -1)


def test_capacity_constraint_and_reconstruction():
    for seed in range(20):
        ps = rand_parcels(30, seed)
        cap = 5 + seed * 3
        chosen, value, weight = solve_knapsack(ps, cap)
        assert weight <= cap
        assert sum(p.value for p in chosen) == value
        assert len({p.id for p in chosen}) == len(chosen)


@pytest.mark.parametrize("seed", range(15))
def test_1d_equals_2d(seed):
    ps = rand_parcels(5 + seed * 20, seed)
    cap = 10 + seed * 13
    assert solve_knapsack_1d(ps, cap) == solve_knapsack(ps, cap)[1]


def test_1d_profile_matches_2d_last_row():
    ps = rand_parcels(40, 3)
    dp = build_dp_table(ps, 60)
    assert knapsack_1d_profile(ps, 60) == dp[-1]


@pytest.mark.parametrize("n,cap", [(1, 3), (4, 10), (8, 15), (10, 25), (12, 30)])
def test_matches_brute_force(n, cap):
    for seed in range(5):
        ps = rand_parcels(n, 100 * n + seed)
        assert solve_knapsack(ps, cap)[1] == brute_force_knapsack(ps, cap)[0]


def test_brute_force_refuses_large_input():
    with pytest.raises(ValueError):
        brute_force_knapsack(rand_parcels(BRUTE_FORCE_LIMIT + 1, 1), 10)


def test_dataset_results_unchanged():
    # Values produced by the original pipeline before the 2.0 upgrade.
    for name, expected in {"small": (7, 129, 25), "large": (85, 2914, 150)}.items():
        ps, _, cap = load_dataset_from_json(DATASETS[name])
        chosen, value, weight = solve_knapsack(merge_sort(ps), cap)
        assert (len(chosen), value, weight) == expected
        assert solve_knapsack_1d(ps, cap) == value


def test_cell_counts():
    assert dp_cell_counts(500, 150) == (501 * 151, 151)
