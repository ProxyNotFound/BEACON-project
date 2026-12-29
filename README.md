# 🚑 BEACON
### Bridging Emergency Ambulance Coordination & Optimized Navigation

**Every Second Matters. Every Route Counts.**

BEACON is a web-based ambulance coordination and route optimization prototype developed as an academic project for the Data Structures course. It helps operators manage emergency requests, prioritize cases, assign ambulance units, and compare alternative routes based on estimated travel time, simulated traffic congestion, and road obstacles.

HEAD
## ✨ Key Features
## Teknologi Utama
- **Backend:** Python, Django, Django Channels (in-memory channel layer untuk pengembangan), Daphne (ASGI)
- **Database:** PostgreSQL (dikonfigurasi melalui `.env`) dengan fallback otomatis ke SQLite untuk pengembangan lokal cepat
- **Frontend:** HTML, CSS, JavaScript (tanpa build bundler)
- **Peta & Routing:**
  - Peta dasar: **Leaflet + OpenFreeMap** (`L.maplibreGL`, gratis tanpa API key)
  - Routing jalan aktual: **OSRM** (*Open Source Routing Machine*) + fallback jaringan jalan simulasi Surakarta
 2d083c1 (chore: snapshot before auth, database.sql, and folder refactor)

<<<<<<< HEAD
- **Emergency Dashboard** — Monitor emergency requests, ambulance availability, active missions, and operational activities.
- **Emergency Request Management** — Create, search, manage, and update emergency reports.
- **Priority Management** — Prioritize emergency cases based on severity and report time.
- **Ambulance Management** — Manage ambulance units, equipment levels, and availability.
- **Ambulance Assignment** — Recommend suitable ambulance units based on estimated arrival time (ETA).
- **Multi-Route Optimization** — Generate and compare alternative routes to identify the fastest journey, not just the shortest distance.
- **Traffic & Obstacle Simulation** — Simulate congestion, road restrictions, and road closures that affect route selection.
- **Live Tracking Simulation** — Monitor ambulance movement using simulated GPS coordinates and WebSocket communication.
- **Mission History** — Search and review emergency mission records.
=======
## Struktur Folder Penting
- `beacon_project/` — konfigurasi proyek Django, URL, ASGI/Channels, dan WSGI
- `core/models.py` — model `Location`, `Ambulance`, `EmergencyRequest`, `Mission`, `ActivityLog`
- `core/services/min_heap.py` — custom `MinHeap` (`insert`, `peek`, `extract_min`, `_heapify_up`, `_heapify_down`), dipakai bersama oleh `priority_service.py` dan `core/services/routing/`
- `core/services/routing/` — modul algoritma rute (`graph.py`, `dijkstra.py`, `k_shortest_paths.py`)
- `core/services/` — layanan bisnis (`road_network.py`, `routing_service.py`, `priority_service.py`, `dispatch_service.py`, `history_service.py`, `tracking_service.py`)
- `core/consumers.py` & `core/routing.py` — WebSocket Django Channels untuk pembaruan posisi `GPS Simulation`
- `core/management/commands/seed_beacon.py` — perintah seed data demo berlabel `Simulasi`
- `static/brand/` — logo SVG buatan sendiri (navbar, sidebar, favicon)
- `templates/` — landing page publik dan halaman dashboard internal
>>>>>>> fa7891f (chore: checkpoint before frontend/backend restructuring and Blue Horizon UI)

## 🗺️ Route Optimization

BEACON's main feature focuses on finding the fastest route through multiple route alternatives.

HEAD
The system evaluates road distance, estimated travel time, simulated congestion, and road obstacles using a weighted road network.

2. **Siapkan file environment**
   ```powershell
   Copy-Item .env.example .env
   ```
   Sesuaikan `DJANGO_SECRET_KEY` dan konfigurasi database (`DB_ENGINE=sqlite` atau `postgresql`).
2d083c1 (chore: snapshot before auth, database.sql, and folder refactor)

**Algorithms & Data Structures:**
- **Weighted Graph & Adjacency List** — Represent road networks and travel costs.
- **Dijkstra's Algorithm** — Calculate shortest-distance and fastest-time paths.
- **Yen's K-Shortest Paths** — Generate multiple alternative routes.
- **Min Heap / Priority Queue** — Efficiently process nodes and route candidates.
- **Dictionary & List** — Manage locations, road segments, routes, and operational data.
- **Sorting & Linear Search** — Organize route candidates and search mission history.

## 🚦 Traffic Simulation

Four scenarios are available for testing route optimization:

1. **Normal** — Roads are relatively clear.
2. **Heavy Congestion** — Traffic congestion and road obstacles increase travel time.
3. **Road Closed** — Closed road segments are excluded from route calculations.
4. **Dynamic Update** — Changes in simulated road conditions trigger route recalculation.

## 🛠️ Technology Stack

| Component | Technology |
|---|---|
| Backend | Python, Django |
| Database | PostgreSQL |
| Frontend | HTML, CSS, Vanilla JavaScript |
| Map Visualization | Leaflet, OpenFreeMap |
| Road Routing | OSRM |
| Real-Time Communication | Django Channels, WebSocket |
| ASGI Server | Daphne |

## 📍 Simulation Dataset

The initial demonstration dataset is based on Surakarta, Indonesia.

- 27 locations
- 54 road segments
- 5 ambulance units
- 7 emergency requests
- 3 missions
- Simulated activity logs

## ⚙️ Installation & Setup

**1. Clone the repository**
```powershell
git clone <repository-url>
cd beacon
```

**2. Create and activate virtual environment**
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

**3. Install dependencies**
```powershell
pip install -r requirements.txt
```

**4. Configure environment**

Copy the example environment file:
```powershell
Copy-Item .env.example .env
```

Configure your PostgreSQL connection in `.env`:

```env
DB_ENGINE=postgresql
POSTGRES_DB=beacon_db
POSTGRES_USER=user
POSTGRES_PASSWORD=your_password
POSTGRES_HOST=127.0.0.1
POSTGRES_PORT=5432
```

Make sure PostgreSQL is running and the database has been created.

**5. Apply migrations and load simulation data**
```powershell
python manage.py migrate
python manage.py seed_beacon
```

**6. Create an operator account**
```powershell
python manage.py createsuperuser
```

**7. Run the application**
```powershell
python manage.py runserver
```

Open the application at:

- Landing Page: `http://127.0.0.1:8000/`
- Operator Login: `http://127.0.0.1:8000/accounts/login/`
- Dashboard: `http://127.0.0.1:8000/dashboard/`
- Route Optimization: `http://127.0.0.1:8000/routes/`

## 🧪 Testing

Run the automated test suite:

```powershell
python manage.py test
```

The project includes tests for data structures, route optimization algorithms, traffic simulation scenarios, ambulance assignment, WebSocket communication, and end-to-end workflows.

**Latest recorded test result: 31/31 tests passed.**

## ⚠️ Academic Project & Limitations

BEACON is an academic prototype, not a production-ready emergency response system.

- Initial locations, road networks, traffic conditions, ambulances, requests, and missions use simulated data based on Surakarta.
- Ambulance tracking uses GPS Simulation, not actual vehicle GPS hardware.
- Traffic congestion and road obstacles are simulated, not sourced from live traffic services.
- OSRM provides road routing and route geometry, not real-time traffic information.
- OpenFreeMap is used for map visualization.

## 📌 Project Status

**Academic Prototype — Data Structures & Algorithms Implementation**

Developed to demonstrate the practical application of data structures and algorithms in emergency ambulance coordination and route optimization.
