from datetime import date

from flask import current_app, session
from flask_wtf import FlaskForm
from wtforms import (
    DateField,
    PasswordField,
    SelectField,
    StringField,
    SubmitField,
    TextAreaField,
)
from wtforms.validators import (
    DataRequired,
    Email,
    EqualTo,
    Length,
    Optional,
    Regexp,
    ValidationError,
)


class DaftarForm(FlaskForm):
    username = StringField(
        "Username",
        validators=[
            DataRequired(message="Username wajib diisi."),
            Length(min=3, max=20, message="Username harus terdiri dari 3-20 karakter."),
            Regexp(
                r"^[A-Za-z0-9_]+$",
                message="Username hanya boleh berisi huruf, angka, dan underscore (_).",
            ),
        ],
    )
    email = StringField(
        "Email",
        validators=[
            DataRequired(message="Email wajib diisi."),
            Email(message="Masukkan alamat email yang valid."),
        ],
    )
    password = PasswordField(
        "Password",
        validators=[
            DataRequired(message="Password wajib diisi."),
            Length(min=8, message="Password minimal 8 karakter."),
        ],
    )
    konfirmasi_password = PasswordField(
        "Konfirmasi Password",
        validators=[
            DataRequired(message="Konfirmasi password wajib diisi."),
            EqualTo("password", message="Konfirmasi password tidak cocok dengan password."),
        ],
    )
    submit = SubmitField("Daftar Akun")

    def validate_username(self, field):
        # Cek duplikasi username secara case-insensitive agar tidak ada akun ganda
        users = current_app.config["DATA"]["users"]
        target = field.data.strip().lower()
        if any(u["username"].lower() == target for u in users):
            raise ValidationError("Username sudah digunakan. Silakan pilih username lain.")


class MasukForm(FlaskForm):
    username = StringField(
        "Username atau Email",
        validators=[DataRequired(message="Username atau email wajib diisi.")],
    )
    password = PasswordField(
        "Password",
        validators=[DataRequired(message="Password wajib diisi.")],
    )
    submit = SubmitField("Masuk")


class TugasForm(FlaskForm):
    judul = StringField(
        "Judul Tugas",
        validators=[
            DataRequired(message="Judul tugas wajib diisi."),
            Length(min=3, max=80, message="Judul tugas harus 3-80 karakter."),
        ],
    )
    deskripsi = TextAreaField(
        "Deskripsi",
        validators=[
            Optional(),
            Length(max=500, message="Deskripsi maksimal 500 karakter."),
        ],
    )
    deadline = DateField(
        "Deadline",
        format="%Y-%m-%d",
        validators=[DataRequired(message="Tanggal deadline wajib diisi.")],
    )
    prioritas = SelectField(
        "Prioritas",
        choices=[
            ("rendah", "Rendah"),
            ("sedang", "Sedang"),
            ("tinggi", "Tinggi"),
        ],
        validators=[DataRequired(message="Prioritas wajib dipilih.")],
    )
    kategori = SelectField(
        "Kategori",
        choices=[
            ("kuliah", "Kuliah"),
            ("kerja", "Kerja"),
            ("pribadi", "Pribadi"),
        ],
        validators=[DataRequired(message="Kategori wajib dipilih.")],
    )
    grup_id = SelectField(
        "Penugasan Grup (Opsional)",
        choices=[],
        validators=[Optional()],
    )
    submit = SubmitField("Simpan Tugas")

    def validate_deadline(self, field):
        if field.data and field.data < date.today():
            raise ValidationError("Deadline tidak boleh berada di masa lalu.")


class GrupForm(FlaskForm):
    nama = StringField(
        "Nama Grup",
        validators=[
            DataRequired(message="Nama grup wajib diisi."),
            Length(min=3, max=40, message="Nama grup harus 3-40 karakter."),
        ],
    )
    deskripsi = TextAreaField(
        "Deskripsi Grup",
        validators=[
            Optional(),
            Length(max=300, message="Deskripsi grup maksimal 300 karakter."),
        ],
    )
    submit = SubmitField("Buat Grup")


class GabungGrupForm(FlaskForm):
    kode = StringField(
        "Kode Undangan",
        filters=[lambda val: val.strip() if val else val],
        validators=[
            DataRequired(message="Kode undangan wajib diisi."),
            Regexp(
                r"^[A-Z0-9]{6}$",
                message="Kode undangan harus 6 karakter huruf kapital atau angka.",
            ),
        ],
    )
    submit = SubmitField("Gabung ke Grup")

    def validate_kode(self, field):
        grups = current_app.config["DATA"]["grups"]
        grup = next((g for g in grups if g["kode"] == field.data), None)
        if not grup:
            raise ValidationError("Kode undangan tidak ditemukan.")

        user_id = session.get("user_id")
        if user_id in grup["anggota_ids"]:
            raise ValidationError("Anda sudah terdaftar sebagai anggota grup ini.")

