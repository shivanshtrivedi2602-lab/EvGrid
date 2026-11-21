"""MEMBER 1 - Users table."""
import pymysql
from werkzeug.security import check_password_hash, generate_password_hash

from models.db import execute, fetch_all, fetch_one
from utils import BusinessError, validate_email, validate_password, validate_phone

HASH_METHOD = "pbkdf2:sha256"


def get_by_id(uid):
    return fetch_one("SELECT user_id, full_name, email, phone, role, created_at FROM Users WHERE user_id=%s", (uid,))


def create_user(name, email, phone, password):
    if len(name) < 2:
        raise BusinessError("Please enter your full name.")
    validate_email(email)
    validate_phone(phone)
    validate_password(password)
    try:
        return execute(
            "INSERT INTO Users (full_name, email, phone, password_hash, role) VALUES (%s,%s,%s,%s,'USER')",
            (name, email.lower(), phone, generate_password_hash(password, method=HASH_METHOD)))
    except pymysql.err.IntegrityError:
        raise BusinessError("An account with this email already exists.")


def authenticate(email, password):
    row = fetch_one("SELECT * FROM Users WHERE email=%s", (email.lower(),))
    if row and check_password_hash(row["password_hash"], password):
        return row
    return None


def update_profile(uid, name, email, phone):
    if len(name) < 2:
        raise BusinessError("Please enter your full name.")
    validate_email(email)
    validate_phone(phone)
    try:
        execute("UPDATE Users SET full_name=%s, email=%s, phone=%s WHERE user_id=%s",
                (name, email.lower(), phone, uid))
    except pymysql.err.IntegrityError:
        raise BusinessError("That email is already used by another account.")


def change_password(uid, current, new, confirm):
    row = fetch_one("SELECT password_hash FROM Users WHERE user_id=%s", (uid,))
    if not check_password_hash(row["password_hash"], current):
        raise BusinessError("Current password is incorrect.")
    if new != confirm:
        raise BusinessError("New passwords do not match.")
    validate_password(new)
    execute("UPDATE Users SET password_hash=%s WHERE user_id=%s",
            (generate_password_hash(new, method=HASH_METHOD), uid))


def user_stats(uid):
    return fetch_one("""
        SELECT
          (SELECT COUNT(*) FROM Reservations WHERE user_id=%(u)s) AS total_reservations,
          (SELECT COUNT(*) FROM Reservations WHERE user_id=%(u)s AND status='Pending') AS pending_reservations,
          (SELECT COUNT(*) FROM Charging_Sessions cs JOIN Reservations r ON r.reservation_id=cs.reservation_id
            WHERE r.user_id=%(u)s AND cs.status='Completed') AS completed_sessions,
          (SELECT COALESCE(SUM(cs.energy_kwh),0) FROM Charging_Sessions cs JOIN Reservations r
            ON r.reservation_id=cs.reservation_id WHERE r.user_id=%(u)s AND cs.status='Completed') AS total_kwh
    """, {"u": uid})


def recent_activity(uid, limit=6):
    return fetch_all("""
        (SELECT 'Reservation' AS kind, CONCAT('Booked ', c.charger_code, ' at ', s.station_name) AS text,
                r.created_at AS happened_at, r.status AS status
           FROM Reservations r JOIN Chargers c ON c.charger_id=r.charger_id
           JOIN Stations s ON s.station_id=c.station_id WHERE r.user_id=%(u)s)
        UNION ALL
        (SELECT 'Payment', CONCAT('Paid ', p.amount, ' for bill #', p.bill_id), p.paid_at, p.payment_status
           FROM Payments p JOIN Bills b ON b.bill_id=p.bill_id
           JOIN Charging_Sessions cs ON cs.session_id=b.session_id
           JOIN Reservations r ON r.reservation_id=cs.reservation_id WHERE r.user_id=%(u)s)
        ORDER BY happened_at DESC LIMIT %(n)s
    """, {"u": uid, "n": limit})
