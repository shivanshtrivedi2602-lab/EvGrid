"""MEMBER 2 - Stations table."""
import pymysql

from models.db import execute, fetch_all, fetch_one
from utils import BusinessError

STATUSES = ["Active", "Inactive", "Maintenance"]


def list_stations(search="", city=""):
    return fetch_all("""
        SELECT s.*, COUNT(c.charger_id) AS total_chargers,
               COALESCE(SUM(c.status='Available'),0) AS available_chargers
          FROM Stations s LEFT JOIN Chargers c ON c.station_id=s.station_id
         WHERE s.station_name LIKE %s AND (%s='' OR s.city=%s)
         GROUP BY s.station_id ORDER BY s.city, s.station_name
    """, (f"%{search}%", city, city))


def cities():
    return [r["city"] for r in fetch_all("SELECT DISTINCT city FROM Stations ORDER BY city")]


def get(station_id):
    return fetch_one("""
        SELECT s.*, COUNT(c.charger_id) AS total_chargers,
               COALESCE(SUM(c.status='Available'),0) AS available_chargers
          FROM Stations s LEFT JOIN Chargers c ON c.station_id=s.station_id
         WHERE s.station_id=%s GROUP BY s.station_id""", (station_id,))


def _validate(name, address, city, status):
    if not name or not address or not city:
        raise BusinessError("Station name, address and city are required.")
    if status not in STATUSES:
        raise BusinessError("Invalid station status.")


def create(name, address, city, status):
    _validate(name, address, city, status)
    try:
        return execute("INSERT INTO Stations (station_name, address, city, status) VALUES (%s,%s,%s,%s)",
                       (name, address, city, status))
    except pymysql.err.IntegrityError:
        raise BusinessError("A station with this name already exists in that city.")


def update(station_id, name, address, city, status):
    _validate(name, address, city, status)
    try:
        execute("UPDATE Stations SET station_name=%s, address=%s, city=%s, status=%s WHERE station_id=%s",
                (name, address, city, status, station_id))
    except pymysql.err.IntegrityError:
        raise BusinessError("A station with this name already exists in that city.")


def set_status(station_id, status):
    if status not in STATUSES:
        raise BusinessError("Invalid station status.")
    execute("UPDATE Stations SET status=%s WHERE station_id=%s", (status, station_id))


def delete(station_id):
    n = fetch_one("SELECT COUNT(*) AS n FROM Chargers WHERE station_id=%s", (station_id,))["n"]
    if n:
        raise BusinessError(f"Cannot delete: this station still has {n} charger(s). Remove or move them first.")
    execute("DELETE FROM Stations WHERE station_id=%s", (station_id,))
