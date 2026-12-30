"""
Idempotent seed command for BEACON Surakarta simulation data.
- Safe to run repeatedly (uses update_or_create, zero duplicates).
- Never deletes operator/user accounts or non-simulation records.
- Supports --reset-demo to remove ONLY BEACON simulation records before reseeding.
"""
import json
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.core.models import ActivityLog, Ambulance, EmergencyRequest, Location, Mission, RoadSegment
from apps.core.services.road_network import SAMPLE_EDGES, SAMPLE_NODES
from apps.core.services.routing_service import compute_demo_route


class Command(BaseCommand):
    help = "Seed BEACON Surakarta simulation data (idempotent; supports --reset-demo)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset-demo",
            action="store_true",
            help="Hapus hanya data simulasi (is_simulation=True) lalu masukkan ulang dataset demo Surakarta.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        if options.get("reset_demo"):
            deleted_logs, _ = ActivityLog.objects.filter(is_simulation=True).delete()
            deleted_missions, _ = Mission.objects.filter(is_simulation=True).delete()
            deleted_requests, _ = EmergencyRequest.objects.filter(is_simulation=True).delete()
            deleted_ambulances, _ = Ambulance.objects.filter(is_simulation=True).delete()
            deleted_segments, _ = RoadSegment.objects.filter(is_simulation=True).delete()
            # Only delete simulation locations not referenced by non-simulation records
            deleted_locations = 0
            for loc in Location.objects.filter(is_simulation=True):
                in_use = (
                    loc.incident_requests.filter(is_simulation=False).exists()
                    or loc.hospital_requests.filter(is_simulation=False).exists()
                    or loc.stationed_ambulances.filter(is_simulation=False).exists()
                    or loc.missions_origin.filter(is_simulation=False).exists()
                    or loc.missions_incident.filter(is_simulation=False).exists()
                    or loc.missions_hospital.filter(is_simulation=False).exists()
                )
                if not in_use:
                    loc.delete()
                    deleted_locations += 1

            self.stdout.write(
                self.style.WARNING(
                    f"Reset demo selesai (data non-simulasi & akun operator tetap aman): "
                    f"{deleted_locations} lokasi, {deleted_ambulances} ambulans, "
                    f"{deleted_requests} permintaan, {deleted_missions} misi, "
                    f"{deleted_logs} log dihapus."
                )
            )

        now = timezone.now()

        # 1. Locations (27 verified Surakarta locations)
        loc_map = {}
        for node_code, name, loc_type, address, lat, lng in SAMPLE_NODES:
            loc, _ = Location.objects.update_or_create(
                node_code=node_code,
                defaults={
                    "name": name,
                    "location_type": loc_type,
                    "address": address,
                    "latitude": lat,
                    "longitude": lng,
                    "is_active": True,
                    "is_simulation": True,
                },
            )
            loc_map[node_code] = loc

        # 1b. Road Segments (Surakarta road network with traffic & obstacle state)
        for src_code, dst_code, distance_km in SAMPLE_EDGES:
            src_loc = loc_map[src_code]
            dst_loc = loc_map[dst_code]
            seg_code = f"{src_code}__{dst_code}"
            RoadSegment.objects.update_or_create(
                segment_code=seg_code,
                defaults={
                    "from_location": src_loc,
                    "to_location": dst_loc,
                    "road_name": f"Ruas {src_loc.name} – {dst_loc.name}",
                    "distance_km": distance_km,
                    "base_speed_kmh": 40.0,
                    "traffic_condition": RoadSegment.TrafficCondition.LANCAR,
                    "obstacle_type": RoadSegment.ObstacleType.NORMAL,
                    "road_condition_factor": 1.0,
                    "is_active": True,
                    "is_simulation": True,
                },
            )

        # 2. Ambulances (5 units matching Surakarta specification)
        ambulances_spec = [
            (
                "AMB-01",
                "AD 9101 SIM",
                "Tim Banjarsari (Simulasi)",
                Ambulance.EquipmentLevel.ALS,
                Ambulance.Status.AVAILABLE,
                "POS-BANJARSARI",
                "Unit ALS siaga wilayah Banjarsari (Simulasi)",
            ),
            (
                "AMB-02",
                "AD 9102 SIM",
                "Tim Laweyan (Simulasi)",
                Ambulance.EquipmentLevel.ALS,
                Ambulance.Status.AVAILABLE,
                "POS-LAWEYAN",
                "Unit ALS siaga wilayah Laweyan (Simulasi)",
            ),
            (
                "AMB-03",
                "AD 9103 SIM",
                "Tim Jebres (Simulasi)",
                Ambulance.EquipmentLevel.BLS,
                Ambulance.Status.AVAILABLE,
                "POS-JEBRES",
                "Unit BLS siaga wilayah Jebres (Simulasi)",
            ),
            (
                "AMB-04",
                "AD 9104 SIM",
                "Tim Pasar Kliwon (Simulasi)",
                Ambulance.EquipmentLevel.ALS,
                Ambulance.Status.BUSY,
                "POS-PASARKLIWON",
                "Unit ALS aktif dalam misi MSN-SIM-101 (Simulasi)",
            ),
            (
                "AMB-05",
                "AD 9105 SIM",
                "Tim Pusat Surakarta (Simulasi)",
                Ambulance.EquipmentLevel.BLS,
                Ambulance.Status.AVAILABLE,
                "SIMP-BALAIKOTA",
                "Unit BLS siaga pusat Kota Surakarta (Simulasi)",
            ),
        ]
        amb_map = {}
        for code, plate, crew, equip, status, loc_code, notes in ambulances_spec:
            loc = loc_map[loc_code]
            amb, _ = Ambulance.objects.update_or_create(
                unit_code=code,
                defaults={
                    "plate_number": plate,
                    "crew_name": crew,
                    "equipment_level": equip,
                    "status": status,
                    "current_location": loc,
                    "current_lat": loc.latitude,
                    "current_lng": loc.longitude,
                    "notes": notes,
                    "is_simulation": True,
                },
            )
            amb_map[code] = amb

        # 3. Emergency Requests (7 requests: 2 Critical, 3 High, 2 Normal)
        requests_spec = [
            {
                "case_code": "REQ-SIM-001",
                "reporter_name": "Budi Santoso (Simulasi)",
                "reporter_phone": "000-000-0101",
                "summary": "Kecelakaan lalu lintas di depan Pasar Gede",
                "description": "Data simulasi: korban mengalami cedera kepala dan nyeri dada, membutuhkan evakuasi segera.",
                "incident": "LOC-PASARGEDE",
                "hospital": "RS-DROEN",
                "priority": EmergencyRequest.Priority.CRITICAL,
                "status": EmergencyRequest.Status.PENDING,
                "minutes_ago": 7,
            },
            {
                "case_code": "REQ-SIM-002",
                "reporter_name": "Rina Wulandari (Simulasi)",
                "reporter_phone": "000-000-0102",
                "summary": "Pasien sesak napas akut di Taman Sriwedari",
                "description": "Data simulasi: pasien membutuhkan dukungan oksigen darurat dan rujukan cepat.",
                "incident": "LOC-SRIWEDARI",
                "hospital": "RS-PANTIWALUYO",
                "priority": EmergencyRequest.Priority.CRITICAL,
                "status": EmergencyRequest.Status.PENDING,
                "minutes_ago": 14,
            },
            {
                "case_code": "REQ-SIM-003",
                "reporter_name": "Hendra Gunawan (Simulasi)",
                "reporter_phone": "000-000-0103",
                "summary": "Gangguan jantung mendadak di kawasan Pasar Klewer",
                "description": "Data simulasi: unit AMB-04 sedang dalam perjalanan menuju lokasi kejadian.",
                "incident": "LOC-PASARKLEWER",
                "hospital": "RS-MOEWARDI",
                "priority": EmergencyRequest.Priority.HIGH,
                "status": EmergencyRequest.Status.EN_ROUTE,
                "minutes_ago": 19,
            },
            {
                "case_code": "REQ-SIM-004",
                "reporter_name": "Dimas Prasetyo (Simulasi)",
                "reporter_phone": "000-000-0104",
                "summary": "Pingsan di area Solo Paragon Mall",
                "description": "Data simulasi: pasien sadar sebagian, memerlukan penanganan medis segera.",
                "incident": "LOC-PARAGON",
                "hospital": "RS-PANTIWALUYO",
                "priority": EmergencyRequest.Priority.HIGH,
                "status": EmergencyRequest.Status.PENDING,
                "minutes_ago": 24,
            },
            {
                "case_code": "REQ-SIM-005",
                "reporter_name": "Larasati Putri (Simulasi)",
                "reporter_phone": "000-000-0105",
                "summary": "Cedera olahraga di kawasan UNS Kentingan",
                "description": "Data simulasi: evakuasi telah diselesaikan dan pasien tiba di RSUD Dr. Moewardi.",
                "incident": "LOC-UNS",
                "hospital": "RS-MOEWARDI",
                "priority": EmergencyRequest.Priority.HIGH,
                "status": EmergencyRequest.Status.COMPLETED,
                "minutes_ago": 145,
            },
            {
                "case_code": "REQ-SIM-006",
                "reporter_name": "Sari Kartika (Simulasi)",
                "reporter_phone": "000-000-0106",
                "summary": "Cedera ringan akibat terpeleset di Pasar Nusukan",
                "description": "Data simulasi: pasien stabil, membutuhkan transport medis menuju RS tujuan.",
                "incident": "LOC-PASARNUSUKAN",
                "hospital": "RS-FATMAWATI",
                "priority": EmergencyRequest.Priority.NORMAL,
                "status": EmergencyRequest.Status.PENDING,
                "minutes_ago": 32,
            },
            {
                "case_code": "REQ-SIM-007",
                "reporter_name": "Agus Wibowo (Simulasi)",
                "reporter_phone": "000-000-0107",
                "summary": "Bantuan rujukan medis wisatawan di Keraton Kasunanan",
                "description": "Data simulasi: pasien telah dievakuasi ke RS Dr. Oen Kandang Sapi dan misi selesai.",
                "incident": "LOC-KERATON",
                "hospital": "RS-DROEN",
                "priority": EmergencyRequest.Priority.NORMAL,
                "status": EmergencyRequest.Status.COMPLETED,
                "minutes_ago": 230,
            },
        ]

        req_map = {}
        for spec in requests_spec:
            req, _ = EmergencyRequest.objects.update_or_create(
                case_code=spec["case_code"],
                defaults={
                    "reporter_name": spec["reporter_name"],
                    "reporter_phone": spec["reporter_phone"],
                    "summary": spec["summary"],
                    "description": spec["description"],
                    "incident_location": loc_map[spec["incident"]],
                    "destination_hospital": loc_map[spec["hospital"]],
                    "priority": spec["priority"],
                    "status": spec["status"],
                    "reported_at": now - timedelta(minutes=spec["minutes_ago"]),
                    "is_simulation": True,
                },
            )
            req_map[spec["case_code"]] = req

        # 4. Missions (3 missions: 1 En Route, 2 Completed)
        active_route = compute_demo_route(loc_map["POS-PASARKLIWON"], loc_map["LOC-PASARKLEWER"])
        active_points = active_route["simulation_points"]
        active_step = min(2, max(0, len(active_points) - 1))
        if active_points:
            amb_active = amb_map["AMB-04"]
            amb_active.current_lat = active_points[active_step][0]
            amb_active.current_lng = active_points[active_step][1]
            amb_active.save(update_fields=["current_lat", "current_lng", "updated_at"])

        Mission.objects.update_or_create(
            mission_code="MSN-SIM-101",
            defaults={
                "request": req_map["REQ-SIM-003"],
                "ambulance": amb_map["AMB-04"],
                "origin_location": loc_map["POS-PASARKLIWON"],
                "incident_location": loc_map["LOC-PASARKLEWER"],
                "destination_hospital": loc_map["RS-MOEWARDI"],
                "status": Mission.Status.EN_ROUTE,
                "eta_minutes": active_route["eta_minutes"],
                "distance_km": active_route["distance_km"],
                "route_source": Mission.RouteSource.DEMO_SIMULATION,
                "route_path_labels": json.dumps(active_route["path_labels"]),
                "route_coordinates_json": json.dumps(active_points),
                "assignment_reason": "Data simulasi Surakarta: unit ALS terdekat dari Pos Pasar Kliwon.",
                "simulation_step": active_step,
                "assigned_at": now - timedelta(minutes=17),
                "departed_at": now - timedelta(minutes=15),
                "arrived_at": None,
                "completed_at": None,
                "is_simulation": True,
            },
        )

        hist_route_1 = compute_demo_route(loc_map["POS-JEBRES"], loc_map["LOC-UNS"])
        Mission.objects.update_or_create(
            mission_code="MSN-SIM-098",
            defaults={
                "request": req_map["REQ-SIM-005"],
                "ambulance": amb_map["AMB-03"],
                "origin_location": loc_map["POS-JEBRES"],
                "incident_location": loc_map["LOC-UNS"],
                "destination_hospital": loc_map["RS-MOEWARDI"],
                "status": Mission.Status.COMPLETED,
                "eta_minutes": hist_route_1["eta_minutes"],
                "distance_km": hist_route_1["distance_km"],
                "route_source": Mission.RouteSource.DEMO_SIMULATION,
                "route_path_labels": json.dumps(hist_route_1["path_labels"]),
                "route_coordinates_json": json.dumps(hist_route_1["simulation_points"]),
                "assignment_reason": "Data simulasi Surakarta: unit BLS terdekat dari Pos Jebres.",
                "simulation_step": max(0, len(hist_route_1["simulation_points"]) - 1),
                "assigned_at": now - timedelta(minutes=142),
                "departed_at": now - timedelta(minutes=139),
                "arrived_at": now - timedelta(minutes=134),
                "completed_at": now - timedelta(minutes=112),
                "is_simulation": True,
            },
        )

        hist_route_2 = compute_demo_route(loc_map["POS-LAWEYAN"], loc_map["LOC-KERATON"])
        Mission.objects.update_or_create(
            mission_code="MSN-SIM-097",
            defaults={
                "request": req_map["REQ-SIM-007"],
                "ambulance": amb_map["AMB-02"],
                "origin_location": loc_map["POS-LAWEYAN"],
                "incident_location": loc_map["LOC-KERATON"],
                "destination_hospital": loc_map["RS-DROEN"],
                "status": Mission.Status.COMPLETED,
                "eta_minutes": hist_route_2["eta_minutes"],
                "distance_km": hist_route_2["distance_km"],
                "route_source": Mission.RouteSource.DEMO_SIMULATION,
                "route_path_labels": json.dumps(hist_route_2["path_labels"]),
                "route_coordinates_json": json.dumps(hist_route_2["simulation_points"]),
                "assignment_reason": "Data simulasi Surakarta: unit ALS tersedia dari Pos Laweyan.",
                "simulation_step": max(0, len(hist_route_2["simulation_points"]) - 1),
                "assigned_at": now - timedelta(minutes=225),
                "departed_at": now - timedelta(minutes=221),
                "arrived_at": now - timedelta(minutes=212),
                "completed_at": now - timedelta(minutes=188),
                "is_simulation": True,
            },
        )

        # 5. Activity Logs (idempotent via update_or_create on title+category+is_simulation)
        logs_spec = [
            (
                ActivityLog.Category.REQUEST,
                "[Simulasi] Permintaan darurat REQ-SIM-001 diterima",
                "Kawasan Pasar Gede Hardjonagoro — pelaporan awal masuk sistem",
                7,
            ),
            (
                ActivityLog.Category.REQUEST,
                "[Simulasi] Prioritas REQ-SIM-001 ditetapkan sebagai Critical",
                "Dinaikkan ke urutan respons teratas bersama REQ-SIM-002",
                6,
            ),
            (
                ActivityLog.Category.MISSION,
                "[Simulasi] Penugasan AMB-04 ke misi MSN-SIM-101",
                "REQ-SIM-003 (High) — Pos Ambulans Pasar Kliwon menuju Pasar Klewer",
                17,
            ),
            (
                ActivityLog.Category.MISSION,
                "[Simulasi] Status misi MSN-SIM-101 berubah menjadi En Route",
                "AMB-04 bergerak menuju kawasan Pasar Klewer (GPS Simulation)",
                15,
            ),
            (
                ActivityLog.Category.MISSION,
                "[Simulasi] Misi MSN-SIM-098 selesai di RSUD Dr. Moewardi",
                "AMB-03 menyelesaikan evakuasi UNS Kentingan dan kembali Available",
                112,
            ),
            (
                ActivityLog.Category.MISSION,
                "[Simulasi] Misi MSN-SIM-097 selesai di RS Dr. Oen Kandang Sapi",
                "AMB-02 menyelesaikan rujukan Keraton Kasunanan dan kembali Available",
                188,
            ),
            (
                ActivityLog.Category.SYSTEM,
                "[Simulasi] Dataset simulasi Surakarta siap digunakan",
                "27 lokasi, 5 ambulans, 7 permintaan, 3 misi (seluruhnya data akademik)",
                240,
            ),
        ]
        for category, title, detail, minutes_ago in logs_spec:
            ActivityLog.objects.update_or_create(
                category=category,
                title=title,
                is_simulation=True,
                defaults={
                    "detail": detail,
                    "created_at": now - timedelta(minutes=minutes_ago),
                },
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"Seed simulasi Surakarta selesai: {Location.objects.count()} lokasi, "
                f"{RoadSegment.objects.count()} ruas jalan, "
                f"{Ambulance.objects.count()} ambulans, "
                f"{EmergencyRequest.objects.count()} permintaan, "
                f"{Mission.objects.count()} misi, "
                f"{ActivityLog.objects.count()} log aktivitas."
            )
        )
