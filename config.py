import os
from dotenv import load_dotenv

load_dotenv() # Load environment variables from .env file


def _require_env(key, default=None):
    """Get an environment variable, raising an error if required and missing."""
    value = os.environ.get(key, default)
    if value is None:
        raise ValueError(f"Missing required environment variable: {key}. "
                         f"Please set it in your .env file. See .env.example for reference.")
    return value


class Config:
    SECRET_KEY = _require_env('SECRET_KEY', 'dev-secret-key-change-in-production')
    MAIL_SERVER = 'smtp.gmail.com'
    MAIL_PORT = 587
    MAIL_USE_TLS = True
    MAIL_USERNAME = _require_env('MAIL_USERNAME')
    MAIL_PASSWORD = _require_env('MAIL_PASSWORD')
    ADMIN_EMAIL = os.environ.get('ADMIN_EMAIL', '')

    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL', 'sqlite:///site.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    CELERY_BROKER_URL = os.environ.get('CELERY_BROKER_URL', 'redis://localhost:6379/0')
    CELERY_RESULT_BACKEND = os.environ.get('CELERY_RESULT_BACKEND', 'redis://localhost:6379/0')

    GEMINI_API_KEY = _require_env('GEMINI_API_KEY')

    # For URL generation (local development)
    SERVER_NAME = os.environ.get('SERVER_NAME', 'localhost:5000')
    PREFERRED_URL_SCHEME = os.environ.get('PREFERRED_URL_SCHEME', 'http')

    # OpenWeatherMap API Key (Free tier allows 1,000 calls/day)
    # Sign up here: https://openweathermap.org/api
    OPENWEATHERMAP_API_KEY = _require_env('OPENWEATHERMAP_API_KEY')