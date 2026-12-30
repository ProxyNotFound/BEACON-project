"""
Yen's K-Shortest Loopless Paths algorithm built on BEACON's custom
Dijkstra + MinHeap implementation.

Used to discover up to K genuinely distinct alternative routes on the
weighted Surakarta road network.
"""
from typing import Any, Dict, List, Set, Tuple

from apps.core.services.min_heap import MinHeap
from apps.core.services.routing.dijkstra import find_shortest_path_weighted
from apps.core.services.routing.graph import Graph


def _path_cost(graph: Graph, path: List[str]) -> float:
    """Compute exact sum of edge weights along `path`."""
    total = 0.0
    for idx in range(len(path) - 1):
        src, dst = path[idx], path[idx + 1]
        edge_weights = [w for nb, w in graph.neighbors(src) if nb == dst]
        if not edge_weights:
            return float("inf")
        total += min(edge_weights)
    return round(total, 4)


def find_k_shortest_paths(
    graph: Graph,
    start: str,
    goal: str,
    k: int = 3,
) -> List[Dict[str, Any]]:
    """
    Find up to `k` distinct loopless shortest paths from `start` to `goal`
    ordered by ascending `total_cost`.

    Each returned item is: {"path": [...], "total_cost": float}.
    """
    if k <= 0 or not graph.has_node(start) or not graph.has_node(goal):
        return []

    first = find_shortest_path_weighted(graph, start, goal)
    if not first["found"]:
        return []

    confirmed_paths: List[Dict[str, Any]] = [
        {"path": first["path"], "total_cost": first["total_cost"]}
    ]
    if start == goal or k == 1:
        return confirmed_paths

    # Candidate min-heap ordered by (total_cost, path_tuple)
    candidates_heap: MinHeap[Tuple[float, Tuple[str, ...]]] = MinHeap()
    seen_candidates: Set[Tuple[str, ...]] = {tuple(first["path"])}

    for _ in range(1, k):
        prev_path = confirmed_paths[-1]["path"]

        for spur_idx in range(len(prev_path) - 1):
            spur_node = prev_path[spur_idx]
            root_path = prev_path[: spur_idx + 1]

            blocked_edges: Set[Tuple[str, str]] = set()
            for item in confirmed_paths:
                existing = item["path"]
                if len(existing) > spur_idx and existing[: spur_idx + 1] == root_path:
                    blocked_edges.add((existing[spur_idx], existing[spur_idx + 1]))

            blocked_nodes: Set[str] = set(root_path[:-1])

            spur_res = find_shortest_path_weighted(
                graph,
                spur_node,
                goal,
                blocked_nodes=blocked_nodes,
                blocked_edges=blocked_edges,
            )
            if not spur_res["found"]:
                continue

            total_path = root_path[:-1] + spur_res["path"]
            path_key = tuple(total_path)
            if path_key in seen_candidates:
                continue

            total_cost = _path_cost(graph, total_path)
            if total_cost == float("inf"):
                continue

            seen_candidates.add(path_key)
            candidates_heap.insert((total_cost, path_key))

        if candidates_heap.is_empty():
            break

        best_cost, best_tuple = candidates_heap.extract_min()
        confirmed_paths.append({"path": list(best_tuple), "total_cost": best_cost})

    return confirmed_paths
