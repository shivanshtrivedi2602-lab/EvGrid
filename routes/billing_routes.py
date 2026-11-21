"""MEMBER 4 - bills, payments, tariffs."""
from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from models import billing as bill_model
from models import tariff as tariff_model
from utils import BusinessError, admin_required, clean, user_required

bp = Blueprint("billing", __name__)


@bp.route("/bills")
@user_required
def my_bills():
    uid = g.user["user_id"]
    return render_template("user/bills.html", bills=bill_model.bills_for_user(uid),
                           payments=bill_model.payments_for_user(uid))


@bp.route("/bills/<int:bill_id>")
@user_required
def bill_detail(bill_id):
    b = bill_model.get_bill(bill_id, g.user["user_id"])
    if not b:
        abort(404)
    return render_template("user/bill_detail.html", b=b, methods=bill_model.METHODS)


@bp.route("/bills/<int:bill_id>/pay", methods=["POST"])
@user_required
def pay(bill_id):
    try:
        bill_model.pay(g.user["user_id"], bill_id, request.form.get("method", ""))
        flash("Payment successful (simulated).", "success")
    except BusinessError as e:
        flash(str(e), "danger")
    return redirect(url_for("billing.bill_detail", bill_id=bill_id))


# ----- admin -----
@bp.route("/admin/bills")
@admin_required
def admin_bills():
    status = clean(request.args.get("status"), 10)
    return render_template("admin/bills.html", bills=bill_model.bills_all(status), payments=bill_model.payments_all(),
                           summary=bill_model.revenue_summary(), status=status)


@bp.route("/admin/tariffs")
@admin_required
def admin_tariffs():
    return render_template("admin/tariffs.html", tariffs=tariff_model.list_all())


@bp.route("/admin/tariffs/new", methods=["POST"])
@admin_required
def admin_tariff_add():
    try:
        tariff_model.create(clean(request.form.get("tariff_name"), 80), request.form.get("price_per_kwh", ""),
                            bool(request.form.get("activate")))
        flash("Tariff added.", "success")
    except BusinessError as e:
        flash(str(e), "danger")
    return redirect(url_for("billing.admin_tariffs"))


@bp.route("/admin/tariffs/<int:tid>/price", methods=["POST"])
@admin_required
def admin_tariff_price(tid):
    try:
        tariff_model.update_price(tid, request.form.get("price_per_kwh", ""))
        flash("Price updated. Existing bills keep their original rate.", "success")
    except BusinessError as e:
        flash(str(e), "danger")
    return redirect(url_for("billing.admin_tariffs"))


@bp.route("/admin/tariffs/<int:tid>/toggle", methods=["POST"])
@admin_required
def admin_tariff_toggle(tid):
    tariff_model.set_active(tid, request.form.get("active") == "1")
    flash("Tariff status updated.", "success")
    return redirect(url_for("billing.admin_tariffs"))
