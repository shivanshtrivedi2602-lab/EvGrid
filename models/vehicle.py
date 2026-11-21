"""MEMBER 1 - Vehicles table."""
import pymysql

from models.db import execute, fetch_all, fetch_one
from utils import BusinessError

TYPES = ["Car", "Bike", "Scooter", "Bus", "Other"]


def list_for_user(uid):
    return fetch_all("SELECT * FROM Vehicles WHERE user_id=%s ORDER BY vehicle_id DESC", (uid,))


def get_for_user(vid, uid):
    return fetch_one("SELECT * FROM Vehicles WHERE vehicle_id=%s AND user_id=%s", (vid, uid))


def _validate(name, model, reg, vtype):
    if not name or not model or not reg:
        raise BusinessError("Vehicle name, model and registration number are required.")
    if vtype not in TYPES:
        raise BusinessError("Invalid vehicle type.")


def create(uid, name, model, reg, vtype):
    _validate(name, model, reg, vtype)
    try:
        return execute("INSERT INTO Vehicles (user_id, vehicle_name, vehicle_model, registration_no, vehicle_type) "
                       "VALUES (%s,%s,%s,%s,%s)", (uid, name, model, reg.upper().replace(" ", ""), vtype))
    except pymysql.err.IntegrityError:
        raise BusinessError("A vehicle with this registration number already exists.")


def update(vid, uid, name, model, reg, vtype):
    if not get_for_user(vid, uid):
        raise BusinessError("Vehicle not found.")
    _validate(name, model, reg, vtype)
    try:
        execute("UPDATE Vehicles SET vehicle_name=%s, vehicle_model=%s, registration_no=%s, vehicle_type=%s "
                "WHERE vehicle_id=%s AND user_id=%s",
                (name, model, reg.upper().replace(" ", ""), vtype, vid, uid))
    except pymysql.err.IntegrityError:
        raise BusinessError("A vehicle with this registration number already exists.")


def delete(vid, uid):
    if not get_for_user(vid, uid):
        raise BusinessError("Vehicle not found.")
    used = fetch_one("SELECT COUNT(*) AS n FROM Reservations WHERE vehicle_id=%s", (vid,))["n"]
    if used:
        raise BusinessError("This vehicle has reservations and cannot be removed.")
    execute("DELETE FROM Vehicles WHERE vehicle_id=%s AND user_id=%s", (vid, uid))
