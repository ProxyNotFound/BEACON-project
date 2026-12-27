# Ringkasan Proyek BEACON

**BEACON** (*Bridging Emergency Ambulance Coordination & Optimized Navigation*) adalah aplikasi web prototipe akademik (UAS Struktur Data) untuk membantu operator mengoordinasikan permintaan darurat, menentukan urutan prioritas, memilih unit ambulans terbaik, membandingkan beberapa alternatif rute berdasarkan waktu tempuh dan simulasi kemacetan/hambatan, memantau pergerakan simulasi secara *realtime*, serta menyimpan riwayat misi.

> **Penting:** Seluruh data awal (lokasi Surakarta, ruas jalan, kondisi kemacetan/hambatan, armada, permintaan, dan misi) diberi label **Simulasi** dan pelacakan armada menggunakan **`GPS Simulation`**. Aplikasi ini bukan sistem operasional layanan darurat sungguhan.

---

## 1. Teknologi & Arsitektur

| Lapisan | Teknologi |
| :--- | :--- |
| Backend | Python 3.13, Django 6.1 |
| Database | PostgreSQL (`beacon_db`, 16 tabel termasuk `core_roadsegment`), fallback opsional ke SQLite via `.env` |
| Realtime Tracking | Django Channels (`InMemoryChannelLayer` untuk development) + Daphne (ASGI) |
| Frontend | HTML, CSS kustom responsif (tema terang warm-white + sidebar deep navy), Vanilla JavaScript |
| Peta | **Leaflet** + **OpenFreeMap** (`L.maplibreGL` dengan style `liberty`, gratis tanpa API key, atribusi OpenFreeMap/OpenMapTiles/OSM) |
| Routing Geometri | **OSRM** (*Open Source Routing Machine*, `router.project-osrm.org`, gratis) dengan fallback koordinat jaringan jalan lokal |
| Identitas Visual | Logo SVG buatan sendiri (3 versi: navbar, sidebar, favicon) |

---

## 2. Akun & Autentikasi (Tanpa Email)

- Landing page `/` dapat diakses publik tanpa login; seluruh halaman operasional internal dilindungi login Django (`/accounts/login/`).
- **Superuser maupun user biasa login hanya menggunakan `username` dan `password`** — **tidak memerlukan email**.
- Saat membuat superuser melalui `python manage.py createsuperuser`, kolom `Email address:` cukup dikosongkan (`Enter`).

---

## 3. Penjelasan Lengkap Fitur & Alur Kerjanya

### 0. Landing Page (`/`)
- **Fungsi:** Halaman pengenalan publik tanpa login dengan hero *"Every Second Matters. Every Route Counts."*, Problem & Solution, ringkasan 8 modul utama, 5 langkah *How It Works*, informasi proyek akademik (*About*), tombol CTA (*Get Started* / *Login*), dan footer.
- **Alur:** Pengunjung meninjau informasi aplikasi lalu menekan **Login** atau **Get Started** untuk masuk ke konsol operator.

### 1. Emergency Dashboard (`/dashboard/`)
- **Fungsi:** Pusat ringkasan operasional yang seluruh angkanya diambil langsung dari database PostgreSQL (`beacon_db`): total permintaan, jumlah permintaan `Pending`, jumlah ambulans `Available` dan `Busy`, jumlah misi aktif, jumlah misi selesai, banner permintaan prioritas tertinggi saat ini, grafik batang distribusi status, daftar urutan penanganan teratas, misi aktif, dan feed aktivitas terbaru (`ActivityLog`).
- **Alur:** Operator memantau kondisi armada dan langsung menekan **Pilih Ambulans** pada kasus paling mendesak atau membuat laporan baru.

### 2. Emergency Request (`/requests/`, `/requests/new/`, `/requests/<id>/`)
- **Fungsi:** Mencatat laporan darurat baru (pelapor, kontak opsional, ringkasan, catatan lapangan, lokasi kejadian, rumah sakit tujuan opsional, tingkat prioritas), mencari/memfilter daftar laporan, melihat halaman detail, dan memperbarui status (`Pending`, `Assigned`, `En Route`, `Arrived`, `Completed`, `Cancelled`).
- **Alur:** Laporan baru otomatis berstatus `Pending` dengan stempel waktu `reported_at`. Perubahan status pada kasus yang memiliki misi aktif otomatis disinkronkan dengan `Mission` dan `Ambulance`.

### 3. Ambulance Management (`/ambulances/`, `/ambulances/new/`, `/ambulances/<id>/edit/`)
- **Fungsi:** CRUD armada ambulans (`unit_code`, nomor polisi, kru, level peralatan `ALS`/`BLS`, status `Available`/`Busy`, lokasi penempatan saat ini).
- **Alur & Pengaman:** Unit yang sedang menjalankan misi aktif tidak dapat diubah statusnya menjadi `Available` maupun dihapus, dan unit yang sudah memiliki riwayat misi dilindungi dari penghapusan agar integritas riwayat tetap terjaga.

### 4. Priority Management (`/priority/`)
- **Fungsi:** Mengelola daftar permintaan `Pending` yang diurutkan otomatis oleh backend berdasarkan tingkat kegawatan (`Critical = 1`, `High = 2`, `Normal = 3`) dan waktu masuk paling awal (*oldest-first* jika prioritas sama).
- **Alur:** Operator dapat mengubah tingkat prioritas suatu kasus langsung dari papan ini; saat disimpan ke database, urutan penanganan langsung diperbarui secara otomatis.

### 5. Ambulance Assignment (`/assign/`, `/assign/<id>/`)
- **Fungsi:** Memilih unit ambulans terbaik untuk permintaan `Pending`. Hanya menampilkan unit `Available` yang tidak memiliki misi aktif.
- **Alur:**
  1. Sistem membandingkan ETA dan jarak dari lokasi masing-masing unit `Available` menuju lokasi kejadian.
  2. Sistem merekomendasikan unit dengan ETA terendah (serta preferensi `ALS` untuk kasus `Critical` jika seri) lengkap dengan alasan rekomendasi.
  3. Penugasan **hanya dibuat setelah operator mengonfirmasi**.
  4. Transaksi atomik (`transaction.atomic` + `select_for_update(of=("self",))`) dan partial `UNIQUE` constraint PostgreSQL mencegah satu unit mendapat dua misi aktif sekaligus.
  5. Setelah dikonfirmasi, ambulans berubah menjadi `Busy`, permintaan menjadi `Assigned`, dan misi baru dibuat.

### 6. Route Optimization (`/routes/`)
- **Fungsi:** Sistem optimasi rute ambulans berbasis perbandingan **minimal 3 alternatif rute** (apabila jaringan jalan memungkinkan) dengan prioritas utama **meminimalkan waktu tempuh**, bukan sekadar jarak terpendek.
- **Model Pembobotan Ruas Jalan (`RoadSegment`):**
  $$\text{Bobot Edge (menit)} = (\text{Waktu Dasar} \times \text{Faktor Kondisi Jalan}) + \text{Penalti Kemacetan} + \text{Penalti Hambatan}$$
  - *Kemacetan (Simulasi):* `Lancar` (+0%), `Ramai` (+35%), `Macet` (+95%), `Macet Berat` (+180%).
  - *Hambatan (Simulasi):* `Jalan Normal` (+0 mnt), `Kepadatan Kendaraan` (+1.2 mnt), `Penyempitan Jalan` (+2.5 mnt), `Hambatan Sementara` (+3.8 mnt), `Jalan Ditutup` (dikeluarkan dari jaringan jalan yang dapat dilewati).
- **4 Skenario Demonstrasi Terintegrasi:**
  1. `normal`: Seluruh ruas lancar sehingga rute terpendek juga menjadi rute tercepat.
  2. `heavy_congestion`: Rute terpendek mengalami `Macet Berat` & `Penyempitan Jalan` sehingga sistem merekomendasikan rute alternatif yang lebih cepat.
  3. `road_closed`: Salah satu ruas utama berstatus `Jalan Ditutup` sehingga dikeluarkan dari jalur dan sistem mencari jalur alternatif lain.
  4. `dynamic_update`: Perubahan kondisi lalu lintas dinamis memperbarui rekomendasi secara langsung.
- **Tampilan & Alur:**
  - **Panel Kiri:** Pilihan lokasi awal & tujuan, tombol **Cari Alternatif Rute**, informasi lokasi ambulans `Available`, serta pemilih 4 skenario simulasi lalu lintas.
  - **Panel Kanan (Peta OpenFreeMap):** Menampilkan seluruh alternatif rute secara bersamaan (**Hijau** = rekomendasi, **Biru** = alternatif pertama, **Oranye** = alternatif lainnya), marker awal & tujuan, serta label jelas bahwa kondisi lalu lintas adalah simulasi.
  - **Panel Perbandingan:** Menampilkan **Rekomendasi Sistem** (alasan dinamis hasil perhitungan), perbandingan eksplisit *Waktu Tercepat vs Jarak Terpendek*, kartu detail tiap alternatif (nama, jarak, ETA, kemacetan, hambatan, skor optimasi 0–100, urutan titik, tombol **Pilih Rute**), dan form **Konfirmasi Rute & Tugaskan Ambulans** yang menyimpan rute terpilih ke `Mission`.
  - **Penanganan Rute Tidak Ditemukan:** Memilih `ZONA-ISOLASI` menampilkan pesan informatif bahwa tidak ada jalur yang terhubung.

### 7. Live Tracking (`/tracking/`)
- **Fungsi:** Memantau pergerakan penanda ambulans pada misi aktif melalui **Django Channels WebSocket** (`/ws/tracking/`) dengan label transparan **`GPS Simulation`**.
- **Alur:** Operator menekan **Langkah Berikutnya** atau **Jalankan Simulasi** (*auto-play*) untuk menggerakkan penanda sepanjang koordinat rute; status misi otomatis bertransisi dari `Assigned` → `En Route` → `Arrived`. Operator dapat menekan **Selesaikan Misi** atau **Batalkan**, yang otomatis membebaskan unit ambulans kembali menjadi `Available`.

### 8. Mission History (`/history/`, `/history/<id>/`)
- **Fungsi:** Arsip seluruh misi (kode misi, unit, lokasi awal/kejadian/RS tujuan, jarak, ETA, waktu ditugaskan, waktu selesai, dan status).
- **Alur:** Operator dapat mencari berdasarkan kata kunci (*linear search*), menyaring menurut status/prioritas/sumber rute, mengurutkan berdasarkan waktu/ETA/jarak/unit/status, dan membuka halaman detail misi lengkap dengan peta jalur serta alasan penugasan.

---

## 4. Alur Kerja End-to-End BEACON

```mermaid
flowchart LR
    A["1. Request<br/>(Laporan Darurat Baru)"] --> B["2. Priority Assessment<br/>(Urutkan Critical / High / Normal + Waktu)"]
    B --> C["3. Route & Assignment<br/>(Bandingkan Alternatif Rute & ETA Unit Available)"]
    C --> D["4. Konfirmasi Operator<br/>(Simpan Misi & Rute Terpilih, Unit = Busy)"]
    D --> E["5. Live Tracking<br/>(GPS Simulation via WebSocket Channels)"]
    E --> F["6. Selesai & Riwayat<br/>(Unit Kembali Available, Tersimpan di History)"]
```

---

## 5. Daftar Lengkap Struktur Data & Algoritma di Backend

Seluruh struktur data ditempatkan di modul terpisah dan **dipanggil langsung oleh fitur aplikasi** (istilah teknis struktur data tidak ditampilkan di antarmuka web):

| Struktur Data / Algoritma | Lokasi File | Peran Nyata di Backend |
| :--- | :--- | :--- |
| **MinHeap** buatan sendiri (`insert`, `peek`, `extract_min`, `_heapify_up`, `_heapify_down`) | [min_heap.py](file:///d:/coding/project/beacon/core/data_structures/min_heap.py) | 1) Mengurutkan `EmergencyRequest` `Pending` berdasarkan `(Critical=1, High=2, Normal=3, waktu masuk, id)` di `priority_service.py`.<br>2) Memilih simpul biaya terkecil pada Dijkstra.<br>3) Mengurutkan kandidat jalur pada algoritma Yen. |
| **Weighted Graph** (Adjacency List berisi tuple `(neighbor, weight)`) | [graph.py](file:///d:/coding/project/beacon/core/data_structures/graph.py) & [optimization_service.py](file:///d:/coding/project/beacon/core/services/optimization_service.py) | Merepresentasikan 27 simpul lokasi Surakarta dan 54 ruas jalan `RoadSegment` dalam dua graf berbobot: bobot **jarak (`km`)** dan bobot **biaya waktu (`menit`)** (mengecualikan ruas `Jalan Ditutup`). |
| **Dijkstra** buatan sendiri (memakai `MinHeap`, `visited` set, relaksasi sisi, rekonstruksi jalur, serta `blocked_nodes`/`blocked_edges`) | [dijkstra.py](file:///d:/coding/project/beacon/core/data_structures/dijkstra.py) | Menghitung jalur jarak terpendek, jalur waktu tercepat, evaluasi ETA kandidat ambulans, serta sub-rutin jalur terpendek pada algoritma Yen. |
| **Yen's K-Shortest Paths** | [k_shortest_paths.py](file:///d:/coding/project/beacon/core/data_structures/k_shortest_paths.py) | Menghasilkan beberapa alternatif jalur sederhana (*loopless*) yang benar-benar berbeda pada jaringan jalan Surakarta. |
| **Dictionary Bawaan** | [priority_service.py](file:///d:/coding/project/beacon/core/services/priority_service.py), [dispatch_service.py](file:///d:/coding/project/beacon/core/services/dispatch_service.py), [optimization_service.py](file:///d:/coding/project/beacon/core/services/optimization_service.py) | Akses cepat berdasarkan ID/kode untuk `EmergencyRequest`, `Ambulance`, `Location`, dan `RoadSegment` (`segment_map[(u, v)]`). |
| **List & Sorting** | [dispatch_service.py](file:///d:/coding/project/beacon/core/services/dispatch_service.py), [optimization_service.py](file:///d:/coding/project/beacon/core/services/optimization_service.py), [history_service.py](file:///d:/coding/project/beacon/core/services/history_service.py) | Menyimpan daftar titik jalur/koordinat, mengurutkan kandidat ambulans berdasarkan ETA, mengurutkan alternatif rute, dan mengurutkan riwayat misi. |
| **Linear Search** | [history_service.py](file:///d:/coding/project/beacon/core/services/history_service.py) | `linear_search_missions()` memindai riwayat misi berdasarkan kata kunci pencarian operator. |

---

## 6. Hasil Akhir Pengujian & Status Database

- **Database Aktif:** PostgreSQL (`beacon_db` pada `127.0.0.1:5432`) dengan **16 tabel** (6 tabel aplikasi `core_*` + 10 tabel bawaan Django) dan seluruh migrasi (`core.0001` s/d `core.0004`) telah diterapkan.
- **Data Simulasi Surakarta (`seed_beacon`):** 27 lokasi, 54 ruas jalan (`RoadSegment`), 5 ambulans, 7 permintaan darurat, 3 misi, dan log aktivitas simulasi (idempoten, aman dijalankan berulang, tersedia `--reset-demo` tanpa menghapus akun operator maupun data non-simulasi).
- **Automated Test Suite (`python manage.py test -v 2`):** **31/31 test LULUS (0 gagal/error)** terhadap PostgreSQL `test_beacon_db`, mencakup seluruh struktur data (`MinHeap`, `Graph`, `Dijkstra`, `Yen's K-Shortest Paths`), 4 skenario kemacetan & jalan ditutup Surakarta, fallback OSRM, pencegahan penugasan ganda, WebSocket Channels, alur lengkap end-to-end, dan validasi UI.

---

## 7. Perintah Menjalankan Aplikasi

```powershell
cd d:\coding\project\beacon
.venv\Scripts\Activate.ps1
python manage.py migrate
python manage.py seed_beacon
python manage.py createsuperuser   # Email opsional (tekan Enter untuk dikosongkan)
python manage.py runserver
```

- **Landing Page:** `http://127.0.0.1:8000/`
- **Login Operator:** `http://127.0.0.1:8000/accounts/login/`
- **Dashboard:** `http://127.0.0.1:8000/dashboard/`
- **Route Optimization:** `http://127.0.0.1:8000/routes/`

Dokumentasi struktur tabel PostgreSQL secara rinci tersedia di [DATABASE.md](DATABASE.md), dan panduan instalasi awal tersedia di [README.md](README.md).
