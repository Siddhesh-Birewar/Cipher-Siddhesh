"""Plug-and-Play Department Onboarding package for CIPHER."""

from app.departments.onboarder import (
    ALLOWED_CLEARANCE_LEVELS,
    DepartmentConfigPayload,
    list_departments,
    onboard_department,
)

__all__ = [
    "ALLOWED_CLEARANCE_LEVELS",
    "DepartmentConfigPayload",
    "list_departments",
    "onboard_department",
]
