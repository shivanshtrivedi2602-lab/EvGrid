import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    SECRET_KEY = os.environ.get("EVGRID_SECRET", "change-this-secret-key-before-deploying")
    DB_HOST = os.environ.get("EVGRID_DB_HOST", "localhost")
    DB_PORT = int(os.environ.get("EVGRID_DB_PORT", "3306"))
    DB_USER = os.environ.get("EVGRID_DB_USER", "root")
    DB_PASSWORD = os.environ.get("EVGRID_DB_PASSWORD", "")
    DB_NAME = os.environ.get("EVGRID_DB_NAME", "evgrid")
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    MAX_RESERVATION_HOURS = 4
    MAX_SESSION_KWH = 200
