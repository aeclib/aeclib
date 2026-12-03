from __future__ import annotations

import math
from typing import Any, Dict, Optional

from .constants import (
    DEFAULT_CONSERVATIVE_KE,
    DEFAULT_ENCLOSURE_CLASSIFICATION,
    DEFAULT_K_ZT,
    DEFAULT_RISK_CATEGORY,
    DEFAULT_STRUCTURE_TYPE,
    GCPI_VALUES,
    KD_VALUES,
    KE_ELEVATION_COEFFICIENT_FT,
    EnclosureClassification,
    ExposureCategory,
    RiskCategory,
    WindStructureType,
)


def validate_risk_category(risk_category: RiskCategory) -> RiskCategory:
    """
    Validate and normalize a building Risk Category.

    Applicable to:
    - ASCE 7-22 Table 1.5-1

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


def validate_exposure_category(exposure_category: ExposureCategory) -> ExposureCategory:
    """
    Validate and normalize a surface roughness Exposure Category.

    Applicable to:
    - ASCE 7-22 Section 26.7.3

    Args:
        exposure_category: Surface roughness exposure category (B, C, or D).

    Returns:
        Normalized ExposureCategory enum member.
    """
    if isinstance(exposure_category, ExposureCategory):
        return exposure_category
    normalized = str(exposure_category).strip().upper()
    try:
        return ExposureCategory(normalized)
    except ValueError as exc:
        valid = ", ".join(item.value for item in ExposureCategory)
        raise ValueError(f"Invalid exposure_category '{exposure_category}'. Expected one of: {valid}.") from exc


def validate_enclosure_classification(
    enclosure_classification: EnclosureClassification,
) -> EnclosureClassification:
    """
    Validate and normalize a building Enclosure Classification.

    Applicable to:
    - ASCE 7-22 Section 26.2

    Args:
        enclosure_classification: Building enclosure classification.

    Returns:
        Normalized EnclosureClassification enum member.
    """
    if isinstance(enclosure_classification, EnclosureClassification):
        return enclosure_classification
    normalized = str(enclosure_classification).strip().lower().replace(" ", "_").replace("-", "_")
    try:
        return EnclosureClassification(normalized)
    except ValueError as exc:
        valid = ", ".join(item.value for item in EnclosureClassification)
        raise ValueError(
            f"Invalid enclosure_classification '{enclosure_classification}'. Expected one of: {valid}."
        ) from exc


def get_kd(structure_type: WindStructureType = WindStructureType.BUILDINGS) -> Dict[str, Any]:
    """
    Retrieve the Wind Directionality Factor (K_d) for a given structure type.

    Applicable to:
    - ASCE 7-22 Table 26.6-1

    Args:
        structure_type: Structure classification.

    Returns:
        Dictionary with "value" and "structure_type" keys.
    """
    if isinstance(structure_type, WindStructureType):
        st = structure_type
    else:
        normalized = str(structure_type).strip().lower().replace(" ", "_").replace("-", "_")
        try:
            st = WindStructureType(normalized)
        except ValueError as exc:
            valid = ", ".join(item.value for item in WindStructureType)
            raise ValueError(f"Invalid structure_type '{structure_type}'. Expected one of: {valid}.") from exc

    return {
        "value": KD_VALUES[st],
        "structure_type": st.value,
    }


def calc_ke(elevation_ft: Optional[float] = None, conservative: bool = False) -> Dict[str, Any]:
    """
    Calculate the Ground Elevation Factor (K_e) from ground elevation above sea level.

    Applicable to:
    - ASCE 7-22 Section 26.9
    - ASCE 7-22 Table 26.9-1

    Args:
        elevation_ft: Ground elevation above sea level in feet (z_e). Optional when conservative is True.
        conservative: If True, return the permitted conservative factor of 1.00.

    Returns:
        Dictionary with "value", "elevation_ft", and "conservative" keys.
    """
    if conservative:
        # Conservative factor K_e = 1.00 permitted for all elevations (ASCE 7-22 Table 26.9-1 Note 2)
        return {
            "value": 1.0,
            "elevation_ft": float(elevation_ft) if elevation_ft is not None else None,
            "conservative": True,
        }

    if elevation_ft is None:
        raise ValueError("elevation_ft is required when conservative is False.")

    z_e = float(elevation_ft)
    # K_e = exp(-0.0000362 * z_e) for z_e in feet (ASCE 7-22 Table 26.9-1 Note 1)
    value = round(math.exp(-KE_ELEVATION_COEFFICIENT_FT * z_e), 4)
    return {
        "value": value,
        "elevation_ft": z_e,
        "conservative": False,
    }


def get_gcpi(enclosure_classification: EnclosureClassification) -> Dict[str, Any]:
    """
    Retrieve the Internal Pressure Coefficient (GC_pi) for a building enclosure classification.

    Applicable to:
    - ASCE 7-22 Table 26.13-1

    Args:
        enclosure_classification: Building enclosure classification.

    Returns:
        Dictionary with "positive", "negative", and "enclosure_classification" keys.
    """
    enc = validate_enclosure_classification(enclosure_classification)
    pos, neg = GCPI_VALUES[enc]
    return {
        "positive": pos,
        "negative": neg,
        "enclosure_classification": enc.value,
    }


def build_wind_criteria(
    basic_wind_speed_mph: float,
    exposure_category: ExposureCategory,
    risk_category: Optional[RiskCategory] = None,
    enclosure_classification: Optional[EnclosureClassification] = None,
    elevation_ft: Optional[float] = None,
    conservative_ke: bool = DEFAULT_CONSERVATIVE_KE,
    k_zt: Optional[float] = None,
    structure_type: Optional[WindStructureType] = None,
) -> Dict[str, Any]:
    """
    Validate and assemble site wind design criteria parameters.

    Applicable to:
    - ASCE 7-22 Chapter 26
    - ASCE 7-22 Table 1.5-1
    - ASCE 7-22 Table 26.6-1
    - ASCE 7-22 Section 26.7.3
    - ASCE 7-22 Section 26.8
    - ASCE 7-22 Table 26.9-1
    - ASCE 7-22 Table 26.13-1

    Args:
        basic_wind_speed_mph: Basic wind speed V (3-second gust at 33 ft, Exposure C) in mph.
        exposure_category: Surface roughness exposure category.
        risk_category: Building risk category (defaults to Risk Category II when omitted).
        enclosure_classification: Building enclosure classification (defaults to enclosed when omitted).
        elevation_ft: Site elevation above sea level in feet (optional when conservative_ke is True).
        conservative_ke: Whether to apply the conservative K_e = 1.00 factor.
        k_zt: Topographic factor K_zt (defaults to 1.0 when omitted; must be >= 1.0).
        structure_type: Structure classification for K_d lookup (defaults to buildings when omitted).

    Returns:
        Dictionary of normalized wind design criteria parameters.
    """
    speed = float(basic_wind_speed_mph)
    if speed <= 0:
        raise ValueError(f"basic_wind_speed_mph must be positive, got {basic_wind_speed_mph}.")

    # Topographic factor K_zt defaults to 1.0 and cannot be less than 1.0 (ASCE 7-22 Section 26.8)
    topo = DEFAULT_K_ZT if k_zt is None else float(k_zt)
    if topo < 1.0:
        raise ValueError(f"k_zt must be >= 1.0, got {k_zt}.")

    risk = validate_risk_category(DEFAULT_RISK_CATEGORY if risk_category is None else risk_category)
    exposure = validate_exposure_category(exposure_category)
    enclosure = DEFAULT_ENCLOSURE_CLASSIFICATION if enclosure_classification is None else enclosure_classification
    st = DEFAULT_STRUCTURE_TYPE if structure_type is None else structure_type

    kd_res = get_kd(st)
    ke_res = calc_ke(elevation_ft, conservative=conservative_ke)
    gcpi_res = get_gcpi(enclosure)

    return {
        "basic_wind_speed_mph": speed,
        "risk_category": risk.value,
        "exposure_category": exposure.value,
        "site_elevation_ft": ke_res["elevation_ft"],
        "k_d": kd_res["value"],
        "k_e": ke_res["value"],
        "k_zt": topo,
        "enclosure_classification": gcpi_res["enclosure_classification"],
        "gc_pi_pos": gcpi_res["positive"],
        "gc_pi_neg": gcpi_res["negative"],
    }
