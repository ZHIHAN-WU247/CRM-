from datetime import datetime, timezone
from decimal import Decimal

from flask import Blueprint, flash, redirect, render_template, request, url_for
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import contains_eager

from models import Order, db


finance_bp = Blueprint("finance", __name__)
ZERO_AMOUNT = Decimal("0.00")
BUSINESS_TIMEZONE = datetime.now().astimezone().tzinfo


def _month_range():
    now = datetime.now(BUSINESS_TIMEZONE)
    year_value = request.args.get("year", "").strip()
    month_value = request.args.get("month", "").strip()
    period_value = request.args.get("period", "").strip()
    supplied = bool(year_value or month_value or period_value)

    try:
        if year_value or month_value:
            if not year_value or not month_value:
                raise ValueError
            year = int(year_value)
            month = int(month_value)
        elif period_value:
            selected = datetime.strptime(period_value, "%Y-%m")
            year, month = selected.year, selected.month
        else:
            year, month = now.year, now.month
        month_start_local = datetime(year, month, 1, tzinfo=BUSINESS_TIMEZONE)
    except (TypeError, ValueError):
        year, month = now.year, now.month
        month_start_local = datetime(year, month, 1, tzinfo=BUSINESS_TIMEZONE)
        if supplied:
            flash("年月参数无效，已显示当前月份", "danger")

    if month == 12:
        next_month_start_local = datetime(
            year + 1, 1, 1, tzinfo=BUSINESS_TIMEZONE
        )
    else:
        next_month_start_local = datetime(
            year, month + 1, 1, tzinfo=BUSINESS_TIMEZONE
        )
    month_start = month_start_local.astimezone(timezone.utc).replace(tzinfo=None)
    next_month_start = next_month_start_local.astimezone(timezone.utc).replace(
        tzinfo=None
    )
    return year, month, month_start, next_month_start


@finance_bp.get("")
def dashboard():
    year, month, month_start, next_month_start = _month_range()
    totals = db.session.execute(
        db.select(
            db.func.sum(Order.service_fee).label("total_income"),
            db.func.sum(Order.cost_amount).label("total_cost"),
            db.func.sum(Order.profit).label("total_profit"),
            db.func.count(Order.id).label("order_count"),
        ).where(
            Order.created_at >= month_start,
            Order.created_at < next_month_start,
        )
    ).one()

    stats = {
        "order_count": totals.order_count or 0,
        "total_income": totals.total_income or ZERO_AMOUNT,
        "total_cost": totals.total_cost or ZERO_AMOUNT,
        "total_profit": totals.total_profit or ZERO_AMOUNT,
    }
    return render_template(
        "finance.html",
        stats=stats,
        selected_period=f"{year:04d}-{month:02d}",
    )


@finance_bp.get("/payments")
def payments():
    query = (
        db.select(Order)
        .join(Order.customer)
        .options(contains_eager(Order.customer))
        .where(Order.payment_status.in_(("unpaid", "partial")))
        .order_by(Order.created_at.desc())
    )
    orders = db.session.execute(query).scalars().all()
    return render_template("payments.html", orders=orders)


@finance_bp.post("/mark_paid/<int:id>")
def mark_paid(id):
    order = db.get_or_404(Order, id)
    if order.payment_status == "paid":
        flash(f"订单 {order.tracking_number} 已是已付款状态", "success")
        return redirect(url_for("finance.payments"))

    order.payment_status = "paid"
    try:
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        flash(f"订单 {order.tracking_number} 付款状态更新失败", "danger")
    else:
        flash(f"订单 {order.tracking_number} 已标记为已付款", "success")
    return redirect(url_for("finance.payments"))
