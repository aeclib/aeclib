from __future__ import annotations

from typing import Optional

from aeclib.core import ComplianceResult, ComplianceStatus

from .constants import ACCEPTABLE_SILL_PLATE_USE_CATEGORIES, AwpaUseCategory


def validate_sill_plate_decay_protection(
    resting_on_earth_contact_concrete: bool,
    is_preservative_treated: bool,
    is_naturally_durable: bool = False,
    awpa_use_category: Optional[AwpaUseCategory] = None,
) -> ComplianceResult:
    """
    Validate decay protection for wood sills or bottom plates bearing on concrete or masonry
    in direct contact with earth.

    Applicable to:
    - IRC 2024 Section R304.1
    - IBC 2024 Section 2304.12.1.4

    Args:
        resting_on_earth_contact_concrete: True if the wood sill/plate rests directly on concrete
            or masonry that is in direct contact with earth.
        is_preservative_treated: True if the wood sill/plate is preservative-treated.
        is_naturally_durable: True if the wood is an approved naturally durable species (heartwood).
        awpa_use_category: Optional AWPA U1 use category specified for preservative-treated lumber
            (must be UC2 or higher when provided).

    Returns:
        ComplianceResult (PASS, FAIL, or NOT_APPLICABLE).
    """
    if not resting_on_earth_contact_concrete:
        return ComplianceResult(
            status=ComplianceStatus.NOT_APPLICABLE,
            message=(
                "[NOT_APPLICABLE] Decay protection is not required for wood sills/plates "
                "not bearing on concrete or masonry in direct contact with earth."
            ),
        )

    if is_naturally_durable:
        return ComplianceResult(status=ComplianceStatus.PASS)

    if not is_preservative_treated:
        return ComplianceResult(
            status=ComplianceStatus.FAIL,
            message=(
                "[FAIL] Wood sills or bottom plates resting on concrete or masonry in direct "
                "contact with earth must be preservative-treated or naturally durable wood."
            ),
        )

    if awpa_use_category is not None:
        try:
            normalized = (
                awpa_use_category
                if isinstance(awpa_use_category, AwpaUseCategory)
                else AwpaUseCategory(str(awpa_use_category).strip().upper())
            )
        except ValueError as exc:
            valid = ", ".join(item.value for item in AwpaUseCategory)
            raise ValueError(
                f"Unknown AWPA use category '{awpa_use_category}'. Expected one of: {valid}."
            ) from exc

        if normalized not in ACCEPTABLE_SILL_PLATE_USE_CATEGORIES:
            return ComplianceResult(
                status=ComplianceStatus.FAIL,
                message=(
                    f"[FAIL] AWPA use category '{normalized.value}' is insufficient for a sill/bottom "
                    "plate bearing on concrete in direct contact with earth (UC2 or higher required)."
                ),
            )

    return ComplianceResult(status=ComplianceStatus.PASS)
