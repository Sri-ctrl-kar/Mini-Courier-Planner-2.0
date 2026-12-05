"""
Reproduces the documented greedy-vs-optimal Knapsack comparison
(report.md Section 4.3, SUMMARY.md Section 7).

The greedy heuristic is defined here only as a test oracle; the application
always uses the exact 0/1 DP for cargo selection.
"""
import pytest

from courier_planner.knapsack import solve_knapsack, solve_knapsack_1d
from courier_planner.parcels import Parcel, load_dataset_from_json
from courier_planner.sorting import merge_sort
from courier_planner.store import DATASETS
from courier_planner.validation import brute_force_knapsack


def density_greedy(parcels, capacity, stop_at_first_misfit=False, reverse_ties=False):
    """Sort by value/weight (desc); load every parcel that still fits."""
    order = sorted(parcels, key=lambda p: (-p.value / p.weight, -p.id if reverse_ties else p.id))
    weight = value = 0
    taken = []
    for p in order:
        if weight + p.weight <= capacity:
            weight += p.weight
            value += p.value
            taken.append(p.id)
        elif stop_at_first_misfit:
            break
    return value, weight, sorted(taken)


def test_small_dataset_ratio_is_124_of_129():
    parcels, _, capacity = load_dataset_from_json(DATASETS["small"])
    assert (len(parcels), capacity) == (10, 25)

    chosen, optimum, opt_weight = solve_knapsack(merge_sort(parcels), capacity)
    assert (optimum, opt_weight) == (129, 25)
    assert sorted(p.id for p in chosen) == [2, 4, 5, 7, 8, 9, 10]
    assert solve_knapsack_1d(parcels, capacity) == 129
    assert brute_force_knapsack(parcels, capacity)[0] == 129

    for stop in (False, True):
        for rev in (False, True):
            assert density_greedy(parcels, capacity, stop, rev) == (124, 21, [1, 2, 4, 5, 7, 8, 9])
    assert round(124 / 129 * 100, 1) == 96.1


@pytest.mark.parametrize("capacity", [10, 100, 1000])
def test_plain_density_greedy_has_no_constant_factor_guarantee(capacity):
    parcels = [Parcel(1, 1, 2, 1, 1), Parcel(2, capacity, capacity, 1, 1)]
    greedy_value = density_greedy(parcels, capacity)[0]
    optimum = solve_knapsack(parcels, capacity)[1]
    assert (greedy_value, optimum) == (2, capacity)
    assert greedy_value / optimum == 2 / capacity  # tends to 0 as capacity grows
