"""Custom exceptions used across Smart Life Planner."""


class SmartPlannerError(Exception):
    """Base class for every application-specific error."""


class ValidationError(SmartPlannerError, ValueError):
    """User input or a value failed validation."""


class DestinationError(SmartPlannerError, ValueError):
    """Destination is unknown or its cost information is missing/invalid."""


class PlanError(SmartPlannerError):
    """A trip-plan workflow rule was broken (e.g. nothing to confirm)."""


class BudgetError(SmartPlannerError):
    """A monthly-budget rule was broken (duplicate category, unknown expense...)."""


class DataFileError(SmartPlannerError):
    """A data file could not be written."""


class ReportError(SmartPlannerError):
    """Report data is invalid or inconsistent."""


class PDFGenerationError(ReportError):
    """A PDF could not be produced."""
