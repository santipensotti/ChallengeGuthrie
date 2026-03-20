import os


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-key")

    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL", "sqlite:////tmp/app.db")
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    OLLAMA_BASE_URL = os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434")
    OLLAMA_DEFAULT_MODEL = os.environ.get("OLLAMA_DEFAULT_MODEL", "gemma3:270m")

    ROUTER_MIN_SCORE = int(os.environ.get("ROUTER_MIN_SCORE", "1"))