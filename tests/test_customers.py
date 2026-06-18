import importlib
import sys
import unittest
from pathlib import Path

from flask import Flask


PROJECT_ROOT = Path(__file__).resolve().parents[1]
CUSTOMER_FILE = PROJECT_ROOT / "customer.py"
sys.path.insert(0, str(PROJECT_ROOT))

from models import Customer, Order, db  # noqa: E402


class CustomerCrudTestCase(unittest.TestCase):
    def setUp(self):
        self.feature_exists = CUSTOMER_FILE.exists()
        if not self.feature_exists:
            return

        customer_module = importlib.import_module("customer")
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
        self.app.register_blueprint(customer_module.customer_bp, url_prefix="/customers")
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
        self.assertTrue(self.feature_exists, "customer.py 尚未创建")

    def add_customer(self, name="测试客户", customer_type="B2C"):
        with self.app.app_context():
            customer = Customer(
                name=name,
                phone="13800000000",
                email="customer@example.com",
                address="上海市浦东新区",
                customer_type=customer_type,
            )
            db.session.add(customer)
            db.session.commit()
            return customer.id

    def test_list_supports_name_search(self):
        self.require_feature()
        self.add_customer("东方贸易")
        self.add_customer("海洋物流", "B2B")

        response = self.client.get("/customers?search=东方")
        html = response.get_data(as_text=True)

        self.assertEqual(response.status_code, 200)
        self.assertIn("东方贸易", html)
        self.assertNotIn("海洋物流", html)
        self.assertIn("新增客户", html)

    def test_add_form_only_offers_b2c_and_b2b(self):
        self.require_feature()
        html = self.client.get("/customers/add").get_data(as_text=True)

        self.assertIn('value="B2C"', html)
        self.assertIn('value="B2B"', html)
        self.assertNotIn('value="C2C"', html)

    def test_add_rejects_blank_name_and_invalid_customer_type(self):
        self.require_feature()
        response = self.client.post(
            "/customers/add",
            data={"name": "  ", "customer_type": "C2C"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("请输入客户姓名", response.get_data(as_text=True))
        with self.app.app_context():
            self.assertEqual(db.session.query(Customer).count(), 0)

    def test_add_creates_customer_and_flashes_success(self):
        self.require_feature()
        response = self.client.post(
            "/customers/add",
            data={
                "name": "星河商贸",
                "phone": "13900000000",
                "email": "hello@example.com",
                "address": "深圳市南山区",
                "customer_type": "B2B",
            },
            follow_redirects=True,
        )

        html = response.get_data(as_text=True)
        self.assertIn("客户新增成功", html)
        self.assertIn("星河商贸", html)
        with self.app.app_context():
            customer = db.session.query(Customer).one()
            self.assertEqual(customer.customer_type, "B2B")

    def test_edit_updates_customer(self):
        self.require_feature()
        customer_id = self.add_customer("旧名称")

        response = self.client.post(
            f"/customers/edit/{customer_id}",
            data={
                "name": "新名称",
                "phone": "",
                "email": "new@example.com",
                "address": "北京市朝阳区",
                "customer_type": "B2B",
            },
            follow_redirects=True,
        )

        self.assertIn("客户信息更新成功", response.get_data(as_text=True))
        with self.app.app_context():
            customer = db.session.get(Customer, customer_id)
            self.assertEqual(customer.name, "新名称")
            self.assertEqual(customer.phone, "")
            self.assertEqual(customer.customer_type, "B2B")

    def test_delete_requires_post_and_removes_customer(self):
        self.require_feature()
        customer_id = self.add_customer()

        self.assertEqual(self.client.get(f"/customers/delete/{customer_id}").status_code, 405)
        response = self.client.post(
            f"/customers/delete/{customer_id}", follow_redirects=True
        )

        self.assertIn("客户删除成功", response.get_data(as_text=True))
        with self.app.app_context():
            self.assertIsNone(db.session.get(Customer, customer_id))

    def test_delete_preserves_customer_with_orders(self):
        self.require_feature()
        customer_id = self.add_customer()
        with self.app.app_context():
            db.session.add(
                Order(
                    tracking_number="TEST-ORDER-001",
                    customer_id=customer_id,
                    courier_company="DHL",
                    sender_name="寄件人",
                    sender_phone="13800000001",
                    sender_address="上海",
                    receiver_name="收件人",
                    receiver_phone="13800000002",
                    receiver_address="纽约",
                )
            )
            db.session.commit()

        response = self.client.post(
            f"/customers/delete/{customer_id}", follow_redirects=True
        )

        self.assertIn("该客户存在关联订单，无法删除", response.get_data(as_text=True))
        with self.app.app_context():
            self.assertIsNotNone(db.session.get(Customer, customer_id))


if __name__ == "__main__":
    unittest.main()
