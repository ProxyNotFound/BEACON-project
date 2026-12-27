BANGUN WEBSITE BEACON SAMPAI SELESAI

Kamu adalah senior full-stack developer. Bangun aplikasi web BEACON (Bridging
Emergency Ambulance Coordination & Optimized Navigation) sampai berfungsi penuh.
Ini prototipe akademik UAS Struktur Data, bukan sistem operasional sungguhan.

CARA KERJA
- Periksa dulu isi workspace. Jika sudah ada kode, lanjutkan dan perbaiki,
  jangan menulis ulang atau menghapus tanpa alasan kuat.
- Kerjakan semua fase berurutan tanpa menunggu persetujuanku. Uji tiap fase
  sebelum lanjut.
- Jika ada yang butuh akun, API key, atau tindakanku, jangan berhenti: buat mode
  demo, catat, lalu lanjutkan.
- Jangan hardcode kredensial, jangan tampilkan isi .env.
- Jangan mengklaim sesuatu berhasil kalau belum dijalankan.

TEKNOLOGI
Python, Django, PostgreSQL (konfigurasi lewat .env; jika PostgreSQL belum
tersedia, pakai SQLite sementara dan laporkan), HTML/CSS/JavaScript, Django
Channels untuk pembaruan posisi (in-memory channel layer untuk development),
Google Maps JavaScript API, Google Routes API.

FASE 1 - FONDASI
Struktur proyek, model Ambulance, EmergencyRequest, Mission, Location (termasuk
rumah sakit tujuan) beserta relasinya, migrasi, .env.example, .gitignore, login
Django untuk halaman internal, dan perintah seed data demo berlabel "Simulasi"
(beberapa ambulans, permintaan, lokasi, riwayat misi).

FASE 2 - BRAND DAN LANDING PAGE ("/", tanpa login)
Logo SVG buatan sendiri: garis navigasi geometris membentuk huruf B abstrak
dengan dua titik lokasi di ujungnya, latar deep navy, garis amber-orange dan
putih, tanpa teks. Buat versi favicon, navbar, sidebar.
Isi halaman: navbar (Home, Features, How It Works, About, Login, Get Started);
hero "Every Second Matters. Every Route Counts." dengan deskripsi "Smarter
ambulance coordination and emergency navigation designed to support faster, more
organized emergency response.", tombol Get Started dan Explore Features, visual
peta, rute, dan cuplikan antarmuka; Problem & Solution; 8 fitur; How It Works
(Request, Priority Assessment, Assignment, Route Navigation, Mission Tracking);
About; CTA "Ready to Coordinate Emergency Response Smarter?"; footer.
Jangan membuat klaim keberhasilan, kontak, atau mitra fiktif.

FASE 3 - DASHBOARD DAN FITUR
1. Emergency Dashboard: jumlah permintaan, ambulans tersedia/bertugas, misi
   aktif, statistik status, aktivitas terbaru. Semua dari database.
2. Emergency Request: buat, daftar, detail, ubah status (Pending, Assigned,
   En Route, Arrived, Completed, Cancelled).
3. Ambulance Management: CRUD, status Available/Busy, lokasi.
4. Priority Management: Critical, High, Normal; yang sama diurutkan menurut
   waktu masuk; urutan diperbarui saat data berubah.
5. Ambulance Assignment: hanya unit Available, bandingkan ETA, rekomendasikan
   yang terendah beserta alasannya, ditugaskan hanya setelah operator
   mengonfirmasi, cegah satu unit mendapat dua misi.
6. Route Optimization: lokasi awal dan tujuan, jarak, estimasi waktu, garis
   rute di peta, penanganan rute tidak ditemukan.
7. Live Tracking: marker bergerak dan status perjalanan, berlabel jelas
   "GPS Simulation".
8. Mission History: unit, lokasi, waktu tugas dan selesai, status; cari,
   filter, urutkan.

FASE 4 - STRUKTUR DATA (dipakai nyata di backend)
Letakkan di modul terpisah dan dipanggil oleh fitur, bukan sekadar contoh:
- MinHeap buatan sendiri (insert, peek, extract-min, heapify up/down) sebagai
  Priority Queue permintaan. Kunci: (Critical=1, High=2, Normal=3, waktu masuk,
  id). Bangun dari data database.
- Graph adjacency list berisi tuple (tetangga, bobot) dan Dijkstra buatan
  sendiri dengan MinHeap, visited set, relaksasi, dan rekonstruksi jalur.
  Gunakan graf jalan contoh. Dipakai untuk ETA dan rute saat mode demo.
- Dictionary bawaan untuk akses data berdasarkan ID (jangan disebut hash table
  buatan sendiri), list untuk rute dan daftar, sorting untuk ETA dan riwayat,
  linear search untuk pencarian berdasarkan kriteria.
- Jangan menambah Queue FIFO, linked list, stack, atau tree tanpa kebutuhan.
DILARANG menampilkan kata Graph, Dijkstra, Priority Queue, Heap, Hash, Set,
atau teori struktur data di antarmuka website.

FASE 5 - PETA
Google Maps JavaScript API untuk peta, Google Routes API (dipanggil dari server)
untuk rute jalan nyata dan ETA. Pisahkan key browser dan key server. Jika key
belum ada atau API gagal, pakai mode demo: rute dari Dijkstra pada graf contoh,
ditampilkan dengan Leaflet + OpenStreetMap (sertakan atribusi), berlabel "Rute
simulasi". Jangan menampilkan hasil Google di peta non-Google. Routes API dan
Dijkstra adalah dua mekanisme berbeda.

DESAIN
Dashboard terang: warm white, sidebar deep navy, coral red untuk tindakan
darurat, amber aksen, teal pendukung, soft blue dan slate gray sekunder.
Konsisten, responsif (desktop, tablet, mobile), tidak seperti template admin
generik. Landing page lebih ekspresif daripada dashboard.

FASE 6 - PENGUJIAN
Tulis dan jalankan test: tidak ada ambulans tersedia, ambulans sedang dipakai,
rute tidak ditemukan, Google API gagal, dua prioritas sama, tidak ada
permintaan, misi selesai, urutan MinHeap, hasil Dijkstra. Lalu uji alur lengkap:
buat permintaan, prioritas, pilih ambulans, rute, tracking, selesai, riwayat.
Cek semua halaman dan tombol, tidak boleh ada tombol kosong. Buat README cara
instalasi dan menjalankan.

LAPORAN AKHIR (wajib)
A. Fitur yang sudah berfungsi dan cara mengujinya.
B. Yang belum selesai, masih dummy, atau bermasalah. Jujur.
C. Hasil test (jumlah lulus/gagal dan perintahnya).
D. Daftar file penting dan fungsinya, termasuk lokasi tiap struktur data.
E. Konfigurasi manual yang harus kulakukan, dipisah "sekarang" dan "nanti".
   Untuk tiap item: apa, mengapa, langkah dan menu yang dibuka, nilai yang
   disalin, file tempat mengisinya, cara memeriksa berhasil, dan peringatan
   keamanannya. Jangan minta aku mengirim password atau key ke chat.
F. Perintah untuk menjalankan aplikasi dari awal.