"""MEMBER 4 - Charging_Sessions table (simulated charging)."""
from datetime import date, datetime
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")

from flask import current_app

from models.db import fetch_all, fetch_one, transaction
from utils import BusinessError, to_decimal_str

BASE = """
    SELECT cs.*, r.reservation_id, r.user_id, r.reservation_date, r.start_time AS slot_start, r.end_time AS slot_end,
           u.full_name, u.email, u.phone, v.vehicle_name, v.registration_no,
           c.charger_id, c.charger_code, c.charger_type, c.power_kw, s.station_name, s.city,
           t.tariff_name, t.price_per_kwh, b.bill_id, b.total_amount, b.bill_status
      FROM Charging_Sessions cs
      JOIN Reservations r ON r.reservation_id=cs.reservation_id
      JOIN Users u ON u.user_id=r.user_id
      JOIN Vehicles v ON v.vehicle_id=r.vehicle_id
      JOIN Chargers c ON c.charger_id=r.charger_id
      JOIN Stations s ON s.station_id=c.station_id
      JOIN Tariffs t ON t.tariff_id=cs.tariff_id
      LEFT JOIN Bills b ON b.session_id=cs.session_id
"""


def list_for_user(uid):
    return fetch_all(BASE + " WHERE r.user_id=%s ORDER BY cs.start_time DESC", (uid,))


def list_all(status="", q=""):
    return fetch_all(BASE + " WHERE (%s='' OR cs.status=%s) AND (%s='' OR u.full_name LIKE %s OR u.email LIKE %s) "
                            "ORDER BY cs.start_time DESC", (status, status, q, f"%{q}%", f"%{q}%"))


def get(session_id, uid=None):
    sql, args = BASE + " WHERE cs.session_id=%s", [session_id]
    if uid is not None:
        sql += " AND r.user_id=%s"
        args.append(uid)
    return fetch_one(sql, args)


def startable_reservations(uid):
    """Today's Pending/Confirmed reservations with no session yet."""
    return fetch_all("""
        SELECT r.reservation_id, r.reservation_date, r.start_time, r.end_time, r.status,
               c.charger_code, c.status AS charger_status, s.station_name, v.vehicle_name
          FROM Reservations r JOIN Chargers c ON c.charger_id=r.charger_id
          JOIN Stations s ON s.station_id=c.station_id JOIN Vehicles v ON v.vehicle_id=r.vehicle_id
          LEFT JOIN Charging_Sessions cs ON cs.reservation_id=r.reservation_id
         WHERE r.user_id=%s AND r.status IN ('Pending','Confirmed') AND r.reservation_date=%s AND cs.session_id IS NULL
         ORDER BY r.start_time""", (uid, datetime.now(IST).date()))


def start(uid, reservation_id):
    with transaction() as cur:
        cur.execute("SELECT * FROM Reservations WHERE reservation_id=%s AND user_id=%s FOR UPDATE", (reservation_id, uid))
        r = cur.fetchone()
        if not r:
            raise BusinessError("Reservation not found.")
        if r["status"] not in ("Pending", "Confirmed"):
            raise BusinessError(f"A {r['status'].lower()} reservation cannot be used for charging.")
        if r["reservation_date"] != datetime.now(IST).replace(tzinfo=None):
            raise BusinessError("Charging can only be started on the day of the reservation.")
        cur.execute("SELECT 1 FROM Charging_Sessions WHERE reservation_id=%s", (reservation_id,))
        if cur.fetchone():
            raise BusinessError("A charging session already exists for this reservation.")
        cur.execute("SELECT * FROM Chargers WHERE charger_id=%s FOR UPDATE", (r["charger_id"],))
        ch = cur.fetchone()
        if ch["status"] != "Available":
            raise BusinessError(f"The charger is currently {ch['status'].lower()}; charging cannot start.")
        cur.execute("SELECT tariff_id FROM Tariffs WHERE is_active=1 ORDER BY tariff_id DESC LIMIT 1")
        t = cur.fetchone()
        if not t:
            raise BusinessError("No active tariff is configured. Please contact the administrator.")
        cur.execute("INSERT INTO Charging_Sessions (reservation_id, tariff_id, start_time, status) "
                    "VALUES (%s,%s,%s,'In Progress')", (reservation_id, t["tariff_id"], datetime.now(IST)))
        sid = cur.lastrowid
        cur.execute("UPDATE Chargers SET status='Occupied' WHERE charger_id=%s", (r["charger_id"],))
        return sid


def suggested_kwh(sess):
    """Calculate energy using actual elapsed session time."""
    hours = max(
        (datetime.now() - sess["start_time"]).total_seconds() / 3600,
        0
    )
    return round(min(float(sess["power_kw"]) * hours, 100), 2)
def complete(uid, session_id):
    with transaction() as cur:
        cur.execute("""
            SELECT cs.*, r.charger_id, r.user_id,
                   c.power_kw
            FROM Charging_Sessions cs
            JOIN Reservations r ON r.reservation_id = cs.reservation_id
            JOIN Chargers c ON c.charger_id = r.charger_id
            WHERE cs.session_id=%s FOR UPDATE
        """, (session_id,))

        s = cur.fetchone()

        if not s or s["user_id"] != uid:
            raise BusinessError("Charging session not found.")

        if s["status"] != "In Progress":
            raise BusinessError("This session is already completed.")

        end_time = datetime.now(IST).replace(tzinfo=None)
        elapsed = max((end_time - s["start_time"]).total_seconds() / 3600, 0)

        energy = round(min(float(s["power_kw"]) * elapsed, 100), 2)

        if energy <= 0:
            raise BusinessError("Please wait a little before completing charging.")

        cur.execute(
            "SELECT price_per_kwh FROM Tariffs WHERE tariff_id=%s",
            (s["tariff_id"],)
        )
        rate = float(cur.fetchone()["price_per_kwh"])
        total = round(energy * rate, 2)

        cur.execute("""
            UPDATE Charging_Sessions
            SET end_time=%s, energy_kwh=%s, status='Completed'
            WHERE session_id=%s
        """, (end_time, energy, session_id))

        cur.execute("""
            INSERT INTO Bills (session_id, total_amount, bill_status)
            VALUES (%s,%s,'Unpaid')
        """, (session_id, total))

        bill_id = cur.lastrowid

        cur.execute(
            "UPDATE Reservations SET status='Completed' WHERE reservation_id=%s",
            (s["reservation_id"],)
        )

        cur.execute(
            "UPDATE Chargers SET status='Available' WHERE charger_id=%s AND status='Occupied'",
            (s["charger_id"],)
        )

        return bill_id