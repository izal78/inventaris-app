# Sistem Inventaris

Aplikasi web sederhana untuk mengelola data produk dan stok. Dibangun dengan
**FastAPI** (backend RESTful API), **SQLite** (penyimpanan data), antarmuka web
**HTML/CSS/JavaScript** murni, dan dibungkus dengan **Docker**.

## Identitas Mahasiswa

| | |
|---|---|
| Nama | Aprizal |
| NPM | 2371020057 |
| Kelas | 7C |
| klompok kompre | 4 |

## Tautan

- **Repositori GitHub:** *([isi tautan repositori](https://github.com/izal78/inventaris-app))*
- **Video Tutorial (Google Drive):** *((https://drive.google.com/drive/folders/1AuTA0VsZhJ48d5mcDInHfUPlc4PlNe80?usp=sharing))*

## Fitur

- Tambah, lihat, ubah, dan hapus produk
- Pencarian berdasarkan nama atau SKU, serta filter berdasarkan kategori
- Penambahan dan pengurangan stok (stok keluar tidak boleh melebihi stok tersedia)
- Ringkasan: total produk, total unit stok, nilai inventaris (Rp), dan jumlah produk stok menipis
- Pesan error yang jelas di formulir dan notifikasi
- **Login** dengan token JWT dan password yang di-hash menggunakan bcrypt
- **Otorisasi berbasis peran:** admin mengelola produk dan pengguna, staf hanya membaca dan mengubah stok
- **Audit stok:** setiap perubahan stok mencatat pengguna, jumlah perubahan, dan sisa stok
- **Header keamanan HTTP:** Content-Security-Policy, X-Frame-Options, dan X-Content-Type-Options

## Teknologi

| Lapisan | Teknologi |
|---|---|
| Backend / API | Python 3.13, FastAPI, Pydantic |
| Penyimpanan | SQLite (`sqlite3` bawaan Python) |
| Autentikasi | JWT (PyJWT), bcrypt untuk hashing password |
| Frontend | HTML, CSS, JavaScript (tanpa framework) |
| Pengujian | pytest, httpx (TestClient) |
| Container | Docker |

## Arsitektur

```
Browser (HTML/CSS/JS)
        │  fetch() JSON
        ▼
FastAPI  ──  app/main.py        : endpoint REST, validasi input, status code
        │
        ▼
Service  ──  app/service.py     : aturan bisnis (SKU unik, stok tidak negatif)
        │
        ▼
Repository ── app/repository.py : kontrak ProductRepository (abstrak)
        │                          └─ SQLiteProductRepository (implementasi)
        ▼
Model    ──  app/models.py      : Entity → Product (encapsulation + validasi)
```

### Penerapan OOP

- **Encapsulation:** atribut `Product` (`_name`, `_price`, `_stock`, dan lainnya) bersifat privat dan hanya dapat diubah lewat *property* yang memvalidasi data. Contohnya, `price` menolak nilai negatif dan `reduce_stock()` menolak pengurangan melebihi stok.
- **Inheritance:** `Product` mewarisi `Entity` yang menyediakan `id` dan `created_at`.
- **Polymorphism:** `SQLiteProductRepository` mengimplementasikan kontrak abstrak `ProductRepository`, sehingga penyimpanan dapat diganti tanpa mengubah service.

## Struktur Folder

```
inventaris-app/
├── app/
│   ├── config.py        # Konfigurasi dari environment variable
│   ├── errors.py        # Exception khusus beserta HTTP status code-nya
│   ├── handlers.py      # Penanganan error terpusat (JSON konsisten)
│   ├── main.py          # Endpoint REST, autentikasi, dan header keamanan
│   ├── models.py        # Model domain: Entity, Product, User, StockMovement
│   ├── repository.py    # Penyimpanan SQLite (produk, pengguna, riwayat stok)
│   ├── schemas.py       # Skema request dan respons JSON
│   ├── security.py      # Hashing bcrypt dan token JWT
│   └── service.py       # Logika bisnis dan autentikasi
├── static/
│   ├── index.html       # Halaman utama
│   ├── style.css        # Gaya tampilan
│   └── app.js           # Logika frontend dan pemanggilan API
├── tests/
│   ├── conftest.py
│   ├── test_api.py      # Pengujian fungsional dan error: skenario normal, gagal, autentikasi, dan dokumentasi
├── Dockerfile
├── .dockerignore
├── requirements.txt
└── requirements-dev.txt
```

## Autentikasi dan Peran

| Peran | Yang bisa dilakukan |
|---|---|
| **admin** | Semua fitur: tambah, ubah, dan hapus produk; kelola pengguna; lihat riwayat stok |
| **staff** | Melihat produk dan ringkasan, serta mengubah stok (tercatat atas namanya) |

Admin pertama dibuat otomatis saat aplikasi pertama kali dijalankan, dengan username dari `ADMIN_USERNAME` dan password dari `ADMIN_PASSWORD`. Admin lain atau staf dibuat oleh admin lewat `POST /api/users`.

### Variabel lingkungan

| Variabel | Wajib | Keterangan |
|---|---|---|
| `SECRET_KEY` | Ya di produksi | Kunci penandatangan token. Jika kosong, dibuat acak setiap kali aplikasi dinyalakan, sehingga semua login harus diulang |
| `ADMIN_USERNAME` | Tidak | Username admin pertama. Default `admin` |
| `ADMIN_PASSWORD` | Ya di produksi | Password admin pertama. Hanya dipakai saat database belum punya pengguna. Jika kosong, password sementara dicetak di log saat startup |
| `TOKEN_EXPIRE_MINUTES` | Tidak | Masa berlaku token. Default `60` |
| `DATABASE_PATH` | Tidak | Lokasi file SQLite. Default `data/inventory.db` |

Contoh cara login dengan curl:

```bash
curl -X POST http://localhost:8000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username": "admin", "password": "PASSWORD_ANDA"}'
```

Salin nilai `access_token` dari respons, lalu kirim di header `Authorization: Bearer <token>` untuk endpoint lain.

## Cara Menjalankan (Lokal)

Membutuhkan Python 3.11 atau lebih baru.

```bash
# 1. Buat dan aktifkan virtual environment
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

# 2. Pasang dependensi
pip install -r requirements-dev.txt

# 3. Jalankan server (atur password admin pertama)
ADMIN_PASSWORD="admin-rahasia-123" uvicorn app.main:app --reload --port 8000
```

Di Windows PowerShell, atur variabel dengan `$env:ADMIN_PASSWORD="admin-rahasia-123"` sebelum menjalankan `uvicorn`.

Buka **http://localhost:8000** di browser. Dokumentasi interaktif API tersedia di **http://localhost:8000/docs**.

Database default disimpan di `data/inventory.db`. Lokasinya dapat diubah lewat variabel `DATABASE_PATH`.

## Cara Menjalankan dengan Docker

```bash
# Build image
docker build -t inventaris-app .

# Jalankan container (data disimpan di volume bernama "inventaris-data")
docker run -d --name inventaris -p 8000:8000 \
  -e SECRET_KEY="ganti-dengan-kunci-acak-panjang" \
  -e ADMIN_PASSWORD="admin-rahasia-123" \
  -v inventaris-data:/app/data inventaris-app

# Cek status
docker ps
curl http://localhost:8000/api/health

# Hentikan dan hapus container
docker stop inventaris && docker rm inventaris
```

Setelah container berjalan, buka **http://localhost:8000** dan masuk dengan username `admin` dan password dari `ADMIN_PASSWORD`.

Catatan: `ADMIN_PASSWORD` hanya berpengaruh saat database belum punya pengguna. Jika ingin mengganti password admin di volume yang sudah ada, hapus volume dengan `docker volume rm inventaris-data`, lalu jalankan ulang container. Data produk juga ikut terhapus.

## Dokumentasi API

Semua respons berbentuk JSON. Endpoint berada di bawah prefix `/api`. Kolom **Akses** menunjukkan peran yang boleh memakai endpoint tersebut.

| Method | Endpoint | Akses | Keterangan | Status sukses |
|---|---|---|---|---|
| GET | `/api/health` | Publik | Cek server dan koneksi database | 200 / 503 |
| POST | `/api/auth/login` | Publik | Login, mengembalikan token | 200 |
| GET | `/api/auth/me` | Login | Data pengguna yang sedang login | 200 |
| GET | `/api/users` | Admin | Daftar pengguna | 200 |
| POST | `/api/users` | Admin | Buat pengguna baru (`role`: `admin` atau `staff`) | 201 |
| GET | `/api/summary` | Login | Ringkasan inventaris | 200 |
| GET | `/api/categories` | Login | Daftar kategori | 200 |
| GET | `/api/products?search=&category=` | Login | Daftar produk (dapat difilter) | 200 |
| GET | `/api/products/{id}` | Login | Detail produk | 200 |
| POST | `/api/products` | Admin | Tambah produk | 201 |
| PUT | `/api/products/{id}` | Admin | Ubah produk | 200 |
| DELETE | `/api/products/{id}` | Admin | Hapus produk | 204 |
| POST | `/api/products/{id}/stock` | Login | Ubah stok, `{"change": 5}` masuk, `{"change": -2}` keluar. Tercatat atas nama pengguna | 200 |
| GET | `/api/products/{id}/movements` | Admin | Riwayat perubahan stok | 200 |

Contoh permintaan:

```bash
curl -X POST http://localhost:8000/api/products \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer TOKEN_ANDA" \
  -d '{"name": "Kopi Arabika", "sku": "KP-001", "price": 85000, "stock": 10, "category": "Minuman"}'
```

### Format Error

Setiap error memakai format yang sama:

```json
{
  "error": {
    "type": "conflict",
    "message": "SKU 'KP-001' sudah digunakan.",
    "status": 409
  }
}
```

| Status | `type` | Kapan terjadi |
|---|---|---|
| 400 | `validation_error` | Input kosong, tipe data salah, field wajib hilang, harga atau stok negatif, password terlalu pendek, JSON rusak |
| 401 | `unauthorized` | Belum login, username atau password salah, token tidak valid, atau sesi sudah berakhir |
| 403 | `forbidden` | Sudah login, tetapi peran tidak punya izin untuk tindakan ini |
| 404 | `not_found` | Produk atau endpoint tidak ditemukan |
| 409 | `conflict` | SKU atau username sudah dipakai |
| 409 | `insufficient_stock` | Stok keluar melebihi stok tersedia |
| 500 | `internal_error` | Kesalahan tak terduga. Detail teknis hanya dicatat di log server, tidak ditampilkan ke klien |

## Pengujian

```bash
pytest -v
```

Pengujian mencakup login, token kedaluwarsa, pembatasan peran admin dan staf, riwayat stok, dan penyimpanan password dalam bentuk hash.

Pengujian mencakup skenario normal (CRUD, pencarian, filter, ringkasan, stok) dan skenario gagal (SKU duplikat, input kosong, tipe data salah, JSON rusak, produk tidak ditemukan, stok kurang, error tak terduga).

## Catatan Pengembangan

- Harga disimpan sebagai bilangan bulat dalam Rupiah untuk menghindari kesalahan pembulatan pada angka desimal.
- SKU otomatis diubah menjadi huruf besar dan dicek keunikannya.
- Produk dianggap **stok menipis** jika stoknya kurang dari atau sama dengan 5.
