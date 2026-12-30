"""
Custom Dijkstra shortest-path algorithm using BEACON's custom MinHeap,
visited set, edge relaxation, and path reconstruction.
"""
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

from apps.core.services.min_heap import MinHeap
from apps.core.services.routing.graph import Graph

# Assumed average urban ambulance speed in demo simulation mode (km/h)
DEMO_AVG_SPEED_KMH = 40.0


def find_shortest_path_weighted(
    graph: Graph,
    start: str,
    goal: str,
    blocked_nodes: Optional[Iterable[str]] = None,
    blocked_edges: Optional[Iterable[Tuple[str, str]]] = None,
) -> Dict[str, Any]:
    """
    Compute the minimum-cost simple path between `start` and `goal` on `graph`
    using Dijkstra + custom MinHeap, optionally ignoring `blocked_nodes` and
    directed `blocked_edges` (used by Yen's K-Shortest Paths algorithm).
    """
    if not graph.has_node(start) or not graph.has_node(goal):
        return {"found": False, "path": [], "total_cost": float("inf")}

    blocked_node_set: Set[str] = set(blocked_nodes or ())
    blocked_edge_set: Set[Tuple[str, str]] = set(blocked_edges or ())

    if start in blocked_node_set or goal in blocked_node_set:
        return {"found": False, "path": [], "total_cost": float("inf")}

    if start == goal:
        return {"found": True, "path": [start], "total_cost": 0.0}

    distances: Dict[str, float] = {node_id: float("inf") for node_id in graph.nodes()}
    distances[start] = 0.0
    previous: Dict[str, Optional[str]] = {start: None}
    visited: Set[str] = set()

    min_heap: MinHeap[Tuple[float, str]] = MinHeap()
    min_heap.insert((0.0, start))

    while not min_heap.is_empty():
        current_cost, current_node = min_heap.extract_min()

        if current_node in visited or current_node in blocked_node_set:
            continue
        visited.add(current_node)

        if current_node == goal:
            break

        for neighbor, weight in graph.neighbors(current_node):
            if neighbor in visited or neighbor in blocked_node_set:
                continue
            if (current_node, neighbor) in blocked_edge_set:
                continue
            new_cost = current_cost + weight
            if new_cost < distances[neighbor]:
                distances[neighbor] = new_cost
                previous[neighbor] = current_node
                min_heap.insert((new_cost, neighbor))

    total_cost = distances.get(goal, float("inf"))
    if total_cost == float("inf"):
        return {"found": False, "path": [], "total_cost": float("inf")}

    path: List[str] = []
    cursor: Optional[str] = goal
    while cursor is not None:
        path.append(cursor)
        cursor = previous.get(cursor)
    path.reverse()

    return {"found": True, "path": path, "total_cost": round(total_cost, 4)}


def find_shortest_path(
    graph: Graph,
    start: str,
    goal: str,
    avg_speed_kmh: float = DEMO_AVG_SPEED_KMH,
) -> Dict[str, Any]:
    """
    Compute the shortest path between `start` and `goal` on `graph`.

    Returns a dictionary:
      - found: bool
      - path: list of node IDs from start to goal (empty if unreachable)
      - distance_km: float (rounded to 2 decimals, None if unreachable)
      - eta_minutes: float (rounded to 1 decimal, None if unreachable)
      - reason: human-readable status message when unreachable
    """
    if not graph.has_node(start) or not graph.has_node(goal):
        return {
            "found": False,
            "path": [],
            "distance_km": None,
            "eta_minutes": None,
            "reason": "Titik awal atau tujuan tidak tersedia pada jaringan jalan simulasi.",
        }

    if start == goal:
        return {
            "found": True,
            "path": [start],
            "distance_km": 0.0,
            "eta_minutes": 1.0,
            "reason": "",
        }

    res = find_shortest_path_weighted(graph, start, goal)
    if not res["found"]:
        return {
            "found": False,
            "path": [],
            "distance_km": None,
            "eta_minutes": None,
            "reason": "Tidak ditemukan jalur yang menghubungkan titik awal dan tujuan.",
        }

    total_distance = res["total_cost"]
    eta_minutes = max(1.0, (total_distance / max(avg_speed_kmh, 1.0)) * 60.0)
    return {
        "found": True,
        "path": res["path"],
        "distance_km": round(total_distance, 2),
        "eta_minutes": round(eta_minutes, 1),
        "reason": "",
    }
