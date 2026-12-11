from __future__ import annotations

from typing import Any, Dict, List, Optional

from aeclib.us.common.constants import IbcEdition
from aeclib.us.structural.constants import AsceEdition, resolve_asce_edition

from .constants import (
    DEFAULT_ENCLOSURE_CLASSIFICATION,
    ENVELOPE_CASE_A_GCPF,
    ENVELOPE_CASE_A_THETA_BREAKPOINTS,
    ENVELOPE_CASE_B_GCPF,
    ENVELOPE_EDGE_STRIP_HEIGHT_FACTOR,
    ENVELOPE_EDGE_STRIP_LEAST_DIM_FACTOR,
    ENVELOPE_EDGE_STRIP_MIN_FT,
    ENVELOPE_EDGE_STRIP_MIN_LEAST_DIM_FACTOR,
    ENVELOPE_MAX_MEAN_ROOF_HEIGHT_FT,
    ENVELOPE_TORSIONAL_EXEMPT_HEIGHT_FT,
    ENVELOPE_TORSIONAL_FACTOR,
    EnclosureClassification,
    EnvelopeLoadCase,
)
from .criteria import validate_enclosure_classification
from .mwfrs import _interp_1d


def validate_envelope_load_case(load_case: EnvelopeLoadCase | str) -> EnvelopeLoadCase:
    """
    Validate and normalize an Envelope Procedure basic wind load case.

    Applicable to:
    - ASCE 7-10 Figure 28.4-1
    - ASCE 7-16 Figure 28.3-1
    - ASCE 7-22 Figure 28.3-1

    Args:
        load_case: Basic wind load case ("A" or "B", or "case_a" / "case_b").

    Returns:
        Normalized EnvelopeLoadCase enum member.
    """
    if isinstance(load_case, EnvelopeLoadCase):
        return load_case
    normalized = str(load_case).strip().upper().replace("-", "_").replace(" ", "_")
    if normalized.startswith("CASE_"):
        normalized = normalized[5:]
    try:
        return EnvelopeLoadCase(normalized)
    except ValueError as exc:
        valid = ", ".join(item.value for item in EnvelopeLoadCase)
        raise ValueError(f"Invalid load_case '{load_case}'. Expected one of: {valid}.") from exc


def validate_envelope_eligibility(
    mean_roof_height_ft: float,
    least_horizontal_dim_ft: float,
    enclosure_classification: EnclosureClassification | str = DEFAULT_ENCLOSURE_CLASSIFICATION,
    edition: Optional[AsceEdition | IbcEdition | str] = None,
) -> Dict[str, Any]:
    """
    Evaluate whether a structure satisfies low-rise eligibility requirements for the
    Envelope Procedure (h <= 60 ft, h <= least horizontal dimension, non-open enclosure).

    Applicable to:
    - ASCE 7-10 Section 26.2 & Section 28.1.2
    - ASCE 7-16 Section 26.2 & Section 28.1.2
    - ASCE 7-22 Section 26.2 & Section 28.1.2

    Args:
        mean_roof_height_ft: Mean roof height h in feet.
        least_horizontal_dim_ft: Least horizontal plan dimension in feet.
        enclosure_classification: Building enclosure classification.
        edition: ASCE 7 edition or IBC alias (defaults to ASCE 7-22).

    Returns:
        Dictionary with eligible flag, blocking reasons, engineering advisories, and geometry limits.
    """
    h = float(mean_roof_height_ft)
    least_dim = float(least_horizontal_dim_ft)
    if h <= 0 or least_dim <= 0:
        raise ValueError("mean_roof_height_ft and least_horizontal_dim_ft must be positive.")

    enc = validate_enclosure_classification(enclosure_classification)
    ed = resolve_asce_edition(edition)

    reasons: List[str] = []
    advisories: List[Dict[str, str]] = []

    # Low-rise building definition: h <= 60 ft and h <= least horizontal dimension (ASCE 7 Sec. 26.2)
    if h > ENVELOPE_MAX_MEAN_ROOF_HEIGHT_FT:
        reasons.append(
            f"Mean roof height ({h:.2f} ft) exceeds the {ENVELOPE_MAX_MEAN_ROOF_HEIGHT_FT:.0f} ft "
            "low-rise building limit."
        )
    if h > least_dim:
        reasons.append(
            f"Mean roof height ({h:.2f} ft) exceeds the least horizontal building dimension ({least_dim:.2f} ft)."
        )

    # Envelope Procedure applies to enclosed, partially enclosed, and (ASCE 7-16+) partially open buildings
    if enc == EnclosureClassification.OPEN:
        reasons.append("Open buildings are not eligible for the low-rise envelope procedure.")
    elif enc == EnclosureClassification.PARTIALLY_OPEN and ed == AsceEdition.ASCE_7_10:
        advisories.append(
            {
                "code": "partially_open_legacy_edition",
                "severity": "warning",
                "message": (
                    "Partially open enclosure classification was introduced in later standard editions; "
                    "verify enclosure treatment for this edition."
                ),
            }
        )

    return {
        "eligible": len(reasons) == 0,
        "reasons": reasons,
        "advisories": advisories,
        "mean_roof_height_ft": round(h, 4),
        "least_horizontal_dimension_ft": round(least_dim, 4),
        "max_mean_roof_height_ft": ENVELOPE_MAX_MEAN_ROOF_HEIGHT_FT,
        "enclosure_classification": enc.value,
        "edition": ed.value,
    }


def calc_end_zone_width_a(
    least_horizontal_dim_ft: float,
    mean_roof_height_ft: float,
) -> Dict[str, Any]:
    """
    Calculate the Envelope Procedure edge-strip width (a) and end-zone width (2a).

    Applicable to:
    - ASCE 7-10 Figure 28.4-1
    - ASCE 7-16 Figure 28.3-1
    - ASCE 7-22 Figure 28.3-1

    Args:
        least_horizontal_dim_ft: Least horizontal plan dimension in feet.
        mean_roof_height_ft: Mean roof height h in feet.

    Returns:
        Dictionary with a_ft, two_a_ft, and least_horizontal_dimension_ft.
    """
    least_dim = float(least_horizontal_dim_ft)
    h = float(mean_roof_height_ft)
    if least_dim <= 0 or h <= 0:
        raise ValueError("least_horizontal_dim_ft and mean_roof_height_ft must be positive.")

    # a = min(0.10 * least_dim, 0.40 * h), but not less than max(0.04 * least_dim, 3.0 ft)
    # (ASCE 7-10 Fig. 28.4-1; ASCE 7-16/22 Fig. 28.3-1)
    a_upper = min(ENVELOPE_EDGE_STRIP_LEAST_DIM_FACTOR * least_dim, ENVELOPE_EDGE_STRIP_HEIGHT_FACTOR * h)
    a_ft = max(a_upper, ENVELOPE_EDGE_STRIP_MIN_LEAST_DIM_FACTOR * least_dim, ENVELOPE_EDGE_STRIP_MIN_FT)
    two_a_ft = 2.0 * a_ft

    return {
        "a_ft": round(a_ft, 4),
        "two_a_ft": round(two_a_ft, 4),
        "least_horizontal_dimension_ft": round(least_dim, 4),
    }


def get_envelope_gcpf(
    roof_pitch_deg: float = 0.0,
    load_case: EnvelopeLoadCase | str = EnvelopeLoadCase.CASE_A,
) -> Dict[str, Any]:
    """
    Retrieve Envelope Procedure external pressure coefficients (GC_pf) for a roof slope angle
    and basic wind load case (Case A or Case B).

    Applicable to:
    - ASCE 7-10 Figure 28.4-1
    - ASCE 7-16 Figure 28.3-1
    - ASCE 7-22 Figure 28.3-1

    Args:
        roof_pitch_deg: Roof slope angle above horizontal in degrees (0 to 90).
        load_case: Basic load case ("A" transverse / normal to ridge, or "B" longitudinal / parallel).

    Returns:
        Dictionary with load_case, roof_pitch_deg, and interpolated zone (GC_pf) coefficients.
    """
    theta = float(roof_pitch_deg)
    if not (0.0 <= theta <= 90.0):
        raise ValueError(f"roof_pitch_deg must be between 0 and 90 degrees, got {roof_pitch_deg}.")

    lc = validate_envelope_load_case(load_case)
    if lc == EnvelopeLoadCase.CASE_B:
        zones = {zone: round(val, 4) for zone, val in ENVELOPE_CASE_B_GCPF.items()}
    else:
        zones = {
            zone: round(_interp_1d(theta, ENVELOPE_CASE_A_THETA_BREAKPOINTS, vals), 4)
            for zone, vals in ENVELOPE_CASE_A_GCPF.items()
        }

    return {
        "load_case": lc.value,
        "roof_pitch_deg": round(theta, 2),
        "zones": zones,
    }


def calc_envelope_pressures(
    q_h_psf: float,
    roof_pitch_deg: float = 0.0,
    load_case: EnvelopeLoadCase | str = EnvelopeLoadCase.CASE_A,
    gc_pi_pos: float = 0.18,
    gc_pi_neg: float = -0.18,
    load_factor: float = 1.0,
) -> Dict[str, Any]:
    """
    Calculate Envelope Procedure external and combined net surface wind pressures across all
    building zones using p = q_h * [(GC_pf) - (GC_pi)].

    Applicable to:
    - ASCE 7-10 Section 28.4.1, Eq. 28.4-1 & Figure 28.4-1
    - ASCE 7-16 Section 28.3.1, Eq. 28.3-1 & Figure 28.3-1
    - ASCE 7-22 Section 28.3.1, Eq. 28.3-1 & Figure 28.3-1

    Args:
        q_h_psf: Velocity pressure q_h evaluated at mean roof height h in psf.
        roof_pitch_deg: Roof slope angle above horizontal in degrees (0 to 90).
        load_case: Basic wind load case ("A" or "B").
        gc_pi_pos: Positive internal pressure coefficient (+GC_pi).
        gc_pi_neg: Negative internal pressure coefficient (-GC_pi).
        load_factor: Load combination factor applied to wind effects (e.g., 1.0 LRFD or 0.6 ASD).

    Returns:
        Dictionary with zone pressures, (GC_pf) coefficients, wall zone mapping, and net lateral
        wall pressures for end and interior zones.
    """
    q_h = float(q_h_psf)
    factor = float(load_factor)
    if q_h <= 0:
        raise ValueError(f"q_h_psf must be positive, got {q_h_psf}.")
    if factor <= 0:
        raise ValueError(f"load_factor must be positive, got {load_factor}.")

    lc = validate_envelope_load_case(load_case)
    gcpf_res = get_envelope_gcpf(roof_pitch_deg=roof_pitch_deg, load_case=lc)
    gcpf = gcpf_res["zones"]

    # p = q_h * [(GC_pf) - (GC_pi)] (ASCE 7-10 Eq. 28.4-1; ASCE 7-16/22 Eq. 28.3-1)
    zones: Dict[str, Dict[str, float]] = {}
    for zone_name, coeff in gcpf.items():
        zones[zone_name] = {
            "gc_pf": coeff,
            "external_psf": round(q_h * coeff * factor, 2),
            "with_pos_gcpi_psf": round(q_h * (coeff - float(gc_pi_pos)) * factor, 2),
            "with_neg_gcpi_psf": round(q_h * (coeff - float(gc_pi_neg)) * factor, 2),
        }

    if lc == EnvelopeLoadCase.CASE_A:
        ww_int, lw_int, ww_end, lw_end = "1", "4", "1E", "4E"
    else:
        ww_int, lw_int, ww_end, lw_end = "5", "6", "5E", "6E"

    # Internal pressures cancel across opposing windward/leeward walls
    wall_net_int_psf = q_h * (gcpf[ww_int] - gcpf[lw_int]) * factor
    wall_net_end_psf = q_h * (gcpf[ww_end] - gcpf[lw_end]) * factor

    return {
        "load_case": lc.value,
        "roof_pitch_deg": gcpf_res["roof_pitch_deg"],
        "q_h_psf": round(q_h, 4),
        "load_factor": factor,
        "gcpf": gcpf_res,
        "zones": zones,
        "wall_zones": {
            "windward_interior": ww_int,
            "leeward_interior": lw_int,
            "windward_end": ww_end,
            "leeward_end": lw_end,
        },
        "wall_net_end_zone_psf": round(wall_net_end_psf, 4),
        "wall_net_interior_zone_psf": round(wall_net_int_psf, 4),
    }


def check_envelope_torsional_exemption(
    story_count: int,
    mean_roof_height_ft: float,
    is_light_frame_or_flexible_diaphragm: bool = False,
) -> Dict[str, Any]:
    """
    Evaluate whether a low-rise building is exempt from the Envelope Procedure torsional
    wind load case (25% reduced half-width loading).

    Applicable to:
    - ASCE 7-10 Figure 28.4-1 (Note 5)
    - ASCE 7-16 Figure 28.3-1 (Note 5)
    - ASCE 7-22 Figure 28.3-1 (Note 5)

    Args:
        story_count: Number of building stories.
        mean_roof_height_ft: Mean roof height h in feet.
        is_light_frame_or_flexible_diaphragm: True for light-frame construction or flexible diaphragms.

    Returns:
        Dictionary with required flag, exemption_reason, and reduction_factor.
    """
    n_stories = int(story_count)
    mean_h = float(mean_roof_height_ft)
    if n_stories <= 0 or mean_h <= 0:
        raise ValueError("story_count and mean_roof_height_ft must be positive.")

    # Torsional exemptions (ASCE 7 Fig. 28.3-1 / 28.4-1 Note 5)
    exemption_reason: Optional[str] = None
    if n_stories == 1 and mean_h <= ENVELOPE_TORSIONAL_EXEMPT_HEIGHT_FT:
        exemption_reason = "One-story building with mean roof height at or below 30 ft."
    elif n_stories <= 2 and is_light_frame_or_flexible_diaphragm:
        exemption_reason = "Building of two stories or less with light-frame construction or flexible diaphragms."

    return {
        "required": exemption_reason is None,
        "exemption_reason": exemption_reason,
        "reduction_factor": ENVELOPE_TORSIONAL_FACTOR,
    }
