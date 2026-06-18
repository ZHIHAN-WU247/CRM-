import importlib
import sys
import unittest
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from flask import Flask


PROJECT_ROOT = Path(__file__).resolve().parents[1]
FINANCE_FILE = PROJECT_ROOT / "finance.py"
sys.path.insert(0, str(PROJECT_ROOT))

from customer import customer_bp  # noqa: E402
from models import Customer, Order, db  # noqa: E402
from order import order_bp  # noqa: E402


class FinanceTestCase(unittest.TestCase):
    def setUp(self):
        self.feature_exists = FINANCE_FILE.exists()
        if not self.feature_exists:
            return

        finance_module = importlib.import_module("finance")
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
        self.app.register_blueprint(order_bp, url_prefix="/orders")
        self.app.register_blueprint(finance_module.finance_bp, url_prefix="/finance")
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
        self.assertTrue(self.feature_exists, "finance.py 尚未创建")

    def add_customer(self, name="财务测试客户"):
        with self.app.app_context():
            customer = Customer(
                name=name,
                phone="13800000000",
                email=f"{name}@example.com",
                address="上海市",
                customer_type="B2B",
            )
            db.session.add(customer)
            db.session.commit()
            return customer.id

    def add_order(
        self,
        customer_id,
        tracking_number,
        created_at,
        service_fee="100.00",
        cost_amount="60.00",
        profit="40.00",
        payment_status="unpaid",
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
                service_fee=Decimal(service_fee),
                cost_amount=Decimal(cost_amount),
                profit=Decimal(profit),
                payment_status=payment_status,
                order_status="shipping",
                created_at=created_at,
                updated_at=created_at,
            )
            db.session.add(order)
            db.session.commit()
            return order.id

    def test_dashboard_aggregates_selected_month_and_excludes_next_month(self):
        self.require_feature()
        customer_id = self.add_customer()
        self.add_order(
            customer_id,
            "JUNE-001",
            datetime(2026, 6, 1, 0, 0),
            "100.25",
            "60.00",
            "40.25",
        )
        self.add_order(
            customer_id,
            "JUNE-002",
            datetime(2026, 6, 30, 15, 59, 59),
            "200.25",
            "100.00",
            "100.25",
        )
        self.add_order(
            customer_id,
            "NEXT-MONTH-UTC",
            datetime(2026, 6, 30, 16, 0),
            "999.00",
            "1.00",
            "998.00",
        )

        response = self.client.get("/finance?year=2026&month=6")
        html = response.get_data(as_text=True)

        self.assertEqual(response.status_code, 200)
        self.assertIn('data-stat="order-count" data-value="2"', html)
        self.assertIn('data-stat="total-income" data-value="300.50"', html)
        self.assertIn('data-stat="total-cost" data-value="160.00"', html)
        self.assertIn('data-stat="total-profit" data-value="140.50"', html)
        self.assertIn('value="2026-06"', html)

    def test_dashboard_converts_empty_sums_to_zero(self):
        self.require_feature()

        html = self.client.get("/finance?year=2025&month=2").get_data(as_text=True)

        self.assertIn('data-stat="order-count" data-value="0"', html)
        self.assertEqual(html.count('data-value="0.00"'), 3)

    def test_month_picker_period_parameter_is_supported(self):
        self.require_feature()
        customer_id = self.add_customer()
        self.add_order(
            customer_id,
            "PERIOD-001",
            datetime(2026, 5, 15),
            "88.00",
            "20.00",
            "68.00",
        )

        html = self.client.get("/finance?period=2026-05").get_data(as_text=True)

        self.assertIn('data-stat="total-income" data-value="88.00"', html)
        self.assertIn('value="2026-05"', html)

    def test_payments_lists_only_unsettled_orders_newest_first(self):
        self.require_feature()
        first_customer = self.add_customer("甲客户")
        second_customer = self.add_customer("乙客户")
        self.add_order(
            first_customer,
            "UNPAID-OLD",
            datetime(2026, 6, 1),
            payment_status="unpaid",
        )
        self.add_order(
            second_customer,
            "PARTIAL-NEW",
            datetime(2026, 6, 2),
            payment_status="partial",
        )
        self.add_order(
            first_customer,
            "PAID-HIDDEN",
            datetime(2026, 6, 3),
            payment_status="paid",
        )

        html = self.client.get("/finance/payments").get_data(as_text=True)

        self.assertIn("待收款/未结清订单", html)
        self.assertIn("UNPAID-OLD", html)
        self.assertIn("甲客户", html)
        self.assertIn("PARTIAL-NEW", html)
        self.assertIn("乙客户", html)
        self.assertNotIn("PAID-HIDDEN", html)
        self.assertLess(html.index("PARTIAL-NEW"), html.index("UNPAID-OLD"))
        self.assertIn("待核对", html)

    def test_mark_paid_requires_post_and_updates_order(self):
        self.require_feature()
        customer_id = self.add_customer()
        order_id = self.add_order(
            customer_id,
            "PAY-ME-001",
            datetime(2026, 6, 1),
            payment_status="partial",
        )

        self.assertEqual(
            self.client.get(f"/finance/mark_paid/{order_id}").status_code, 405
        )
        response = self.client.post(
            f"/finance/mark_paid/{order_id}", follow_redirects=True
        )

        self.assertIn(
            "订单 PAY-ME-001 已标记为已付款", response.get_data(as_text=True)
        )
        with self.app.app_context():
            self.assertEqual(db.session.get(Order, order_id).payment_status, "paid")

    def test_mark_paid_returns_404_for_unknown_order(self):
        self.require_feature()
        self.assertEqual(self.client.post("/finance/mark_paid/9999").status_code, 404)


if __name__ == "__main__":
    unittest.main()
