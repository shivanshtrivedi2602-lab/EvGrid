"""MEMBER 5 - maintenance records."""
from datetime import date

from flask import Blueprint, flash, redirect, render_template, request, url_for

from models import charger as charger_model
from models import maintenance as m_model
from utils import BusinessError, admin_required, clean

bp = Blueprint("maintenance", __name__)


@bp.route("/admin/maintenance")
@admin_required
def records():
    status = clean(request.args.get("status"), 20)
    return render_template("admin/maintenance.html", records=m_model.list_all(status), status=status,
                           chargers=charger_model.list_all(), statuses=m_model.STATUSES,
                           next_map=m_model.NEXT, today=date.today().isoformat())


@bp.route("/admin/maintenance/new", methods=["POST"])
@admin_required
def add():
    f = request.form
    try:
        m_model.create(f.get("charger_id", type=int), clean(f.get("description"), 300),
                       f.get("maintenance_date", ""), f.get("status", "Pending"))
        flash("Maintenance record created. The charger is now marked as under maintenance.", "success")
    except BusinessError as e:
        flash(str(e), "danger")
    return redirect(url_for("maintenance.records"))


@bp.route("/admin/maintenance/<int:mid>/status", methods=["POST"])
@admin_required
def update(mid):
    try:
        m_model.update_status(mid, request.form.get("status", ""))
        flash("Maintenance status updated.", "success")
    except BusinessError as e:
        flash(str(e), "danger")
    return redirect(url_for("maintenance.records"))
