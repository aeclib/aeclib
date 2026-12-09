from __future__ import annotations

from enum import Enum
from typing import Dict, Optional

from aeclib.us.common.constants import IbcEdition, validate_ibc_edition


class AsceEdition(str, Enum):
    """Supported ASCE 7 structural loading standard editions."""

    ASCE_7_10 = "asce7_10"
    ASCE_7_16 = "asce7_16"
    ASCE_7_22 = "asce7_22"


DEFAULT_ASCE_EDITION: AsceEdition = AsceEdition.ASCE_7_22

# Mapping from IBC edition to its referenced ASCE 7 structural standard edition
IBC_TO_ASCE_EDITION: Dict[IbcEdition, AsceEdition] = {
    IbcEdition.IBC_2015: AsceEdition.ASCE_7_10,
    IbcEdition.IBC_2018: AsceEdition.ASCE_7_16,
    IbcEdition.IBC_2021: AsceEdition.ASCE_7_16,
    IbcEdition.IBC_2024: AsceEdition.ASCE_7_22,
}


def resolve_asce_edition(edition: Optional[AsceEdition | IbcEdition | str]) -> AsceEdition:
    """
    Validate and resolve an ASCE 7 edition or IBC edition alias to an AsceEdition.

    Applicable to:
    - ASCE 7-10 / 7-16 / 7-22
    - IBC 2015 / 2018 / 2021 / 2024 Chapter 16

    Args:
        edition: AsceEdition, IbcEdition, or string identifier (defaults to ASCE 7-22 when omitted).

    Returns:
        Normalized AsceEdition enum member.
    """
    if edition is None:
        return DEFAULT_ASCE_EDITION
    if isinstance(edition, AsceEdition):
        return edition
    if isinstance(edition, IbcEdition):
        return IBC_TO_ASCE_EDITION[edition]

    normalized = str(edition).strip().lower().replace("-", "_").replace(" ", "_")
    try:
        return AsceEdition(normalized)
    except ValueError:
        pass

    try:
        ibc = validate_ibc_edition(edition)
        return IBC_TO_ASCE_EDITION[ibc]
    except ValueError as exc:
        valid_asce = ", ".join(item.value for item in AsceEdition)
        valid_ibc = ", ".join(item.value for item in IbcEdition)
        raise ValueError(
            f"Invalid structural edition '{edition}'. Expected ASCE ({valid_asce}) or IBC ({valid_ibc})."
        ) from exc
