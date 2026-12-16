"""Production WSGI entrypoint.

Run with gunicorn (Docker/Linux):  gunicorn wsgi:app --bind 0.0.0.0:$PORT
The Flask development server in run.py is for local development only.
"""

from app import app

__all__ = ["app"]
