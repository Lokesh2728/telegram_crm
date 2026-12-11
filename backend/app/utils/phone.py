"""Phone number parsing, normalization, and masking utilities."""

import re
from app.core.exceptions import TelegramInvalidPhoneError

# E.164 format regex: optional +, followed by 7 to 15 digits
E164_REGEX = re.compile(r"^\+?[1-9]\d{6,14}$")


def normalize_phone_number(phone: str) -> str:
    """Normalize and validate international phone number.
    
    Removes spaces, hyphens, parentheses. Ensures leading '+' and valid digit count.
    Raises TelegramInvalidPhoneError if invalid.
    """
    if not phone or not isinstance(phone, str):
        raise TelegramInvalidPhoneError("Phone number is required.")

    # Remove formatting characters
    cleaned = re.sub(r"[\s\-\(\)\.]", "", phone.strip())

    if not cleaned.startswith("+"):
        cleaned = "+" + cleaned

    if not E164_REGEX.match(cleaned):
        raise TelegramInvalidPhoneError(
            f"Invalid phone number format: '{phone}'. Expected international format (e.g. +1234567890)."
        )

    return cleaned


def mask_phone_number(phone: str) -> str:
    """Mask phone number to obscure sensitive digits for safe API output.
    
    Example: '+1234567890' -> '+123****7890'
    """
    if not phone:
        return ""
    
    cleaned = phone.strip()
    if len(cleaned) <= 6:
        return cleaned[:2] + "****"

    prefix_len = 3 if cleaned.startswith("+") else 2
    suffix_len = 4
    masked_middle = "*" * max(3, len(cleaned) - prefix_len - suffix_len)
    return f"{cleaned[:prefix_len]}{masked_middle}{cleaned[-suffix_len:]}"


def phone_to_session_identifier(phone: str) -> str:
    """Derive safe filename session identifier from normalized phone number.
    
    Example: '+1234567890' -> 'session_1234567890'
    """
    digits_only = re.sub(r"\D", "", phone)
    return f"session_{digits_only}"

