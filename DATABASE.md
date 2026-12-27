# Dokumentasi Database BEACON (`beacon_db`)

Dokumen ini menjelaskan struktur database PostgreSQL untuk aplikasi **BEACON (Bridging Emergency Ambulance Coordination & Optimized Navigation)**.

> **Catatan keamanan:** Password database, secret key, dan API key tidak dicantumkan di dokumen ini. Semua kredensial dibaca dari file `.env` lokal.

## 1. Informasi Koneksi

| Parameter | Nilai |
| :--- | :--- |
| DBMS | PostgreSQL 19.0 |
| Engine Django | `django.db.backends.postgresql` |
| Nama Database | `beacon_db` |
| Pengguna | `daffa` |
| Host | `127.0.0.1` |
| Port | `5432` |
| Password | Dibaca dari `.env` (`POSTGRES_PASSWORD`) |
| Schema | `public` |
| Total Tabel | **15 tabel** (5 tabel aplikasi `core_*` + 10 tabel bawaan Django) |

> **Catatan:** Jika `DB_ENGINE=sqlite` di `.env`, Django otomatis kembali ke `db.sqlite3` untuk pengembangan lokal cepat. Saat ini konfigurasi aktif menggunakan PostgreSQL (`beacon_db`).

---

## 2. Diagram Relasi Antar Tabel (ERD)

```mermaid
erDiagram
    auth_user ||--o{ core_mission : "assigned_by"
    auth_user ||--o{ core_activitylog : "actor"
    core_location ||--o{ core_ambulance : "current_location"
    core_location ||--o{ core_emergencyrequest : "incident_location"
    core_location ||--o{ core_emergencyrequest : "destination_hospital"
    core_location ||--o{ core_mission : "origin_location"
    core_location ||--o{ core_mission : "incident_location"
    core_location ||--o{ core_mission : "destination_hospital"
    core_ambulance ||--o{ core_mission : "ambulance"
    core_emergencyrequest ||--o{ core_mission : "request"

    core_location {
        bigint id PK
        varchar node_code UK
        varchar name
        varchar location_type
        varchar address
        double latitude
        double longitude
        boolean is_active
        boolean is_simulation
        timestamptz created_at
        timestamptz updated_at
    }

    core_ambulance {
        bigint id PK
        varchar unit_code UK
        varchar plate_number
        varchar crew_name
        varchar equipment_level
        varchar status
        bigint current_location_id FK
        double current_lat
        double current_lng
        varchar notes
        boolean is_simulation
        timestamptz created_at
        timestamptz updated_at
    }

    core_emergencyrequest {
        bigint id PK
        varchar case_code UK
        varchar reporter_name
        varchar reporter_phone
        varchar summary
        text description
        bigint incident_location_id FK
        bigint destination_hospital_id FK
        varchar priority
        varchar status
        timestamptz reported_at
        timestamptz updated_at
        boolean is_simulation
    }

    core_mission {
        bigint id PK
        varchar mission_code UK
        bigint request_id FK
        bigint ambulance_id FK
        bigint origin_location_id FK
        bigint incident_location_id FK
        bigint destination_hospital_id FK
        varchar status
        double eta_minutes
        double distance_km
        varchar route_source
        text route_path_labels
        text route_coordinates_json
        text assignment_reason
        integer simulation_step
        integer assigned_by_id FK
        timestamptz assigned_at
        timestamptz departed_at
        timestamptz arrived_at
        timestamptz completed_at
        boolean is_simulation
    }

    core_activitylog {
        bigint id PK
        varchar category
        varchar title
        varchar detail
        integer actor_id FK
        boolean is_simulation
        timestamptz created_at
    }

    auth_user {
        integer id PK
        varchar username UK
        varchar password
        varchar email
        boolean is_superuser
        boolean is_staff
        boolean is_active
    }
```

---

## 3. Daftar Seluruh Tabel & Jumlah Data Saat Ini

### A. Tabel Aplikasi BEACON (`core_*`)

| Nama Tabel | Fungsi | Baris Saat Ini | Migration |
| :--- | :--- | :---: | :--- |
| `core_location` | Menyimpan pos ambulans, rumah sakit, persimpangan/landmark, titik kejadian, dan zona uji terisolasi | **27** | `core.0001`, `core.0002` |
| `core_ambulance` | Menyimpan data unit ambulans, kru, level peralatan (`ALS`/`BLS`), status, dan koordinat terkini | **5** | `core.0001`, `core.0002` |
| `core_emergencyrequest` | Menyimpan laporan darurat masuk, prioritas, lokasi kejadian, RS tujuan, dan status penanganan | **7** | `core.0001`, `core.0002` |
| `core_mission` | Menghubungkan satu permintaan dengan satu ambulans, rute, jarak, ETA, status misi, dan waktu | **3** | `core.0001`, `core.0002` |
| `core_activitylog` | Mencatat jejak aktivitas operasional dan aktivitas simulasi untuk audit dan feed dashboard | **7** | `core.0001`, `core.0002` |

### B. Tabel Bawaan Django (`auth_*`, `django_*`)

| Nama Tabel | Fungsi | Baris Saat Ini |
| :--- | :--- | :---: |
| `auth_user` | Akun superuser dan operator biasa (login memakai `username` + `password`, email bersifat opsional) | 0 |
| `auth_group` | Grup hak akses Django | 0 |
| `auth_group_permissions` | Relasi grup ke permission | 0 |
| `auth_permission` | Daftar izin model Django | 44 |
| `auth_user_groups` | Relasi user ke grup | 0 |
| `auth_user_user_permissions` | Relasi izin khusus per user | 0 |
| `django_admin_log` | Riwayat perubahan melalui panel `/admin/` | 0 |
| `django_content_type` | Metadata model Django | 11 |
| `django_migrations` | Catatan migration yang sudah diterapkan | 20 |
| `django_session` | Penyimpanan sesi login browser | 0 |

---

## 4. Rincian Kolom & Constraint Tiap Tabel `core_*`

### 4.1 `core_location`

| Kolom | Tipe PostgreSQL | Nullable | Keterangan |
| :--- | :--- | :---: | :--- |
| `id` | `bigint` (PK) | Tidak | Primary key otomatis |
| `node_code` | `varchar` (UNIQUE) | Tidak | Kode lokasi unik (contoh: `POS-BANJARSARI`, `RS-MOEWARDI`) |
| `name` | `varchar` | Tidak | Nama lokasi |
| `location_type` | `varchar` | Tidak | Nilai: `base`, `hospital`, `landmark`, `incident` |
| `address` | `varchar` | Tidak | Alamat lokasi (kosong diperbolehkan string `""`) |
| `latitude` | `double precision` | Tidak | Koordinat lintang (`-90` s/d `90`) |
| `longitude` | `double precision` | Tidak | Koordinat bujur (`-180` s/d `180`) |
| `is_active` | `boolean` | Tidak | Status aktif lokasi (default `True`) |
| `is_simulation` | `boolean` | Tidak | Penanda data simulasi (default `True`) |
| `created_at` | `timestamptz` | Tidak | Waktu dibuat |
| `updated_at` | `timestamptz` | Tidak | Waktu pembaruan terakhir |

**Constraint:**
- `core_location_node_code_key` (`UNIQUE` pada `node_code`)
- `location_latitude_range` (`CHECK`: `-90 <= latitude <= 90`)
- `location_longitude_range` (`CHECK`: `-180 <= longitude <= 180`)
- `location_valid_type` (`CHECK`: `location_type IN ('base','incident','hospital','landmark')`)

---

### 4.2 `core_ambulance`

| Kolom | Tipe PostgreSQL | Nullable | Keterangan |
| :--- | :--- | :---: | :--- |
| `id` | `bigint` (PK) | Tidak | Primary key otomatis |
| `unit_code` | `varchar` (UNIQUE) | Tidak | Kode unik unit (contoh: `AMB-01`) |
| `plate_number` | `varchar` | Tidak | Nomor polisi kendaraan |
| `crew_name` | `varchar` | Tidak | Nama tim/kru |
| `equipment_level` | `varchar` | Tidak | Nilai: `BLS`, `ALS` |
| `status` | `varchar` | Tidak | Nilai: `Available`, `Busy` |
| `current_location_id` | `bigint` (FK) | Ya | FK → `core_location.id` (`SET NULL`) |
| `current_lat` | `double precision` | Ya | Posisi lintang terkini |
| `current_lng` | `double precision` | Ya | Posisi bujur terkini |
| `notes` | `varchar` | Tidak | Catatan tambahan unit |
| `is_simulation` | `boolean` | Tidak | Penanda data simulasi |
| `created_at` | `timestamptz` | Tidak | Waktu dibuat |
| `updated_at` | `timestamptz` | Tidak | Waktu pembaruan terakhir |

**Constraint:**
- `core_ambulance_unit_code_key` (`UNIQUE` pada `unit_code`)
- `ambulance_valid_status` (`CHECK`: `status IN ('Available','Busy')`)
- `ambulance_valid_equipment` (`CHECK`: `equipment_level IN ('BLS','ALS')`)

---

### 4.3 `core_emergencyrequest`

| Kolom | Tipe PostgreSQL | Nullable | Keterangan |
| :--- | :--- | :---: | :--- |
| `id` | `bigint` (PK) | Tidak | Primary key otomatis |
| `case_code` | `varchar` (UNIQUE) | Tidak | Nomor laporan unik (contoh: `REQ-SIM-001`) |
| `reporter_name` | `varchar` | Tidak | Nama pelapor |
| `reporter_phone` | `varchar` | Tidak | Nomor kontak dummy/opsional |
| `summary` | `varchar` | Tidak | Ringkasan kejadian |
| `description` | `text` | Tidak | Deskripsi detail kejadian |
| `incident_location_id` | `bigint` (FK) | Tidak | FK → `core_location.id` (`PROTECT`) |
| `destination_hospital_id` | `bigint` (FK) | Ya | FK → `core_location.id` (`SET NULL`, khusus `hospital`) |
| `priority` | `varchar` | Tidak | Nilai: `Critical`, `High`, `Normal` |
| `status` | `varchar` | Tidak | Nilai: `Pending`, `Assigned`, `En Route`, `Arrived`, `Completed`, `Cancelled` |
| `reported_at` | `timestamptz` | Tidak | Waktu laporan masuk |
| `updated_at` | `timestamptz` | Tidak | Waktu pembaruan terakhir |
| `is_simulation` | `boolean` | Tidak | Penanda data simulasi |

**Constraint:**
- `core_emergencyrequest_case_code_key` (`UNIQUE` pada `case_code`)
- `request_valid_priority` (`CHECK`: `priority IN ('Critical','High','Normal')`)
- `request_valid_status` (`CHECK`: `status IN ('Pending','Assigned','En Route','Arrived','Completed','Cancelled')`)

---

### 4.4 `core_mission`

| Kolom | Tipe PostgreSQL | Nullable | Keterangan |
| :--- | :--- | :---: | :--- |
| `id` | `bigint` (PK) | Tidak | Primary key otomatis |
| `mission_code` | `varchar` (UNIQUE) | Tidak | Nomor misi unik (contoh: `MSN-SIM-101`) |
| `request_id` | `bigint` (FK) | Tidak | FK → `core_emergencyrequest.id` (`CASCADE`) |
| `ambulance_id` | `bigint` (FK) | Tidak | FK → `core_ambulance.id` (`PROTECT`) |
| `origin_location_id` | `bigint` (FK) | Tidak | FK → `core_location.id` (`PROTECT`) |
| `incident_location_id` | `bigint` (FK) | Tidak | FK → `core_location.id` (`PROTECT`) |
| `destination_hospital_id` | `bigint` (FK) | Ya | FK → `core_location.id` (`SET NULL`) |
| `status` | `varchar` | Tidak | Nilai: `Assigned`, `En Route`, `Arrived`, `Completed`, `Cancelled` |
| `eta_minutes` | `double precision` | Ya | Estimasi waktu tempuh (menit, `>= 0`) |
| `distance_km` | `double precision` | Ya | Jarak perjalanan (km, `>= 0`) |
| `route_source` | `varchar` | Tidak | Nilai: `google_routes`, `demo_simulation` |
| `route_path_labels` | `text` | Tidak | JSON daftar nama titik jalur |
| `route_coordinates_json` | `text` | Tidak | JSON daftar koordinat `[lat, lng]` |
| `assignment_reason` | `text` | Tidak | Alasan pemilihan/konfirmasi penugasan |
| `simulation_step` | `integer` | Tidak | Indeks langkah `GPS Simulation` (`>= 0`) |
| `assigned_by_id` | `integer` (FK) | Ya | FK → `auth_user.id` (`SET NULL`) |
| `assigned_at` | `timestamptz` | Tidak | Waktu penugasan |
| `departed_at` | `timestamptz` | Ya | Waktu berangkat |
| `arrived_at` | `timestamptz` | Ya | Waktu tiba di lokasi |
| `completed_at` | `timestamptz` | Ya | Waktu misi selesai/dibatalkan |
| `is_simulation` | `boolean` | Tidak | Penanda data simulasi |

**Constraint:**
- `core_mission_mission_code_key` (`UNIQUE` pada `mission_code`)
- `mission_valid_status` (`CHECK`: status misi valid)
- `mission_non_negative_eta` (`CHECK`: `eta_minutes IS NULL OR eta_minutes >= 0`)
- `mission_non_negative_distance` (`CHECK`: `distance_km IS NULL OR distance_km >= 0`)
- `core_mission_simulation_step_check` (`CHECK`: `simulation_step >= 0`)
- `unique_active_mission_per_ambulance` (Partial `UNIQUE`: satu ambulans tidak boleh memiliki lebih dari satu misi dengan status `Assigned`, `En Route`, atau `Arrived`)
- `unique_active_mission_per_request` (Partial `UNIQUE`: satu request tidak boleh memiliki lebih dari satu misi aktif)

---

### 4.5 `core_activitylog`

| Kolom | Tipe PostgreSQL | Nullable | Keterangan |
| :--- | :--- | :---: | :--- |
| `id` | `bigint` (PK) | Tidak | Primary key otomatis |
| `category` | `varchar` | Tidak | Nilai: `request`, `ambulance`, `mission`, `route`, `system` |
| `title` | `varchar` | Tidak | Ringkasan aktivitas |
| `detail` | `varchar` | Tidak | Keterangan tambahan |
| `actor_id` | `integer` (FK) | Ya | FK → `auth_user.id` (`SET NULL`) |
| `is_simulation` | `boolean` | Tidak | Penanda log simulasi (default `False` agar log asli aman saat `--reset-demo`) |
| `created_at` | `timestamptz` | Tidak | Waktu aktivitas tercatat |

---

## 5. Ringkasan Dataset Simulasi Surakarta

- **Lokasi (`core_location` — 27 baris):**
  - 4 pos ambulans (`POS-BANJARSARI`, `POS-LAWEYAN`, `POS-JEBRES`, `POS-PASARKLIWON`)
  - 4 rumah sakit (`RS-MOEWARDI`, `RS-DROEN`, `RS-PANTIWALUYO`, `RS-FATMAWATI`)
  - 11 persimpangan/landmark (`SIMP-GLADAG`, `SIMP-BALAIKOTA`, `SIMP-BALAPAN`, `SIMP-TIRTONADI`, `SIMP-MANAHAN`, `SIMP-PURWOSARI`, `SIMP-GENDENGAN`, `SIMP-NGARSOPURO`, `SIMP-PANGGUNG`, `SIMP-JOGLO`, `SIMP-BARON`)
  - 7 titik kejadian (`LOC-PASARGEDE`, `LOC-KERATON`, `LOC-UNS`, `LOC-SRIWEDARI`, `LOC-PARAGON`, `LOC-PASARKLEWER`, `LOC-PASARNUSUKAN`)
  - 1 titik pengujian terisolasi (`ZONA-ISOLASI`) tanpa koneksi jalan
- **Ambulans (`core_ambulance` — 5 baris):** `AMB-01` (Banjarsari, ALS, Available), `AMB-02` (Laweyan, ALS, Available), `AMB-03` (Jebres, BLS, Available), `AMB-04` (Pasar Kliwon, ALS, Busy), `AMB-05` (Pusat Surakarta, BLS, Available).
- **Permintaan Darurat (`core_emergencyrequest` — 7 baris):** 2 Critical (`Pending`), 3 High (`1 En Route`, `1 Pending`, `1 Completed`), 2 Normal (`1 Pending`, `1 Completed`).
- **Misi (`core_mission` — 3 baris):** 1 `En Route` (`MSN-SIM-101` untuk `AMB-04` → `REQ-SIM-003`), 2 `Completed` (`MSN-SIM-098`, `MSN-SIM-097`).
- **Log Aktivitas (`core_activitylog` — 7 baris):** penerimaan laporan, penetapan prioritas, penugasan ambulans, perubahan status `En Route`, penyelesaian 2 misi, dan inisialisasi dataset.

---

## 6. Perintah Pengelolaan Database

```powershell
# Periksa konsistensi model dan migration
.venv\Scripts\python.exe manage.py check
.venv\Scripts\python.exe manage.py makemigrations --check

# Terapkan migration ke PostgreSQL beacon_db
.venv\Scripts\python.exe manage.py migrate

# Isi data simulasi Surakarta (aman dijalankan berulang / idempoten)
.venv\Scripts\python.exe manage.py seed_beacon

# Reset HANYA data simulasi (akun operator & data non-simulasi tetap aman)
.venv\Scripts\python.exe manage.py seed_beacon --reset-demo

# Buat superuser (saat diminta Email, cukup tekan Enter untuk dikosongkan)
.venv\Scripts\python.exe manage.py createsuperuser
```
