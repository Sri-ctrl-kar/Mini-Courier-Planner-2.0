import random

from courier_planner.parcels import Parcel, load_dataset_from_json
from courier_planner.sorting import merge_sort
from courier_planner.store import DATASETS
from courier_planner.validation import is_correctly_ordered


def key(p):
    return (p.deadline, -p.value, p.id)


def test_empty_and_single():
    assert merge_sort([]) == []
    one = [Parcel(1, 2, 3, 4, 5)]
    assert merge_sort(one) == one and merge_sort(one) is not one


def test_deadline_then_priority_order():
    ps = [Parcel(1, 1, 10, 3, 1), Parcel(2, 1, 50, 3, 1), Parcel(3, 1, 5, 1, 1), Parcel(4, 1, 30, 2, 1)]
    assert [p.id for p in merge_sort(ps)] == [3, 4, 2, 1]


def test_duplicate_values():
    ps = [Parcel(i, 1, v, d, 1) for i, (d, v) in enumerate([(2, 9), (1, 9), (2, 9), (1, 9)], start=1)]
    assert [p.id for p in merge_sort(ps)] == [2, 4, 1, 3]


def test_stability_for_equal_keys():
    tied = [Parcel(7, w, 20, 3, 1) for w in range(1, 30)]
    assert [p.weight for p in merge_sort(tied)] == list(range(1, 30))


def test_random_against_reference_and_no_mutation():
    rng = random.Random(5)
    ps = [Parcel(i, rng.randint(1, 9), rng.randint(1, 50), rng.randint(1, 10), 1) for i in range(400)]
    before = list(ps)
    out = merge_sort(ps)
    assert [key(p) for p in out] == sorted(key(p) for p in ps)
    assert ps == before


def test_project_datasets_sorted():
    for path in DATASETS.values():
        parcels, _, _ = load_dataset_from_json(path)
        out = merge_sort(parcels)
        assert is_correctly_ordered(out) and len(out) == len(parcels)
