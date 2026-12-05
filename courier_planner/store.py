"""
store.py - Parcel workspace: CRUD, input validation and JSON persistence.

Added in Mini Courier Planner 2.0 for the Streamlit dashboard. A workspace holds
the parcel inventory, the road network, the vehicle capacity, a delivery status
for each parcel and a short log of dispatch runs. It is saved as JSON so edits
survive application restarts. The original datasets in data/*.json are only
read, never modified.
"""

import csv
import io
import json
import os
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional

from courier_planner.parcels import Parcel, generate_dataset, load_dataset_from_json

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
DATASETS = {"small": os.path.join(DATA_DIR, "small.json"),
            "large": os.path.join(DATA_DIR, "large.json")}

STATUSES = ["Pending", "Out for Delivery", "Delivered"]
MAX_ACTIVITY = 25


def validate_parcel(parcel: Parcel, graph: Dict[int, Dict[int, int]],
                    existing_ids: Optional[set] = None) -> List[str]:
    """
    Returns a list of human-readable problems with a parcel (empty list = valid).

    Rules: unique positive integer ID, positive integer weight, non-negative
    integer priority, deadline >= 1, destination is a non-depot node of the graph.
    """
    errors: List[str] = []

    def is_int(x) -> bool:
        return isinstance(x, int) and not isinstance(x, bool)

    if not is_int(parcel.id) or parcel.id <= 0:
        errors.append(f"Parcel ID must be a positive integer (got {parcel.id!r}).")
    elif existing_ids is not None and parcel.id in existing_ids:
        errors.append(f"Parcel ID {parcel.id} already exists - IDs must be unique.")
    if not is_int(parcel.weight) or parcel.weight <= 0:
        errors.append(f"Weight must be a positive whole number of kg (got {parcel.weight!r}).")
    if not is_int(parcel.value) or parcel.value < 0:
        errors.append(f"Priority must be a non-negative integer (got {parcel.value!r}).")
    if not is_int(parcel.deadline) or parcel.deadline < 1:
        errors.append(f"Deadline slot must be an integer >= 1 (got {parcel.deadline!r}).")
    if parcel.dest_node not in graph or parcel.dest_node == 0:
        errors.append(f"Destination must be a delivery node 1..{len(graph) - 1} (got {parcel.dest_node!r}).")
    return errors


def find_duplicate_ids(parcels: List[Parcel]) -> List[int]:
    seen, dups = set(), []
    for p in parcels:
        if p.id in seen and p.id not in dups:
            dups.append(p.id)
        seen.add(p.id)
    return dups


@dataclass
class Workspace:
    dataset_name: str
    capacity: int
    parcels: List[Parcel]
    graph: Dict[int, Dict[int, int]]
    status: Dict[int, str] = field(default_factory=dict)
    activity: List[dict] = field(default_factory=list)

    # ------------------------------------------------------------------ factory
    @classmethod
    def from_dataset(cls, name: str) -> "Workspace":
        if name not in DATASETS:
            raise ValueError(f"Unknown dataset '{name}'")
        parcels, graph, capacity = load_dataset_from_json(DATASETS[name])
        dups = find_duplicate_ids(parcels)
        if dups:
            raise ValueError(f"Dataset '{name}' contains duplicate parcel IDs: {dups}")
        return cls(name, capacity, parcels, graph, {p.id: "Pending" for p in parcels})

    @classmethod
    def generated(cls, num_parcels: int, num_nodes: int, capacity: int, seed: int) -> "Workspace":
        parcels, graph, capacity = generate_dataset(num_parcels, num_nodes, capacity, seed=seed)
        name = f"generated (N={num_parcels}, V={num_nodes}, seed={seed})"
        return cls(name, capacity, parcels, graph, {p.id: "Pending" for p in parcels})

    # --------------------------------------------------------------------- CRUD
    def ids(self) -> set:
        return {p.id for p in self.parcels}

    def get(self, parcel_id: int) -> Optional[Parcel]:
        return next((p for p in self.parcels if p.id == parcel_id), None)

    def next_id(self) -> int:
        return max(self.ids(), default=0) + 1

    def add_parcel(self, parcel: Parcel) -> None:
        errors = validate_parcel(parcel, self.graph, self.ids())
        if errors:
            raise ValueError(" ".join(errors))
        self.parcels.append(parcel)
        self.status[parcel.id] = "Pending"

    def update_parcel(self, parcel_id: int, updated: Parcel) -> None:
        current = self.get(parcel_id)
        if current is None:
            raise KeyError(f"Parcel {parcel_id} not found")
        others = self.ids() - {parcel_id}
        errors = validate_parcel(updated, self.graph, others)
        if errors:
            raise ValueError(" ".join(errors))
        idx = self.parcels.index(current)
        self.parcels[idx] = updated
        status = self.status.pop(parcel_id, "Pending")
        self.status[updated.id] = status

    def delete_parcel(self, parcel_id: int) -> None:
        current = self.get(parcel_id)
        if current is None:
            raise KeyError(f"Parcel {parcel_id} not found")
        self.parcels.remove(current)
        self.status.pop(parcel_id, None)

    def set_status(self, parcel_ids, status: str) -> None:
        if status not in STATUSES:
            raise ValueError(f"Unknown status '{status}'")
        for pid in parcel_ids:
            if self.get(pid) is not None:
                self.status[pid] = status

    def dispatchable(self) -> List[Parcel]:
        """Parcels that still need a vehicle (not yet delivered or on the road)."""
        return [p for p in self.parcels if self.status.get(p.id, "Pending") == "Pending"]

    def log_dispatch(self, entry: dict) -> None:
        entry = {"time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), **entry}
        self.activity.insert(0, entry)
        del self.activity[MAX_ACTIVITY:]

    # -------------------------------------------------------------- persistence
    def to_dict(self) -> dict:
        return {
            "dataset_name": self.dataset_name,
            "vehicle_capacity": self.capacity,
            "parcels": [p.to_dict() for p in self.parcels],
            "graph": {str(u): {str(v): w for v, w in nbrs.items()} for u, nbrs in self.graph.items()},
            "status": {str(k): v for k, v in self.status.items()},
            "activity": self.activity,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Workspace":
        parcels = [Parcel.from_dict(p) for p in data["parcels"]]
        dups = find_duplicate_ids(parcels)
        if dups:
            raise ValueError(f"Workspace contains duplicate parcel IDs: {dups}")
        graph = {int(u): {int(v): int(w) for v, w in nbrs.items()} for u, nbrs in data["graph"].items()}
        for p in parcels:
            errors = validate_parcel(p, graph)
            if errors:
                raise ValueError(f"Parcel {p.id}: {' '.join(errors)}")
        status = {int(k): v for k, v in data.get("status", {}).items() if v in STATUSES}
        for p in parcels:
            status.setdefault(p.id, "Pending")
        return cls(data.get("dataset_name", "workspace"), int(data["vehicle_capacity"]),
                   parcels, graph, status, list(data.get("activity", [])))

    def save(self, path: str) -> None:
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, indent=2)
        os.replace(tmp, path)  # atomic replace: no half-written workspace files

    @classmethod
    def load(cls, path: str) -> "Workspace":
        with open(path, "r", encoding="utf-8") as f:
            return cls.from_dict(json.load(f))

    # ------------------------------------------------------------------ exports
    def export_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2)

    def parcels_csv(self) -> str:
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["id", "weight_kg", "priority", "deadline", "dest_node", "status"])
        for p in self.parcels:
            writer.writerow([p.id, p.weight, p.value, p.deadline, p.dest_node, self.status.get(p.id, "Pending")])
        return buf.getvalue()
