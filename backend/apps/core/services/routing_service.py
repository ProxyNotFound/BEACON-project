"""
Routing service for BEACON using free/open-source engines:
1. OSRM (Open Source Routing Machine) public API for actual road routing & ETA.
2. Local simulation routing (custom Dijkstra on the Surakarta road network) as
   an explicit fallback when OSRM is unavailable or for isolated-node testing.

Results always carry `is_simulation` and `source_label` so actual routing
and simulation fallback are clearly distinguished in the UI.
"""
from typing import Any, Dict, List, Optional

import requests

from apps.core.services.road_network import build_sample_road_graph, interpolate_coordinates
from apps.core.services.routing.dijkstra import find_shortest_path
from apps.core.services.routing.graph import Graph

OSRM_ROUTE_ENDPOINT = "https://router.project-osrm.org/route/v1/driving"
ISOLATED_TEST_CODES = {"ZONA-ISOLASI"}


def _extract_osrm_waypoints(route_obj: Dict[str, Any], origin_name: str, dest_name: str) -> List[str]:
    """Build a readable ordered list of road/waypoint names from OSRM legs/steps."""
    labels: List[str] = [origin_name]
    legs = route_obj.get("legs") or []
    for leg in legs:
        for step in leg.get("steps") or []:
            road_name = (step.get("name") or "").strip()
            if road_name and road_name != labels[-1]:
                labels.append(road_name)
    if labels[-1] != dest_name:
        labels.append(dest_name)
    return labels


def compute_osrm_route(origin, destination, timeout_seconds: int = 8) -> Dict[str, Any]:
    """Call public OSRM API to compute an actual road route and ETA."""
    if origin.node_code in ISOLATED_TEST_CODES or destination.node_code in ISOLATED_TEST_CODES:
        return {
            "found": False,
            "is_isolated": True,
            "source": "demo_simulation",
            "reason": "Titik tujuan atau awal merupakan zona terputus yang tidak memiliki akses jalan.",
        }

    coords_param = (
        f"{float(origin.longitude)},{float(origin.latitude)};"
        f"{float(destination.longitude)},{float(destination.latitude)}"
    )
    url = f"{OSRM_ROUTE_ENDPOINT}/{coords_param}"
    params = {
        "overview": "full",
        "geometries": "geojson",
        "steps": "true",
    }
    headers = {
        "User-Agent": "BEACON-Emergency-Prototype/1.0",
        "Accept": "application/json",
    }

    try:
        response = requests.get(url, params=params, headers=headers, timeout=timeout_seconds)
        if response.status_code != 200:
            return {
                "found": False,
                "is_isolated": False,
                "source": "osrm",
                "reason": f"Server OSRM mengembalikan status HTTP {response.status_code}.",
            }
        data = response.json()
    except (requests.RequestException, ValueError) as exc:
        return {
            "found": False,
            "is_isolated": False,
            "source": "osrm",
            "reason": f"Gagal terhubung ke layanan routing OSRM ({exc}).",
        }

    if data.get("code") != "Ok" or not data.get("routes"):
        return {
            "found": False,
            "is_isolated": False,
            "source": "osrm",
            "reason": data.get("message") or "OSRM tidak menemukan jalur jalan yang menghubungkan kedua titik.",
        }

    best = data["routes"][0]
    distance_m = float(best.get("distance", 0.0))
    duration_s = float(best.get("duration", 0.0))
    raw_geojson_coords = (best.get("geometry") or {}).get("coordinates") or []

    # OSRM GeoJSON returns [lng, lat]; Leaflet expects [lat, lng]
    lat_lng_coords: List[List[float]] = [
        [round(float(pt[1]), 6), round(float(pt[0]), 6)]
        for pt in raw_geojson_coords
        if isinstance(pt, (list, tuple)) and len(pt) >= 2
    ]
    if not lat_lng_coords:
        lat_lng_coords = [
            [float(origin.latitude), float(origin.longitude)],
            [float(destination.latitude), float(destination.longitude)],
        ]

    waypoints = _extract_osrm_waypoints(best, origin.name, destination.name)
    sim_points = (
        interpolate_coordinates(lat_lng_coords, steps_per_segment=1)
        if len(lat_lng_coords) > 25
        else interpolate_coordinates(lat_lng_coords, steps_per_segment=4)
    )

    return {
        "found": True,
        "is_isolated": False,
        "is_simulation": False,
        "source": "osrm",
        "source_label": "Rute Aktual (OSRM)",
        "map_provider": "leaflet",
        "distance_km": round(distance_m / 1000.0, 2),
        "eta_minutes": round(max(1.0, duration_s / 60.0), 1),
        "path_codes": [origin.node_code, destination.node_code],
        "path_labels": waypoints,
        "coordinates": lat_lng_coords,
        "simulation_points": sim_points,
        "reason": "",
        "fallback_used": False,
        "fallback_reason": "",
    }


def compute_demo_route(
    origin,
    destination,
    graph: Optional[Graph] = None,
) -> Dict[str, Any]:
    """Compute shortest path on the local Surakarta simulation road network."""
    road_graph = graph or build_sample_road_graph()
    result = find_shortest_path(road_graph, origin.node_code, destination.node_code)

    if not result["found"]:
        return {
            "found": False,
            "is_simulation": True,
            "source": "demo_simulation",
            "source_label": "Rute Simulasi",
            "map_provider": "leaflet",
            "distance_km": None,
            "eta_minutes": None,
            "path_codes": [],
            "path_labels": [],
            "coordinates": [],
            "simulation_points": [],
            "reason": result["reason"],
            "fallback_used": False,
            "fallback_reason": "",
        }

    node_map = road_graph.node_map()
    path_labels: List[str] = []
    raw_coords: List[List[float]] = []

    for code in result["path"]:
        meta = node_map.get(code, {})
        path_labels.append(str(meta.get("name", code)))
        raw_coords.append([float(meta.get("lat", 0.0)), float(meta.get("lng", 0.0))])

    return {
        "found": True,
        "is_simulation": True,
        "source": "demo_simulation",
        "source_label": "Rute Simulasi",
        "map_provider": "leaflet",
        "distance_km": result["distance_km"],
        "eta_minutes": result["eta_minutes"],
        "path_codes": result["path"],
        "path_labels": path_labels,
        "coordinates": raw_coords,
        "simulation_points": interpolate_coordinates(raw_coords, steps_per_segment=5),
        "reason": "",
        "fallback_used": False,
        "fallback_reason": "",
    }


def compute_route(
    origin,
    destination,
    prefer_live: bool = True,
    graph: Optional[Graph] = None,
    **_kwargs,
) -> Dict[str, Any]:
    """
    Resolve route using OSRM (actual road routing) when `prefer_live` is True.
    If OSRM fails or is unreachable, falls back cleanly to local simulation routing
    and attaches an informative `fallback_reason` so the UI never disguises
    simulation results as actual routing.
    """
    if prefer_live:
        osrm_result = compute_osrm_route(origin, destination)
        if osrm_result.get("found"):
            return osrm_result
        if osrm_result.get("is_isolated"):
            return {
                "found": False,
                "is_simulation": True,
                "source": "demo_simulation",
                "source_label": "Rute Simulasi",
                "map_provider": "leaflet",
                "distance_km": None,
                "eta_minutes": None,
                "path_codes": [],
                "path_labels": [],
                "coordinates": [],
                "simulation_points": [],
                "reason": osrm_result["reason"],
                "fallback_used": False,
                "fallback_reason": "",
            }

        demo_result = compute_demo_route(origin, destination, graph=graph)
        demo_result["fallback_used"] = True
        demo_result["source_label"] = "Rute Simulasi (Fallback)"
        demo_result["fallback_reason"] = (
            f"Layanan routing OSRM tidak tersedia ({osrm_result.get('reason', 'gangguan koneksi')}). "
            "Menampilkan rute simulasi dari jaringan jalan lokal."
        )
        return demo_result

    return compute_demo_route(origin, destination, graph=graph)
