"""MEMBER 2 - station discovery (user) and station/charger management (admin)."""
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from models import charger as charger_model
from models import station as station_model
from models import tariff as tariff_model
from utils import BusinessError, admin_required, clean, user_required

bp = Blueprint("station", __name__)


# ----- user side -----
@bp.route("/stations")
@user_required
def find():
    q, city = clean(request.args.get("q"), 100), clean(request.args.get("city"), 60)
    tariff = tariff_model.get_active()
    return render_template("user/stations.html", stations=station_model.list_stations(q, city),
                           cities=station_model.cities(), q=q, city=city, tariff=tariff)


@bp.route("/stations/<int:sid>")
@user_required
def detail(sid):
    s = station_model.get(sid)
    if not s:
        abort(404)
    return render_template("user/station_detail.html", s=s, chargers=charger_model.list_for_station(sid),
                           tariff=tariff_model.get_active())


# ----- admin: stations -----
def _station_fields():
    f = request.form
    return clean(f.get("station_name"), 100), clean(f.get("address"), 200), clean(f.get("city"), 60), f.get("status", "Active")


@bp.route("/admin/stations")
@admin_required
def admin_stations():
    return render_template("admin/stations.html", stations=station_model.list_stations(), statuses=station_model.STATUSES)


@bp.route("/admin/stations/new", methods=["GET", "POST"])
@admin_required
def admin_station_add():
    if request.method == "POST":
        try:
            station_model.create(*_station_fields())
            flash("Station added.", "success")
            return redirect(url_for("station.admin_stations"))
        except BusinessError as e:
            flash(str(e), "danger")
    return render_template("admin/station_form.html", s=request.form, statuses=station_model.STATUSES, editing=False)


@bp.route("/admin/stations/<int:sid>/edit", methods=["GET", "POST"])
@admin_required
def admin_station_edit(sid):
    s = station_model.get(sid)
    if not s:
        abort(404)
    if request.method == "POST":
        try:
            station_model.update(sid, *_station_fields())
            flash("Station updated.", "success")
            return redirect(url_for("station.admin_stations"))
        except BusinessError as e:
            flash(str(e), "danger")
            s = request.form
    return render_template("admin/station_form.html", s=s, statuses=station_model.STATUSES, editing=True, sid=sid)


@bp.route("/admin/stations/<int:sid>/status", methods=["POST"])
@admin_required
def admin_station_status(sid):
    try:
        station_model.set_status(sid, request.form.get("status", ""))
        flash("Station status updated.", "success")
    except BusinessError as e:
        flash(str(e), "danger")
    return redirect(url_for("station.admin_stations"))


@bp.route("/admin/stations/<int:sid>/delete", methods=["POST"])
@admin_required
def admin_station_delete(sid):
    try:
        station_model.delete(sid)
        flash("Station deleted.", "success")
    except BusinessError as e:
        flash(str(e), "danger")
    return redirect(url_for("station.admin_stations"))


# ----- admin: chargers -----
def _charger_fields():
    f = request.form
    return (int(f.get("station_id") or 0), clean(f.get("charger_code"), 20), f.get("charger_type", ""),
            f.get("power_kw", ""), f.get("status", "Available"))


@bp.route("/admin/chargers")
@admin_required
def admin_chargers():
    sid = request.args.get("station_id", type=int)
    status = clean(request.args.get("status"), 20)
    return render_template("admin/chargers.html", chargers=charger_model.list_all(sid, status),
                           stations=station_model.list_stations(), sid=sid, status=status,
                           statuses=charger_model.STATUSES)


@bp.route("/admin/chargers/new", methods=["GET", "POST"])
@admin_required
def admin_charger_add():
    if request.method == "POST":
        try:
            charger_model.create(*_charger_fields())
            flash("Charger added.", "success")
            return redirect(url_for("station.admin_chargers"))
        except BusinessError as e:
            flash(str(e), "danger")
    default = request.form or {"station_id": request.args.get("station_id", type=int)}
    return render_template("admin/charger_form.html", c=default, stations=station_model.list_stations(),
                           types=charger_model.TYPES, statuses=charger_model.STATUSES, editing=False)


@bp.route("/admin/chargers/<int:cid>/edit", methods=["GET", "POST"])
@admin_required
def admin_charger_edit(cid):
    c = charger_model.get(cid)
    if not c:
        abort(404)
    if request.method == "POST":
        try:
            charger_model.update(cid, *_charger_fields())
            flash("Charger updated.", "success")
            return redirect(url_for("station.admin_chargers"))
        except BusinessError as e:
            flash(str(e), "danger")
            c = request.form
    return render_template("admin/charger_form.html", c=c, stations=station_model.list_stations(),
                           types=charger_model.TYPES, statuses=charger_model.STATUSES, editing=True, cid=cid)


@bp.route("/admin/chargers/<int:cid>/status", methods=["POST"])
@admin_required
def admin_charger_status(cid):
    try:
        charger_model.set_status(cid, request.form.get("status", ""))
        flash("Charger status updated.", "success")
    except BusinessError as e:
        flash(str(e), "danger")
    return redirect(request.referrer or url_for("station.admin_chargers"))
