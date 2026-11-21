"""MEMBER 1 - user dashboard and profile."""
from flask import Blueprint, flash, g, redirect, render_template, request, url_for

from analytics import reports
from models import user as user_model
from utils import BusinessError, clean, user_required

bp = Blueprint("user", __name__)


@bp.route("/dashboard")
@user_required
def dashboard():
    return render_template("user/dashboard.html", stats=user_model.user_stats(g.user["user_id"]),
                           activity=user_model.recent_activity(g.user["user_id"]),
                           chart=reports.user_history_chart(g.user["user_id"]))


@bp.route("/profile", methods=["GET", "POST"])
@user_required
def profile():
    if request.method == "POST":
        try:
            if request.form.get("action") == "password":
                f = request.form
                user_model.change_password(g.user["user_id"], f.get("current", ""), f.get("new", ""), f.get("confirm", ""))
                flash("Password changed successfully.", "success")
            else:
                user_model.update_profile(g.user["user_id"], clean(request.form.get("full_name"), 100),
                                          clean(request.form.get("email"), 120), clean(request.form.get("phone"), 15))
                flash("Profile updated.", "success")
            return redirect(url_for("user.profile"))
        except BusinessError as e:
            flash(str(e), "danger")
    return render_template("user/profile.html", u=user_model.get_by_id(g.user["user_id"]))
