from __future__ import annotations

from enum import Enum


class AwpaUseCategory(str, Enum):
    """AWPA U1 preservative-treated wood use categories applicable to sill and framing members."""

    UC1 = "UC1"  # Interior construction, dry
    UC2 = "UC2"  # Interior construction, damp
    UC3A = "UC3A"  # Exterior construction, above ground, coated
    UC3B = "UC3B"  # Exterior construction, above ground, uncoated
    UC4A = "UC4A"  # Ground contact, general use
    UC4B = "UC4B"  # Ground contact, heavy duty
    UC4C = "UC4C"  # Ground contact, extreme duty


# Minimum AWPA use categories permitted for sill/bottom plates on concrete in direct earth contact
ACCEPTABLE_SILL_PLATE_USE_CATEGORIES = frozenset(
    {
        AwpaUseCategory.UC2,
        AwpaUseCategory.UC3A,
        AwpaUseCategory.UC3B,
        AwpaUseCategory.UC4A,
        AwpaUseCategory.UC4B,
        AwpaUseCategory.UC4C,
    }
)
