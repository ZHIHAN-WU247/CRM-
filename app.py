from pathlib import Path

from flask import Flask, render_template

from config import Config
from customer import customer_bp
from finance import finance_bp
from models import Customer, Order, Transaction, db
from order import order_bp


PROJECT_ROOT = Path(__file__).resolve().parent
DATA_DIR = PROJECT_ROOT / "data"

app = Flask(__name__, instance_path=str(PROJECT_ROOT))
app.config.from_object(Config)
db.init_app(app)
app.register_blueprint(customer_bp, url_prefix="/customers")
app.register_blueprint(order_bp, url_prefix="/orders")
app.register_blueprint(finance_bp, url_prefix="/finance")


@app.route("/")
def index():
    return render_template("index.html")


DATA_DIR.mkdir(parents=True, exist_ok=True)
with app.app_context():
    db.create_all()


if __name__ == "__main__":
    app.run(debug=app.config["DEBUG"])
