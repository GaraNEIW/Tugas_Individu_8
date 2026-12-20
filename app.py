import os
import random
import string
from datetime import date, timedelta
from functools import wraps
from urllib.parse import urlparse

from flask import (
    Flask,
    abort,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from flask_jwt_extended import (
    JWTManager,
    create_access_token,
    get_jwt,
    get_jwt_identity,
    jwt_required,
)
from flask_wtf.csrf import CSRFProtect
from werkzeug.security import check_password_hash, generate_password_hash

from config import Config
from forms import DaftarForm, GabungGrupForm, GrupForm, MasukForm, TugasForm

# Di Vercel, file statis disajikan dari folder public/ oleh CDN.
# static_url_path="" membuat URL yang sama berlaku saat dijalankan lokal.
app = Flask(__name__, static_folder="public", static_url_path="")
app.config.from_object(Config)

# Rahasia wajib datang dari environment variable (tidak ada nilai default)
for _key in ("SECRET_KEY", "JWT_SECRET_KEY"):
    if not app.config.get(_key):
        raise RuntimeError(
            f"Environment variable {_key} belum diisi. "
            "Salin .env.example menjadi .env (lokal) atau isi di dashboard Vercel."
        )

# Mengaktifkan proteksi CSRF untuk seluruh form termasuk form aksi POST kecil
csrf = CSRFProtect(app)
jwt = JWTManager(app)


def init_seed_data():
    """Menyiapkan data awal di memori (2 user demo, 1 grup, dan beberapa tugas)."""
    today = date.today()
    users = [
        {
            "id": 1,
            "username": "andi_mhs",
            "email": "andi@kampus.ac.id",
            "password_hash": generate_password_hash("password123"),
            "role": "pelanggan",
        },
        {
            "id": 2,
            "username": "budi_kerja",
            "email": "budi@kantor.co.id",
            "password_hash": generate_password_hash("password123"),
            "role": "pelanggan",
        },
        {
            "id": 3,
            "username": "admin",
            "email": "admin@timesync.id",
            "password_hash": generate_password_hash("admin12345"),
            "role": "admin",
        },
    ]

    grups = [
        {
            "id": 1,
            "nama": "Kelompok Pemweb 7",
            "deskripsi": "Koordinasi tugas kuliah Pemrograman Web dan jadwal kerja paruh waktu.",
            "kode": "SYNC07",
            "pemilik_id": 1,
            "anggota_ids": [1],
        }
    ]

    tugas = [
        {
            "id": 1,
            "judul": "Submit Laporan Praktikum Flask Forms",
            "deskripsi": "Pastikan validasi CSRF dan pola PRG sudah diuji di browser.",
            "deadline": today,
            "prioritas": "tinggi",
            "kategori": "kuliah",
            "grup_id": 1,
            "pembuat_id": 1,
            "selesai": False,
            "diselesaikan_oleh": None,
        },
        {
            "id": 2,
            "judul": "Rekap Absensi Shift Malam",
            "deskripsi": "Kirim rekap jam kerja minggu ini ke supervisor sebelum jam 17.00.",
            "deadline": today + timedelta(days=2),
            "prioritas": "sedang",
            "kategori": "kerja",
            "grup_id": None,
            "pembuat_id": 1,
            "selesai": False,
            "diselesaikan_oleh": None,
        },
        {
            "id": 3,
            "judul": "Review Desain Wireframe Kelompok",
            "deskripsi": "Bahas pembagian halaman Bootstrap untuk presentasi minggu depan.",
            "deadline": today - timedelta(days=1),
            "prioritas": "tinggi",
            "kategori": "kuliah",
            "grup_id": 1,
            "pembuat_id": 1,
            "selesai": False,
            "diselesaikan_oleh": None,
        },
        {
            "id": 4,
            "judul": "Bayar Tagihan Kos Bulan Ini",
            "deskripsi": "Transfer sebelum tanggal jatuh tempo.",
            "deadline": today + timedelta(days=4),
            "prioritas": "rendah",
            "kategori": "pribadi",
            "grup_id": None,
            "pembuat_id": 1,
            "selesai": True,
            "diselesaikan_oleh": 1,
        },
        {
            "id": 5,
            "judul": "Siapkan Slide Presentasi Magang",
            "deskripsi": "Rangkum progres sprint minggu kedua.",
            "deadline": today + timedelta(days=1),
            "prioritas": "tinggi",
            "kategori": "kerja",
            "grup_id": None,
            "pembuat_id": 2,
            "selesai": False,
            "diselesaikan_oleh": None,
        },
    ]

    app.config["DATA"] = {
        "users": users,
        "grups": grups,
        "tugas": tugas,
        "next_ids": {"user": 4, "grup": 2, "tugas": 6},
    }


init_seed_data()


def get_data():
    return app.config["DATA"]


def get_current_user():
    user_id = session.get("user_id")
    if not user_id:
        return None
    return next((u for u in get_data()["users"] if u["id"] == user_id), None)


def get_user_map():
    return {u["id"]: u for u in get_data()["users"]}


def get_user_grups(user_id):
    return [g for g in get_data()["grups"] if user_id in g["anggota_ids"]]


def generate_kode_undangan():
    existing = {g["kode"] for g in get_data()["grups"]}
    chars = string.ascii_uppercase + string.digits
    while True:
        kode = "".join(random.choices(chars, k=6))
        if kode not in existing:
            return kode


def safe_redirect_target(fallback_endpoint):
    """Mencegah open redirect saat kembali ke halaman sebelumnya setelah POST."""
    ref = request.referrer
    if ref:
        parsed = urlparse(ref)
        if not parsed.netloc or parsed.netloc == request.host:
            return ref
    return url_for(fallback_endpoint)


def find_user(identifier):
    """Cari user berdasarkan username atau email (tidak peka huruf besar/kecil)."""
    identifier = (identifier or "").strip().lower()
    return next(
        (
            u
            for u in get_data()["users"]
            if u["username"].lower() == identifier or u["email"].lower() == identifier
        ),
        None,
    )


def get_visible_tasks(user):
    """Tugas pribadi milik user ditambah tugas dari grup yang diikutinya."""
    grup_ids = {g["id"] for g in get_user_grups(user["id"])}
    return [
        t
        for t in get_data()["tugas"]
        if (t["grup_id"] is None and t["pembuat_id"] == user["id"])
        or (t["grup_id"] in grup_ids)
    ]


def login_required(view_func):
    """Decorator buatan sendiri untuk melindungi route yang membutuhkan sesi login."""

    @wraps(view_func)
    def wrapped_view(*args, **kwargs):
        if not get_current_user():
            flash("Silakan masuk terlebih dahulu untuk mengakses halaman ini.", "warning")
            return redirect(url_for("masuk"))
        return view_func(*args, **kwargs)

    return wrapped_view


def role_required(*roles):
    """Otorisasi berbasis peran. Peran dibaca dari data user di server,
    bukan dari cookie, sehingga tidak bisa dimanipulasi. Letakkan di bawah
    @login_required. Peran tidak sesuai -> 403 Forbidden."""

    def decorator(view_func):
        @wraps(view_func)
        def wrapped_view(*args, **kwargs):
            user = get_current_user()
            if not user or user.get("role") not in roles:
                abort(403)
            return view_func(*args, **kwargs)

        return wrapped_view

    return decorator


@app.context_processor
def inject_globals():
    return {
        "current_user": get_current_user(),
        "today": date.today(),
    }


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/daftar", methods=["GET", "POST"])
def daftar():
    if get_current_user():
        return redirect(url_for("dashboard"))

    form = DaftarForm()
    if form.validate_on_submit():
        data = get_data()
        user_id = data["next_ids"]["user"]
        data["next_ids"]["user"] += 1

        data["users"].append(
            {
                "id": user_id,
                "username": form.username.data.strip(),
                "email": form.email.data.strip().lower(),
                "password_hash": generate_password_hash(form.password.data),
                "role": "pelanggan",  # registrasi publik selalu menjadi pelanggan
            }
        )
        flash("Akun berhasil dibuat. Silakan masuk dengan akun baru Anda.", "success")
        return redirect(url_for("masuk"))

    return render_template("daftar.html", form=form)


@app.route("/masuk", methods=["GET", "POST"])
def masuk():
    if get_current_user():
        return redirect(url_for("dashboard"))

    form = MasukForm()
    if form.validate_on_submit():
        user = find_user(form.username.data)

        if user and check_password_hash(user["password_hash"], form.password.data):
            session.clear()  # cegah session fixation
            session["user_id"] = user["id"]
            session["role"] = user["role"]
            flash(f"Selamat datang kembali, {user['username']}.", "success")
            if user["role"] == "admin":
                return redirect(url_for("admin_dashboard"))
            return redirect(url_for("dashboard"))

        flash("Username/email atau password salah.", "danger")
        return redirect(url_for("masuk"))

    return render_template("masuk.html", form=form)


@app.route("/keluar", methods=["POST"])
@login_required
def keluar():
    session.clear()
    flash("Anda telah keluar dari sesi.", "success")
    return redirect(url_for("index"))


@app.route("/dashboard")
@login_required
def dashboard():
    user = get_current_user()
    data = get_data()
    user_grups = get_user_grups(user["id"])
    grup_map = {g["id"]: g for g in user_grups}
    user_map = get_user_map()

    # Hanya tampilkan tugas pribadi milik user atau tugas dari grup yang diikuti
    visible_tasks = get_visible_tasks(user)

    total_tasks = len(visible_tasks)
    completed_tasks = sum(1 for t in visible_tasks if t["selesai"])
    progress_pct = round((completed_tasks / total_tasks) * 100) if total_tasks else 0

    active_filter = request.args.get("filter", "semua")
    today = date.today()

    if active_filter == "hari_ini":
        filtered_tasks = [t for t in visible_tasks if t["deadline"] == today]
    elif active_filter == "mendesak":
        filtered_tasks = [
            t
            for t in visible_tasks
            if not t["selesai"] and (t["prioritas"] == "tinggi" or t["deadline"] <= today)
        ]
    elif active_filter == "selesai":
        filtered_tasks = [t for t in visible_tasks if t["selesai"]]
    else:
        active_filter = "semua"
        filtered_tasks = visible_tasks

    filtered_tasks = sorted(filtered_tasks, key=lambda t: (t["selesai"], t["deadline"]))

    return render_template(
        "dashboard.html",
        tasks=filtered_tasks,
        grup_map=grup_map,
        user_map=user_map,
        active_filter=active_filter,
        total_tasks=total_tasks,
        completed_tasks=completed_tasks,
        progress_pct=progress_pct,
        user_grups=user_grups,
    )


@app.route("/tugas/baru", methods=["GET", "POST"])
@login_required
def tambah_tugas():
    user = get_current_user()
    user_grups = get_user_grups(user["id"])

    form = TugasForm()
    form.grup_id.choices = [("", "Pribadi (Tidak masuk grup)")] + [
        (str(g["id"]), g["nama"]) for g in user_grups
    ]

    if request.method == "GET":
        preset_grup = request.args.get("grup_id", "")
        if preset_grup and any(str(g["id"]) == preset_grup for g in user_grups):
            form.grup_id.data = preset_grup

    if form.validate_on_submit():
        raw_grup_id = form.grup_id.data
        grup_id = int(raw_grup_id) if raw_grup_id else None

        if grup_id is not None and not any(g["id"] == grup_id for g in user_grups):
            abort(403)

        data = get_data()
        tugas_id = data["next_ids"]["tugas"]
        data["next_ids"]["tugas"] += 1

        data["tugas"].append(
            {
                "id": tugas_id,
                "judul": form.judul.data.strip(),
                "deskripsi": (form.deskripsi.data or "").strip(),
                "deadline": form.deadline.data,
                "prioritas": form.prioritas.data,
                "kategori": form.kategori.data,
                "grup_id": grup_id,
                "pembuat_id": user["id"],
                "selesai": False,
                "diselesaikan_oleh": None,
            }
        )
        flash("Tugas baru berhasil ditambahkan.", "success")
        if grup_id is not None:
            return redirect(url_for("grup_detail", grup_id=grup_id))
        return redirect(url_for("dashboard"))

    return render_template("tugas_form.html", form=form)


@app.route("/tugas/<int:tugas_id>/selesai", methods=["POST"])
@login_required
def toggle_tugas(tugas_id):
    user = get_current_user()
    data = get_data()
    tugas = next((t for t in data["tugas"] if t["id"] == tugas_id), None)
    if not tugas:
        abort(404)

    if tugas["grup_id"] is None:
        if tugas["pembuat_id"] != user["id"]:
            abort(403)
    else:
        grup = next((g for g in data["grups"] if g["id"] == tugas["grup_id"]), None)
        if not grup or user["id"] not in grup["anggota_ids"]:
            abort(403)

    if tugas["selesai"]:
        tugas["selesai"] = False
        tugas["diselesaikan_oleh"] = None
        flash("Status tugas dikembalikan menjadi belum selesai.", "success")
    else:
        tugas["selesai"] = True
        tugas["diselesaikan_oleh"] = user["id"]
        flash("Tugas ditandai selesai.", "success")

    return redirect(safe_redirect_target("dashboard"))


@app.route("/tugas/<int:tugas_id>/hapus", methods=["POST"])
@login_required
def hapus_tugas(tugas_id):
    user = get_current_user()
    data = get_data()
    tugas = next((t for t in data["tugas"] if t["id"] == tugas_id), None)
    if not tugas:
        abort(404)

    # Hanya pembuat tugas atau pemilik grup yang berhak menghapus
    is_creator = tugas["pembuat_id"] == user["id"]
    is_group_owner = False
    if tugas["grup_id"] is not None:
        grup = next((g for g in data["grups"] if g["id"] == tugas["grup_id"]), None)
        is_group_owner = grup is not None and grup["pemilik_id"] == user["id"]

    is_admin = user.get("role") == "admin"

    if not (is_creator or is_group_owner or is_admin):
        abort(403)

    data["tugas"] = [t for t in data["tugas"] if t["id"] != tugas_id]
    flash("Tugas berhasil dihapus.", "success")
    return redirect(safe_redirect_target("dashboard"))


@app.route("/grup")
@login_required
def grup_list():
    user = get_current_user()
    data = get_data()
    user_grups = get_user_grups(user["id"])
    user_map = get_user_map()

    grup_cards = []
    for g in user_grups:
        g_tasks = [t for t in data["tugas"] if t["grup_id"] == g["id"]]
        total = len(g_tasks)
        done = sum(1 for t in g_tasks if t["selesai"])
        pct = round((done / total) * 100) if total else 0
        grup_cards.append(
            {
                "grup": g,
                "pemilik": user_map.get(g["pemilik_id"]),
                "total_tasks": total,
                "done_tasks": done,
                "progress_pct": pct,
            }
        )

    return render_template("grup_list.html", grup_cards=grup_cards)


@app.route("/grup/baru", methods=["GET", "POST"])
@login_required
def buat_grup():
    user = get_current_user()
    form = GrupForm()
    if form.validate_on_submit():
        data = get_data()
        grup_id = data["next_ids"]["grup"]
        data["next_ids"]["grup"] += 1
        kode = generate_kode_undangan()

        data["grups"].append(
            {
                "id": grup_id,
                "nama": form.nama.data.strip(),
                "deskripsi": (form.deskripsi.data or "").strip(),
                "kode": kode,
                "pemilik_id": user["id"],
                "anggota_ids": [user["id"]],
            }
        )
        flash(f"Grup berhasil dibuat. Kode undangan: {kode}", "success")
        return redirect(url_for("grup_detail", grup_id=grup_id))

    return render_template("grup_form.html", form=form)


@app.route("/grup/gabung", methods=["GET", "POST"])
@login_required
def gabung_grup():
    user = get_current_user()
    form = GabungGrupForm()
    if form.validate_on_submit():
        data = get_data()
        grup = next((g for g in data["grups"] if g["kode"] == form.kode.data), None)
        if not grup:
            abort(404)

        grup["anggota_ids"].append(user["id"])
        flash(f"Anda berhasil bergabung ke grup {grup['nama']}.", "success")
        return redirect(url_for("grup_detail", grup_id=grup["id"]))

    return render_template("gabung_grup.html", form=form)


@app.route("/grup/<int:grup_id>")
@login_required
def grup_detail(grup_id):
    user = get_current_user()
    data = get_data()
    grup = next((g for g in data["grups"] if g["id"] == grup_id), None)
    if not grup:
        abort(404)

    if user["id"] not in grup["anggota_ids"]:
        abort(403)

    user_map = get_user_map()
    anggota = [user_map[uid] for uid in grup["anggota_ids"] if uid in user_map]
    grup_tasks = [t for t in data["tugas"] if t["grup_id"] == grup_id]
    grup_tasks = sorted(grup_tasks, key=lambda t: (t["selesai"], t["deadline"]))

    total_tasks = len(grup_tasks)
    completed_tasks = sum(1 for t in grup_tasks if t["selesai"])
    progress_pct = round((completed_tasks / total_tasks) * 100) if total_tasks else 0

    return render_template(
        "grup_detail.html",
        grup=grup,
        anggota=anggota,
        tasks=grup_tasks,
        user_map=user_map,
        total_tasks=total_tasks,
        completed_tasks=completed_tasks,
        progress_pct=progress_pct,
    )


@app.route("/grup/<int:grup_id>/keluar", methods=["POST"])
@login_required
def keluar_grup(grup_id):
    user = get_current_user()
    data = get_data()
    grup = next((g for g in data["grups"] if g["id"] == grup_id), None)
    if not grup:
        abort(404)

    if user["id"] not in grup["anggota_ids"]:
        abort(403)

    if grup["pemilik_id"] == user["id"]:
        flash("Pemilik grup tidak dapat keluar dari grup yang dibuatnya.", "warning")
        return redirect(url_for("grup_detail", grup_id=grup_id))

    grup["anggota_ids"] = [uid for uid in grup["anggota_ids"] if uid != user["id"]]
    flash(f"Anda telah keluar dari grup {grup['nama']}.", "success")
    return redirect(url_for("grup_list"))


@app.route("/admin")
@login_required
@role_required("admin")
def admin_dashboard():
    data = get_data()
    user_map = get_user_map()
    grup_cards = []
    for g in data["grups"]:
        g_tasks = [t for t in data["tugas"] if t["grup_id"] == g["id"]]
        grup_cards.append(
            {
                "grup": g,
                "pemilik": user_map.get(g["pemilik_id"]),
                "jumlah_anggota": len(g["anggota_ids"]),
                "jumlah_tugas": len(g_tasks),
            }
        )
    semua_tugas = sorted(data["tugas"], key=lambda t: (t["selesai"], t["deadline"]))
    return render_template(
        "admin_dashboard.html",
        users=data["users"],
        grup_cards=grup_cards,
        tasks=semua_tugas,
        user_map=user_map,
        grup_map={g["id"]: g for g in data["grups"]},
        total_selesai=sum(1 for t in data["tugas"] if t["selesai"]),
    )


# ---------------------------------------------------------------------------
# REST API dengan autentikasi JWT
# ---------------------------------------------------------------------------
def serialize_tugas(t):
    return {
        "id": t["id"],
        "judul": t["judul"],
        "deskripsi": t["deskripsi"],
        "deadline": t["deadline"].isoformat(),
        "prioritas": t["prioritas"],
        "kategori": t["kategori"],
        "grup_id": t["grup_id"],
        "selesai": t["selesai"],
    }


def api_current_user():
    return find_user(get_jwt_identity())


@app.post("/api/login")
@csrf.exempt  # API memakai token Bearer, bukan cookie, sehingga CSRF tidak berlaku
def api_login():
    payload = request.get_json(silent=True) or {}
    user = find_user(payload.get("username"))
    if not user or not check_password_hash(user["password_hash"], payload.get("password", "")):
        return jsonify(msg="Username atau password salah"), 401
    token = create_access_token(
        identity=user["username"],
        additional_claims={"role": user["role"]},
    )
    return jsonify(access_token=token, token_type="Bearer", expires_in=3600)


@app.get("/api/profil")
@jwt_required()
def api_profil():
    user = api_current_user()
    if not user:
        return jsonify(msg="User tidak ditemukan"), 401
    return jsonify(
        id=user["id"],
        username=user["username"],
        email=user["email"],
        role=user["role"],
    )


@app.get("/api/tugas")
@jwt_required()
def api_tugas():
    user = api_current_user()
    if not user:
        return jsonify(msg="User tidak ditemukan"), 401
    tugas = sorted(get_visible_tasks(user), key=lambda t: (t["selesai"], t["deadline"]))
    return jsonify([serialize_tugas(t) for t in tugas])


@app.get("/api/admin/users")
@jwt_required()
def api_admin_users():
    # Otorisasi di server: peran dibaca dari claim token yang sudah ditandatangani
    if get_jwt().get("role") != "admin":
        return jsonify(msg="Hanya admin yang boleh mengakses endpoint ini"), 403
    return jsonify(
        [
            {"id": u["id"], "username": u["username"], "email": u["email"], "role": u["role"]}
            for u in get_data()["users"]
        ]
    )


@app.errorhandler(403)
def forbidden(_error):
    return render_template("403.html"), 403


if __name__ == "__main__":
    # Debug hanya menyala lewat environment variable (FLASK_DEBUG=1), tidak di production
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")

