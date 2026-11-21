"""MEMBER 5 - Maintenance_Records table."""
from datetime import datetime

from models.db import fetch_all, fetch_one, transaction
from utils import BusinessError

STATUSES = ["Pending", "In Progress", "Completed"]
NEXT = {"Pending": ["In Progress", "Completed"], "In Progress": ["Completed"], "Completed": []}


def list_all(status="", charger_id=None):
    return fetch_all("""SELECT m.*, c.charger_code, s.station_name FROM Maintenance_Records m
        JOIN Chargers c ON c.charger_id=m.charger_id JOIN Stations s ON s.station_id=c.station_id
        WHERE (%s='' OR m.status=%s) AND (%s IS NULL OR m.charger_id=%s)
        ORDER BY m.maintenance_date DESC, m.maintenance_id DESC""", (status, status, charger_id, charger_id))


def create(charger_id, description, day, status):
    if not description or len(description) < 5:
        raise BusinessError("Please enter a maintenance description (at least 5 characters).")
    if status not in STATUSES:
        raise BusinessError("Invalid maintenance status.")
    try:
        datetime.strptime(day, "%Y-%m-%d")
    except (ValueError, TypeError):
        raise BusinessError("Please enter a valid maintenance date.")
    with transaction() as cur:
        cur.execute("SELECT * FROM Chargers WHERE charger_id=%s FOR UPDATE", (charger_id,))
        ch = cur.fetchone()
        if not ch:
            raise BusinessError("Please choose a valid charger.")
        if status != "Completed":
            if ch["status"] == "Occupied":
                raise BusinessError("This charger is occupied by a charging session. Try again after it finishes.")
            cur.execute("UPDATE Chargers SET status='Maintenance' WHERE charger_id=%s", (charger_id,))
        cur.execute("INSERT INTO Maintenance_Records (charger_id, description, maintenance_date, status) VALUES (%s,%s,%s,%s)",
                    (charger_id, description, day, status))


def update_status(maintenance_id, new_status):
    with transaction() as cur:
        cur.execute("SELECT * FROM Maintenance_Records WHERE maintenance_id=%s FOR UPDATE", (maintenance_id,))
        m = cur.fetchone()
        if not m:
            raise BusinessError("Maintenance record not found.")
        if new_status not in NEXT[m["status"]]:
            raise BusinessError(f"Cannot change status from {m['status']} to {new_status}.")
        cur.execute("UPDATE Maintenance_Records SET status=%s WHERE maintenance_id=%s", (new_status, maintenance_id))
        if new_status == "Completed":
            cur.execute("SELECT COUNT(*) AS n FROM Maintenance_Records WHERE charger_id=%s AND status<>'Completed'", (m["charger_id"],))
            if cur.fetchone()["n"] == 0:  # no other open work -> charger returns to service
                cur.execute("UPDATE Chargers SET status='Available' WHERE charger_id=%s AND status='Maintenance'", (m["charger_id"],))
