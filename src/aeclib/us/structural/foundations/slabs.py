from __future__ import annotations

import logging

from aeclib.core import ComplianceResult, ComplianceStatus

from .constants import (
    IBC_COMMERCIAL_VAPOR_RETARDER_THICKNESS_MIL,
    MAX_GRANULAR_BASE_AGGREGATE_IN,
    MIN_GRANULAR_BASE_THICKNESS_IN,
    MIN_RADON_AGGREGATE_THICKNESS_IN,
    MIN_SLAB_THICKNESS_IN,
    MIN_VAPOR_RETARDER_LAP_IN,
    MIN_VAPOR_RETARDER_THICKNESS_MIL,
)

logger = logging.getLogger("aeclib")


def validate_slab_thickness(thickness_in: float) -> ComplianceResult:
    """
    Validate minimum concrete slab-on-ground thickness.

    Applicable to:
    - IBC 2024 Section 1907.3
    - IRC 2024 Section R506.1

    Args:
        thickness_in: Concrete slab thickness in inches.

    Returns:
        ComplianceResult (PASS or FAIL).
    """
    if thickness_in < MIN_SLAB_THICKNESS_IN:
        return ComplianceResult(
            status=ComplianceStatus.FAIL,
            message=(
                f"[FAIL] Concrete slab thickness {thickness_in} in is less than the minimum "
                f"required {MIN_SLAB_THICKNESS_IN} in."
            ),
        )
    return ComplianceResult(status=ComplianceStatus.PASS)


def validate_granular_base(
    thickness_in: float,
    max_aggregate_size_in: float,
    is_clean_graded: bool = True,
    is_well_drained_soil_exempt: bool = False,
) -> ComplianceResult:
    """
    Validate granular base course / capillary break beneath concrete slabs on ground.

    Applicable to:
    - IRC 2024 Section R506.2.2
    - IBC 2024 Section 1907

    Args:
        thickness_in: Base course thickness in inches.
        max_aggregate_size_in: Maximum aggregate particle size in inches.
        is_clean_graded: True if base material is clean graded gravel, crushed rock, or crushed stone.
        is_well_drained_soil_exempt: True if site soil qualifies for the well-drained soil exemption.

    Returns:
        ComplianceResult (PASS, FAIL, or NOT_APPLICABLE).
    """
    if is_well_drained_soil_exempt:
        return ComplianceResult(
            status=ComplianceStatus.NOT_APPLICABLE,
            message="[NOT_APPLICABLE] Granular base course is not required over exempt well-drained soils.",
        )

    failures = []
    if thickness_in < MIN_GRANULAR_BASE_THICKNESS_IN:
        failures.append(
            f"Granular base thickness {thickness_in} in is less than minimum {MIN_GRANULAR_BASE_THICKNESS_IN} in."
        )
    if max_aggregate_size_in > MAX_GRANULAR_BASE_AGGREGATE_IN:
        failures.append(
            f"Maximum aggregate size {max_aggregate_size_in} in exceeds limit of {MAX_GRANULAR_BASE_AGGREGATE_IN} in."
        )
    if not is_clean_graded:
        failures.append("Granular base material must be clean graded gravel, crushed rock, or crushed stone.")

    if failures:
        return ComplianceResult(
            status=ComplianceStatus.FAIL,
            message=f"[FAIL] {' '.join(failures)}",
        )

    return ComplianceResult(status=ComplianceStatus.PASS)


def validate_vapor_retarder(
    thickness_mil: float,
    lap_in: float = 6.0,
    meets_astm_e1745_class_a: bool = True,
    is_unheated_or_exempt: bool = False,
) -> ComplianceResult:
    """
    Validate under-slab vapor retarder thickness, seam lap, and ASTM E1745 Class A performance.

    Enforces the 10-mil ASTM E1745 Class A baseline that satisfies both 2024 IRC and 2024 IBC.
    When a design specifies at least 6-mil polyethylene with a 6-inch lap but does not meet
    the 10-mil ASTM E1745 Class A baseline, returns FAIL and logs that 6-mil polyethylene
    is permitted under IBC 2024 Section 1907.4.

    Applicable to:
    - IRC 2024 Section R506.2.3
    - IBC 2024 Section 1907.4

    Args:
        thickness_mil: Vapor retarder nominal thickness in mils.
        lap_in: Seam overlap width in inches.
        meets_astm_e1745_class_a: True if the membrane conforms to ASTM E1745 Class A.
        is_unheated_or_exempt: True for unheated/detached utility structures exempt from vapor retarders.

    Returns:
        ComplianceResult (PASS, FAIL, or NOT_APPLICABLE).
    """
    if is_unheated_or_exempt:
        return ComplianceResult(
            status=ComplianceStatus.NOT_APPLICABLE,
            message="[NOT_APPLICABLE] Vapor retarder is not required for exempt unheated structures.",
        )

    failures = []
    if thickness_mil < MIN_VAPOR_RETARDER_THICKNESS_MIL:
        failures.append(
            f"Vapor retarder thickness {thickness_mil} mil is less than the {MIN_VAPOR_RETARDER_THICKNESS_MIL} mil "
            "baseline."
        )
    if not meets_astm_e1745_class_a:
        failures.append("Vapor retarder must conform to ASTM E1745 Class A.")
    if lap_in < MIN_VAPOR_RETARDER_LAP_IN:
        failures.append(
            f"Vapor retarder seam lap {lap_in} in is less than minimum {MIN_VAPOR_RETARDER_LAP_IN} in."
        )

    if failures:
        ibc_note = ""
        if thickness_mil >= IBC_COMMERCIAL_VAPOR_RETARDER_THICKNESS_MIL and lap_in >= MIN_VAPOR_RETARDER_LAP_IN:
            ibc_note = (
                " Note: 6-mil polyethylene vapor retarder with 6 in lapped seams is acceptable "
                "for commercial structures per IBC 2024 Section 1907.4."
            )
            logger.info(ibc_note.strip())

        return ComplianceResult(
            status=ComplianceStatus.FAIL,
            message=f"[FAIL] {' '.join(failures)}{ibc_note}",
        )

    return ComplianceResult(status=ComplianceStatus.PASS)


def validate_passive_radon_subslab(
    has_soil_gas_retarder: bool,
    joints_and_penetrations_sealed: bool,
    aggregate_thickness_in: float,
    radon_control_required: bool = True,
) -> ComplianceResult:
    """
    Validate sub-slab passive radon / soil-gas control assembly requirements.

    Applicable to:
    - IRC 2024 Appendix AF

    Args:
        has_soil_gas_retarder: True if a continuous soil-gas retarder is installed beneath the slab.
        joints_and_penetrations_sealed: True if all slab joints and penetrations are sealed.
        aggregate_thickness_in: Thickness of gas-permeable aggregate layer beneath the retarder in inches.
        radon_control_required: True where passive radon control is adopted/required by the jurisdiction.

    Returns:
        ComplianceResult (PASS, FAIL, or NOT_APPLICABLE).
    """
    if not radon_control_required:
        return ComplianceResult(
            status=ComplianceStatus.NOT_APPLICABLE,
            message="[NOT_APPLICABLE] Passive radon sub-slab control is not required.",
        )

    failures = []
    if not has_soil_gas_retarder:
        failures.append("Continuous soil-gas retarder is required.")
    if not joints_and_penetrations_sealed:
        failures.append("Soil-gas retarder joints and slab penetrations must be sealed.")
    if aggregate_thickness_in < MIN_RADON_AGGREGATE_THICKNESS_IN:
        failures.append(
            f"Gas-permeable aggregate layer thickness {aggregate_thickness_in} in is less than "
            f"minimum {MIN_RADON_AGGREGATE_THICKNESS_IN} in."
        )

    if failures:
        return ComplianceResult(
            status=ComplianceStatus.FAIL,
            message=f"[FAIL] {' '.join(failures)}",
        )

    return ComplianceResult(status=ComplianceStatus.PASS)
