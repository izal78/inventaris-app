# Sistem Inventaris

Aplikasi web sederhana untuk mengelola data produk dan stok. Dibangun dengan
**FastAPI** (backend RESTful API), **SQLite** (penyimpanan data), antarmuka web
**HTML/CSS/JavaScript** murni, dan dibungkus dengan **Docker**.

## Identitas Mahasiswa

| | |
|---|---|
| Nama | *(isi nama lengkap)* |
| NIM | *(isi NIM)* |
| Kelas | *(isi kelas)* |

## Tautan

- **Repositori GitHub:** *(isi tautan repositori)*
- **Video Tutorial (Google Drive):** *(isi tautan video)*

## Fitur

- Tambah, lihat, ubah, dan hapus produk
- Pencarian berdasarkan nama atau SKU, serta filter berdasarkan kategori
- Penambahan dan pengurangan stok (stok keluar tidak boleh melebihi stok tersedia)
- Ringkasan: total produk, total unit stok, nilai inventaris (Rp), dan jumlah produk stok menipis
- Pesan error yang jelas di formulir dan notifikasi

## Teknologi

| Lapisan | Teknologi |
|---|---|
| Backend / API | Python 3.13, FastAPI, Pydantic |
| Penyimpanan | SQLite (`sqlite3` bawaan Python) |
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
│   ├── main.py          # Endpoint REST dan pembuatan aplikasi FastAPI
│   ├── models.py        # Model domain (OOP)
│   ├── repository.py    # Penyimpanan SQLite
│   ├── schemas.py       # Skema request JSON
│   └── service.py       # Logika bisnis
├── static/
│   ├── index.html       # Halaman utama
│   ├── style.css        # Gaya tampilan
│   └── app.js           # Logika frontend dan pemanggilan API
├── tests/
│   ├── conftest.py
│   └── test_api.py      # 22 pengujian skenario normal, gagal, dan dokumentasi
├── Dockerfile
├── .dockerignore
├── requirements.txt
└── requirements-dev.txt
```

## Cara Menjalankan (Lokal)

Membutuhkan Python 3.11 atau lebih baru.

```bash
# 1. Buat dan aktifkan virtual environment
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

# 2. Pasang dependensi
pip install -r requirements-dev.txt

# 3. Jalankan server
uvicorn app.main:app --reload --port 8000
```

Buka **http://localhost:8000** di browser. Dokumentasi interaktif API tersedia di **http://localhost:8000/docs**.

Database default disimpan di `data/inventory.db`. Lokasinya dapat diubah lewat variabel `DATABASE_PATH`.

## Cara Menjalankan dengan Docker

```bash
# Build image
docker build -t inventaris-app .

# Jalankan container (data disimpan di volume bernama "inventaris-data")
docker run -d --name inventaris -p 8000:8000 -v inventaris-data:/app/data inventaris-app

# Cek status
docker ps
curl http://localhost:8000/api/health

# Hentikan dan hapus container
docker stop inventaris && docker rm inventaris
```

Setelah container berjalan, buka **http://localhost:8000**.

## Dokumentasi API

Semua respons berbentuk JSON. Endpoint berada di bawah prefix `/api`.

| Method | Endpoint | Keterangan | Status sukses |
|---|---|---|---|
| GET | `/api/health` | Cek server dan koneksi database (503 jika database bermasalah) | 200 / 503 |
| GET | `/api/summary` | Ringkasan inventaris | 200 |
| GET | `/api/categories` | Daftar kategori | 200 |
| GET | `/api/products?search=&category=` | Daftar produk (dapat difilter) | 200 |
| POST | `/api/products` | Tambah produk | 201 |
| GET | `/api/products/{id}` | Detail produk | 200 |
| PUT | `/api/products/{id}` | Ubah produk (kirim field yang ingin diubah) | 200 |
| DELETE | `/api/products/{id}` | Hapus produk | 204 |
| POST | `/api/products/{id}/stock` | Ubah stok, `{"change": 5}` masuk, `{"change": -2}` keluar | 200 |

Contoh permintaan:

```bash
curl -X POST http://localhost:8000/api/products \
  -H "Content-Type: application/json" \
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
| 400 | `validation_error` | Input kosong, tipe data salah, field wajib hilang, harga atau stok negatif, JSON rusak |
| 404 | `not_found` | Produk atau endpoint tidak ditemukan |
| 409 | `conflict` | SKU sudah dipakai |
| 409 | `insufficient_stock` | Stok keluar melebihi stok tersedia |
| 500 | `internal_error` | Kesalahan tak terduga. Detail teknis hanya dicatat di log server, tidak ditampilkan ke klien |

## Pengujian

```bash
pytest -v
```

Pengujian mencakup skenario normal (CRUD, pencarian, filter, ringkasan, stok) dan skenario gagal (SKU duplikat, input kosong, tipe data salah, JSON rusak, produk tidak ditemukan, stok kurang, error tak terduga).

## Catatan Pengembangan

- Harga disimpan sebagai bilangan bulat dalam Rupiah untuk menghindari kesalahan pembulatan pada angka desimal.
- SKU otomatis diubah menjadi huruf besar dan dicek keunikannya.
- Produk dianggap **stok menipis** jika stoknya kurang dari atau sama dengan 5.
