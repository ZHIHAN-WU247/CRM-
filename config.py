import os


class Config:
    SQLALCHEMY_DATABASE_URI = "sqlite:///data/express.db"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-key-change-me")
    DEBUG = os.getenv("FLASK_DEBUG", "true").lower() in {"1", "true", "yes"}
