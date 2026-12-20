import os
from datetime import timedelta

from dotenv import load_dotenv

load_dotenv()  # membaca file .env saat development lokal (diabaikan jika tidak ada)

_DEBUG = os.environ.get("FLASK_DEBUG") == "1"


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY")
    JWT_SECRET_KEY = os.environ.get("JWT_SECRET_KEY")
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=1)

    # Cookie session yang aman (Secure dimatikan hanya saat debug di http://localhost)
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SECURE = not _DEBUG
    SESSION_COOKIE_SAMESITE = "Lax"
