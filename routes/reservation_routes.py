"""MEMBER 3 - reservations (user booking + admin monitoring)."""
from datetime import date

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from models import charger as charger_model
from models import reservation as res_model
from models import station as station_model
from models import vehicle as vehicle_model
from utils import BusinessError, admin_required, clean, user_required

bp = Blueprint("reservation", __name__)


@bp.route("/reservations")
@user_required
def my_reservations():
    return render_template("user/reservations.html", reservations=res_model.list_for_user(g.user["user_id"]))


@bp.route("/reservations/new", methods=["GET", "POST"])
@user_required
def new():
    f = request.form if request.method == "POST" else request.args
    station_id = f.get("station_id", type=int)
    charger_id = f.get("charger_id", type=int)
    if request.method == "POST":
        try:
            rid = res_model.create(g.user["user_id"], f.get("vehicle_id", type=int), charger_id,
                                   f.get("reservation_date", ""), f.get("start_time", ""), f.get("end_time", ""))
            flash("Reservation created. Status: Pending.", "success")
            return redirect(url_for("reservation.detail", rid=rid))
        except BusinessError as e:
            flash(str(e), "danger")
    chargers = [c for c in charger_model.list_for_station(station_id) if c["status"] == "Available"] if station_id else []
    return render_template("user/reservation_new.html", f=f, stations=[s for s in station_model.list_stations() if s["status"] == "Active"],
                           chargers=chargers, vehicles=vehicle_model.list_for_user(g.user["user_id"]),
                           slots=res_model.booked_slots(charger_id) if charger_id else [],
                           today=date.today().isoformat(), station_id=station_id, charger_id=charger_id)


@bp.route("/reservations/<int:rid>")
@user_required
def detail(rid):
    r = res_model.get(rid, g.user["user_id"])
    if not r:
        abort(404)
    return render_template("shared/reservation_detail.html", r=r, layout="user/layout.html", admin=False)


@bp.route("/reservations/<int:rid>/cancel", methods=["POST"])
@user_required
def cancel(rid):
    try:
        res_model.cancel(rid, g.user["user_id"])
        flash("Reservation cancelled.", "success")
    except BusinessError as e:
        flash(str(e), "danger")
    return redirect(url_for("reservation.my_reservations"))


# ----- admin -----
@bp.route("/admin/reservations")
@admin_required
def admin_reservations():
    q, day, status = clean(request.args.get("q"), 100), clean(request.args.get("date"), 10), clean(request.args.get("status"), 20)
    sid = request.args.get("station_id", type=int)
    return render_template("admin/reservations.html", reservations=res_model.list_all(q, sid, day, status),
                           stations=station_model.list_stations(), statuses=res_model.STATUSES,
                           q=q, day=day, status=status, sid=sid)


@bp.route("/admin/reservations/<int:rid>")
@admin_required
def admin_detail(rid):
    r = res_model.get(rid)
    if not r:
        abort(404)
    return render_template("shared/reservation_detail.html", r=r, layout="admin/layout.html", admin=True)


@bp.route("/admin/reservations/<int:rid>/cancel", methods=["POST"])
@admin_required
def admin_cancel(rid):
    try:
        res_model.cancel(rid)
        flash("Reservation cancelled.", "success")
    except BusinessError as e:
        flash(str(e), "danger")
    return redirect(request.referrer or url_for("reservation.admin_reservations"))


@bp.route("/admin/reservations/<int:rid>/confirm", methods=["POST"])
@admin_required
def admin_confirm(rid):
    try:
        res_model.confirm(rid)
        flash("Reservation confirmed.", "success")
    except BusinessError as e:
        flash(str(e), "danger")
    return redirect(request.referrer or url_for("reservation.admin_reservations"))
