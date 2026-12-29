# Lokasi Struktur Data & Algoritma BEACON (UAS Struktur Data)

Seluruh struktur data dan algoritma ditempatkan langsung pada modul fitur yang memakainya (tanpa folder terpisah `data_structures/`), serta menghindari duplikasi kode untuk struktur data yang dipakai bersama oleh lebih dari satu fitur.

## 1. Pemetaan Struktur Data ke Modul Fitur

| Struktur Data / Algoritma | Lokasi File Baru | Dipakai Oleh Fitur | Keterangan Implementasi |
| :--- | :--- | :--- | :--- |
| **MinHeap** (`insert`, `peek`, `extract_min`, `_heapify_up`, `_heapify_down`, `to_sorted_list`) | `core/services/min_heap.py` | **Priority Management** (`priority_service.py`) & **Route Optimization** (`dijkstra.py`, `k_shortest_paths.py`) | Disimpan di satu tempat agar tidak terjadi duplikasi antara modul antrean prioritas dan modul routing. |
| **Priority Queue** (`build_priority_heap`, `get_ordered_pending_requests`, `get_next_priority_request`) | `core/services/priority_service.py` | **Emergency Dashboard**, **Priority Management**, & **Ambulance Assignment** | Membangun `MinHeap` dari `EmergencyRequest` berstatus `Pending` dengan kunci `(Critical=1, High=2, Normal=3, reported_at, id)`. |
| **Weighted Graph** (Adjacency List berisi tuple `(neighbor, weight)`) | `core/services/routing/graph.py` | **Route Optimization**, **Ambulance Assignment**, & **Seed Jaringan Jalan** (`road_network.py`) | Merepresentasikan 27 simpul lokasi Surakarta dan 54 ruas jalan `RoadSegment` dalam graf berbobot jarak (`km`) maupun biaya waktu (`menit`). |
| **Dijkstra** (`find_shortest_path`, `find_shortest_path_weighted`) | `core/services/routing/dijkstra.py` | **Route Optimization** (`optimization_service.py`, `routing_service.py`) & **Ambulance Assignment** (`dispatch_service.py`) | Menggunakan `MinHeap`, `visited` set, relaksasi sisi, rekonstruksi jalur, serta dukungan `blocked_nodes`/`blocked_edges`. |
| **Yen's K-Shortest Paths** (`find_k_shortest_paths`) | `core/services/routing/k_shortest_paths.py` | **Route Optimization** (`optimization_service.py`) | Menghasilkan hingga `k` jalur alternatif sederhana (*loopless*) yang benar-benar berbeda pada graf jalan Surakarta. |
| **Dictionary Bawaan (`dict`)** | `priority_service.py`, `dispatch_service.py`, `optimization_service.py` | **Priority**, **Assignment**, & **Route Optimization** | Pemetaan ID/kode (`request_by_id`, `ambulance_by_id`, `segment_map[(u, v)]`, `node_meta[code]`) untuk akses cepat. |
| **List & Sorting** | `dispatch_service.py`, `optimization_service.py`, `history_service.py` | **Assignment**, **Route Optimization**, & **Mission History** | Menyimpan urutan titik jalur, mengurutkan kandidat ETA ambulans, mengurutkan alternatif rute, dan mengurutkan riwayat misi. |
| **Linear Search** (`linear_search_missions`) | `core/services/history_service.py` | **Mission History** | Memindai riwayat misi secara linear berdasarkan kata kunci pencarian operator. |

## 2. Alasan Pemindahan
1. Mengelompokkan algoritma routing (`Graph`, `Dijkstra`, `Yen's K-Shortest Paths`) ke dalam submodul fitur `core/services/routing/`.
2. Menempatkan `MinHeap` di `core/services/min_heap.py` sebagai satu sumber tunggal yang diimpor oleh modul permintaan (`priority_service.py`) dan modul routing (`core/services/routing/`), tanpa duplikasi kode.
3. App `core/` dan folder `core/migrations/` tidak dipindahkan agar riwayat migrasi PostgreSQL (`core.0001`–`0005`) tetap utuh.
