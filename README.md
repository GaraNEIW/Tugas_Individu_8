# TimeSync

Aplikasi web **To-Do List & Manajemen Waktu** berbasis Flask untuk mahasiswa yang juga bekerja. Pengguna mengelola tugas pribadi (`kuliah`, `kerja`, `pribadi`) dan berkolaborasi dalam **grup** lewat kode undangan 6 karakter.

## Fitur Tugas Individu 8

| Checklist | Implementasi |
| :--- | :--- |
| Login & logout session, password ter-hash | `/masuk`, `/keluar` (POST + CSRF), `werkzeug.security`, `session.clear()` saat login & logout |
| RBAC minimal 2 peran | Peran `admin` dan `pelanggan`; decorator `@login_required` + `@role_required("admin")`; peran tidak sesuai -> `403` |
| Autentikasi JWT | `POST /api/login`, lalu `GET /api/profil`, `GET /api/tugas`, `GET /api/admin/users` (khusus admin) dengan `@jwt_required()` |
| Environment variable | `config.py` + `python-dotenv`; `.env` ada di `.gitignore`; contoh di `.env.example`; aplikasi menolak start jika secret kosong |
| Deployment cloud | Vercel (HTTPS otomatis), lihat panduan di bawah |

Keamanan tambahan: cookie `HttpOnly`, `Secure` (production), `SameSite=Lax`; pesan login gagal selalu sama; peran dibaca dari data server (bukan dari cookie); registrasi publik selalu menjadi `pelanggan`.

## Akun Uji

| Peran | Username | Password |
| :--- | :--- | :--- |
| admin | `admin` | `admin12345` |
| pelanggan | `andi_mhs` | `password123` |
| pelanggan | `budi_kerja` | `password123` |

## Menjalankan Lokal

```bash
python -m venv venv
source venv/bin/activate        # Windows: .\venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env            # Windows: copy .env.example .env
python -c "import secrets; print(secrets.token_hex(32))"   # jalankan 2x, isi SECRET_KEY & JWT_SECRET_KEY di .env
python app.py
```

Buka `http://127.0.0.1:5000`.

## Mencoba API JWT

```bash
# 1. Login, dapatkan token
curl -X POST https://NAMA-APP.vercel.app/api/login \
  -H "Content-Type: application/json" \
  -d '{"username":"andi_mhs","password":"password123"}'

# 2. Akses endpoint terlindungi
curl https://NAMA-APP.vercel.app/api/profil -H "Authorization: Bearer <access_token>"
```

| Kondisi | Status |
| :--- | :--- |
| Tanpa token | `401` |
| Token rusak | `422` |
| Token kedaluwarsa | `401` |
| Token pelanggan ke `/api/admin/users` | `403` |
| Token valid | `200` |

## Deploy ke Vercel

1. Push project ke GitHub (pastikan `.env` tidak ikut ter-commit).
2. Di vercel.com pilih **Add New > Project**, impor repository. Framework terdeteksi otomatis sebagai Flask (`app.py` berisi variabel `app`), tanpa build command khusus.
3. Pada **Environment Variables** tambahkan `SECRET_KEY` dan `JWT_SECRET_KEY` (nilai acak panjang). Jangan isi `FLASK_DEBUG`.
4. Klik **Deploy**, lalu akses `https://NAMA-APP.vercel.app`.

Catatan Vercel: file statis disajikan dari folder `public/` (CDN), bukan `static/`. Python 3.13 diatur lewat `.python-version`.

## Batasan Data

Data user/grup/tugas masih disimpan **di memori** (seperti Tugas 7). Di Vercel (serverless), memori tidak dijamin menetap antar request, sehingga data baru (registrasi, tugas baru) dapat hilang kapan saja. Akun uji bawaan selalu tersedia. Pada pertemuan 14 data dipindahkan ke database (PostgreSQL).
