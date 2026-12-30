from datetime import timedelta
from unittest.mock import MagicMock, patch

import requests
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from apps.core.models import ActivityLog, Ambulance, EmergencyRequest, Location, Mission
from apps.core.services.dispatch_service import (
    AssignmentError,
    assign_ambulance_to_request,
    evaluate_available_ambulances,
    sync_mission_status,
)
from apps.core.services.history_service import filter_and_sort_missions, linear_search_missions
from apps.core.services.priority_service import get_next_priority_request, get_ordered_pending_requests
from apps.core.services.road_network import SAMPLE_NODES
from apps.core.services.routing_service import compute_route


class ServiceLogicTests(TestCase):
    def setUp(self):
        self.locs = {}
        for code, name, loc_type, addr, lat, lng in SAMPLE_NODES:
            self.locs[code] = Location.objects.create(
                node_code=code,
                name=name,
                location_type=loc_type,
                address=addr,
                latitude=lat,
                longitude=lng,
                is_active=True,
                is_simulation=True,
            )

    def test_no_requests_returns_empty_priority_order(self):
        self.assertEqual(get_ordered_pending_requests(), [])
        self.assertIsNone(get_next_priority_request())

    def test_two_equal_priorities_ordered_by_oldest_timestamp_first(self):
        now = timezone.now()
        later = EmergencyRequest.objects.create(
            reporter_name="Later",
            summary="Kasus High Kedua",
            incident_location=self.locs["LOC-PASARGEDE"],
            priority=EmergencyRequest.Priority.HIGH,
            reported_at=now - timedelta(minutes=2),
        )
        earlier = EmergencyRequest.objects.create(
            reporter_name="Earlier",
            summary="Kasus High Pertama",
            incident_location=self.locs["LOC-SRIWEDARI"],
            priority=EmergencyRequest.Priority.HIGH,
            reported_at=now - timedelta(minutes=15),
        )
        critical = EmergencyRequest.objects.create(
            reporter_name="Critical",
            summary="Kasus Kritis",
            incident_location=self.locs["LOC-PARAGON"],
            priority=EmergencyRequest.Priority.CRITICAL,
            reported_at=now,
        )

        ordered = get_ordered_pending_requests()
        self.assertEqual([r.id for r in ordered], [critical.id, earlier.id, later.id])

    def test_no_ambulances_available(self):
        Ambulance.objects.create(
            unit_code="AMB-99",
            plate_number="AD 9999 SIM",
            crew_name="Tim Busy",
            status=Ambulance.Status.BUSY,
            current_location=self.locs["POS-BANJARSARI"],
        )
        req = EmergencyRequest.objects.create(
            reporter_name="Tester",
            summary="Test no unit",
            incident_location=self.locs["LOC-PASARGEDE"],
            priority=EmergencyRequest.Priority.CRITICAL,
        )
        eval_res = evaluate_available_ambulances(req)
        self.assertTrue(eval_res["no_available_units"])
        self.assertEqual(eval_res["candidates"], [])
        self.assertIsNone(eval_res["recommendation"])

    def test_busy_ambulance_and_double_mission_prevented(self):
        amb = Ambulance.objects.create(
            unit_code="AMB-01",
            plate_number="AD 9101 SIM",
            crew_name="Tim Banjarsari",
            status=Ambulance.Status.AVAILABLE,
            current_location=self.locs["POS-BANJARSARI"],
        )
        req1 = EmergencyRequest.objects.create(
            reporter_name="Satu",
            summary="Kasus Pertama",
            incident_location=self.locs["LOC-PASARNUSUKAN"],
            priority=EmergencyRequest.Priority.CRITICAL,
        )
        req2 = EmergencyRequest.objects.create(
            reporter_name="Dua",
            summary="Kasus Kedua",
            incident_location=self.locs["LOC-PASARGEDE"],
            priority=EmergencyRequest.Priority.HIGH,
        )

        mission = assign_ambulance_to_request(req1.id, amb.id)
        amb.refresh_from_db()
        self.assertEqual(amb.status, Ambulance.Status.BUSY)
        self.assertEqual(mission.status, Mission.Status.ASSIGNED)

        # Assigning the same busy ambulance to another request MUST fail
        with self.assertRaises(AssignmentError):
            assign_ambulance_to_request(req2.id, amb.id)

        # Completing mission releases ambulance back to Available
        sync_mission_status(mission, Mission.Status.COMPLETED)
        amb.refresh_from_db()
        req1.refresh_from_db()
        self.assertEqual(amb.status, Ambulance.Status.AVAILABLE)
        self.assertEqual(req1.status, EmergencyRequest.Status.COMPLETED)

        # Now the ambulance can safely accept req2
        mission2 = assign_ambulance_to_request(req2.id, amb.id)
        self.assertEqual(mission2.status, Mission.Status.ASSIGNED)

    def test_route_not_found_blocks_assignment(self):
        amb = Ambulance.objects.create(
            unit_code="AMB-02",
            plate_number="AD 9102 SIM",
            crew_name="Tim Laweyan",
            status=Ambulance.Status.AVAILABLE,
            current_location=self.locs["POS-LAWEYAN"],
        )
        req = EmergencyRequest.objects.create(
            reporter_name="Terisolasi",
            summary="Zona terputus",
            incident_location=self.locs["ZONA-ISOLASI"],
            priority=EmergencyRequest.Priority.HIGH,
        )
        eval_res = evaluate_available_ambulances(req)
        self.assertTrue(eval_res["no_reachable_units"])
        with self.assertRaises(AssignmentError):
            assign_ambulance_to_request(req.id, amb.id)

    @patch("apps.core.services.routing_service.requests.get")
    def test_osrm_success_returns_actual_route(self, mock_get):
        ok_resp = MagicMock()
        ok_resp.status_code = 200
        ok_resp.json.return_value = {
            "code": "Ok",
            "routes": [
                {
                    "distance": 4350.0,
                    "duration": 540.0,
                    "geometry": {
                        "coordinates": [
                            [110.8102, -7.5423],
                            [110.8214, -7.5567],
                            [110.8422, -7.5581],
                        ]
                    },
                    "legs": [
                        {
                            "steps": [
                                {"name": "Jl. Adi Sumarmo"},
                                {"name": "Jl. Kolonel Sutarto"},
                            ]
                        }
                    ],
                }
            ],
        }
        mock_get.return_value = ok_resp

        result = compute_route(
            self.locs["POS-BANJARSARI"],
            self.locs["RS-MOEWARDI"],
            prefer_live=True,
        )
        self.assertTrue(result["found"])
        self.assertFalse(result["is_simulation"])
        self.assertEqual(result["source"], "osrm")
        self.assertEqual(result["source_label"], "Rute Aktual (OSRM)")
        self.assertEqual(result["distance_km"], 4.35)
        self.assertEqual(result["eta_minutes"], 9.0)
        self.assertIn("Jl. Adi Sumarmo", result["path_labels"])

    @patch("apps.core.services.routing_service.requests.get")
    def test_osrm_failure_falls_back_to_demo_simulation(self, mock_get):
        mock_get.side_effect = requests.RequestException("Network timeout")
        result = compute_route(
            self.locs["POS-BANJARSARI"],
            self.locs["RS-MOEWARDI"],
            prefer_live=True,
        )
        self.assertTrue(result["found"])
        self.assertTrue(result["is_simulation"])
        self.assertEqual(result["source"], "demo_simulation")
        self.assertEqual(result["map_provider"], "leaflet")
        self.assertTrue(result["fallback_used"])
        self.assertIn("OSRM", result["fallback_reason"])
        self.assertIn("simulasi", result["source_label"].lower())

    @patch("apps.core.services.routing_service.requests.get")
    def test_osrm_http_500_falls_back_cleanly(self, mock_get):
        bad_resp = MagicMock()
        bad_resp.status_code = 500
        mock_get.return_value = bad_resp
        result = compute_route(
            self.locs["POS-BANJARSARI"],
            self.locs["RS-MOEWARDI"],
            prefer_live=True,
        )
        self.assertEqual(result["source"], "demo_simulation")
        self.assertTrue(result["is_simulation"])
        self.assertTrue(result["fallback_used"])

    def test_mission_history_linear_search_and_sort(self):
        amb1 = Ambulance.objects.create(
            unit_code="AMB-A",
            plate_number="AD 1 SIM",
            crew_name="Tim Satu",
            status=Ambulance.Status.AVAILABLE,
            current_location=self.locs["POS-BANJARSARI"],
        )
        amb2 = Ambulance.objects.create(
            unit_code="AMB-B",
            plate_number="AD 2 SIM",
            crew_name="Tim Dua",
            status=Ambulance.Status.AVAILABLE,
            current_location=self.locs["POS-LAWEYAN"],
        )
        req1 = EmergencyRequest.objects.create(
            reporter_name="Alice",
            summary="Insiden Pasar Gede",
            incident_location=self.locs["LOC-PASARGEDE"],
            priority=EmergencyRequest.Priority.CRITICAL,
        )
        req2 = EmergencyRequest.objects.create(
            reporter_name="Bob",
            summary="Insiden Keraton",
            incident_location=self.locs["LOC-KERATON"],
            priority=EmergencyRequest.Priority.NORMAL,
        )
        m1 = assign_ambulance_to_request(req1.id, amb1.id)
        m2 = assign_ambulance_to_request(req2.id, amb2.id)
        sync_mission_status(m1, Mission.Status.COMPLETED)

        all_missions = list(
            Mission.objects.select_related(
                "ambulance", "request", "origin_location", "incident_location", "destination_hospital"
            )
        )
        self.assertEqual(len(linear_search_missions(all_missions, "pasar gede")), 1)
        self.assertEqual(len(linear_search_missions(all_missions, "AMB-B")), 1)
        sorted_by_unit = filter_and_sort_missions(sort_by="unit_asc")
        self.assertEqual([m.ambulance.unit_code for m in sorted_by_unit], ["AMB-A", "AMB-B"])

    def test_seed_idempotent_and_reset_demo_preserves_operator_and_real_data(self):
        User = get_user_model()
        operator = User.objects.create_user(username="op_keep", password="SafePassword!123")
        real_loc = Location.objects.create(
            node_code="REAL-LOC-01",
            name="Lokasi Nyata Operator",
            location_type=Location.LocationType.INCIDENT,
            address="Surakarta",
            latitude=-7.56,
            longitude=110.82,
            is_active=True,
            is_simulation=False,
        )
        real_log = ActivityLog.objects.create(
            category=ActivityLog.Category.SYSTEM,
            title="Log nyata non-simulasi",
            actor=operator,
            is_simulation=False,
        )

        # Run seed twice — no duplicates
        call_command("seed_beacon")
        counts_first = (
            Location.objects.filter(is_simulation=True).count(),
            Ambulance.objects.filter(is_simulation=True).count(),
            EmergencyRequest.objects.filter(is_simulation=True).count(),
            Mission.objects.filter(is_simulation=True).count(),
            ActivityLog.objects.filter(is_simulation=True).count(),
        )
        call_command("seed_beacon")
        counts_second = (
            Location.objects.filter(is_simulation=True).count(),
            Ambulance.objects.filter(is_simulation=True).count(),
            EmergencyRequest.objects.filter(is_simulation=True).count(),
            Mission.objects.filter(is_simulation=True).count(),
            ActivityLog.objects.filter(is_simulation=True).count(),
        )
        self.assertEqual(counts_first, (27, 5, 7, 3, 7))
        self.assertEqual(counts_second, counts_first)

        # Reset demo preserves operator account and non-simulation records
        call_command("seed_beacon", reset_demo=True)
        self.assertTrue(User.objects.filter(pk=operator.pk).exists())
        self.assertTrue(Location.objects.filter(pk=real_loc.pk).exists())
        self.assertTrue(ActivityLog.objects.filter(pk=real_log.pk).exists())
        self.assertEqual(Location.objects.filter(is_simulation=True).count(), 27)
        self.assertEqual(Ambulance.objects.filter(is_simulation=True).count(), 5)
