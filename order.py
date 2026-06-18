import math
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from flask import Blueprint, flash, redirect, render_template, request, url_for
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import contains_eager

from models import Customer, Order, db


order_bp = Blueprint("order", __name__)
PAYMENT_STATUSES = ("unpaid", "partial", "paid")
ORDER_STATUSES = ("pending", "shipping", "delivered")
MONEY_PRECISION = Decimal("0.01")

REQUIRED_TEXT_FIELDS = {
    "tracking_number": "请输入运单号",
    "courier_company": "请输入快递公司",
    "sender_name": "请输入发件人姓名",
    "sender_phone": "请输入发件人电话",
    "sender_address": "请输入发件人地址",
    "receiver_name": "请输入收件人姓名",
    "receiver_phone": "请输入收件人电话",
    "receiver_address": "请输入收件人地址",
}


def _all_customers():
    return db.session.execute(
        db.select(Customer).order_by(Customer.name.asc())
    ).scalars().all()


def _read_order_form():
    fields = (
        "customer_id",
        "tracking_number",
        "courier_company",
        "sender_name",
        "sender_phone",
        "sender_address",
        "receiver_name",
        "receiver_phone",
        "receiver_address",
        "goods_description",
        "weight",
        "volume",
        "service_fee",
        "cost_amount",
        "payment_status",
        "order_status",
    )
    return {field: request.form.get(field, "").strip() for field in fields}


def _parse_money(value, label, errors):
    if not value:
        return Decimal("0.00")
    try:
        amount = Decimal(value)
    except InvalidOperation:
        errors.append(f"{label}格式不正确")
        return Decimal("0.00")
    if not amount.is_finite():
        errors.append(f"{label}格式不正确")
        return Decimal("0.00")
    if amount < 0:
        errors.append(f"{label}不能小于 0")
    return amount.quantize(MONEY_PRECISION, rounding=ROUND_HALF_UP)


def _parse_measurement(value, label, errors):
    if not value:
        return None
    try:
        measurement = float(value)
    except ValueError:
        errors.append(f"{label}格式不正确")
        return None
    if not math.isfinite(measurement):
        errors.append(f"{label}格式不正确")
        return None
    if measurement < 0:
        errors.append(f"{label}不能小于 0")
    return measurement


def _validate_order_form(form_data, current_order_id=None):
    errors = []
    for field, message in REQUIRED_TEXT_FIELDS.items():
        if not form_data[field]:
            errors.append(message)

    try:
        customer_id = int(form_data["customer_id"])
    except (TypeError, ValueError):
        customer_id = None
    if customer_id is None or db.session.get(Customer, customer_id) is None:
        errors.append("请选择有效的客户")

    service_fee = _parse_money(form_data["service_fee"], "服务费", errors)
    cost_amount = _parse_money(form_data["cost_amount"], "成本", errors)
    weight = _parse_measurement(form_data["weight"], "重量", errors)
    volume = _parse_measurement(form_data["volume"], "体积", errors)

    if form_data["payment_status"] not in PAYMENT_STATUSES:
        errors.append("请选择有效的付款状态")
    if form_data["order_status"] not in ORDER_STATUSES:
        errors.append("请选择有效的订单状态")

    if form_data["tracking_number"]:
        duplicate_query = db.select(Order.id).where(
            Order.tracking_number == form_data["tracking_number"]
        )
        if current_order_id is not None:
            duplicate_query = duplicate_query.where(Order.id != current_order_id)
        if db.session.scalar(duplicate_query) is not None:
            errors.append("运单号已存在")

    order_data = {
        "customer_id": customer_id,
        "tracking_number": form_data["tracking_number"],
        "courier_company": form_data["courier_company"],
        "sender_name": form_data["sender_name"],
        "sender_phone": form_data["sender_phone"],
        "sender_address": form_data["sender_address"],
        "receiver_name": form_data["receiver_name"],
        "receiver_phone": form_data["receiver_phone"],
        "receiver_address": form_data["receiver_address"],
        "goods_description": form_data["goods_description"],
        "weight": weight,
        "volume": volume,
        "service_fee": service_fee,
        "cost_amount": cost_amount,
        "profit": service_fee - cost_amount,
        "payment_status": form_data["payment_status"],
        "order_status": form_data["order_status"],
    }
    return order_data, errors


def _render_order_form(order=None, form_data=None, status_code=200):
    return (
        render_template(
            "order_form.html",
            order=order,
            form_data=form_data or {},
            customers=_all_customers(),
        ),
        status_code,
    )


@order_bp.get("")
def list_orders():
    payment_status = request.args.get("payment_status", "").strip()
    order_status = request.args.get("order_status", "").strip()
    if payment_status not in PAYMENT_STATUSES:
        payment_status = ""
    if order_status not in ORDER_STATUSES:
        order_status = ""

    query = (
        db.select(Order)
        .join(Order.customer)
        .options(contains_eager(Order.customer))
        .order_by(Order.created_at.desc())
    )
    if payment_status:
        query = query.where(Order.payment_status == payment_status)
    if order_status:
        query = query.where(Order.order_status == order_status)

    orders = db.session.execute(query).scalars().all()
    return render_template(
        "orders.html",
        orders=orders,
        payment_status=payment_status,
        order_status=order_status,
    )


@order_bp.route("/add", methods=["GET", "POST"])
def add_order():
    if request.method == "GET":
        return _render_order_form()

    form_data = _read_order_form()
    order_data, errors = _validate_order_form(form_data)
    if errors:
        for error in errors:
            flash(error, "danger")
        return _render_order_form(form_data=form_data)

    db.session.add(Order(**order_data))
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        flash("运单号已存在", "danger")
        return _render_order_form(form_data=form_data)
    except SQLAlchemyError:
        db.session.rollback()
        flash("订单保存失败，请稍后重试", "danger")
        return _render_order_form(form_data=form_data, status_code=500)

    flash("订单新增成功", "success")
    return redirect(url_for("order.list_orders"))


@order_bp.route("/edit/<int:id>", methods=["GET", "POST"])
def edit_order(id):
    order = db.get_or_404(Order, id)
    if request.method == "GET":
        return _render_order_form(order=order)

    form_data = _read_order_form()
    order_data, errors = _validate_order_form(form_data, current_order_id=order.id)
    if errors:
        for error in errors:
            flash(error, "danger")
        return _render_order_form(order=order, form_data=form_data)

    for field, value in order_data.items():
        setattr(order, field, value)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        flash("运单号已存在", "danger")
        return _render_order_form(order=order, form_data=form_data)
    except SQLAlchemyError:
        db.session.rollback()
        flash("订单信息更新失败，请稍后重试", "danger")
        return _render_order_form(
            order=order, form_data=form_data, status_code=500
        )

    flash("订单信息更新成功", "success")
    return redirect(url_for("order.list_orders"))


@order_bp.post("/delete/<int:id>")
def delete_order(id):
    order = db.get_or_404(Order, id)
    if order.transactions:
        flash("该订单存在关联收支记录，无法删除", "danger")
        return redirect(url_for("order.list_orders"))

    try:
        db.session.delete(order)
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        flash("订单删除失败，请稍后重试", "danger")
    else:
        flash("订单删除成功", "success")
    return redirect(url_for("order.list_orders"))
