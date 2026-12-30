"""
BEACON Multi-Route Optimization & Traffic Simulation Service.

Combines:
- Weighted Graph (time + simulated traffic + simulated obstacle penalties)
- Dijkstra + MinHeap (shortest distance & minimum-cost path)
- Yen's K-Shortest Paths (multiple genuinely distinct alternative routes)
- Built-in dictionary lookup for RoadSegment metadata
- Optional OSRM street geometry enrichment (never claiming OSRM provides live traffic)
"""
from typing import Any, Dict, List, Optional, Tuple

import requests

from apps.core.models import Location, RoadSegment
from apps.core.services.road_network import SAMPLE_EDGES, SAMPLE_NODES
from apps.core.services.routing.dijkstra import find_shortest_path_weighted
from apps.core.services.routing.graph import Graph
from apps.core.services.routing.k_shortest_paths import find_k_shortest_paths

OSRM_ROUTE_ENDPOINT = "https://router.project-osrm.org/route/v1/driving"
ISOLATED_TEST_CODES = {"ZONA-ISOLASI"}

TRAFFIC_SEVERITY_ORDER = {
    RoadSegment.TrafficCondition.LANCAR: 1,
    RoadSegment.TrafficCondition.RAMAI: 2,
    RoadSegment.TrafficCondition.MACET: 3,
    RoadSegment.TrafficCondition.MACET_BERAT: 4,
}

SCENARIO_DEFINITIONS = {
    "normal": {
        "title": "Skenario 1: Kondisi Normal (Terpendek = Tercepat)",
        "description": "Seluruh ruas jalan utama Lancar dan normal sehingga rute terpendek juga menjadi rute tercepat.",
    },
    "heavy_congestion": {
        "title": "Skenario 2: Kemacetan Berat di Rute Terpendek",
        "description": "Koridor terpendek (Simpang Joglo – RS Dr. Oen – RSUD Dr. Moewardi) mengalami Macet Berat & Penyempitan Jalan sehingga rute alternatif lebih cepat.",
    },
    "road_closed": {
        "title": "Skenario 3: Jalan Ditutup",
        "description": "Ruas Simpang Joglo – RS Dr. Oen berstatus Jalan Ditutup sehingga dikeluarkan dari jalur dan sistem mencari jalur alternatif lain.",
    },
    "dynamic_update": {
        "title": "Skenario 4: Perubahan Lalu Lintas Dinamis",
        "description": "Koridor utara (Nusukan – Tirtonadi) berubah menjadi Macet sehingga rekomendasi berpindah ke koridor alternatif yang lebih lancar.",
    },
}


def apply_traffic_scenario(scenario_key: str) -> Dict[str, Any]:
    """
    Update simulated RoadSegment traffic/obstacle states in PostgreSQL
    to demonstrate the 4 required academic scenarios.
    """
    if scenario_key not in SCENARIO_DEFINITIONS:
        scenario_key = "normal"

    # First reset all active segments to Lancar / Jalan Normal
    RoadSegment.objects.filter(is_simulation=True).update(
        traffic_condition=RoadSegment.TrafficCondition.LANCAR,
        obstacle_type=RoadSegment.ObstacleType.NORMAL,
        road_condition_factor=1.0,
    )

    if scenario_key == "heavy_congestion":
        RoadSegment.objects.filter(
            segment_code__in=[
                "SIMP-JOGLO__RS-DROEN",
                "RS-DROEN__RS-MOEWARDI",
                "RS-DROEN__SIMP-PANGGUNG",
            ]
        ).update(
            traffic_condition=RoadSegment.TrafficCondition.MACET_BERAT,
            obstacle_type=RoadSegment.ObstacleType.PENYEMPITAN,
            road_condition_factor=1.15,
        )
        RoadSegment.objects.filter(
            segment_code__in=["POS-BANJARSARI__SIMP-JOGLO"]
        ).update(
            traffic_condition=RoadSegment.TrafficCondition.MACET,
            obstacle_type=RoadSegment.ObstacleType.KEPADATAN,
        )
    elif scenario_key == "road_closed":
        RoadSegment.objects.filter(
            segment_code__in=["SIMP-JOGLO__RS-DROEN"]
        ).update(
            traffic_condition=RoadSegment.TrafficCondition.MACET_BERAT,
            obstacle_type=RoadSegment.ObstacleType.DITUTUP,
        )
        RoadSegment.objects.filter(
            segment_code__in=["POS-BANJARSARI__SIMP-JOGLO"]
        ).update(
            traffic_condition=RoadSegment.TrafficCondition.RAMAI,
            obstacle_type=RoadSegment.ObstacleType.KEPADATAN,
        )
    elif scenario_key == "dynamic_update":
        RoadSegment.objects.filter(
            segment_code__in=[
                "POS-BANJARSARI__LOC-PASARNUSUKAN",
                "LOC-PASARNUSUKAN__SIMP-TIRTONADI",
                "SIMP-TIRTONADI__RS-DROEN",
                "SIMP-JOGLO__RS-DROEN",
            ]
        ).update(
            traffic_condition=RoadSegment.TrafficCondition.MACET_BERAT,
            obstacle_type=RoadSegment.ObstacleType.SEMENTARA,
        )
        RoadSegment.objects.filter(
            segment_code__in=["POS-BANJARSARI__SIMP-MANAHAN"]
        ).update(
            traffic_condition=RoadSegment.TrafficCondition.RAMAI,
            obstacle_type=RoadSegment.ObstacleType.NORMAL,
        )

    return {"key": scenario_key, **SCENARIO_DEFINITIONS[scenario_key]}


def _build_network_graphs() -> Tuple[
    Graph,
    Graph,
    Dict[Tuple[str, str], RoadSegment],
    Dict[str, Dict[str, Any]],
]:
    """
    Build two weighted Graphs from PostgreSQL RoadSegment records:
    - distance_graph: edge weight = distance_km (for Shortest Distance)
    - time_graph: edge weight = travel_cost_minutes (for Fastest Route + Yen's K-Shortest)
    Excludes any segment marked `Jalan Ditutup` or inactive.
    """
    distance_graph = Graph()
    time_graph = Graph()
    segment_map: Dict[Tuple[str, str], RoadSegment] = {}
    node_meta: Dict[str, Dict[str, Any]] = {}

    locations = list(Location.objects.filter(is_active=True))
    if locations:
        for loc in locations:
            distance_graph.add_node(loc.node_code, name=loc.name, lat=loc.latitude, lng=loc.longitude)
            time_graph.add_node(loc.node_code, name=loc.name, lat=loc.latitude, lng=loc.longitude)
            node_meta[loc.node_code] = {
                "code": loc.node_code,
                "name": loc.name,
                "lat": loc.latitude,
                "lng": loc.longitude,
            }
    else:
        for code, name, _t, _a, lat, lng in SAMPLE_NODES:
            distance_graph.add_node(code, name=name, lat=lat, lng=lng)
            time_graph.add_node(code, name=name, lat=lat, lng=lng)
            node_meta[code] = {"code": code, "name": name, "lat": lat, "lng": lng}

    segments = list(
        RoadSegment.objects.filter(is_active=True).select_related("from_location", "to_location")
    )

    if segments:
        for seg in segments:
            if not seg.is_passable:
                continue
            u = seg.from_location.node_code
            v = seg.to_location.node_code
            segment_map[(u, v)] = seg
            segment_map[(v, u)] = seg

            distance_graph.add_edge(u, v, seg.distance_km, bidirectional=True)
            time_graph.add_edge(u, v, seg.compute_travel_cost_minutes(), bidirectional=True)
    else:
        for u, v, dist_km in SAMPLE_EDGES:
            base_time = (dist_km / 40.0) * 60.0
            distance_graph.add_edge(u, v, dist_km, bidirectional=True)
            time_graph.add_edge(u, v, round(base_time, 3), bidirectional=True)

    return distance_graph, time_graph, segment_map, node_meta


def _fetch_osrm_geometry(
    node_coords: List[List[float]],
    timeout_seconds: float = 2.8,
) -> Tuple[List[List[float]], str, str]:
    """
    Fetch real road polyline geometry from OSRM along the given waypoint sequence.
    OSRM is ONLY used for road geometry here; traffic/obstacles come from BEACON's
    Surakarta simulation segments.
    """
    if len(node_coords) < 2:
        return node_coords, "local_network", ""

    coords_param = ";".join(f"{pt[1]},{pt[0]}" for pt in node_coords)
    url = f"{OSRM_ROUTE_ENDPOINT}/{coords_param}"
    try:
        resp = requests.get(
            url,
            params={"overview": "full", "geometries": "geojson"},
            headers={"User-Agent": "BEACON-Emergency-Prototype/1.0", "Accept": "application/json"},
            timeout=timeout_seconds,
        )
        if resp.status_code != 200:
            return node_coords, "local_network", f"OSRM HTTP {resp.status_code}"
        data = resp.json()
        if data.get("code") != "Ok" or not data.get("routes"):
            return node_coords, "local_network", "OSRM tidak mengembalikan geometri"
        raw = (data["routes"][0].get("geometry") or {}).get("coordinates") or []
        converted = [
            [round(float(p[1]), 6), round(float(p[0]), 6)]
            for p in raw
            if isinstance(p, (list, tuple)) and len(p) >= 2
        ]
        if converted:
            return converted, "osrm", ""
    except (requests.RequestException, ValueError) as exc:
        return node_coords, "local_network", str(exc)

    return node_coords, "local_network", "Geometri OSRM kosong"


def _evaluate_path_metrics(
    path: List[str],
    segment_map: Dict[Tuple[str, str], RoadSegment],
    node_meta: Dict[str, Dict[str, Any]],
) -> Dict[str, Any]:
    """Aggregate distance, travel time, traffic condition, and obstacles along a path."""
    total_distance = 0.0
    total_minutes = 0.0
    base_minutes = 0.0
    max_traffic = RoadSegment.TrafficCondition.LANCAR
    max_traffic_rank = 1
    obstacles_found: List[str] = []
    segment_details: List[Dict[str, Any]] = []

    for idx in range(len(path) - 1):
        u, v = path[idx], path[idx + 1]
        seg = segment_map.get((u, v))
        if seg:
            seg_cost = seg.compute_travel_cost_minutes()
            total_distance += seg.distance_km
            total_minutes += seg_cost
            base_minutes += seg.base_time_minutes
            rank = TRAFFIC_SEVERITY_ORDER.get(seg.traffic_condition, 1)
            if rank > max_traffic_rank:
                max_traffic_rank = rank
                max_traffic = seg.traffic_condition
            if seg.obstacle_type != RoadSegment.ObstacleType.NORMAL:
                obstacles_found.append(seg.obstacle_type)
            segment_details.append(
                {
                    "road": seg.road_name or seg.segment_code,
                    "distance_km": round(seg.distance_km, 2),
                    "time_min": round(seg_cost, 1),
                    "traffic": seg.traffic_condition,
                    "obstacle": seg.obstacle_type,
                }
            )
        else:
            # Fallback if RoadSegment table was empty
            total_distance += 1.5
            total_minutes += 2.25
            base_minutes += 2.25

    path_labels = [str(node_meta.get(code, {}).get("name", code)) for code in path]
    node_coords = [
        [float(node_meta[code]["lat"]), float(node_meta[code]["lng"])]
        for code in path
        if code in node_meta
    ]

    obstacle_count = len(obstacles_found)
    if obstacle_count == 0:
        obstacle_summary = "Jalan Normal (0 hambatan)"
    else:
        unique_obs = list(dict.fromkeys(obstacles_found))
        obstacle_summary = f"{obstacle_count} hambatan ({', '.join(unique_obs)})"

    return {
        "path_codes": path,
        "path_labels": path_labels,
        "node_coords": node_coords,
        "distance_km": round(total_distance, 2),
        "eta_minutes": round(max(1.0, total_minutes), 1),
        "base_minutes": round(max(1.0, base_minutes), 1),
        "penalty_minutes": round(max(0.0, total_minutes - base_minutes), 1),
        "traffic_condition": max_traffic,
        "traffic_rank": max_traffic_rank,
        "obstacle_count": obstacle_count,
        "obstacle_summary": obstacle_summary,
        "segments": segment_details,
    }


def compute_alternative_routes(
    origin: Location,
    destination: Location,
    k: int = 3,
    enrich_osrm: bool = True,
) -> Dict[str, Any]:
    """
    Compute up to `k` genuinely distinct alternative routes from `origin` to `destination`
    using Weighted Graph + Dijkstra + Yen's K-Shortest Paths + Shortest Distance comparison.
    """
    if origin.node_code in ISOLATED_TEST_CODES or destination.node_code in ISOLATED_TEST_CODES:
        return {
            "found": False,
            "alternatives": [],
            "recommended": None,
            "recommendation_reason": "",
            "comparison": None,
            "osrm_warning": "",
            "reason": "Titik awal atau tujuan merupakan zona terputus yang tidak memiliki akses jalan.",
        }

    if origin.node_code == destination.node_code:
        single = {
            "id": "route-1",
            "name": "Rute A — Lokasi Sama",
            "distance_km": 0.0,
            "eta_minutes": 1.0,
            "base_minutes": 1.0,
            "penalty_minutes": 0.0,
            "traffic_condition": "Lancar",
            "obstacle_count": 0,
            "obstacle_summary": "Jalan Normal (0 hambatan)",
            "optimization_score": 100.0,
            "is_recommended": True,
            "is_fastest": True,
            "is_shortest": True,
            "path_codes": [origin.node_code],
            "path_labels": [origin.name],
            "coordinates": [[origin.latitude, origin.longitude]],
            "geometry_source": "local_network",
            "color": "#16A34A",
            "segments": [],
        }
        return {
            "found": True,
            "alternatives": [single],
            "recommended": single,
            "recommendation_reason": f"{single['name']} direkomendasikan karena titik awal dan tujuan berada pada lokasi yang sama.",
            "comparison": {"are_same": True, "time_saved_minutes": 0.0, "distance_diff_km": 0.0},
            "osrm_warning": "",
            "reason": "",
        }

    distance_graph, time_graph, segment_map, node_meta = _build_network_graphs()

    # A. Shortest Distance path (distance-weighted Dijkstra)
    shortest_dist_res = find_shortest_path_weighted(
        distance_graph, origin.node_code, destination.node_code
    )
    # B. Fastest & K-Shortest Paths (time + traffic + obstacle weighted Yen's algorithm)
    k_paths = find_k_shortest_paths(
        time_graph, origin.node_code, destination.node_code, k=max(k, 4)
    )

    if not k_paths and not shortest_dist_res["found"]:
        return {
            "found": False,
            "alternatives": [],
            "recommended": None,
            "recommendation_reason": "",
            "comparison": None,
            "osrm_warning": "",
            "reason": "Tidak ditemukan jalur yang dapat dilalui antara lokasi awal dan tujuan (kemungkinan ruas jalan tertutup).",
        }

    # Collect unique paths (preserving fastest paths + ensuring shortest distance path is included)
    unique_paths: List[List[str]] = []
    seen_tuples = set()
    for item in k_paths:
        t = tuple(item["path"])
        if t not in seen_tuples:
            seen_tuples.add(t)
            unique_paths.append(item["path"])

    shortest_dist_tuple = tuple(shortest_dist_res["path"]) if shortest_dist_res["found"] else None
    if shortest_dist_tuple and shortest_dist_tuple not in seen_tuples:
        unique_paths.append(shortest_dist_res["path"])

    evaluated = [
        _evaluate_path_metrics(path, segment_map, node_meta) for path in unique_paths
    ]

    # Sort primarily by lowest ETA (fastest), then fewer obstacles, then shorter distance
    evaluated.sort(
        key=lambda r: (r["eta_minutes"], r["obstacle_count"], r["distance_km"])
    )

    # Keep top `k` (but ensure shortest-distance path stays in the comparison if within k+1)
    if len(evaluated) > k:
        top_k = evaluated[:k]
        if shortest_dist_tuple and all(
            tuple(item["path_codes"]) != shortest_dist_tuple for item in top_k
        ):
            shortest_item = next(
                (item for item in evaluated if tuple(item["path_codes"]) == shortest_dist_tuple),
                None,
            )
            if shortest_item:
                top_k[-1] = shortest_item
        evaluated = top_k

    best_eta = evaluated[0]["eta_minutes"]
    min_dist = min(item["distance_km"] for item in evaluated)

    osrm_warnings: List[str] = []
    route_letters = ["Rute A", "Rute B", "Rute C", "Rute D"]
    palette = ["#16A34A", "#2563EB", "#F97316", "#0F766E"]

    alternatives: List[Dict[str, Any]] = []
    for idx, item in enumerate(evaluated):
        is_fastest = idx == 0
        is_shortest = (
            tuple(item["path_codes"]) == shortest_dist_tuple
            if shortest_dist_tuple
            else item["distance_km"] == min_dist
        )

        letter = route_letters[idx] if idx < len(route_letters) else f"Rute {idx + 1}"
        if is_fastest and is_shortest:
            subtitle = "Waktu Tercepat & Jarak Terpendek"
        elif is_fastest:
            subtitle = "Waktu Tercepat"
        elif is_shortest:
            subtitle = "Jarak Terpendek"
        elif item["traffic_rank"] <= evaluated[0]["traffic_rank"]:
            subtitle = "Alternatif Minim Kemacetan"
        else:
            subtitle = "Jalur Alternatif"

        # Optimization score (0-100): time ratio (70%) + traffic smoothness (20%) + low obstacles (10%)
        time_ratio = best_eta / max(item["eta_minutes"], 0.1)
        traffic_score = max(0.0, 1.0 - (item["traffic_rank"] - 1) * 0.25)
        obstacle_score = max(0.0, 1.0 - item["obstacle_count"] * 0.25)
        opt_score = round((time_ratio * 70.0) + (traffic_score * 20.0) + (obstacle_score * 10.0), 1)

        if enrich_osrm:
            coords, geom_src, warn = _fetch_osrm_geometry(item["node_coords"])
            if warn:
                osrm_warnings.append(warn)
        else:
            coords, geom_src = item["node_coords"], "local_network"

        alternatives.append(
            {
                "id": f"route-{idx + 1}",
                "name": f"{letter} — {subtitle}",
                "short_name": letter,
                "subtitle": subtitle,
                "distance_km": item["distance_km"],
                "eta_minutes": item["eta_minutes"],
                "base_minutes": item["base_minutes"],
                "penalty_minutes": item["penalty_minutes"],
                "traffic_condition": item["traffic_condition"],
                "traffic_rank": item["traffic_rank"],
                "obstacle_count": item["obstacle_count"],
                "obstacle_summary": item["obstacle_summary"],
                "optimization_score": opt_score,
                "is_recommended": is_fastest,
                "is_fastest": is_fastest,
                "is_shortest": is_shortest,
                "path_codes": item["path_codes"],
                "path_labels": item["path_labels"],
                "coordinates": coords,
                "geometry_source": geom_src,
                "color": palette[idx] if idx < len(palette) else "#64748B",
                "segments": item["segments"],
            }
        )

    recommended = alternatives[0]
    shortest_alt = next((a for a in alternatives if a["is_shortest"]), recommended)
    are_same = recommended["id"] == shortest_alt["id"]
    time_saved = round(max(0.0, shortest_alt["eta_minutes"] - recommended["eta_minutes"]), 1)
    dist_diff = round(recommended["distance_km"] - shortest_alt["distance_km"], 2)

    if len(alternatives) == 1:
        rec_reason = (
            f"{recommended['name']} direkomendasikan sebagai satu-satunya jalur yang dapat dilalui "
            f"dengan estimasi waktu {recommended['eta_minutes']} menit ({recommended['distance_km']} km, kondisi {recommended['traffic_condition']})."
        )
    elif are_same:
        rec_reason = (
            f"{recommended['name']} direkomendasikan karena sekaligus menjadi rute tercepat ({recommended['eta_minutes']} menit) "
            f"dan terpendek ({recommended['distance_km']} km) dengan kondisi lalu lintas {recommended['traffic_condition']}."
        )
    else:
        rec_reason = (
            f"{recommended['name']} direkomendasikan karena memiliki estimasi waktu tempuh paling cepat "
            f"({recommended['eta_minutes']} menit, kondisi {recommended['traffic_condition']}, {recommended['obstacle_count']} hambatan) "
            f"— lebih cepat {time_saved} menit dibandingkan rute jarak terpendek ({shortest_alt['name']}, {shortest_alt['eta_minutes']} menit)."
        )

    osrm_warning = ""
    if osrm_warnings:
        osrm_warning = (
            f"Geometri OSRM sebagian tidak tersedia ({osrm_warnings[0]}). "
            "Jalur ditampilkan menggunakan koordinat jaringan jalan lokal."
        )

    return {
        "found": True,
        "alternatives": alternatives,
        "recommended": recommended,
        "recommendation_reason": rec_reason,
        "comparison": {
            "are_same": are_same,
            "fastest_name": recommended["name"],
            "fastest_eta": recommended["eta_minutes"],
            "fastest_distance": recommended["distance_km"],
            "shortest_name": shortest_alt["name"],
            "shortest_eta": shortest_alt["eta_minutes"],
            "shortest_distance": shortest_alt["distance_km"],
            "time_saved_minutes": time_saved,
            "distance_diff_km": dist_diff,
        },
        "osrm_warning": osrm_warning,
        "reason": "",
    }
