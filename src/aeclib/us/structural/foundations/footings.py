from __future__ import annotations

from typing import Dict, Optional

from aeclib.core import ComplianceResult, ComplianceStatus

from .constants import (
    MIN_EXTERIOR_FOOTING_DEPTH_IN,
    MIN_FOOTING_PROJECTION_IN,
    MIN_FOOTING_THICKNESS_IN,
    MIN_FOOTING_WIDTH_IN,
    PRESCRIPTIVE_FOOTING_COMMERCIAL_IN,
    PRESCRIPTIVE_FOOTING_RESIDENTIAL_IN,
)


def validate_minimum_footing_dimensions(
    width_in: float,
    thickness_in: float,
    projection_in: Optional[float] = None,
) -> ComplianceResult:
    """
    Validate baseline minimum footing width, thickness, and optional footing projection.

    Applicable to:
    - IBC 2024 Section 1809.7
    - IRC 2024 Section R403.1.1

    Args:
        width_in: Footing width in inches.
        thickness_in: Footing thickness in inches.
        projection_in: Optional horizontal projection of footing beyond supported wall face in inches.

    Returns:
        ComplianceResult (PASS or FAIL).
    """
    failures = []

    if width_in < MIN_FOOTING_WIDTH_IN:
        failures.append(f"Footing width {width_in} in is less than minimum {MIN_FOOTING_WIDTH_IN} in.")

    if thickness_in < MIN_FOOTING_THICKNESS_IN:
        failures.append(f"Footing thickness {thickness_in} in is less than minimum {MIN_FOOTING_THICKNESS_IN} in.")

    if projection_in is not None:
        if projection_in < MIN_FOOTING_PROJECTION_IN:
            failures.append(
                f"Footing projection {projection_in} in is less than minimum {MIN_FOOTING_PROJECTION_IN} in."
            )
        if projection_in > thickness_in:
            failures.append(
                f"Footing projection {projection_in} in exceeds footing thickness {thickness_in} in."
            )

    if failures:
        return ComplianceResult(
            status=ComplianceStatus.FAIL,
            message=f"[FAIL] {' '.join(failures)}",
        )

    return ComplianceResult(status=ComplianceStatus.PASS)


def validate_footing_depth(
    depth_below_undisturbed_grade_in: float,
    is_exterior: bool = True,
    frost_depth_in: float = 0.0,
    is_conditioned_interior: bool = False,
    is_frost_protected_shallow: bool = False,
    bearing_on_frozen_soil: bool = False,
    bearing_on_solid_rock: bool = False,
) -> ComplianceResult:
    """
    Validate footing embedment depth below undisturbed ground surface and frost protection.

    Applicable to:
    - IBC 2024 Sections 1809.4, 1809.5
    - IRC 2024 Sections R403.1.4, R403.1.4.1

    Args:
        depth_below_undisturbed_grade_in: Depth from undisturbed ground surface to bottom of footing in inches.
        is_exterior: True for exterior perimeter footings; False for interior footings.
        frost_depth_in: Local frost line depth below finished grade in inches.
        is_conditioned_interior: True if an interior footing is located inside conditioned space.
        is_frost_protected_shallow: True if designed as a frost-protected shallow foundation.
        bearing_on_frozen_soil: True if the footing bears on frozen soil during construction.
        bearing_on_solid_rock: True if the footing bears directly on solid rock.

    Returns:
        ComplianceResult (PASS or FAIL).
    """
    if frost_depth_in < 0.0:
        raise ValueError(f"Frost depth must be non-negative, got {frost_depth_in}.")

    if bearing_on_frozen_soil:
        return ComplianceResult(
            status=ComplianceStatus.FAIL,
            message="[FAIL] Footings must not bear on frozen soil.",
        )

    if depth_below_undisturbed_grade_in < 0.0:
        return ComplianceResult(
            status=ComplianceStatus.FAIL,
            message=(
                f"[FAIL] Footing depth below undisturbed grade ({depth_below_undisturbed_grade_in} in) "
                "must be non-negative."
            ),
        )

    # Interior footings inside conditioned space are exempt from exterior frost depth
    if not is_exterior and is_conditioned_interior:
        return ComplianceResult(status=ComplianceStatus.PASS)

    failures = []

    # Exterior footings must extend at least 12 in below undisturbed ground surface unless on solid rock
    if is_exterior and not bearing_on_solid_rock:
        if depth_below_undisturbed_grade_in < MIN_EXTERIOR_FOOTING_DEPTH_IN:
            failures.append(
                f"Exterior footing depth {depth_below_undisturbed_grade_in} in is less than "
                f"minimum {MIN_EXTERIOR_FOOTING_DEPTH_IN} in below undisturbed grade."
            )

    # Frost protection applies to exterior footings and unconditioned interior footings
    needs_frost_protection = frost_depth_in > 0.0 and not is_frost_protected_shallow and not bearing_on_solid_rock
    if needs_frost_protection and depth_below_undisturbed_grade_in < frost_depth_in:
        failures.append(
            f"Footing depth {depth_below_undisturbed_grade_in} in does not extend below "
            f"frost line depth of {frost_depth_in} in."
        )

    if failures:
        return ComplianceResult(
            status=ComplianceStatus.FAIL,
            message=f"[FAIL] {' '.join(failures)}",
        )

    return ComplianceResult(status=ComplianceStatus.PASS)


def get_prescriptive_footing_dimensions(
    stories_supported: int,
    is_residential: bool = False,
) -> Dict[str, float]:
    """
    Retrieve prescriptive minimum footing width and thickness for light-frame construction.

    Applicable to:
    - IBC 2024 Table 1809.7
    - IRC 2024 Section R403.1.1, Table R403.1(1)

    Args:
        stories_supported: Number of floors supported by the footing (1 to 3; roof-only uses 1).
        is_residential: When True, permits reduced residential plain-concrete thickness for 3-story footings.

    Returns:
        Dictionary with keys "min_width_in" and "min_thickness_in".
    """
    table = PRESCRIPTIVE_FOOTING_RESIDENTIAL_IN if is_residential else PRESCRIPTIVE_FOOTING_COMMERCIAL_IN
    if stories_supported not in table:
        raise ValueError(
            f"Prescriptive footing table supports 1 to 3 stories, got {stories_supported}."
        )
    return table[stories_supported].copy()


def validate_prescriptive_footing_dimensions(
    width_in: float,
    thickness_in: float,
    stories_supported: int,
    is_residential: bool = False,
) -> ComplianceResult:
    """
    Validate footing width and thickness against prescriptive light-frame table minimums.

    Applicable to:
    - IBC 2024 Section 1809.7, Table 1809.7
    - IRC 2024 Section R403.1, Table R403.1(1)

    Args:
        width_in: Footing width in inches.
        thickness_in: Footing thickness in inches.
        stories_supported: Number of floors supported by the footing (roof-only uses 1).
        is_residential: When True, permits reduced residential plain-concrete thickness for 3-story footings.

    Returns:
        ComplianceResult (PASS, FAIL, or NOT_APPLICABLE).
    """
    if stories_supported < 1:
        raise ValueError(f"stories_supported must be at least 1, got {stories_supported}.")

    if stories_supported > 3:
        return ComplianceResult(
            status=ComplianceStatus.NOT_APPLICABLE,
            message=(
                f"[NOT_APPLICABLE] Prescriptive footing tables apply to 1-3 supported stories "
                f"(got {stories_supported})."
            ),
        )

    req = get_prescriptive_footing_dimensions(
        stories_supported=stories_supported,
        is_residential=is_residential,
    )
    failures = []
    if width_in < req["min_width_in"]:
        failures.append(
            f"Footing width {width_in} in is less than prescriptive minimum {req['min_width_in']} in "
            f"for {stories_supported}-story support."
        )
    if thickness_in < req["min_thickness_in"]:
        failures.append(
            f"Footing thickness {thickness_in} in is less than prescriptive minimum {req['min_thickness_in']} in "
            f"for {stories_supported}-story support."
        )

    if failures:
        return ComplianceResult(
            status=ComplianceStatus.FAIL,
            message=f"[FAIL] {' '.join(failures)}",
        )

    return ComplianceResult(status=ComplianceStatus.PASS)
