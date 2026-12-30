from apps.core.services.routing.graph import Graph

# Verified Surakarta (Solo), Jawa Tengah simulation dataset (27 locations):
# - 4 ambulance base stations (base)
# - 4 hospitals (hospital)
# - 11 intersections / landmarks (landmark)
# - 7 incident locations (incident)
# - 1 deliberately isolated test node (ZONA-ISOLASI) with zero edges
SAMPLE_NODES = [
    # (node_code, name, location_type, address, lat, lng)
    # --- 4 Pos Ambulans ---
    (
        "POS-BANJARSARI",
        "Pos Ambulans Banjarsari",
        "base",
        "Jl. Adi Sumarmo, Banyuanyar, Kec. Banjarsari, Kota Surakarta, Jawa Tengah 57137",
        -7.542300,
        110.810200,
    ),
    (
        "POS-LAWEYAN",
        "Pos Ambulans Laweyan",
        "base",
        "Jl. Dr. Radjiman No.352, Penumping, Kec. Laweyan, Kota Surakarta, Jawa Tengah 57141",
        -7.571300,
        110.808900,
    ),
    (
        "POS-JEBRES",
        "Pos Ambulans Jebres",
        "base",
        "Jl. Ki Hajar Dewantara No.27, Jebres, Kec. Jebres, Kota Surakarta, Jawa Tengah 57126",
        -7.555000,
        110.852000,
    ),
    (
        "POS-PASARKLIWON",
        "Pos Ambulans Pasar Kliwon",
        "base",
        "Jl. Kapten Mulyadi No.278, Joyosuran, Kec. Pasar Kliwon, Kota Surakarta, Jawa Tengah 57133",
        -7.584900,
        110.836300,
    ),
    # --- 4 Rumah Sakit ---
    (
        "RS-MOEWARDI",
        "RSUD Dr. Moewardi Surakarta",
        "hospital",
        "Jl. Kolonel Sutarto No.132, Jebres, Kec. Jebres, Kota Surakarta, Jawa Tengah 57126",
        -7.558100,
        110.842200,
    ),
    (
        "RS-DROEN",
        "RS Dr. Oen Kandang Sapi Solo",
        "hospital",
        "Jl. Brigjen Katamso No.55, Tegalharjo, Kec. Jebres, Kota Surakarta, Jawa Tengah 57128",
        -7.555648,
        110.838184,
    ),
    (
        "RS-PANTIWALUYO",
        "RS Panti Waluyo Surakarta",
        "hospital",
        "Jl. Jend. A. Yani No.1-2, Kerten, Kec. Laweyan, Kota Surakarta, Jawa Tengah 57143",
        -7.560370,
        110.790100,
    ),
    (
        "RS-FATMAWATI",
        "RSUD Ibu Fatmawati Soekarno",
        "hospital",
        "Jl. Lettu Sumarto No.1, Kadipiro, Kec. Banjarsari, Kota Surakarta, Jawa Tengah 57136",
        -7.526173,
        110.812827,
    ),
    # --- 11 Persimpangan / Landmark ---
    (
        "SIMP-GLADAG",
        "Bundaran Gladag",
        "landmark",
        "Jl. Slamet Riyadi, Gladag, Kec. Pasar Kliwon, Kota Surakarta",
        -7.572400,
        110.829200,
    ),
    (
        "SIMP-BALAIKOTA",
        "Balai Kota Surakarta",
        "landmark",
        "Jl. Jenderal Sudirman No.2, Kedung Lumbu, Kec. Pasar Kliwon, Kota Surakarta",
        -7.569167,
        110.828889,
    ),
    (
        "SIMP-BALAPAN",
        "Stasiun Solo Balapan",
        "landmark",
        "Jl. Wolter Monginsidi No.112, Kestalan, Kec. Banjarsari, Kota Surakarta",
        -7.556700,
        110.821400,
    ),
    (
        "SIMP-TIRTONADI",
        "Terminal Tirtonadi",
        "landmark",
        "Jl. Jend. A. Yani No.262, Gilingan, Kec. Banjarsari, Kota Surakarta",
        -7.552970,
        110.820530,
    ),
    (
        "SIMP-MANAHAN",
        "Stadion Manahan",
        "landmark",
        "Jl. Adi Sucipto No.1, Manahan, Kec. Banjarsari, Kota Surakarta",
        -7.555600,
        110.806400,
    ),
    (
        "SIMP-PURWOSARI",
        "Stasiun Purwosari",
        "landmark",
        "Jl. Slamet Riyadi, Purwosari, Kec. Laweyan, Kota Surakarta",
        -7.557800,
        110.800600,
    ),
    (
        "SIMP-GENDENGAN",
        "Simpang Gendengan",
        "landmark",
        "Jl. Slamet Riyadi, Penumping, Kec. Laweyan, Kota Surakarta",
        -7.564900,
        110.803800,
    ),
    (
        "SIMP-NGARSOPURO",
        "Simpang Ngarsopuro",
        "landmark",
        "Jl. Diponegoro, Keprabon, Kec. Banjarsari, Kota Surakarta",
        -7.566800,
        110.820900,
    ),
    (
        "SIMP-PANGGUNG",
        "Bundaran Panggung Jebres",
        "landmark",
        "Jl. Kolonel Sutarto - Jl. Urip Sumoharjo, Jebres, Kota Surakarta",
        -7.559800,
        110.837400,
    ),
    (
        "SIMP-JOGLO",
        "Simpang Joglo",
        "landmark",
        "Jl. Ki Mangun Sarkoro - Jl. Sumpah Pemuda, Banjarsari, Kota Surakarta",
        -7.540600,
        110.820800,
    ),
    (
        "SIMP-BARON",
        "Simpang Baron",
        "landmark",
        "Jl. Dr. Radjiman, Panularan, Kec. Laweyan, Kota Surakarta",
        -7.573900,
        110.813100,
    ),
    # --- 7 Titik Kejadian ---
    (
        "LOC-PASARGEDE",
        "Kawasan Pasar Gede Hardjonagoro",
        "incident",
        "Jl. Jend. Urip Sumoharjo, Sudiroprajan, Kec. Jebres, Kota Surakarta",
        -7.569400,
        110.831400,
    ),
    (
        "LOC-KERATON",
        "Kawasan Keraton Kasunanan Surakarta",
        "incident",
        "Baluwarti, Kec. Pasar Kliwon, Kota Surakarta",
        -7.575488,
        110.825211,
    ),
    (
        "LOC-UNS",
        "Kawasan UNS Kentingan",
        "incident",
        "Jl. Ir. Sutami No.36, Kentingan, Kec. Jebres, Kota Surakarta",
        -7.559925,
        110.856648,
    ),
    (
        "LOC-SRIWEDARI",
        "Kawasan Taman Sriwedari",
        "incident",
        "Jl. Slamet Riyadi No.275, Sriwedari, Kec. Laweyan, Kota Surakarta",
        -7.569900,
        110.811900,
    ),
    (
        "LOC-PARAGON",
        "Kawasan Solo Paragon Mall",
        "incident",
        "Jl. Yosodipuro No.133, Mangkubumen, Kec. Banjarsari, Kota Surakarta",
        -7.562400,
        110.809900,
    ),
    (
        "LOC-PASARKLEWER",
        "Kawasan Pasar Klewer",
        "incident",
        "Jl. Dr. Radjiman, Gajahan, Kec. Pasar Kliwon, Kota Surakarta",
        -7.575500,
        110.826800,
    ),
    (
        "LOC-PASARNUSUKAN",
        "Kawasan Pasar Nusukan",
        "incident",
        "Jl. Kapten Piere Tendean, Nusukan, Kec. Banjarsari, Kota Surakarta",
        -7.547074,
        110.821048,
    ),
    # --- 1 Titik Pengujian Jaringan Terisolasi (sengaja tanpa edge) ---
    (
        "ZONA-ISOLASI",
        "Zona Terputus (Uji Tanpa Rute)",
        "incident",
        "Titik pengujian jaringan terisolasi (Simulasi)",
        -7.598000,
        110.875000,
    ),
]

# Undirected weighted road segments (source_code, target_code, approximate distance_km)
SAMPLE_EDGES = [
    # Koridor Utara - Banjarsari
    ("RS-FATMAWATI", "SIMP-JOGLO", 2.0),
    ("RS-FATMAWATI", "POS-BANJARSARI", 2.2),
    ("POS-BANJARSARI", "SIMP-JOGLO", 1.4),
    ("POS-BANJARSARI", "SIMP-MANAHAN", 1.8),
    ("POS-BANJARSARI", "LOC-PASARNUSUKAN", 1.5),
    ("SIMP-JOGLO", "LOC-PASARNUSUKAN", 0.9),
    ("SIMP-JOGLO", "RS-DROEN", 2.8),
    ("LOC-PASARNUSUKAN", "SIMP-TIRTONADI", 0.8),
    ("SIMP-TIRTONADI", "SIMP-BALAPAN", 0.6),
    ("SIMP-TIRTONADI", "RS-DROEN", 2.3),
    ("SIMP-TIRTONADI", "SIMP-MANAHAN", 1.8),
    # Koridor Barat - Laweyan & Manahan
    ("RS-PANTIWALUYO", "SIMP-PURWOSARI", 1.4),
    ("RS-PANTIWALUYO", "SIMP-MANAHAN", 2.1),
    ("RS-PANTIWALUYO", "SIMP-GENDENGAN", 1.8),
    ("SIMP-MANAHAN", "SIMP-PURWOSARI", 0.9),
    ("SIMP-MANAHAN", "LOC-PARAGON", 1.1),
    ("SIMP-MANAHAN", "SIMP-BALAPAN", 1.9),
    ("SIMP-PURWOSARI", "SIMP-GENDENGAN", 1.0),
    ("SIMP-GENDENGAN", "LOC-PARAGON", 0.9),
    ("SIMP-GENDENGAN", "LOC-SRIWEDARI", 1.2),
    ("SIMP-GENDENGAN", "POS-LAWEYAN", 1.1),
    ("LOC-PARAGON", "SIMP-BALAPAN", 1.6),
    ("LOC-PARAGON", "SIMP-NGARSOPURO", 1.5),
    ("LOC-PARAGON", "LOC-SRIWEDARI", 1.0),
    ("POS-LAWEYAN", "LOC-SRIWEDARI", 0.5),
    ("POS-LAWEYAN", "SIMP-BARON", 0.7),
    ("LOC-SRIWEDARI", "SIMP-NGARSOPURO", 1.3),
    ("LOC-SRIWEDARI", "SIMP-BARON", 0.6),
    # Koridor Tengah - Ngarsopuro, Balai Kota, Gladag
    ("SIMP-BALAPAN", "SIMP-NGARSOPURO", 1.3),
    ("SIMP-BALAPAN", "SIMP-PANGGUNG", 2.1),
    ("SIMP-BALAPAN", "RS-DROEN", 2.2),
    ("SIMP-NGARSOPURO", "SIMP-BALAIKOTA", 1.1),
    ("SIMP-NGARSOPURO", "SIMP-GLADAG", 1.3),
    ("SIMP-NGARSOPURO", "LOC-PASARKLEWER", 1.4),
    ("SIMP-BALAIKOTA", "LOC-PASARGEDE", 0.4),
    ("SIMP-BALAIKOTA", "SIMP-GLADAG", 0.5),
    ("SIMP-BALAIKOTA", "SIMP-PANGGUNG", 1.7),
    ("LOC-PASARGEDE", "SIMP-PANGGUNG", 1.5),
    ("LOC-PASARGEDE", "SIMP-GLADAG", 0.6),
    # Koridor Selatan - Pasar Kliwon & Keraton
    ("SIMP-BARON", "LOC-PASARKLEWER", 1.7),
    ("SIMP-BARON", "LOC-KERATON", 1.6),
    ("SIMP-GLADAG", "LOC-PASARKLEWER", 0.6),
    ("SIMP-GLADAG", "LOC-KERATON", 0.7),
    ("SIMP-GLADAG", "POS-PASARKLIWON", 1.8),
    ("LOC-PASARKLEWER", "LOC-KERATON", 0.3),
    ("LOC-KERATON", "POS-PASARKLIWON", 1.8),
    ("LOC-PASARGEDE", "POS-PASARKLIWON", 2.1),
    # Koridor Timur - Jebres & UNS
    ("RS-DROEN", "SIMP-PANGGUNG", 0.6),
    ("RS-DROEN", "RS-MOEWARDI", 0.7),
    ("SIMP-PANGGUNG", "RS-MOEWARDI", 0.8),
    ("RS-MOEWARDI", "POS-JEBRES", 1.3),
    ("RS-MOEWARDI", "LOC-UNS", 1.9),
    ("POS-JEBRES", "LOC-UNS", 0.9),
    ("POS-JEBRES", "RS-DROEN", 1.9),
]


def build_sample_road_graph() -> Graph:
    """Construct the adjacency-list Graph used in BEACON demo routing mode."""
    graph = Graph()
    for node_code, name, _loc_type, _addr, lat, lng in SAMPLE_NODES:
        graph.add_node(node_code, name=name, lat=lat, lng=lng)
    for src, dst, weight in SAMPLE_EDGES:
        graph.add_edge(src, dst, weight, bidirectional=True)
    return graph


def interpolate_coordinates(
    path_coords: list[list[float]],
    steps_per_segment: int = 4,
) -> list[list[float]]:
    """Expand sparse node waypoints into smoother points for GPS Simulation playback."""
    if len(path_coords) <= 1:
        return path_coords

    expanded: list[list[float]] = []
    for idx in range(len(path_coords) - 1):
        lat1, lng1 = path_coords[idx]
        lat2, lng2 = path_coords[idx + 1]
        for step in range(steps_per_segment):
            t = step / steps_per_segment
            expanded.append([round(lat1 + (lat2 - lat1) * t, 6), round(lng1 + (lng2 - lng1) * t, 6)])
    expanded.append([round(path_coords[-1][0], 6), round(path_coords[-1][1], 6)])
    return expanded
