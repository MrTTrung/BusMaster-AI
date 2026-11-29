import re
from typing import Optional

# Shared phone normalization for schemas that store user/contact phones.
LOCAL_PHONE_PATTERN = re.compile(r"^0\d{9,10}$")
INTERNATIONAL_PHONE_PATTERN = re.compile(r"^\+84\d{9,10}$")


def normalize_phone(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    if not isinstance(value, str):
        return value

    cleaned = re.sub(r"[\s.\-()]", "", value)
    if not cleaned:
        raise ValueError("Phone number must not be empty")
    if not (
        LOCAL_PHONE_PATTERN.fullmatch(cleaned)
        or INTERNATIONAL_PHONE_PATTERN.fullmatch(cleaned)
    ):
        raise ValueError("Invalid phone number")
    return cleaned
