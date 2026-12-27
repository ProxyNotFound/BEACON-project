"""
Ambulance dispatch & assignment service.
- Considers only Available units without active missions.
- Uses built-in dictionary for ID lookups.
- Compares ETAs using the active routing service (Google Routes or demo Dijkstra).
- Sorts candidates by ETA (and ALS preference on exact tie).
- Recommends the lowest-ETA unit with a clear reason, requiring operator confirmation.
- Enforces atomic conflict prevention so one unit never holds two active missions.
"""
import json
from typing import Any, Dict, List

from django.db import transaction
from django.utils import timezone

from core.models import ActivityLog, Ambulance, EmergencyRequest, Mission
from core.services.routing_service import compute_route


class AssignmentError(Exception):
    """Raised when an operator assignment cannot safely be completed."""


def evaluate_available_ambulances(
    emergency_request: EmergencyRequest,
    prefer_google: bool = True,
) -> Dict[str, Any]:
    """
    Evaluate all Available ambulances against `emergency_request.incident_location`.
    Returns sorted candidates, recommendation, and diagnostic counts.
    """
    all_ambulances = list(
        Ambulance.objects.select_related("current_location").order_by("unit_code")
    )
    ambulance_by_id: Dict[int, Ambulance] = {amb.id: amb for amb in all_ambulances}

    active_ambulance_ids = set(
        Mission.objects.filter(status__in=Mission.ACTIVE_STATUSES).values_list(
            "ambulance_id", flat=True
        )
    )

    candidates: List[Dict[str, Any]] = []
    unreachable_units: List[Dict[str, Any]] = []
    busy_count = 0

    for amb in ambulance_by_id.values():
        if amb.status != Ambulance.Status.AVAILABLE or amb.id in active_ambulance_ids:
            busy_count += 1
            continue

        if not amb.current_location:
            unreachable_units.append(
                {
                    "ambulance": amb,
                    "reason": "Lokasi awal unit belum ditentukan.",
                }
            )
            continue

        route = compute_route(
            amb.current_location,
            emergency_request.incident_location,
            prefer_google=prefer_google,
        )
        if not route["found"]:
            unreachable_units.append(
                {
                    "ambulance": amb,
                    "reason": route.get("reason", "Rute menuju lokasi kejadian tidak ditemukan."),
                }
            )
            continue

        candidates.append(
            {
                "ambulance": amb,
                "eta_minutes": route["eta_minutes"],
                "distance_km": route["distance_km"],
                "route": route,
                "is_recommended": False,
                "recommendation_reason": "",
            }
        )

    # Sort by lowest ETA first, then prefer ALS on Critical requests, then shortest distance, then unit_code
    def sort_key(item: Dict[str, Any]):
        equip_rank = (
            0
            if (
                emergency_request.priority == EmergencyRequest.Priority.CRITICAL
                and item["ambulance"].equipment_level == Ambulance.EquipmentLevel.ALS
            )
            else 1
        )
        return (
            item["eta_minutes"],
            item["distance_km"],
            equip_rank,
            item["ambulance"].unit_code,
        )

    candidates.sort(key=sort_key)

    recommendation = None
    if candidates:
        best = candidates[0]
        best["is_recommended"] = True
        equip_note = (
            " serta dilengkapi perangkat ALS"
            if best["ambulance"].equipment_level == Ambulance.EquipmentLevel.ALS
            else ""
        )
        source_note = (
            "berdasarkan estimasi jalan langsung (OSRM)"
            if best["route"]["source"] in ("osrm", "google_routes")
            else "berdasarkan estimasi rute simulasi"
        )
        best["recommendation_reason"] = (
            f"Unit {best['ambulance'].unit_code} direkomendasikan karena memiliki ETA terendah "
            f"({best['eta_minutes']} menit, {best['distance_km']} km) {source_note}"
            f"{equip_note} dan saat ini berstatus Available."
        )
        recommendation = best

    return {
        "candidates": candidates,
        "unreachable_units": unreachable_units,
        "recommendation": recommendation,
        "available_count": len(candidates) + len(unreachable_units),
        "busy_count": busy_count,
        "no_available_units": (len(candidates) + len(unreachable_units)) == 0,
        "no_reachable_units": len(candidates) == 0 and len(unreachable_units) > 0,
    }


def assign_ambulance_to_request(
    request_id: int,
    ambulance_id: int,
    operator=None,
    prefer_google: bool = True,
    selected_route: Dict[str, Any] | None = None,
) -> Mission:
    """
    Atomically assign an Available ambulance to a Pending emergency request.
    Prevents double-assignment of both the ambulance and the request.
    """
    with transaction.atomic():
        try:
            emergency_request = (
                EmergencyRequest.objects.select_for_update(of=("self",))
                .select_related("incident_location", "destination_hospital")
                .get(pk=request_id)
            )
        except EmergencyRequest.DoesNotExist as exc:
            raise AssignmentError("Permintaan darurat tidak ditemukan.") from exc

        if emergency_request.status in (
            EmergencyRequest.Status.COMPLETED,
            EmergencyRequest.Status.CANCELLED,
        ):
            raise AssignmentError(
                f"Permintaan {emergency_request.case_code} sudah berstatus {emergency_request.status}."
            )

        existing_req_mission = Mission.objects.filter(
            request=emergency_request,
            status__in=Mission.ACTIVE_STATUSES,
        ).first()
        if existing_req_mission:
            raise AssignmentError(
                f"Permintaan {emergency_request.case_code} sudah memiliki misi aktif ({existing_req_mission.mission_code})."
            )

        try:
            ambulance = (
                Ambulance.objects.select_for_update(of=("self",))
                .select_related("current_location")
                .get(pk=ambulance_id)
            )
        except Ambulance.DoesNotExist as exc:
            raise AssignmentError("Unit ambulans tidak ditemukan.") from exc

        if ambulance.status != Ambulance.Status.AVAILABLE:
            raise AssignmentError(
                f"Unit {ambulance.unit_code} tidak dapat ditugaskan karena sedang berstatus {ambulance.status}."
            )

        if Mission.objects.filter(
            ambulance=ambulance,
            status__in=Mission.ACTIVE_STATUSES,
        ).exists():
            raise AssignmentError(
                f"Unit {ambulance.unit_code} masih memiliki misi aktif lain dan tidak boleh ditugaskan ganda."
            )

        if not ambulance.current_location:
            raise AssignmentError(
                f"Unit {ambulance.unit_code} belum memiliki lokasi awal."
            )

        if selected_route and selected_route.get("coordinates"):
            from core.services.road_network import interpolate_coordinates

            raw_coords = selected_route["coordinates"]
            sim_points = (
                interpolate_coordinates(raw_coords, steps_per_segment=1)
                if len(raw_coords) > 25
                else interpolate_coordinates(raw_coords, steps_per_segment=4)
            )
            route_eta = selected_route["eta_minutes"]
            route_dist = selected_route["distance_km"]
            route_src = (
                Mission.RouteSource.OSRM
                if selected_route.get("geometry_source") == "osrm"
                else Mission.RouteSource.DEMO_SIMULATION
            )
            route_labels = selected_route.get("path_labels", [])
            selected_label = selected_route.get("name", "")
            traffic_sum = selected_route.get("traffic_condition", "")
            obstacle_sum = selected_route.get("obstacle_summary", "")
            opt_score = selected_route.get("optimization_score")
            alternatives_json = json.dumps(selected_route.get("alternatives_snapshot", []))
            reason = (
                f"Dikonfirmasi operator memilih {selected_label}. "
                f"ETA {route_eta} menit ({route_dist} km) • Kondisi: {traffic_sum} • {obstacle_sum}."
            )
        else:
            route = compute_route(
                ambulance.current_location,
                emergency_request.incident_location,
                prefer_live=prefer_google,
            )
            if not route["found"]:
                raise AssignmentError(
                    f"Tidak ada rute dari {ambulance.current_location.name} ke {emergency_request.incident_location.name}: {route.get('reason', '')}"
                )
            route_eta = route["eta_minutes"]
            route_dist = route["distance_km"]
            route_src = route["source"]
            route_labels = route["path_labels"]
            sim_points = route["simulation_points"]
            selected_label = route["source_label"]
            traffic_sum = ""
            obstacle_sum = ""
            opt_score = None
            alternatives_json = ""
            reason = (
                f"Dikonfirmasi operator. ETA {route_eta} menit "
                f"({route_dist} km) melalui {route['source_label']}."
            )

        mission = Mission.objects.create(
            request=emergency_request,
            ambulance=ambulance,
            origin_location=ambulance.current_location,
            incident_location=emergency_request.incident_location,
            destination_hospital=emergency_request.destination_hospital,
            status=Mission.Status.ASSIGNED,
            eta_minutes=route_eta,
            distance_km=route_dist,
            route_source=route_src,
            selected_route_label=selected_label,
            traffic_summary=traffic_sum,
            obstacle_summary=obstacle_sum,
            optimization_score=opt_score,
            route_alternatives_json=alternatives_json,
            route_path_labels=json.dumps(route_labels),
            route_coordinates_json=json.dumps(sim_points),
            assignment_reason=reason,
            simulation_step=0,
            assigned_by=operator if getattr(operator, "is_authenticated", False) else None,
            assigned_at=timezone.now(),
            is_simulation=emergency_request.is_simulation or ambulance.is_simulation,
        )

        ambulance.status = Ambulance.Status.BUSY
        ambulance.current_lat = ambulance.current_location.latitude
        ambulance.current_lng = ambulance.current_location.longitude
        ambulance.save(update_fields=["status", "current_lat", "current_lng", "updated_at"])

        emergency_request.status = EmergencyRequest.Status.ASSIGNED
        emergency_request.save(update_fields=["status", "updated_at"])

        ActivityLog.objects.create(
            category=ActivityLog.Category.MISSION,
            title=f"{ambulance.unit_code} ditugaskan ke {emergency_request.case_code}",
            detail=f"{ambulance.current_location.name} -> {emergency_request.incident_location.name} (ETA {route_eta} mnt)",
            actor=operator if getattr(operator, "is_authenticated", False) else None,
        )

        return mission


def sync_mission_status(mission: Mission, new_status: str, actor=None) -> Mission:
    """
    Update mission status and keep the linked Ambulance and EmergencyRequest in sync.
    When Completed or Cancelled, the Ambulance is safely released back to Available.
    """
    with transaction.atomic():
        mission = (
            Mission.objects.select_for_update(of=("self",))
            .select_related(
                "ambulance", "request", "incident_location", "destination_hospital"
            )
            .get(pk=mission.pk)
        )

        now = timezone.now()
        mission.status = new_status

        if new_status == Mission.Status.EN_ROUTE and mission.departed_at is None:
            mission.departed_at = now
        elif new_status == Mission.Status.ARRIVED:
            if mission.departed_at is None:
                mission.departed_at = now
            mission.arrived_at = now
        elif new_status == Mission.Status.COMPLETED:
            if mission.departed_at is None:
                mission.departed_at = now
            if mission.arrived_at is None:
                mission.arrived_at = now
            mission.completed_at = now
        elif new_status == Mission.Status.CANCELLED:
            mission.completed_at = now

        mission.save()

        # Sync emergency request
        req = mission.request
        req.status = new_status
        req.save(update_fields=["status", "updated_at"])

        # Release ambulance when mission finishes or is cancelled (only if no other active mission)
        amb = mission.ambulance
        if new_status in (Mission.Status.COMPLETED, Mission.Status.CANCELLED):
            other_active = Mission.objects.filter(
                ambulance=amb,
                status__in=Mission.ACTIVE_STATUSES,
            ).exclude(pk=mission.pk).exists()
            if not other_active:
                amb.status = Ambulance.Status.AVAILABLE
                if new_status == Mission.Status.COMPLETED:
                    final_loc = mission.destination_hospital or mission.incident_location
                    amb.current_location = final_loc
                    amb.current_lat = final_loc.latitude
                    amb.current_lng = final_loc.longitude
                amb.save(
                    update_fields=[
                        "status",
                        "current_location",
                        "current_lat",
                        "current_lng",
                        "updated_at",
                    ]
                )
        else:
            if amb.status != Ambulance.Status.BUSY:
                amb.status = Ambulance.Status.BUSY
                amb.save(update_fields=["status", "updated_at"])

        ActivityLog.objects.create(
            category=ActivityLog.Category.MISSION,
            title=f"Status misi {mission.mission_code} menjadi {new_status}",
            detail=f"Unit {amb.unit_code} • Kasus {req.case_code}",
            actor=actor if getattr(actor, "is_authenticated", False) else None,
        )

        return mission
