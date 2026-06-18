import importlib
import sys
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class ApplicationTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(PROJECT_ROOT))
        cls.app_module = importlib.import_module("app")
        cls.models_module = importlib.import_module("models")

    @classmethod
    def tearDownClass(cls):
        sys.path.remove(str(PROJECT_ROOT))

    def test_homepage_renders_management_shell(self):
        response = self.app_module.app.test_client().get("/")
        html = response.get_data(as_text=True)

        self.assertEqual(response.status_code, 200)
        self.assertIn("text/html", response.content_type)
        self.assertIn("欢迎使用跨境快递订单管理系统", html)
        self.assertIn("首页", html)
        self.assertIn("订单管理", html)
        self.assertIn("客户管理", html)
        self.assertIn("财务统计", html)
        self.assertIn("版权所有", html)
        self.assertIn("css/style.css", html)

    def test_stylesheet_defines_required_components(self):
        stylesheet = (PROJECT_ROOT / "static" / "css" / "style.css").read_text(
            encoding="utf-8"
        )

        self.assertIn("#2e7d32", stylesheet.lower())
        self.assertIn(".button", stylesheet)
        self.assertIn("table", stylesheet)
        self.assertIn(".card", stylesheet)
        self.assertIn("@media", stylesheet)

    def test_database_models_are_registered(self):
        with self.app_module.app.app_context():
            table_names = set(
                self.app_module.db.inspect(self.app_module.db.engine).get_table_names()
            )

        self.assertEqual(table_names, {"customers", "orders", "transactions"})
        self.assertTrue(hasattr(self.models_module, "Customer"))
        self.assertTrue(hasattr(self.models_module, "Order"))
        self.assertTrue(hasattr(self.models_module, "Transaction"))


if __name__ == "__main__":
    unittest.main()
