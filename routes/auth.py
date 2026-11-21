"""MEMBER 1 - register / login / logout."""
from flask import Blueprint, flash, g, redirect, render_template, request, session, url_for

from models import user as user_model
from utils import BusinessError, clean

bp = Blueprint("auth", __name__)


def home_for(user):
    return url_for("admin.dashboard") if user["role"] == "ADMIN" else url_for("user.dashboard")


@bp.route("/")
def index():
    return redirect(home_for(g.user) if g.user else url_for("auth.login"))


@bp.route("/register", methods=["GET", "POST"])
def register():
    if g.user:
        return redirect(home_for(g.user))
    if request.method == "POST":
        f = request.form
        try:
            if f.get("password") != f.get("confirm"):
                raise BusinessError("Passwords do not match.")
            user_model.create_user(clean(f.get("full_name"), 100), clean(f.get("email"), 120),
                                   clean(f.get("phone"), 15), f.get("password", ""))
            flash("Account created. Please log in.", "success")
            return redirect(url_for("auth.login"))
        except BusinessError as e:
            flash(str(e), "danger")
    return render_template("auth/register.html", form=request.form)


@bp.route("/login", methods=["GET", "POST"])
def login():
    if g.user:
        return redirect(home_for(g.user))
    if request.method == "POST":
        row = user_model.authenticate(clean(request.form.get("email"), 120), request.form.get("password", ""))
        if row:
            session.clear()  # prevents session fixation
            session["user_id"] = row["user_id"]
            flash(f"Welcome back, {row['full_name']}!", "success")
            return redirect(home_for(row))
        flash("Invalid email or password.", "danger")
    return render_template("auth/login.html")


@bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("auth.login"))
