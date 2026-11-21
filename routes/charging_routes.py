"""MEMBER 4 - charging sessions."""
from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from models import charging_session as cs_model
from utils import BusinessError, admin_required, clean, user_required

bp = Blueprint("charging", __name__)


@bp.route("/sessions")
@user_required
def my_sessions():
    uid = g.user["user_id"]
    return render_template("user/sessions.html", sessions=cs_model.list_for_user(uid),
                           startable=cs_model.startable_reservations(uid))


@bp.route("/sessions/start", methods=["POST"])
@user_required
def start():
    try:
        sid = cs_model.start(g.user["user_id"], request.form.get("reservation_id", type=int))
        flash("Charging started (simulation).", "success")
        return redirect(url_for("charging.detail", sid=sid))
    except BusinessError as e:
        flash(str(e), "danger")
        return redirect(url_for("charging.my_sessions"))


@bp.route("/sessions/<int:sid>")
@user_required
def detail(sid):
    s = cs_model.get(sid, g.user["user_id"])
    if not s:
        abort(404)
    return render_template("shared/session_detail.html", s=s, layout="user/layout.html", admin=False,
                           suggested=cs_model.suggested_kwh(s) if s["status"] == "In Progress" else None)


@bp.route("/sessions/<int:sid>/complete", methods=["POST"])
@user_required
def complete(sid):
    try:
        session = cs_model.get(sid, g.user["user_id"])

        if not session:
            abort(404)

        energy = cs_model.suggested_kwh(session)

        bill_id = cs_model.complete(g.user["user_id"], sid)

        flash("Charging completed and unpaid bill generated.", "success")
        return redirect(url_for("billing.bill_detail", bill_id=bill_id))

    except BusinessError as e:
        flash(str(e), "danger")
        return redirect(url_for("charging.detail", sid=sid))


@bp.route("/admin/sessions")
@admin_required
def admin_sessions():
    status, q = clean(request.args.get("status"), 20), clean(request.args.get("q"), 100)
    return render_template("admin/sessions.html", sessions=cs_model.list_all(status, q), status=status, q=q)


@bp.route("/admin/sessions/<int:sid>")
@admin_required
def admin_detail(sid):
    s = cs_model.get(sid)
    if not s:
        abort(404)
    return render_template("shared/session_detail.html", s=s, layout="admin/layout.html", admin=True, suggested=None)
