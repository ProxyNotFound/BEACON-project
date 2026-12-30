import json
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from apps.core.models import Ambulance, EmergencyRequest, Location, Mission, RoadSegment
from apps.core.services.min_heap import MinHeap
from apps.core.services.optimization_service import (
    apply_traffic_scenario,
    compute_alternative_routes,
)
from apps.core.services.routing.dijkstra import find_shortest_path_weighted
from apps.core.services.routing.graph import Graph
from apps.core.services.routing.k_shortest_paths import find_k_shortest_paths


class MultiRouteOptimizationTests(TestCase):
    def setUp(self):
        call_command("seed_beacon")
        User = get_user_model()
        self.operator = User.objects.create_user(
            username="opt_tester",
            password="SafePassword!99",
        )
        self.origin = Location.objects.get(node_code="POS-BANJARSARI")
        self.dest = Location.objects.get(node_code="RS-MOEWARDI")

    def test_min_heap_extracts_costs_in_ascending_order(self):
        heap = MinHeap()
        for cost, path in [(14.5, ("A", "B")), (6.2, ("A", "C")), (9.8, ("A", "D"))]:
            heap.insert((cost, path))
        self.assertEqual(heap.extract_min()[0], 6.2)
        self.assertEqual(heap.extract_min()[0], 9.8)
        self.assertEqual(heap.extract_min()[0], 14.5)

    def test_dijkstra_finds_minimum_weighted_cost_path(self):
        g = Graph()
        g.add_edge("A", "C", 12.0)  # direct but high travel time
        g.add_edge("A", "B", 3.5)
        g.add_edge("B", "C", 4.0)   # 7.5 total
        res = find_shortest_path_weighted(g, "A", "C")
        self.assertTrue(res["found"])
        self.assertEqual(res["path"], ["A", "B", "C"])
        self.assertEqual(res["total_cost"], 7.5)

    def test_yens_k_shortest_paths_finds_distinct_alternatives(self):
        g = Graph()
        g.add_edge("A", "B", 2.0)
        g.add_edge("B", "D", 2.0)
        g.add_edge("A", "C", 3.0)
        g.add_edge("C", "D", 2.5)
        g.add_edge("B", "C", 1.5)
        paths = find_k_shortest_paths(g, "A", "D", k=3)
        self.assertEqual(len(paths), 3)
        unique = {tuple(p["path"]) for p in paths}
        self.assertEqual(len(unique), 3)
        self.assertLessEqual(paths[0]["total_cost"], paths[1]["total_cost"])
        self.assertLessEqual(paths[1]["total_cost"], paths[2]["total_cost"])

    @patch("apps.core.services.optimization_service._fetch_osrm_geometry")
    def test_scenario_1_normal_shortest_equals_fastest(self, mock_geom):
        mock_geom.side_effect = lambda coords, **kw: (coords, "local_network", "")
        apply_traffic_scenario("normal")

        result = compute_alternative_routes(self.origin, self.dest, k=3, enrich_osrm=False)
        self.assertTrue(result["found"])
        self.assertEqual(len(result["alternatives"]), 3)
        self.assertTrue(result["comparison"]["are_same"])
        self.assertEqual(result["recommended"]["traffic_condition"], "Lancar")

    @patch("apps.core.services.optimization_service._fetch_osrm_geometry")
    def test_scenario_2_heavy_congestion_shortest_differs_from_fastest(self, mock_geom):
        mock_geom.side_effect = lambda coords, **kw: (coords, "local_network", "")
        apply_traffic_scenario("heavy_congestion")

        result = compute_alternative_routes(self.origin, self.dest, k=3, enrich_osrm=False)
        self.assertTrue(result["found"])
        self.assertGreaterEqual(len(result["alternatives"]), 3)
        # Shortest route (via SIMP-JOGLO -> RS-DROEN) is heavily congested,
        # so fastest route must be a different path and save time!
        self.assertFalse(result["comparison"]["are_same"])
        self.assertGreater(result["comparison"]["time_saved_minutes"], 0.0)
        self.assertNotIn("RS-DROEN", result["recommended"]["path_codes"])

    def test_scenario_3_closed_road_excluded_and_alternative_found(self):
        apply_traffic_scenario("road_closed")
        closed_seg = RoadSegment.objects.get(segment_code="SIMP-JOGLO__RS-DROEN")
        self.assertFalse(closed_seg.is_passable)

        result = compute_alternative_routes(self.origin, self.dest, k=3, enrich_osrm=False)
        self.assertTrue(result["found"])
        self.assertGreaterEqual(len(result["alternatives"]), 2)
        for alt in result["alternatives"]:
            pairs = list(zip(alt["path_codes"], alt["path_codes"][1:]))
            self.assertNotIn(("SIMP-JOGLO", "RS-DROEN"), pairs)
            self.assertNotIn(("RS-DROEN", "SIMP-JOGLO"), pairs)

    def test_scenario_4_dynamic_traffic_update_changes_recommendation(self):
        apply_traffic_scenario("normal")
        res_normal = compute_alternative_routes(self.origin, self.dest, k=3, enrich_osrm=False)

        apply_traffic_scenario("dynamic_update")
        res_updated = compute_alternative_routes(self.origin, self.dest, k=3, enrich_osrm=False)

        self.assertTrue(res_updated["found"])
        self.assertNotEqual(
            res_normal["recommended"]["path_codes"],
            res_updated["recommended"]["path_codes"],
        )

    def test_operator_route_selection_persists_to_mission(self):
        self.client.force_login(self.operator)
        apply_traffic_scenario("heavy_congestion")
        opt = compute_alternative_routes(self.origin, self.dest, k=3, enrich_osrm=False)
        chosen = opt["alternatives"][1]  # Operator manually picks second alternative

        amb = Ambulance.objects.filter(status=Ambulance.Status.AVAILABLE).first()
        req = EmergencyRequest.objects.filter(status=EmergencyRequest.Status.PENDING).first()

        resp = self.client.post(
            reverse("route_planner"),
            {
                "action": "confirm_route_assignment",
                "origin": self.origin.pk,
                "destination": self.dest.pk,
                "request_id": req.pk,
                "ambulance_id": amb.pk,
                "selected_route_json": json.dumps(chosen),
                "alternatives_snapshot_json": json.dumps(
                    [{"name": a["name"], "eta_minutes": a["eta_minutes"]} for a in opt["alternatives"]]
                ),
            },
        )
        self.assertRedirects(resp, reverse("live_tracking"))

        mission = Mission.objects.get(request=req, ambulance=amb)
        self.assertEqual(mission.selected_route_label, chosen["name"])
        self.assertEqual(mission.eta_minutes, chosen["eta_minutes"])
        self.assertEqual(mission.distance_km, chosen["distance_km"])
        self.assertEqual(mission.traffic_summary, chosen["traffic_condition"])
        self.assertEqual(mission.optimization_score, chosen["optimization_score"])

        amb.refresh_from_db()
        self.assertEqual(amb.status, Ambulance.Status.BUSY)
