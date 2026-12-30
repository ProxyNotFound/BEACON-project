from django.test import SimpleTestCase

from apps.core.services.min_heap import MinHeap
from apps.core.services.road_network import build_sample_road_graph
from apps.core.services.routing.dijkstra import find_shortest_path
from apps.core.services.routing.graph import Graph


class MinHeapTests(SimpleTestCase):
    def test_insert_peek_and_extract_min_ordering(self):
        heap = MinHeap()
        for value in [(3, 20.0, 1), (1, 50.0, 2), (2, 10.0, 3), (1, 15.0, 4), (1, 15.0, 1)]:
            heap.insert(value)

        self.assertEqual(len(heap), 5)
        self.assertEqual(heap.peek(), (1, 15.0, 1))

        extracted = [heap.extract_min() for _ in range(5)]
        self.assertEqual(
            extracted,
            [
                (1, 15.0, 1),
                (1, 15.0, 4),
                (1, 50.0, 2),
                (2, 10.0, 3),
                (3, 20.0, 1),
            ],
        )
        self.assertTrue(heap.is_empty())

    def test_empty_heap_raises_index_error(self):
        heap = MinHeap()
        with self.assertRaises(IndexError):
            heap.peek()
        with self.assertRaises(IndexError):
            heap.extract_min()

    def test_custom_key_and_non_mutating_to_sorted_list(self):
        items = [
            {"id": 1, "rank": 2, "ts": 10},
            {"id": 2, "rank": 1, "ts": 30},
            {"id": 3, "rank": 1, "ts": 20},
        ]
        heap = MinHeap(key=lambda x: (x["rank"], x["ts"], x["id"]))
        for item in items:
            heap.insert(item)

        sorted_items = heap.to_sorted_list()
        self.assertEqual([x["id"] for x in sorted_items], [3, 2, 1])
        self.assertEqual(len(heap), 3)


class GraphAndDijkstraTests(SimpleTestCase):
    def test_adjacency_list_stores_neighbor_weight_tuples(self):
        g = Graph()
        g.add_edge("A", "B", 2.5)
        neighbors = g.neighbors("A")
        self.assertEqual(neighbors, [("B", 2.5)])
        self.assertIsInstance(neighbors[0], tuple)

    def test_negative_weight_rejected(self):
        g = Graph()
        with self.assertRaises(ValueError):
            g.add_edge("A", "B", -1.0)

    def test_dijkstra_selects_shorter_multi_hop_path(self):
        g = Graph()
        g.add_edge("A", "C", 10.0)
        g.add_edge("A", "B", 3.0)
        g.add_edge("B", "D", 2.0)
        g.add_edge("D", "C", 1.5)

        res = find_shortest_path(g, "A", "C")
        self.assertTrue(res["found"])
        self.assertEqual(res["path"], ["A", "B", "D", "C"])
        self.assertEqual(res["distance_km"], 6.5)
        self.assertGreaterEqual(res["eta_minutes"], 1.0)

    def test_dijkstra_handles_unreachable_route(self):
        g = build_sample_road_graph()
        res = find_shortest_path(g, "POS-BANJARSARI", "ZONA-ISOLASI")
        self.assertFalse(res["found"])
        self.assertEqual(res["path"], [])
        self.assertIsNone(res["distance_km"])

    def test_dijkstra_same_start_and_goal(self):
        g = build_sample_road_graph()
        res = find_shortest_path(g, "POS-BANJARSARI", "POS-BANJARSARI")
        self.assertTrue(res["found"])
        self.assertEqual(res["path"], ["POS-BANJARSARI"])
        self.assertEqual(res["distance_km"], 0.0)
