"""
Mission history search, filter, and sorting service.
Uses explicit linear search over mission records for text criteria matching,
and built-in sorting for flexible ordering.
"""
from typing import List

from apps.core.models import Mission


def linear_search_missions(missions: List[Mission], query: str) -> List[Mission]:
    """
    Linearly scan missions and return those matching `query` across key fields.
    """
    needle = query.strip().lower()
    if not needle:
        return list(missions)

    matched: List[Mission] = []
    for mission in missions:
        haystack_parts = [
            mission.mission_code,
            mission.ambulance.unit_code,
            mission.ambulance.crew_name,
            mission.request.case_code,
            mission.request.summary,
            mission.request.reporter_name,
            mission.origin_location.name,
            mission.incident_location.name,
            mission.destination_hospital.name if mission.destination_hospital else "",
            mission.status,
        ]
        if any(needle in part.lower() for part in haystack_parts):
            matched.append(mission)
    return matched


def filter_and_sort_missions(
    query: str = "",
    status: str = "",
    priority: str = "",
    route_source: str = "",
    sort_by: str = "assigned_desc",
) -> List[Mission]:
    """Fetch, filter, linearly search, and sort mission history records."""
    missions = list(
        Mission.objects.select_related(
            "ambulance",
            "request",
            "origin_location",
            "incident_location",
            "destination_hospital",
        )
    )

    if status:
        missions = [m for m in missions if m.status == status]
    if priority:
        missions = [m for m in missions if m.request.priority == priority]
    if route_source:
        missions = [m for m in missions if m.route_source == route_source]
    if query:
        missions = linear_search_missions(missions, query)

    sort_key_map = {
        "assigned_desc": (lambda m: m.assigned_at.timestamp(), True),
        "assigned_asc": (lambda m: m.assigned_at.timestamp(), False),
        "completed_desc": (
            lambda m: m.completed_at.timestamp() if m.completed_at else 0.0,
            True,
        ),
        "eta_asc": (lambda m: m.eta_minutes if m.eta_minutes is not None else 9999.0, False),
        "eta_desc": (lambda m: m.eta_minutes if m.eta_minutes is not None else -1.0, True),
        "distance_asc": (lambda m: m.distance_km if m.distance_km is not None else 9999.0, False),
        "unit_asc": (lambda m: m.ambulance.unit_code.lower(), False),
        "status_asc": (lambda m: m.status.lower(), False),
    }

    key_fn, reverse = sort_key_map.get(sort_by, sort_key_map["assigned_desc"])
    missions.sort(key=key_fn, reverse=reverse)
    return missions
