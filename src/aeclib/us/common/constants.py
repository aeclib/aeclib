from __future__ import annotations

from enum import Enum
from typing import Optional


class IbcEdition(str, Enum):
    """Supported International Building Code (IBC) editions."""

    IBC_2015 = "ibc2015"
    IBC_2018 = "ibc2018"
    IBC_2021 = "ibc2021"
    IBC_2024 = "ibc2024"


class RiskCategory(str, Enum):
    """Building Risk Categories per IBC Table 1604.5 and ASCE 7 Table 1.5-1."""

    I = "I"  # noqa: E741
    II = "II"
    III = "III"
    IV = "IV"


DEFAULT_IBC_EDITION: IbcEdition = IbcEdition.IBC_2024
DEFAULT_RISK_CATEGORY: RiskCategory = RiskCategory.II


def validate_ibc_edition(edition: Optional[IbcEdition | str]) -> IbcEdition:
    """
    Validate and normalize an IBC standard edition.

    Applicable to:
    - IBC 2015 / 2018 / 2021 / 2024

    Args:
        edition: IBC edition enum or string (defaults to IBC 2024 when omitted).

    Returns:
        Normalized IbcEdition enum member.
    """
    if edition is None:
        return DEFAULT_IBC_EDITION
    if isinstance(edition, IbcEdition):
        return edition
    normalized = str(edition).strip().lower().replace("-", "").replace("_", "").replace(" ", "")
    try:
        return IbcEdition(normalized)
    except ValueError as exc:
        valid = ", ".join(item.value for item in IbcEdition)
        raise ValueError(f"Invalid IBC edition '{edition}'. Expected one of: {valid}.") from exc


def validate_risk_category(risk_category: RiskCategory | str) -> RiskCategory:
    """
    Validate and normalize a building Risk Category.

    Applicable to:
    - IBC 2015 / 2018 / 2021 / 2024 Table 1604.5
    - ASCE 7-10 / 7-16 / 7-22 Table 1.5-1

    Args:
        risk_category: Building risk category (I, II, III, or IV).

    Returns:
        Normalized RiskCategory enum member.
    """
    if isinstance(risk_category, RiskCategory):
        return risk_category
    normalized = str(risk_category).strip().upper()
    try:
        return RiskCategory(normalized)
    except ValueError as exc:
        valid = ", ".join(item.value for item in RiskCategory)
        raise ValueError(f"Invalid risk_category '{risk_category}'. Expected one of: {valid}.") from exc
