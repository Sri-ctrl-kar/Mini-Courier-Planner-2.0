import json

import pytest

from courier_planner.parcels import Parcel
from courier_planner.store import Workspace, find_duplicate_ids, validate_parcel


@pytest.fixture
def ws():
    return Workspace.from_dataset("small")


def test_crud_cycle(ws, tmp_path):
    n = len(ws.parcels)
    ws.add_parcel(Parcel(ws.next_id(), 3, 22, 4, 5))
    assert len(ws.parcels) == n + 1
    ws.update_parcel(11, Parcel(11, 4, 30, 2, 6))
    assert ws.get(11).weight == 4 and ws.status[11] == "Pending"
    ws.delete_parcel(11)
    assert ws.get(11) is None and 11 not in ws.status
    with pytest.raises(KeyError):
        ws.delete_parcel(999)


def test_duplicate_id_rejected(ws):
    with pytest.raises(ValueError, match="already exists"):
        ws.add_parcel(Parcel(1, 3, 22, 4, 5))
    with pytest.raises(ValueError, match="already exists"):
        ws.update_parcel(2, Parcel(1, 3, 22, 4, 5))
    assert find_duplicate_ids([Parcel(1, 1, 1, 1, 1), Parcel(1, 2, 2, 2, 2)]) == [1]


@pytest.mark.parametrize("weight", [0, -5])
def test_invalid_weight_rejected(ws, weight):
    with pytest.raises(ValueError, match="Weight"):
        ws.add_parcel(Parcel(50, weight, 10, 1, 2))


def test_invalid_destination_and_deadline(ws):
    errors = validate_parcel(Parcel(50, 3, 10, 0, 0), ws.graph)
    assert any("Deadline" in e for e in errors) and any("Destination" in e for e in errors)


def test_json_persistence_roundtrip(ws, tmp_path):
    ws.add_parcel(Parcel(42, 7, 33, 3, 4))
    ws.set_status([42], "Delivered")
    ws.log_dispatch({"selected": 3})
    path = tmp_path / "ws" / "workspace.json"
    ws.save(str(path))
    loaded = Workspace.load(str(path))
    assert loaded.parcels == ws.parcels and loaded.graph == ws.graph and loaded.capacity == ws.capacity
    assert loaded.status[42] == "Delivered" and loaded.activity[0]["selected"] == 3
    assert 42 not in {p.id for p in loaded.dispatchable()}


def test_load_rejects_duplicates(ws, tmp_path):
    data = ws.to_dict()
    data["parcels"].append(dict(data["parcels"][0]))
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="duplicate"):
        Workspace.load(str(path))


def test_exports(ws):
    csv_text = ws.parcels_csv()
    assert csv_text.splitlines()[0] == "id,weight_kg,priority,deadline,dest_node,status"
    assert len(csv_text.strip().splitlines()) == len(ws.parcels) + 1
    assert json.loads(ws.export_json())["vehicle_capacity"] == ws.capacity


def test_generated_workspace():
    w = Workspace.generated(30, 10, 40, 7)
    assert len(w.parcels) == 30 and len(w.graph) == 10 and w.capacity == 40
