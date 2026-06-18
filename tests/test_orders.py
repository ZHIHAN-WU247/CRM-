import importlib
import sys
import unittest
from decimal import Decimal
from pathlib import Path

from flask import Flask


PROJECT_ROOT = Path(__file__).resolve().parents[1]
ORDER_FILE = PROJECT_ROOT / "order.py"
sys.path.insert(0, str(PROJECT_ROOT))

from customer import customer_bp  # noqa: E402
from models import Customer, Order, Transaction, db  # noqa: E402


class OrderCrudTestCase(unittest.TestCase):
    def setUp(self):
        self.feature_exists = ORDER_FILE.exists()
        if not self.feature_exists:
            return

        order_module = importlib.import_module("order")
        self.app = Flask(
            __name__,
            template_folder=str(PROJECT_ROOT / "templates"),
            static_folder=str(PROJECT_ROOT / "static"),
        )
        self.app.config.update(
            TESTING=True,
            SECRET_KEY="test-secret",
            SQLALCHEMY_DATABASE_URI="sqlite:///:memory:",
            SQLALCHEMY_TRACK_MODIFICATIONS=False,
        )
        db.init_app(self.app)
        self.app.add_url_rule("/", endpoint="index", view_func=lambda: "")
        self.app.register_blueprint(customer_bp, url_prefix="/customers")
        self.app.register_blueprint(order_module.order_bp, url_prefix="/orders")
        with self.app.app_context():
            db.create_all()
        self.client = self.app.test_client()

    def tearDown(self):
        if not self.feature_exists:
            return
        with self.app.app_context():
            db.session.remove()
            db.drop_all()

    def require_feature(self):
        self.assertTrue(self.feature_exists, "order.py 尚未创建")

    def add_customer(self, name="测试客户"):
        with self.app.app_context():
            customer = Customer(
                name=name,
                phone="13800000000",
                email="order-customer@example.com",
                address="上海市",
                customer_type="B2B",
            )
            db.session.add(customer)
            db.session.commit()
            return customer.id

    def order_payload(self, customer_id, tracking_number="TRACK-001"):
        return {
            "customer_id": str(customer_id),
            "tracking_number": tracking_number,
            "courier_company": "DHL",
            "sender_name": "发件人",
            "sender_phone": "13800000001",
            "sender_address": "上海市浦东新区",
            "receiver_name": "收件人",
            "receiver_phone": "13800000002",
            "receiver_address": "美国纽约",
            "goods_description": "电子配件",
            "weight": "2.5",
            "volume": "0.08",
            "service_fee": "123.45",
            "cost_amount": "23.40",
            "payment_status": "paid",
            "order_status": "shipping",
            "profit": "9999.99",
        }

    def add_order(
        self,
        customer_id,
        tracking_number="TRACK-001",
        payment_status="unpaid",
        order_status="pending",
    ):
        with self.app.app_context():
            order = Order(
                tracking_number=tracking_number,
                customer_id=customer_id,
                courier_company="DHL",
                sender_name="发件人",
                sender_phone="13800000001",
                sender_address="上海",
                receiver_name="收件人",
                receiver_phone="13800000002",
                receiver_address="纽约",
                service_fee=Decimal("100.00"),
                cost_amount=Decimal("60.00"),
                profit=Decimal("40.00"),
                payment_status=payment_status,
                order_status=order_status,
            )
            db.session.add(order)
            db.session.commit()
            return order.id

    def test_models_have_bidirectional_customer_relationship(self):
        self.assertEqual(Order.customer.property.back_populates, "orders")
        self.assertEqual(Customer.orders.property.back_populates, "customer")

    def test_list_joins_customer_and_supports_combined_filters(self):
        self.require_feature()
        first_customer = self.add_customer("星河贸易")
        second_customer = self.add_customer("远洋供应链")
        self.add_order(first_customer, "PAID-001", "paid", "delivered")
        self.add_order(second_customer, "OPEN-002", "unpaid", "pending")

        response = self.client.get(
            "/orders?payment_status=paid&order_status=delivered"
        )
        html = response.get_data(as_text=True)

        self.assertEqual(response.status_code, 200)
        self.assertIn("PAID-001", html)
        self.assertIn("星河贸易", html)
        self.assertNotIn("OPEN-002", html)
        self.assertNotIn("远洋供应链", html)

    def test_add_form_contains_customers_sections_and_profit_preview(self):
        self.require_feature()
        self.add_customer("下拉客户")

        html = self.client.get("/orders/add").get_data(as_text=True)

        self.assertIn("下拉客户", html)
        self.assertIn("基本信息", html)
        self.assertIn("收发件人信息", html)
        self.assertIn("货物与费用", html)
        self.assertIn("预计利润", html)
        self.assertIn('value="partial"', html)
        self.assertIn('value="delivered"', html)

    def test_add_calculates_profit_on_server(self):
        self.require_feature()
        customer_id = self.add_customer()

        response = self.client.post(
            "/orders/add",
            data=self.order_payload(customer_id),
            follow_redirects=True,
        )

        self.assertIn("订单新增成功", response.get_data(as_text=True))
        with self.app.app_context():
            order = db.session.query(Order).one()
            self.assertEqual(order.profit, Decimal("100.05"))
            self.assertEqual(order.customer.name, "测试客户")

    def test_add_rejects_invalid_fields_and_duplicate_tracking_number(self):
        self.require_feature()
        customer_id = self.add_customer()
        self.add_order(customer_id, "DUPLICATE-001")
        invalid_payload = self.order_payload(customer_id, "DUPLICATE-001")
        invalid_payload.update(
            customer_id="9999",
            courier_company=" ",
            service_fee="not-a-number",
            weight="-1",
            payment_status="hacked",
        )

        response = self.client.post("/orders/add", data=invalid_payload)
        html = response.get_data(as_text=True)

        self.assertEqual(response.status_code, 200)
        self.assertIn("请选择有效的客户", html)
        self.assertIn("请输入快递公司", html)
        self.assertIn("服务费格式不正确", html)
        self.assertIn("重量不能小于 0", html)
        self.assertIn("请选择有效的付款状态", html)
        self.assertIn("运单号已存在", html)
        with self.app.app_context():
            self.assertEqual(db.session.query(Order).count(), 1)

    def test_edit_recalculates_profit(self):
        self.require_feature()
        customer_id = self.add_customer()
        order_id = self.add_order(customer_id)
        payload = self.order_payload(customer_id)
        payload.update(service_fee="88.80", cost_amount="100.25")

        response = self.client.post(
            f"/orders/edit/{order_id}", data=payload, follow_redirects=True
        )

        self.assertIn("订单信息更新成功", response.get_data(as_text=True))
        with self.app.app_context():
            order = db.session.get(Order, order_id)
            self.assertEqual(order.profit, Decimal("-11.45"))
            self.assertEqual(order.payment_status, "paid")

    def test_delete_requires_post_and_removes_order(self):
        self.require_feature()
        customer_id = self.add_customer()
        order_id = self.add_order(customer_id)

        self.assertEqual(self.client.get(f"/orders/delete/{order_id}").status_code, 405)
        response = self.client.post(
            f"/orders/delete/{order_id}", follow_redirects=True
        )

        self.assertIn("订单删除成功", response.get_data(as_text=True))
        with self.app.app_context():
            self.assertIsNone(db.session.get(Order, order_id))

    def test_delete_preserves_order_with_transactions(self):
        self.require_feature()
        customer_id = self.add_customer()
        order_id = self.add_order(customer_id)
        with self.app.app_context():
            db.session.add(
                Transaction(
                    order_id=order_id,
                    amount=Decimal("100.00"),
                    transaction_type="income",
                    payment_method="bank",
                    status="completed",
                )
            )
            db.session.commit()

        response = self.client.post(
            f"/orders/delete/{order_id}", follow_redirects=True
        )

        self.assertIn("该订单存在关联收支记录，无法删除", response.get_data(as_text=True))
        with self.app.app_context():
            self.assertIsNotNone(db.session.get(Order, order_id))


if __name__ == "__main__":
    unittest.main()
