"""MEMBER 2 - Chargers table."""
import pymysql

from models.db import execute, fetch_all, fetch_one
from utils import BusinessError, to_decimal_str

STATUSES = ["Available", "Occupied", "Maintenance", "Inactive"]
TYPES = ["AC", "DC Fast"]


def list_for_station(station_id):
    return fetch_all("SELECT * FROM Chargers WHERE station_id=%s ORDER BY charger_code", (station_id,))


def list_all(station_id=None, status=""):
    return fetch_all("""
        SELECT c.*, s.station_name, s.city FROM Chargers c JOIN Stations s ON s.station_id=c.station_id
         WHERE (%s IS NULL OR c.station_id=%s) AND (%s='' OR c.status=%s)
         ORDER BY s.station_name, c.charger_code""", (station_id, station_id, status, status))


def get(charger_id):
    return fetch_one("SELECT c.*, s.station_name, s.status AS station_status FROM Chargers c "
                     "JOIN Stations s ON s.station_id=c.station_id WHERE c.charger_id=%s", (charger_id,))


def _validate(station_id, code, ctype, power, status):
    if not fetch_one("SELECT 1 FROM Stations WHERE station_id=%s", (station_id,)):
        raise BusinessError("Please choose a valid station.")
    if not code:
        raise BusinessError("Charger code is required.")
    if ctype not in TYPES or status not in STATUSES:
        raise BusinessError("Invalid charger type or status.")
    return to_decimal_str(power, "Power (kW)", maximum=500)


def create(station_id, code, ctype, power, status):
    power = _validate(station_id, code, ctype, power, status)
    try:
        return execute("INSERT INTO Chargers (station_id, charger_code, charger_type, power_kw, status) "
                       "VALUES (%s,%s,%s,%s,%s)", (station_id, code, ctype, power, status))
    except pymysql.err.IntegrityError:
        raise BusinessError("This charger code already exists at that station.")


def update(charger_id, station_id, code, ctype, power, status):
    power = _validate(station_id, code, ctype, power, status)
    try:
        execute("UPDATE Chargers SET station_id=%s, charger_code=%s, charger_type=%s, power_kw=%s WHERE charger_id=%s",
                (station_id, code, ctype, power, charger_id))
    except pymysql.err.IntegrityError:
        raise BusinessError("This charger code already exists at that station.")
    set_status(charger_id, status)


def set_status(charger_id, status):
    if status not in STATUSES:
        raise BusinessError("Invalid charger status.")
    row = get(charger_id)
    if not row:
        raise BusinessError("Charger not found.")
    if status == "Available":
        open_m = fetch_one("SELECT COUNT(*) AS n FROM Maintenance_Records WHERE charger_id=%s AND status<>'Completed'",
                           (charger_id,))["n"]
        if open_m:
            raise BusinessError("Complete the open maintenance record before making this charger available.")
        live = fetch_one("SELECT COUNT(*) AS n FROM Charging_Sessions cs JOIN Reservations r ON r.reservation_id=cs.reservation_id "
                         "WHERE r.charger_id=%s AND cs.status='In Progress'", (charger_id,))["n"]
        if live:
            raise BusinessError("A charging session is in progress on this charger.")
    execute("UPDATE Chargers SET status=%s WHERE charger_id=%s", (status, charger_id))
