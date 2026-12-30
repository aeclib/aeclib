from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from aeclib.core import ComplianceResult, ComplianceStatus

VALID_SEISMIC_DESIGN_CATEGORIES = frozenset({"A", "B", "C", "D", "D0", "D1", "D2", "E", "F"})
HIGH_SEISMIC_DESIGN_CATEGORIES = frozenset({"D", "D0", "D1", "D2", "E", "F"})


@dataclass
class RebarProperties:
    nominal_diameter_in: float
    area_sq_in: float
    weight_lb_ft: float


# Standard US deformed bar properties mapping bar size to properties
REBAR_PROPERTIES = {
    3: RebarProperties(0.375, 0.11, 0.376),
    4: RebarProperties(0.500, 0.20, 0.668),
    5: RebarProperties(0.625, 0.31, 1.043),
    6: RebarProperties(0.750, 0.44, 1.502),
    7: RebarProperties(0.875, 0.60, 2.044),
    8: RebarProperties(1.000, 0.79, 2.670),
    9: RebarProperties(1.128, 1.00, 3.400),
    10: RebarProperties(1.270, 1.27, 4.303),
    11: RebarProperties(1.410, 1.56, 5.313),
    14: RebarProperties(1.693, 2.25, 7.650),
    18: RebarProperties(2.257, 4.00, 13.600),
}


def validate_minimum_reinforcement(
    steel_area_sq_in: float,
    width_in: float,
    thickness_in: float,
) -> ComplianceResult:
    """
    Validates reinforcement steel area against ACI 318 minimum temperature
    and shrinkage reinforcement limits (As_min = 0.0018 * b * h).

    Applicable to:
    - ACI 318-25 Section 24.4.3.2

    Args:
        steel_area_sq_in: Proposed reinforcement area in square inches.
        width_in: Footing width in inches (b).
        thickness_in: Footing thickness/height in inches (h).

    Returns:
        ComplianceResult (PASS or FAIL).
    """
    min_ratio = 0.0018
    as_min = min_ratio * width_in * thickness_in

    if steel_area_sq_in < as_min:
        return ComplianceResult(
            status=ComplianceStatus.FAIL,
            message=(
                f"[FAIL] Steel area {steel_area_sq_in:.3f} sq in is less than the ACI 318 "
                f"minimum temperature/shrinkage steel area of {as_min:.3f} sq in (0.0018 * b * h)."
            ),
        )

    return ComplianceResult(status=ComplianceStatus.PASS)


def calculate_development_length(
    bar_size: int,
    steel_yield_strength_psi: float,
    concrete_strength_psi: float,
    is_top_bar: bool = False,
    is_epoxy_coated: bool = False,
) -> float:
    """
    Calculates the tension development length (l_d) in inches for deformed bars
    according to ACI 318 simplified equations.

    Applicable to:
    - ACI 318-25 Section 25.4.2

    Args:
        bar_size: Standard US bar size number (3 through 11).
        steel_yield_strength_psi: Reinforcement yield strength (fy) in psi.
        concrete_strength_psi: Concrete compressive strength (f'c) in psi.
        is_top_bar: True if the bar is a horizontal top bar cast with > 12 in concrete below.
        is_epoxy_coated: True if the reinforcement is epoxy coated.

    Returns:
        The calculated tension development length in inches (minimum 12.0 inches).
    """
    if bar_size not in REBAR_PROPERTIES:
        raise ValueError(f"Unsupported bar size: #{bar_size}. Supported sizes: {list(REBAR_PROPERTIES.keys())}")

    d_b = REBAR_PROPERTIES[bar_size].nominal_diameter_in

    # Modification factors
    psi_t = 1.3 if is_top_bar else 1.0
    psi_e = 1.2 if is_epoxy_coated else 1.0

    # Product of psi_t * psi_e need not exceed 1.7 (ACI 25.4.2.4)
    if psi_t * psi_e > 1.7:
        psi_product = 1.7
    else:
        psi_product = psi_t * psi_e

    psi_g = 1.0  # Grade 60 (fy = 60,000 psi)
    lambda_factor = 1.0  # Normal weight concrete

    # Choose equation based on bar size
    if bar_size <= 6:
        numerator = steel_yield_strength_psi * psi_product * psi_g
        denominator = 25.0 * lambda_factor * (concrete_strength_psi**0.5)
    else:
        numerator = steel_yield_strength_psi * psi_product * psi_g
        denominator = 20.0 * lambda_factor * (concrete_strength_psi**0.5)

    l_d = (numerator / denominator) * d_b

    # Absolute minimum tension development length is 12 inches (ACI 25.4.2.1)
    return max(12.0, l_d)


def calculate_hooked_development_length(
    bar_size: int,
    steel_yield_strength_psi: float,
    concrete_strength_psi: float,
    is_epoxy_coated: bool = False,
) -> float:
    """
    Calculates the tension development length (l_dh) in inches for a standard hook
    according to ACI 318 simplified equations.

    Applicable to:
    - ACI 318-25 Section 25.4.3

    Args:
        bar_size: Standard US bar size number (3 through 11).
        steel_yield_strength_psi: Reinforcement yield strength (fy) in psi.
        concrete_strength_psi: Concrete compressive strength (f'c) in psi.
        is_epoxy_coated: True if the reinforcement is epoxy coated.

    Returns:
        The calculated tension development length for a hook in inches.
    """
    if bar_size not in REBAR_PROPERTIES:
        raise ValueError(f"Unsupported bar size: #{bar_size}. Supported sizes: {list(REBAR_PROPERTIES.keys())}")

    d_b = REBAR_PROPERTIES[bar_size].nominal_diameter_in

    psi_e = 1.2 if is_epoxy_coated else 1.0
    lambda_factor = 1.0  # Normal weight concrete

    # Basic development length for standard hook
    l_dh = (0.02 * psi_e * steel_yield_strength_psi / (lambda_factor * (concrete_strength_psi**0.5))) * d_b

    # Absolute minimums: 8 * d_b or 6 inches
    return max(l_dh, 8.0 * d_b, 6.0)


def validate_prescriptive_monolithic_footing_rebar(
    seismic_design_category: str,
    top_bar_count: int = 0,
    top_bar_size: Optional[int] = None,
    bottom_bar_count: int = 0,
    bottom_bar_size: Optional[int] = None,
    middle_third_bar_count: int = 0,
    middle_third_bar_size: Optional[int] = None,
) -> ComplianceResult:
    """
    Validate prescriptive continuous longitudinal reinforcement for monolithic
    slabs-on-ground with turned-down footings in high seismic design categories.

    Applicable to:
    - IRC 2024 Section R403.1.3.3

    Args:
        seismic_design_category: Seismic Design Category (A, B, C, D, D0, D1, D2, E, or F).
        top_bar_count: Number of continuous longitudinal bars placed near the top of the footing.
        top_bar_size: Standard US bar size for top continuous bars (e.g., 4 for #4).
        bottom_bar_count: Number of continuous longitudinal bars placed near the bottom of the footing.
        bottom_bar_size: Standard US bar size for bottom continuous bars (e.g., 4 for #4).
        middle_third_bar_count: Number of continuous longitudinal bars placed in the middle third of footing depth.
        middle_third_bar_size: Standard US bar size for middle-third continuous bars.

    Returns:
        ComplianceResult (PASS, FAIL, or NOT_APPLICABLE).
    """
    sdc = str(seismic_design_category).strip().upper()
    if sdc not in VALID_SEISMIC_DESIGN_CATEGORIES:
        raise ValueError(
            f"Unknown seismic design category: '{seismic_design_category}'. "
            f"Expected one of: {sorted(VALID_SEISMIC_DESIGN_CATEGORIES)}."
        )

    if sdc not in HIGH_SEISMIC_DESIGN_CATEGORIES:
        return ComplianceResult(
            status=ComplianceStatus.NOT_APPLICABLE,
            message=(
                f"[NOT_APPLICABLE] Prescriptive seismic footing reinforcement is not required "
                f"for Seismic Design Category {sdc}."
            ),
        )

    for size in (top_bar_size, bottom_bar_size, middle_third_bar_size):
        if size is not None and size not in REBAR_PROPERTIES:
            raise ValueError(f"Unsupported bar size: #{size}. Supported sizes: {list(REBAR_PROPERTIES.keys())}")

    # IRC 2024 R403.1.3.3 Option 1: at least one #4 top bar and one #4 bottom bar
    has_top_and_bottom = (
        top_bar_count >= 1
        and top_bar_size is not None
        and top_bar_size >= 4
        and bottom_bar_count >= 1
        and bottom_bar_size is not None
        and bottom_bar_size >= 4
    )

    # IRC 2024 R403.1.3.3 Option 2: at least one #5 bar or two #4 bars in the middle third
    has_middle_third = middle_third_bar_size is not None and (
        (middle_third_bar_count >= 1 and middle_third_bar_size >= 5)
        or (middle_third_bar_count >= 2 and middle_third_bar_size >= 4)
    )

    if has_top_and_bottom or has_middle_third:
        return ComplianceResult(status=ComplianceStatus.PASS)

    return ComplianceResult(
        status=ComplianceStatus.FAIL,
        message=(
            f"[FAIL] Monolithic turned-down footing in Seismic Design Category {sdc} requires "
            "at least one #4 top and one #4 bottom continuous bar, or at least one #5 or two #4 "
            "continuous bars in the middle third of footing depth."
        ),
    )
