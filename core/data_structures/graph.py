"""
Weighted Graph implemented with an adjacency list storing (neighbor, weight) tuples.
Used by BEACON's demo routing engine to represent a sample road network.
"""
from typing import Dict, List, Optional, Tuple

EdgeTuple = Tuple[str, float]


class Graph:
    """Adjacency-list graph where each edge is stored as (neighbor_id, weight_km)."""

    def __init__(self) -> None:
        self._adjacency: Dict[str, List[EdgeTuple]] = {}
        self._nodes: Dict[str, Dict[str, object]] = {}

    def add_node(
        self,
        node_id: str,
        name: str = "",
        lat: float = 0.0,
        lng: float = 0.0,
    ) -> None:
        if node_id not in self._adjacency:
            self._adjacency[node_id] = []
        self._nodes[node_id] = {
            "id": node_id,
            "name": name or node_id,
            "lat": lat,
            "lng": lng,
        }

    def add_edge(
        self,
        source: str,
        target: str,
        weight: float,
        bidirectional: bool = True,
    ) -> None:
        if weight < 0:
            raise ValueError("Edge weight cannot be negative for Dijkstra routing.")
        if source not in self._adjacency:
            self.add_node(source)
        if target not in self._adjacency:
            self.add_node(target)

        self._adjacency[source].append((target, float(weight)))
        if bidirectional:
            self._adjacency[target].append((source, float(weight)))

    def has_node(self, node_id: str) -> bool:
        return node_id in self._adjacency

    def neighbors(self, node_id: str) -> List[EdgeTuple]:
        """Return list of (neighbor, weight) tuples for node_id."""
        return self._adjacency.get(node_id, [])

    def get_node(self, node_id: str) -> Optional[Dict[str, object]]:
        return self._nodes.get(node_id)

    def nodes(self) -> List[str]:
        return list(self._adjacency.keys())

    def node_map(self) -> Dict[str, Dict[str, object]]:
        """Built-in dictionary mapping node ID -> node metadata."""
        return self._nodes
