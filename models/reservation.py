"""MEMBER 3 - Reservations table."""
from datetime import date, datetime, timedelta

from flask import current_app

from models.db import fetch_all, fetch_one, transaction
from utils import BusinessError

STATUSES = ["Pending", "Confirmed", "Cancelled", "Completed"]

BASE = """
    SELECT r.*, u.full_name, u.email, v.vehicle_name, v.registration_no,
           c.charger_code, c.charger_type, c.power_kw, s.station_id, s.station_name, s.city,
           cs.session_id, cs.status AS session_status
      FROM Reservations r
      JOIN Users u ON u.user_id=r.user_id
      JOIN Vehicles v ON v.vehicle_id=r.vehicle_id
      JOIN Chargers c ON c.charger_id=r.charger_id
      JOIN Stations s ON s.station_id=c.station_id
      LEFT JOIN Charging_Sessions cs ON cs.reservation_id=r.reservation_id
"""


def list_for_user(uid):
    return fetch_all(BASE + " WHERE r.user_id=%s ORDER BY r.reservation_date DESC, r.start_time DESC", (uid,))


def list_all(q="", station_id=None, day="", status=""):
    return fetch_all(BASE + """
        WHERE (%s='' OR u.full_name LIKE %s OR u.email LIKE %s)
          AND (%s IS NULL OR s.station_id=%s) AND (%s='' OR r.reservation_date=%s)
          AND (%s='' OR r.status=%s)
        ORDER BY r.reservation_date DESC, r.start_time DESC""",
        (q, f"%{q}%", f"%{q}%", station_id, station_id, day, day or None, status, status))


def get(rid, uid=None):
    sql = BASE + " WHERE r.reservation_id=%s"
    args = [rid]
    if uid is not None:
        sql += " AND r.user_id=%s"
        args.append(uid)
    return fetch_one(sql, args)


def booked_slots(charger_id, from_day=None):
    return fetch_all("""SELECT reservation_date, start_time, end_time, status FROM Reservations
                         WHERE charger_id=%s AND reservation_date>=%s AND status IN ('Pending','Confirmed')
                         ORDER BY reservation_date, start_time LIMIT 15""", (charger_id, from_day or date.today()))


def create(uid, vehicle_id, charger_id, day, start, end):
    try:
        d = datetime.strptime(day, "%Y-%m-%d").date()
        st = datetime.strptime(start, "%H:%M").time()
        en = datetime.strptime(end, "%H:%M").time()
    except (ValueError, TypeError):
        raise BusinessError("Please enter a valid date and time.")
    if d < date.today():
        raise BusinessError("Reservation date cannot be in the past.")
    if en <= st:
        raise BusinessError("End time must be after start time.")
    minutes = (datetime.combine(d, en) - datetime.combine(d, st)).total_seconds() / 60
    if minutes < 15 or minutes > current_app.config["MAX_RESERVATION_HOURS"] * 60:
        raise BusinessError(f"A reservation must be between 15 minutes and {current_app.config['MAX_RESERVATION_HOURS']} hours.")
    if d == date.today() and datetime.combine(d, en) <= datetime.now():
        raise BusinessError("That time slot has already passed.")

    with transaction() as cur:
        cur.execute("SELECT c.status, s.status AS station_status FROM Chargers c JOIN Stations s "
                    "ON s.station_id=c.station_id WHERE c.charger_id=%s FOR UPDATE", (charger_id,))
        ch = cur.fetchone()  # row lock serialises competing bookings for this charger
        if not ch:
            raise BusinessError("Charger not found.")
        if ch["station_status"] != "Active":
            raise BusinessError("This station is not currently accepting reservations.")
        if ch["status"] in ("Maintenance", "Inactive"):
            raise BusinessError(f"This charger is {ch['status'].lower()} and cannot be reserved.")
        cur.execute("SELECT 1 FROM Vehicles WHERE vehicle_id=%s AND user_id=%s", (vehicle_id, uid))
        if not cur.fetchone():
            raise BusinessError("Please select one of your own vehicles.")
        cur.execute("""SELECT 1 FROM Reservations WHERE charger_id=%s AND reservation_date=%s
                         AND status IN ('Pending','Confirmed') AND %s < end_time AND %s > start_time""",
                    (charger_id, d, start, end))
        if cur.fetchone():
            raise BusinessError("This charger is already booked for an overlapping time slot.")
        cur.execute("INSERT INTO Reservations (user_id, vehicle_id, charger_id, reservation_date, start_time, end_time, status) "
                    "VALUES (%s,%s,%s,%s,%s,%s,'Pending')", (uid, vehicle_id, charger_id, d, start, end))
        return cur.lastrowid


def cancel(rid, uid=None):
    """uid=None means an admin cancelling."""
    r = get(rid, uid)
    if not r:
        raise BusinessError("Reservation not found.")
    if r["status"] not in ("Pending", "Confirmed"):
        raise BusinessError(f"A {r['status'].lower()} reservation cannot be cancelled.")
    if r["session_id"]:
        raise BusinessError("Charging has already started for this reservation.")
    with transaction() as cur:
        cur.execute("UPDATE Reservations SET status='Cancelled' WHERE reservation_id=%s", (rid,))


def confirm(rid):
    r = get(rid)
    if not r or r["status"] != "Pending":
        raise BusinessError("Only pending reservations can be confirmed.")
    with transaction() as cur:
        cur.execute("UPDATE Reservations SET status='Confirmed' WHERE reservation_id=%s", (rid,))
