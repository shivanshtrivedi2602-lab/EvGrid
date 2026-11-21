"""MEMBER 5 - admin dashboard and reports."""
from flask import Blueprint, render_template

from analytics import reports
from utils import admin_required

bp = Blueprint("admin", __name__, url_prefix="/admin")


@bp.route("/dashboard")
@admin_required
def dashboard():
    return render_template("admin/dashboard.html", s=reports.dashboard_stats(), charts=reports.admin_dashboard_charts())


@bp.route("/reports")
@admin_required
def reports_page():
    return render_template("admin/reports.html", r=reports.reports_page())
