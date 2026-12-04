"""
Authentication router re-export for the CareerSync HTTP API.

Local account endpoints (``/auth/register``, ``/auth/login``, ``/auth/logout``,
``/auth/status``, ``/auth/me``) are implemented in :mod:`app.auth.routes`.
"""

from app.auth.routes import router

__all__ = ["router"]
