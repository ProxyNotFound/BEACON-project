import re

from channels.testing import WebsocketCommunicator
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from core.models import Ambulance, EmergencyRequest, Location, Mission
from core.services.tracking_service import broadcast_tracking_update

FORBIDDEN_UI_PATTERN = re.compile(
    r"\b(graph|dijkstra|priority queue|heap|hash|set|graf|antrean prioritas|tumpukan|tabel hash)\b",
    re.IGNORECASE,
)


def strip_html_tags_and_scripts(html: str) -> str:
    cleaned = re.sub(r"<script\b[^>]*>.*?</script>", " ", html, flags=re.DOTALL | re.IGNORECASE)
    cleaned = re.sub(r"<style\b[^>]*>.*?</style>", " ", cleaned, flags=re.DOTALL | re.IGNORECASE)
    cleaned = re.sub(r"<[^>]+>", " ", cleaned)
    return re.sub(r"\s+", " ", cleaned)


class ViewsAndEndToEndFlowTests(TestCase):
    def setUp(self):
        call_command("seed_beacon")
        User = get_user_model()
        self.operator = User.objects.create_user(
            username="operator_test",
            password="SafeTestPassword!99",
        )

    def test_landing_page_public_and_exact_copy(self):
        resp = self.client.get(reverse("landing"))
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode("utf-8")
        self.assertIn("Every Second Matters.", html)
        self.assertIn("Every Route Counts.", html)
        self.assertIn(
            "Smarter ambulance coordination and emergency navigation designed to support faster, more organized emergency response.",
            html,
        )
        self.assertIn("Ready to Coordinate Emergency Response Smarter?", html)

        visible_text = strip_html_tags_and_scripts(html)
        self.assertIsNone(
            FORBIDDEN_UI_PATTERN.search(visible_text),
            f"Forbidden term found on landing page: {FORBIDDEN_UI_PATTERN.findall(visible_text)}",
        )

    def test_internal_pages_require_login(self):
        for route_name in (
            "dashboard",
            "request_list",
            "ambulance_list",
            "priority_board",
            "assign_ambulance",
            "route_planner",
            "live_tracking",
            "mission_history",
        ):
            resp = self.client.get(reverse(route_name))
            self.assertEqual(resp.status_code, 302)
            self.assertIn("/accounts/login/", resp.url)

    def test_all_pages_render_without_forbidden_ui_words(self):
        self.client.force_login(self.operator)
        sample_req = EmergencyRequest.objects.first()
        sample_amb = Ambulance.objects.first()
        sample_mission = Mission.objects.first()

        urls = [
            reverse("dashboard"),
            reverse("request_list"),
            reverse("request_create"),
            reverse("request_detail", args=[sample_req.pk]),
            reverse("ambulance_list"),
            reverse("ambulance_create"),
            reverse("ambulance_edit", args=[sample_amb.pk]),
            reverse("priority_board"),
            reverse("assign_ambulance"),
            reverse("route_planner"),
            reverse("live_tracking"),
            reverse("mission_history"),
            reverse("mission_detail", args=[sample_mission.pk]),
        ]

        for url in urls:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200, f"Failed GET {url}")
            visible = strip_html_tags_and_scripts(resp.content.decode("utf-8"))
            match = FORBIDDEN_UI_PATTERN.search(visible)
            self.assertIsNone(
                match,
                f"Forbidden term '{match.group(0) if match else ''}' found on {url}",
            )

    def test_complete_end_to_end_dispatch_lifecycle(self):
        self.client.force_login(self.operator)
        incident = Location.objects.get(node_code="LOC-PASARGEDE")
        hospital = Location.objects.get(node_code="RS-MOEWARDI")

        # 1. Create emergency request
        create_resp = self.client.post(
            reverse("request_create"),
            {
                "reporter_name": "E2E Tester",
                "reporter_phone": "000-111",
                "summary": "Skenario uji lengkap",
                "description": "Pengujian alur dari buat laporan hingga riwayat.",
                "incident_location": incident.pk,
                "destination_hospital": hospital.pk,
                "priority": EmergencyRequest.Priority.CRITICAL,
            },
        )
        self.assertEqual(create_resp.status_code, 302)
        new_req = EmergencyRequest.objects.get(summary="Skenario uji lengkap")
        self.assertEqual(new_req.status, EmergencyRequest.Status.PENDING)

        # 2. Verify it appears on Priority Management
        prio_resp = self.client.get(reverse("priority_board"))
        self.assertContains(prio_resp, new_req.case_code)

        # 3. Assign recommended Available ambulance WITH operator confirmation
        amb = Ambulance.objects.filter(status=Ambulance.Status.AVAILABLE).first()
        assign_resp = self.client.post(
            reverse("assign_ambulance_for", args=[new_req.pk]),
            {
                "request_id": new_req.pk,
                "ambulance_id": amb.pk,
                "confirmed": "yes",
            },
        )
        self.assertRedirects(assign_resp, reverse("live_tracking"))

        mission = Mission.objects.get(request=new_req)
        amb.refresh_from_db()
        self.assertEqual(amb.status, Ambulance.Status.BUSY)

        # 4. Route optimization works AND handles unreachable zone cleanly
        ok_route = self.client.get(
            reverse("route_planner"),
            {"origin": amb.current_location.pk, "destination": hospital.pk},
        )
        self.assertEqual(ok_route.status_code, 200)
        self.assertContains(ok_route, "Perbandingan Alternatif Rute")
        self.assertContains(ok_route, "Rekomendasi Sistem:")

        isolated = Location.objects.get(node_code="ZONA-ISOLASI")
        missing_route = self.client.get(
            reverse("route_planner"),
            {"origin": amb.current_location.pk, "destination": isolated.pk},
        )
        self.assertContains(missing_route, "Rute Tidak Ditemukan")

        # 5. Live tracking step API advances mission & transitions Assigned -> En Route
        step_resp = self.client.post(reverse("tracking_step_api", args=[mission.pk]))
        self.assertEqual(step_resp.status_code, 200)
        payload = step_resp.json()
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["mission"]["label"], "GPS Simulation")
        self.assertIn(payload["mission"]["status"], ("En Route", "Arrived"))

        # 6. Complete mission -> ambulance released & mission visible in history
        finish_resp = self.client.post(
            reverse("mission_status_action", args=[mission.pk]),
            {"status": "Completed", "next": reverse("mission_history")},
        )
        self.assertRedirects(finish_resp, reverse("mission_history"))

        amb.refresh_from_db()
        new_req.refresh_from_db()
        self.assertEqual(amb.status, Ambulance.Status.AVAILABLE)
        self.assertEqual(new_req.status, EmergencyRequest.Status.COMPLETED)

        hist_resp = self.client.get(reverse("mission_history"), {"q": mission.mission_code})
        self.assertContains(hist_resp, mission.mission_code)
        self.assertContains(hist_resp, "Completed")

    async def test_websocket_tracking_auth_and_broadcast(self):
        from channels.routing import URLRouter
        from core.routing import websocket_urlpatterns

        ws_router = URLRouter(websocket_urlpatterns)

        # Anonymous connection is rejected cleanly
        anon_comm = WebsocketCommunicator(ws_router, "/ws/tracking/")
        anon_comm.scope["user"] = AnonymousUser()
        connected, close_code = await anon_comm.connect()
        self.assertFalse(connected)
        self.assertEqual(close_code, 4401)

        # Authenticated operator connects, receives ready event, gets ping/pong & broadcasts
        auth_comm = WebsocketCommunicator(ws_router, "/ws/tracking/")
        auth_comm.scope["user"] = self.operator
        connected, _ = await auth_comm.connect()
        self.assertTrue(connected)

        welcome = await auth_comm.receive_json_from()
        self.assertEqual(welcome["type"], "connection_ready")

        await auth_comm.send_json_to({"action": "ping"})
        pong = await auth_comm.receive_json_from()
        self.assertEqual(pong["type"], "pong")

        # Direct channel-layer send simulates live GPS Simulation update
        from asgiref.sync import sync_to_async

        await sync_to_async(broadcast_tracking_update)(
            {"mission_id": 999, "unit_code": "AMB-TEST", "lat": -6.2, "lng": 106.8, "status": "En Route"}
        )
        update = await auth_comm.receive_json_from()
        self.assertEqual(update["type"], "position_update")
        self.assertEqual(update["unit_code"], "AMB-TEST")

        await auth_comm.disconnect()
