"""Security utilities for sanitizing inputs and preventing injection attacks."""

import re
import html
from typing import Any, Dict


def sanitize_log_input(input_value: Any, max_length: int = 200) -> str:
    """Sanitize input for logging to prevent log injection attacks."""
    if input_value is None:
        return "None"
    
    sanitized = str(input_value)
    sanitized = sanitized.replace('\n', ' ').replace('\r', ' ')
    sanitized = re.sub(r'[\x00-\x1f\x7f-\x9f]', '', sanitized)
    
    if len(sanitized) > max_length:
        sanitized = sanitized[:max_length] + "..."
    
    return sanitized


def sanitize_html_output(input_value: str) -> str:
    """Sanitize HTML output to prevent XSS attacks."""
    if not input_value:
        return ""
    return html.escape(str(input_value), quote=True)


def generate_csrf_token() -> str:
    """Generate a secure CSRF token."""
    import secrets
    return secrets.token_urlsafe(32)


def validate_csrf_token(token: str, expected_token: str) -> bool:
    """Validate CSRF token using constant-time comparison."""
    if not token or not expected_token:
        return False
    return len(token) == len(expected_token) and sum(
        a != b for a, b in zip(token, expected_token)
    ) == 0