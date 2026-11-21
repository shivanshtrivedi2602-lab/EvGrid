"""MEMBER 1 - vehicle CRUD (users only see their own vehicles)."""
from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from models import vehicle as vehicle_model
from utils import BusinessError, clean, user_required

bp = Blueprint("vehicle", __name__)


def _fields():
    f = request.form
    return clean(f.get("vehicle_name"), 80), clean(f.get("vehicle_model"), 80), clean(f.get("registration_no"), 20), f.get("vehicle_type", "")


@bp.route("/vehicles")
@user_required
def vehicles():
    return render_template("user/vehicles.html", vehicles=vehicle_model.list_for_user(g.user["user_id"]))


@bp.route("/vehicles/new", methods=["GET", "POST"])
@user_required
def add():
    if request.method == "POST":
        try:
            vehicle_model.create(g.user["user_id"], *_fields())
            flash("Vehicle added.", "success")
            return redirect(url_for("vehicle.vehicles"))
        except BusinessError as e:
            flash(str(e), "danger")
    return render_template("user/vehicle_form.html", v=request.form, types=vehicle_model.TYPES, editing=False)


@bp.route("/vehicles/<int:vid>/edit", methods=["GET", "POST"])
@user_required
def edit(vid):
    v = vehicle_model.get_for_user(vid, g.user["user_id"])
    if not v:
        abort(404)
    if request.method == "POST":
        try:
            vehicle_model.update(vid, g.user["user_id"], *_fields())
            flash("Vehicle updated.", "success")
            return redirect(url_for("vehicle.vehicles"))
        except BusinessError as e:
            flash(str(e), "danger")
            v = request.form
    return render_template("user/vehicle_form.html", v=v, types=vehicle_model.TYPES, editing=True, vid=vid)


@bp.route("/vehicles/<int:vid>/delete", methods=["POST"])
@user_required
def delete(vid):
    try:
        vehicle_model.delete(vid, g.user["user_id"])
        flash("Vehicle removed.", "success")
    except BusinessError as e:
        flash(str(e), "danger")
    return redirect(url_for("vehicle.vehicles"))
