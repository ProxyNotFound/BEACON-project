# BEACON — Bridging Emergency Ambulance Coordination & Optimized Navigation

Prototipe web akademik (UAS Struktur Data) untuk koordinasi permintaan darurat, manajemen unit ambulans, prioritas penanganan, penugasan armada, perencanaan rute, pelacakan simulasi (`GPS Simulation`), dan riwayat misi.

> **Catatan:** Ini adalah prototipe akademik menggunakan data contoh berlabel **Simulasi**. Bukan sistem operasional layanan darurat sungguhan.

## Teknologi Utama
- **Backend:** Python, Django, Django Channels (in-memory channel layer untuk pengembangan), Daphne (ASGI)
- **Database:** PostgreSQL (dikonfigurasi melalui `.env`) dengan fallback otomatis ke SQLite untuk pengembangan lokal cepat
- **Frontend:** HTML, CSS, JavaScript (tanpa build bundler)
- **Peta:**
  - Mode langsung: **Google Maps JavaScript API** (browser key) + **Google Routes API** (server key)
  - Mode demo/fallback: **Leaflet + OpenStreetMap** dengan rute simulasi

## Struktur Folder Penting
- `beacon_project/` — konfigurasi proyek Django, URL, ASGI/Channels, dan WSGI
- `core/models.py` — model `Location`, `Ambulance`, `EmergencyRequest`, `Mission`, `ActivityLog`
- `core/data_structures/` — implementasi struktur data terpisah yang dipanggil nyata oleh layanan backend:
  - `min_heap.py` — custom `MinHeap` (`insert`, `peek`, `extract_min`, `_heapify_up`, `_heapify_down`)
  - `graph.py` — `Graph` adjacency list berisi tuple `(neighbor, weight)`
  - `dijkstra.py` — `find_shortest_path` dengan `MinHeap`, `visited` set, relaksasi, dan rekonstruksi jalur
- `core/services/` — layanan bisnis (`road_network.py`, `routing_service.py`, `priority_service.py`, `dispatch_service.py`, `history_service.py`, `tracking_service.py`)
- `core/consumers.py` & `core/routing.py` — WebSocket Django Channels untuk pembaruan posisi `GPS Simulation`
- `core/management/commands/seed_beacon.py` — perintah seed data demo berlabel `Simulasi`
- `static/brand/` — logo SVG buatan sendiri (navbar, sidebar, favicon)
- `templates/` — landing page publik dan halaman dashboard internal

## Instalasi & Menjalankan dari Awal

1. **Aktifkan virtual environment & pasang dependensi**
   ```powershell
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

2. **Siapkan file environment**
   ```powershell
   Copy-Item .env.example .env
   ```
   Sesuaikan `DJANGO_SECRET_KEY`, database (`DB_ENGINE=sqlite` atau `postgresql`), serta opsional Google API key (pisah antara `GOOGLE_MAPS_BROWSER_API_KEY` dan `GOOGLE_ROUTES_SERVER_API_KEY`).

3. **Jalankan migrasi & seed data simulasi**
   ```powershell
   python manage.py migrate
   python manage.py seed_beacon
   ```

4. **Buat akun operator Django**
   ```powershell
   python manage.py createsuperuser
   ```

5. **Jalankan server aplikasi**
   ```powershell
   python manage.py runserver
   ```
   *(Dengan `daphne` terpasang di `INSTALLED_APPS`, `runserver` otomatis melayani HTTP sekaligus WebSocket Django Channels.)*

   Atau langsung dengan Daphne:
   ```powershell
   daphne -b 127.0.0.1 -p 8000 beacon_project.asgi:application
   ```

6. **Akses aplikasi**
   - Landing Page (tanpa login): `http://127.0.0.1:8000/`
   - Login Operator: `http://127.0.0.1:8000/accounts/login/`
   - Dashboard: `http://127.0.0.1:8000/dashboard/`

## Menjalankan Pengujian Otomatis
```powershell
python manage.py test
```
