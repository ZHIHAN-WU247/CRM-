from flask import Blueprint, flash, redirect, render_template, request, url_for
from sqlalchemy.exc import SQLAlchemyError

from models import Customer, db


customer_bp = Blueprint("customer", __name__)
CUSTOMER_TYPES = ("B2C", "B2B")


def _read_customer_form():
    return {
        "name": request.form.get("name", "").strip(),
        "phone": request.form.get("phone", "").strip(),
        "email": request.form.get("email", "").strip(),
        "address": request.form.get("address", "").strip(),
        "customer_type": request.form.get("customer_type", "B2C").strip(),
    }


def _validate_customer_form(form_data):
    errors = []
    if not form_data["name"]:
        errors.append("请输入客户姓名")
    if form_data["customer_type"] not in CUSTOMER_TYPES:
        errors.append("请选择有效的客户类型")
    return errors


@customer_bp.get("")
def list_customers():
    search = request.args.get("search", "").strip()
    query = db.select(Customer).order_by(Customer.created_at.desc())
    if search:
        query = query.where(Customer.name.contains(search))
    customers = db.session.execute(query).scalars().all()
    return render_template("customers.html", customers=customers, search=search)


@customer_bp.route("/add", methods=["GET", "POST"])
def add_customer():
    form_data = _read_customer_form() if request.method == "POST" else {}
    if request.method == "POST":
        errors = _validate_customer_form(form_data)
        if errors:
            for error in errors:
                flash(error, "danger")
            return render_template(
                "customer_form.html", customer=None, form_data=form_data
            )

        customer = Customer(**form_data)
        db.session.add(customer)
        try:
            db.session.commit()
        except SQLAlchemyError:
            db.session.rollback()
            flash("客户保存失败，请稍后重试", "danger")
            return render_template(
                "customer_form.html", customer=None, form_data=form_data
            ), 500

        flash("客户新增成功", "success")
        return redirect(url_for("customer.list_customers"))

    return render_template("customer_form.html", customer=None, form_data=form_data)


@customer_bp.route("/edit/<int:id>", methods=["GET", "POST"])
def edit_customer(id):
    customer = db.get_or_404(Customer, id)
    form_data = _read_customer_form() if request.method == "POST" else {}

    if request.method == "POST":
        errors = _validate_customer_form(form_data)
        if errors:
            for error in errors:
                flash(error, "danger")
            return render_template(
                "customer_form.html", customer=customer, form_data=form_data
            )

        for field, value in form_data.items():
            setattr(customer, field, value)
        try:
            db.session.commit()
        except SQLAlchemyError:
            db.session.rollback()
            flash("客户信息更新失败，请稍后重试", "danger")
            return render_template(
                "customer_form.html", customer=customer, form_data=form_data
            ), 500

        flash("客户信息更新成功", "success")
        return redirect(url_for("customer.list_customers"))

    return render_template("customer_form.html", customer=customer, form_data=form_data)


@customer_bp.post("/delete/<int:id>")
def delete_customer(id):
    customer = db.get_or_404(Customer, id)
    if customer.orders:
        flash("该客户存在关联订单，无法删除", "danger")
        return redirect(url_for("customer.list_customers"))

    try:
        db.session.delete(customer)
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        flash("客户删除失败，请稍后重试", "danger")
    else:
        flash("客户删除成功", "success")

    return redirect(url_for("customer.list_customers"))
