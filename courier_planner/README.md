# 📦 Mini-Courier Planner

**DAA Capstone Project | ETCCDA302**

A Python-based courier planning system that selects high-priority parcels within vehicle weight capacity and generates an efficient delivery route using graph algorithms.

**Course:** Design & Analysis of Algorithms  
**University:** K.R. Mangalam University, Gurugram  
**Faculty:** Ruchika Bhakhar

## 👥 Team Members

| Name | Roll Number | Contribution |
|---|---|---|
| Adarsh Anand | 2501730393 | Project Lead, Architecture |
| Rahul Kumar | 2501730394 | Sorting & Dynamic Programming |
| Dev Uppadhyay | 2501730498 | Graph Algorithms & TSP |
| Shubham Dhar Dwivedi | 2501730420 | Benchmarking & Testing |

## 🎯 Problem Statement

The objective is to optimize courier parcel selection and delivery routing while respecting vehicle weight capacity and minimizing travel distance.

## ⚙️ Algorithms Used

| Algorithm | Application | Time Complexity |
|---|---|---|
| Merge Sort | Sort parcels by deadline | O(N log N) |
| 0/1 Knapsack (DP) | Select parcels by maximum priority within capacity | O(N × W) |
| Dijkstra (Min-Heap) | Calculate shortest paths | O((V + E) log V) |
| Nearest-Neighbor TSP | Construct an approximate delivery route | O(K²) |

**Note:** Nearest-Neighbor is a heuristic and does not guarantee the globally shortest route.

## 🔄 System Workflow

1. Load parcel and road-network data from JSON files.
2. Sort parcels using Merge Sort.
3. Select parcels using 0/1 Knapsack.
4. Calculate shortest paths using Dijkstra.
5. Generate the delivery route using Nearest-Neighbor.
6. Display the final dispatch summary and performance metrics.

## 🚀 Installation & Execution

**1. Clone the repository**

```bash
git clone https://github.com/YOUR_USERNAME/mini-courier-planner.git
cd mini-courier-planner
```

**2. Install dependencies**

```bash
pip install -r requirements.txt
```

**3. Run the project**

Small dataset:
```bash
python -m courier_planner.main
```

Large dataset:
```bash
python -m courier_planner.main --dataset large
```

**4. Run performance benchmark**

```bash
python -m courier_planner.benchmark
```

## 📊 Performance Testing

The project was tested with datasets containing 10, 50, 100, 200, and 500 parcels.

**Large Dataset Results:**

| Metric | Result |
|---|---:|
| Total Parcels | 500 |
| Selected Parcels | 85 |
| Vehicle Capacity | 150 kg |
| Total Priority | 2914 |
| Route Distance | 259 km |
| Approx. Execution Time | 52.87 ms |

The benchmark generates a runtime visualization (`runtime.png`).

## 📁 Project Structure

```text
mini-courier-planner/
│
├── courier_planner/
│   ├── main.py
│   ├── benchmark.py
│   ├── parcels.py
│   ├── sorting.py
│   ├── knapsack.py
│   ├── graph.py
│   ├── tsp.py
│   ├── data/
│   │   ├── small.json
│   │   └── large.json
│   └── runtime.png
│
├── requirements.txt
└── README.md
```

## 🔮 Future Scope

- Real-time traffic integration.
- Improved route optimization using 2-Opt.
- Support for multiple delivery vehicles.
- Further optimization of memory and execution time.
