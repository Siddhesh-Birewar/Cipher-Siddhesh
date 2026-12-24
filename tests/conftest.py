"""Pytest session defaults isolating unit tests from production .env runtime mode."""

import os

os.environ.setdefault("APP_ENV", "test")
