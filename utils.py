"""Shared helpers: errors, access-control decorators, CSRF, template filters."""
import re
import secrets
from datetime import date, datetime, time, timedelta
from functools import wraps

from flask import abort, flash, g, redirect, request, session, url_for
from markupsafe import Markup


class BusinessError(Exception):
    """A user-facing validation / business-rule failure."""


EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def clean(value, max_len=255):
    return (value or "").strip()[:max_len]


def validate_phone(phone):
    if not re.fullmatch(r"\+?\d{10,13}", phone):
        raise BusinessError("Phone number must contain 10 to 13 digits.")


def validate_email(email):
    if not EMAIL_RE.match(email):
        raise BusinessError("Please enter a valid email address.")


def validate_password(pw):
    if len(pw) < 8 or not re.search(r"[A-Za-z]", pw) or not re.search(r"\d", pw):
        raise BusinessError("Password must be at least 8 characters and contain letters and digits.")


def to_decimal_str(value, label, minimum=0.0, maximum=None):
    try:
        number = round(float(value), 2)
    except (TypeError, ValueError):
        raise BusinessError(f"{label} must be a number.")
    if number <= minimum:
        raise BusinessError(f"{label} must be greater than {minimum:g}.")
    if maximum is not None and number > maximum:
        raise BusinessError(f"{label} cannot exceed {maximum:g}.")
    return number


# ---------- access control ----------
def load_current_user():
    from models import user as user_model
    uid = session.get("user_id")
    g.user = user_model.get_by_id(uid) if uid else None
    if uid and g.user is None:
        session.clear()


def login_required(view):
    @wraps(view)
    def wrapped(*a, **kw):
        if g.get("user") is None:
            flash("Please log in to continue.", "warning")
            return redirect(url_for("auth.login"))
        return view(*a, **kw)
    return wrapped


def admin_required(view):
    """Admin pages: not logged in -> login; logged in as USER -> 403."""
    @wraps(view)
    @login_required
    def wrapped(*a, **kw):
        if g.user["role"] != "ADMIN":
            abort(403)
        return view(*a, **kw)
    return wrapped


def user_required(view):
    """Customer pages: admins are sent back to their own dashboard."""
    @wraps(view)
    @login_required
    def wrapped(*a, **kw):
        if g.user["role"] != "USER":
            flash("Customer pages are not available to administrators.", "warning")
            return redirect(url_for("admin.dashboard"))
        return view(*a, **kw)
    return wrapped


# ---------- CSRF ----------
def csrf_token():
    if "_csrf" not in session:
        session["_csrf"] = secrets.token_hex(16)
    return session["_csrf"]


def csrf_field():
    return Markup(f'<input type="hidden" name="csrf_token" value="{csrf_token()}">')


def check_csrf():
    if request.method == "POST":
        sent = request.form.get("csrf_token", "")
        if not sent or not secrets.compare_digest(sent, session.get("_csrf", "")):
            abort(400, "Invalid or missing CSRF token.")


# ---------- Jinja filters ----------
def _to_time(v):
    if isinstance(v, timedelta):
        secs = int(v.total_seconds())
        return time(secs // 3600 % 24, secs % 3600 // 60)
    return v


def hm(v):
    v = _to_time(v)
    return v.strftime("%H:%M") if v else "-"


def dmy(v):
    return v.strftime("%d %b %Y") if isinstance(v, (date, datetime)) else "-"


def dmy_hm(v):
    return v.strftime("%d %b %Y, %H:%M") if isinstance(v, datetime) else "-"


def money(v):
    return f"₹{float(v or 0):,.2f}"


def kwh(v):
    return f"{float(v):.2f} kWh" if v is not None else "-"


def duration(start, end):
    if not start or not end:
        return "-"
    mins = int((end - start).total_seconds() // 60)
    return f"{mins // 60}h {mins % 60:02d}m" if mins >= 60 else f"{mins} min"


BADGE = {
    "Active": "success", "Available": "success", "Confirmed": "primary", "Completed": "success",
    "Paid": "success", "Success": "success", "Pending": "warning", "In Progress": "info",
    "Unpaid": "warning", "Occupied": "info", "Maintenance": "danger", "Inactive": "secondary",
    "Cancelled": "secondary", "Failed": "danger",
}


def badge(status):
    return Markup(f'<span class="badge badge-soft bg-{BADGE.get(status, "secondary")}">{status}</span>')
