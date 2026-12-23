"""
Custom exception handler and exception classes.

WHY custom exceptions: DRF's default error responses are inconsistent
(sometimes a dict, sometimes a list, different shapes for different errors).
We enforce ONE consistent error shape across the entire API for predictable
client-side error handling.
"""

import uuid
import traceback
import logging

from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import APIException
from rest_framework.views import exception_handler as drf_exception_handler

logger = logging.getLogger(__name__)


def custom_exception_handler(exc, context):
    """
    Wraps DRF's default exception handler to produce consistent error responses.

    Every error response follows this shape:
    {
        "success": false,
        "error": {
            "code": "machine_readable_code",
            "message": "Human readable summary",
            "details": { ... }
        },
        "meta": {
            "request_id": "uuid",
            "timestamp": "iso-8601"
        }
    }
    """
    # Let DRF handle the exception first to get the Response object
    response = drf_exception_handler(exc, context)

    # Generate a unique request ID for log tracing
    request_id = str(uuid.uuid4())

    if response is not None:
        # Extract error details from DRF's response
        error_data = response.data
        code = _get_error_code(exc, response.status_code)
        message = _get_error_message(exc, error_data)
        details = _get_error_details(error_data)

        response.data = {
            "success": False,
            "error": {
                "code": code,
                "message": message,
                "details": details,
            },
            "meta": {
                "request_id": request_id,
                "timestamp": timezone.now().isoformat(),
            },
        }

        # Log the error for debugging
        logger.warning(
            "API Error [%s] %s: %s (request_id=%s)",
            response.status_code,
            code,
            message,
            request_id,
        )
    else:
        # Unhandled exception — return 500 Internal Server Error
        logger.error(
            "Unhandled exception (request_id=%s): %s\n%s",
            request_id,
            str(exc),
            traceback.format_exc(),
        )

        from rest_framework.response import Response

        response = Response(
            {
                "success": False,
                "error": {
                    "code": "internal_server_error",
                    "message": "An unexpected error occurred. Please try again later.",
                    "details": {},
                },
                "meta": {
                    "request_id": request_id,
                    "timestamp": timezone.now().isoformat(),
                },
            },
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    return response


def _get_error_code(exc, status_code):
    """Map exception to a machine-readable error code."""
    if hasattr(exc, "default_code"):
        return exc.default_code

    code_map = {
        400: "validation_error",
        401: "authentication_failed",
        403: "permission_denied",
        404: "not_found",
        405: "method_not_allowed",
        429: "rate_limit_exceeded",
        500: "internal_server_error",
    }
    return code_map.get(status_code, "error")


def _get_error_message(exc, error_data):
    """Extract a human-readable message from the exception."""
    if hasattr(exc, "detail"):
        if isinstance(exc.detail, str):
            return exc.detail
        if isinstance(exc.detail, list):
            return exc.detail[0] if exc.detail else "An error occurred."
    return str(exc) if str(exc) else "An error occurred."


def _get_error_details(error_data):
    """Extract field-level error details from DRF's error response."""
    if isinstance(error_data, dict):
        # DRF returns field errors as {field: [errors]}
        details = {}
        for key, value in error_data.items():
            if key == "detail":
                continue  # Already extracted as message
            if isinstance(value, list):
                details[key] = [str(v) for v in value]
            else:
                details[key] = str(value)
        return details if details else {}
    if isinstance(error_data, list):
        return {"non_field_errors": [str(e) for e in error_data]}
    return {}


# ── Custom Exception Classes ────────────────────────
# WHY custom exceptions: Provide specific error codes and
# appropriate HTTP status codes for different error scenarios.

class AppException(APIException):
    """Base exception for all application-specific errors."""
    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "An application error occurred."
    default_code = "app_error"


class ResourceNotFound(AppException):
    status_code = status.HTTP_404_NOT_FOUND
    default_detail = "The requested resource was not found."
    default_code = "resource_not_found"


class PermissionDenied(AppException):
    status_code = status.HTTP_403_FORBIDDEN
    default_detail = "You do not have permission to perform this action."
    default_code = "permission_denied"


class RateLimitExceeded(AppException):
    status_code = status.HTTP_429_TOO_MANY_REQUESTS
    default_detail = "Rate limit exceeded. Please try again later."
    default_code = "rate_limit_exceeded"


class ValidationFailed(AppException):
    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Validation failed."
    default_code = "validation_error"


class ConflictError(AppException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "This action conflicts with the current state."
    default_code = "conflict"


class AccountDeactivated(AppException):
    status_code = status.HTTP_403_FORBIDDEN
    default_detail = "This account has been deactivated."
    default_code = "account_deactivated"
