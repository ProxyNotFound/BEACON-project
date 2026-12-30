"""
GPS Simulation tracking service.
Advances active missions along their stored route coordinates and broadcasts
updates over Django Channels (InMemoryChannelLayer in development).
"""
import json
from typing import Any, Dict, List

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer

from apps.core.consumers import TRACKING_GROUP_NAME
from apps.core.models import Mission
from apps.core.services.dispatch_service import sync_mission_status


def _load_coords(mission: Mission) -> List[List[float]]:
    if not mission.route_coordinates_json:
        return [
            [mission.origin_location.latitude, mission.origin_location.longitude],
            [mission.incident_location.latitude, mission.incident_location.longitude],
        ]
    try:
        data = json.loads(mission.route_coordinates_json)
        if isinstance(data, list) and len(data) >= 1:
            return data
    except (ValueError, TypeError):
        pass
    return [
        [mission.origin_location.latitude, mission.origin_location.longitude],
        [mission.incident_location.latitude, mission.incident_location.longitude],
    ]


def serialize_mission_tracking(mission: Mission) -> Dict[str, Any]:
    coords = _load_coords(mission)
    total_steps = max(1, len(coords) - 1)
    clamped_step = min(mission.simulation_step, len(coords) - 1)
    current_lat, current_lng = coords[clamped_step]
    progress_pct = int(round((clamped_step / total_steps) * 100)) if len(coords) > 1 else 100

    return {
        "mission_id": mission.id,
        "mission_code": mission.mission_code,
        "request_code": mission.request.case_code,
        "priority": mission.request.priority,
        "unit_code": mission.ambulance.unit_code,
        "crew_name": mission.ambulance.crew_name,
        "origin_name": mission.origin_location.name,
        "incident_name": mission.incident_location.name,
        "status": mission.status,
        "route_source": mission.route_source,
        "route_source_label": mission.get_route_source_display(),
        "eta_minutes": mission.eta_minutes,
        "distance_km": mission.distance_km,
        "lat": float(current_lat),
        "lng": float(current_lng),
        "step": clamped_step,
        "total_steps": len(coords) - 1,
        "progress_pct": progress_pct,
        "coordinates": coords,
        "label": "GPS Simulation",
    }


def broadcast_tracking_update(payload: Dict[str, Any]) -> None:
    """Send live GPS Simulation payload to connected WebSocket clients."""
    channel_layer = get_channel_layer()
    if channel_layer is None:
        return
    async_to_sync(channel_layer.group_send)(
        TRACKING_GROUP_NAME,
        {
            "type": "mission_position_update",
            "payload": {
                "type": "position_update",
                **payload,
            },
        },
    )


def advance_mission_step(mission_id: int, step_increment: int = 1, actor=None) -> Dict[str, Any]:
    """
    Move an active mission forward along its route coordinates, update DB position
    and status, and broadcast over Django Channels.
    """
    mission = Mission.objects.select_related(
        "ambulance", "request", "origin_location", "incident_location", "destination_hospital"
    ).get(pk=mission_id)

    if not mission.is_active:
        payload = serialize_mission_tracking(mission)
        return payload

    coords = _load_coords(mission)
    max_index = len(coords) - 1
    next_step = min(max_index, mission.simulation_step + max(1, step_increment))

    mission.simulation_step = next_step
    lat, lng = coords[next_step]

    amb = mission.ambulance
    amb.current_lat = float(lat)
    amb.current_lng = float(lng)
    amb.save(update_fields=["current_lat", "current_lng", "updated_at"])

    # Auto-transition Assigned -> En Route on departure, En Route -> Arrived at destination
    if next_step >= max_index and mission.status != Mission.Status.ARRIVED:
        mission.save(update_fields=["simulation_step"])
        mission = sync_mission_status(mission, Mission.Status.ARRIVED, actor=actor)
    elif next_step > 0 and mission.status == Mission.Status.ASSIGNED:
        mission.save(update_fields=["simulation_step"])
        mission = sync_mission_status(mission, Mission.Status.EN_ROUTE, actor=actor)
    else:
        mission.save(update_fields=["simulation_step"])

    payload = serialize_mission_tracking(mission)
    broadcast_tracking_update(payload)
    return payload
