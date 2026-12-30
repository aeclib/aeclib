from __future__ import annotations

from typing import Optional

from aeclib.core import ComplianceResult, ComplianceStatus
from aeclib.us.structural.concrete.reinforcement import (
    HIGH_SEISMIC_DESIGN_CATEGORIES,
    VALID_SEISMIC_DESIGN_CATEGORIES,
)

from .constants import (
    MAX_ANCHOR_BOLT_END_DISTANCE_IN,
    MAX_ANCHOR_BOLT_SPACING_HIGH_DEMAND_IN,
    MAX_ANCHOR_BOLT_SPACING_STANDARD_IN,
    MIN_ANCHOR_BOLT_DIAMETER_IN,
    MIN_ANCHOR_BOLT_EMBEDMENT_IN,
    MIN_ANCHOR_BOLT_END_DISTANCE_IN,
    MIN_ANCHOR_BOLTS_PER_PLATE_PIECE,
    MIN_SEISMIC_PLATE_WASHER_THICKNESS_IN,
    MIN_SEISMIC_PLATE_WASHER_WIDTH_IN,
)


def get_max_prescriptive_anchor_bolt_spacing_in(
    stories_supported: int = 1,
    is_braced_wall: bool = False,
) -> float:
    """
    Retrieve the maximum prescriptive on-center spacing (in inches) for cast-in-place anchor bolts.

    Applicable to:
    - IRC 2024 Sections R403.1.6, R602.11.1
    - IBC 2024 Section 2308.3.1

    Args:
        stories_supported: Number of stories supported by the foundation wall/footing.
        is_braced_wall: True if anchoring a braced wall line or shear wall.

    Returns:
        Maximum permitted anchor bolt spacing in inches (72 in standard, 48 in for > 2 stories or braced walls).
    """
    if stories_supported < 1:
        raise ValueError(f"stories_supported must be at least 1, got {stories_supported}.")

    if stories_supported > 2 or is_braced_wall:
        return MAX_ANCHOR_BOLT_SPACING_HIGH_DEMAND_IN
    return MAX_ANCHOR_BOLT_SPACING_STANDARD_IN


def validate_prescriptive_anchor_bolt_dimensions(
    diameter_in: float,
    embedment_in: float,
) -> ComplianceResult:
    """
    Validate prescriptive cast-in-place foundation anchor bolt diameter and concrete embedment.

    Applicable to:
    - IRC 2024 Section R403.1.6
    - IBC 2024 Section 2308.3.1

    Args:
        diameter_in: Anchor bolt nominal diameter in inches.
        embedment_in: Anchor bolt embedment depth into concrete in inches.

    Returns:
        ComplianceResult (PASS or FAIL).
    """
    failures = []
    if diameter_in < MIN_ANCHOR_BOLT_DIAMETER_IN:
        failures.append(
            f"Anchor bolt diameter {diameter_in} in is less than prescriptive minimum "
            f"{MIN_ANCHOR_BOLT_DIAMETER_IN} in."
        )
    if embedment_in < MIN_ANCHOR_BOLT_EMBEDMENT_IN:
        failures.append(
            f"Anchor bolt embedment {embedment_in} in is less than prescriptive minimum "
            f"{MIN_ANCHOR_BOLT_EMBEDMENT_IN} in."
        )

    if failures:
        return ComplianceResult(
            status=ComplianceStatus.FAIL,
            message=f"[FAIL] {' '.join(failures)}",
        )

    return ComplianceResult(status=ComplianceStatus.PASS)


def validate_prescriptive_anchor_bolt_layout(
    spacing_in: float,
    end_distance_in: float,
    bolts_per_plate_piece: int,
    in_middle_third: bool = True,
    stories_supported: int = 1,
    is_braced_wall: bool = False,
) -> ComplianceResult:
    """
    Validate prescriptive foundation anchor bolt spacing, end distance, count per sill piece, and plate placement.

    Applicable to:
    - IRC 2024 Sections R403.1.6, R602.11.1
    - IBC 2024 Section 2308.3.1

    Args:
        spacing_in: On-center anchor bolt spacing in inches.
        end_distance_in: Distance from bolt center to end of each sill plate section in inches.
        bolts_per_plate_piece: Number of anchor bolts per sill plate piece.
        in_middle_third: True if bolts are located within the middle third of the sill plate width.
        stories_supported: Number of stories supported by the foundation wall/footing.
        is_braced_wall: True if anchoring a braced wall line or shear wall.

    Returns:
        ComplianceResult (PASS or FAIL).
    """
    max_spacing = get_max_prescriptive_anchor_bolt_spacing_in(
        stories_supported=stories_supported,
        is_braced_wall=is_braced_wall,
    )

    failures = []
    if spacing_in > max_spacing:
        failures.append(f"Anchor bolt spacing {spacing_in} in exceeds prescriptive maximum {max_spacing} in.")
    if end_distance_in < MIN_ANCHOR_BOLT_END_DISTANCE_IN or end_distance_in > MAX_ANCHOR_BOLT_END_DISTANCE_IN:
        failures.append(
            f"Anchor bolt end distance {end_distance_in} in must be between "
            f"{MIN_ANCHOR_BOLT_END_DISTANCE_IN} in and {MAX_ANCHOR_BOLT_END_DISTANCE_IN} in."
        )
    if bolts_per_plate_piece < MIN_ANCHOR_BOLTS_PER_PLATE_PIECE:
        failures.append(
            f"Anchor bolt count per plate piece ({bolts_per_plate_piece}) is less than "
            f"minimum {MIN_ANCHOR_BOLTS_PER_PLATE_PIECE}."
        )
    if not in_middle_third:
        failures.append("Anchor bolts must be placed in the middle third of the sill plate width.")

    if failures:
        return ComplianceResult(
            status=ComplianceStatus.FAIL,
            message=f"[FAIL] {' '.join(failures)}",
        )

    return ComplianceResult(status=ComplianceStatus.PASS)


def validate_prescriptive_seismic_plate_washer(
    seismic_design_category: str,
    washer_width_in: Optional[float] = None,
    washer_thickness_in: Optional[float] = None,
) -> ComplianceResult:
    """
    Validate prescriptive steel plate washer dimensions for foundation anchor bolts in high seismic zones.

    Applicable to:
    - IRC 2024 Section R602.11.1
    - IBC 2024 Section 2308.3.1

    Args:
        seismic_design_category: Seismic Design Category (A, B, C, D, D0, D1, D2, E, or F).
        washer_width_in: Square plate washer side dimension in inches (minimum 3.0 in required in SDC D/D0-D2/E/F).
        washer_thickness_in: Steel plate washer thickness in inches (minimum 0.229 in required in SDC D/D0-D2/E/F).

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
                f"[NOT_APPLICABLE] Prescriptive seismic plate washers are not required "
                f"for Seismic Design Category {sdc}."
            ),
        )

    failures = []
    if washer_width_in is None or washer_width_in < MIN_SEISMIC_PLATE_WASHER_WIDTH_IN:
        failures.append(
            f"Plate washer width ({washer_width_in} in) is less than minimum "
            f"{MIN_SEISMIC_PLATE_WASHER_WIDTH_IN} in for Seismic Design Category {sdc}."
        )
    if washer_thickness_in is None or washer_thickness_in < MIN_SEISMIC_PLATE_WASHER_THICKNESS_IN:
        failures.append(
            f"Plate washer thickness ({washer_thickness_in} in) is less than minimum "
            f"{MIN_SEISMIC_PLATE_WASHER_THICKNESS_IN} in for Seismic Design Category {sdc}."
        )

    if failures:
        return ComplianceResult(
            status=ComplianceStatus.FAIL,
            message=f"[FAIL] {' '.join(failures)}",
        )

    return ComplianceResult(status=ComplianceStatus.PASS)
