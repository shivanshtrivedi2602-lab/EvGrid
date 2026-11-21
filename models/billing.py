"""MEMBER 4 - Bills and Payments tables."""
from datetime import datetime

from models.db import fetch_all, fetch_one, transaction
from utils import BusinessError

METHODS = ["UPI", "Card", "Net Banking"]

BILL_BASE = """
    SELECT b.*, cs.energy_kwh, cs.start_time, cs.end_time, t.price_per_kwh, t.tariff_name,
           r.user_id, u.full_name, u.email, s.station_name, c.charger_code,
           (SELECT MAX(p.paid_at) FROM Payments p WHERE p.bill_id=b.bill_id AND p.payment_status='Success') AS paid_at
      FROM Bills b
      JOIN Charging_Sessions cs ON cs.session_id=b.session_id
      JOIN Tariffs t ON t.tariff_id=cs.tariff_id
      JOIN Reservations r ON r.reservation_id=cs.reservation_id
      JOIN Users u ON u.user_id=r.user_id
      JOIN Chargers c ON c.charger_id=r.charger_id
      JOIN Stations s ON s.station_id=c.station_id
"""


def bills_for_user(uid):
    return fetch_all(BILL_BASE + " WHERE r.user_id=%s ORDER BY b.generated_at DESC", (uid,))


def bills_all(status=""):
    return fetch_all(BILL_BASE + " WHERE (%s='' OR b.bill_status=%s) ORDER BY b.generated_at DESC", (status, status))


def get_bill(bill_id, uid=None):
    sql, args = BILL_BASE + " WHERE b.bill_id=%s", [bill_id]
    if uid is not None:
        sql += " AND r.user_id=%s"
        args.append(uid)
    return fetch_one(sql, args)


def payments_for_user(uid):
    return fetch_all("""SELECT p.* FROM Payments p JOIN Bills b ON b.bill_id=p.bill_id
        JOIN Charging_Sessions cs ON cs.session_id=b.session_id JOIN Reservations r ON r.reservation_id=cs.reservation_id
        WHERE r.user_id=%s ORDER BY p.paid_at DESC""", (uid,))


def payments_all():
    return fetch_all("""SELECT p.*, u.full_name, cs.session_id FROM Payments p JOIN Bills b ON b.bill_id=p.bill_id
        JOIN Charging_Sessions cs ON cs.session_id=b.session_id JOIN Reservations r ON r.reservation_id=cs.reservation_id
        JOIN Users u ON u.user_id=r.user_id ORDER BY p.paid_at DESC""")


def revenue_summary():
    return fetch_one("""SELECT
        COALESCE((SELECT SUM(amount) FROM Payments WHERE payment_status='Success'),0) AS revenue,
        COALESCE((SELECT SUM(total_amount) FROM Bills WHERE bill_status='Unpaid'),0) AS outstanding,
        (SELECT COUNT(*) FROM Bills WHERE bill_status='Paid') AS paid_bills,
        (SELECT COUNT(*) FROM Bills WHERE bill_status='Unpaid') AS unpaid_bills""")


def pay(uid, bill_id, method):
    """Simulated payment. Locks the bill so a double-click cannot pay twice."""
    if method not in METHODS:
        raise BusinessError("Please choose a payment method.")
    with transaction() as cur:
        cur.execute("""SELECT b.* FROM Bills b JOIN Charging_Sessions cs ON cs.session_id=b.session_id
                         JOIN Reservations r ON r.reservation_id=cs.reservation_id
                        WHERE b.bill_id=%s AND r.user_id=%s FOR UPDATE""", (bill_id, uid))
        bill = cur.fetchone()
        if not bill:
            raise BusinessError("Bill not found.")
        if bill["bill_status"] == "Paid":
            raise BusinessError("This bill has already been paid.")
        cur.execute("INSERT INTO Payments (bill_id, amount, method, payment_status, paid_at) VALUES (%s,%s,%s,'Success',%s)",
                    (bill_id, bill["total_amount"], method, datetime.now()))
        cur.execute("UPDATE Bills SET bill_status='Paid' WHERE bill_id=%s", (bill_id,))
