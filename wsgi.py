"""
WSGI entry point.
Gunicorn command:  gunicorn wsgi:app
"""
from app import app  # noqa: F401
