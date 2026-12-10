from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Tuple

from aeclib.us.common.constants import DEFAULT_RISK_CATEGORY, IbcEdition, RiskCategory
from aeclib.us.structural.constants import AsceEdition, resolve_asce_edition

from .constants import (
    DEFAULT_CONSERVATIVE_KE,
    DEFAULT_ENCLOSURE_CLASSIFICATION,
    DEFAULT_K_ZT,
    DEFAULT_STRUCTURE_TYPE,
    ENVELOPE_CASE_A_GCPF,
    ENVELOPE_CASE_A_THETA_BREAKPOINTS,
    ENVELOPE_CASE_B_GCPF,
    ENVELOPE_EDGE_STRIP_HEIGHT_FACTOR,
    ENVELOPE_EDGE_STRIP_LEAST_DIM_FACTOR,
    ENVELOPE_EDGE_STRIP_MIN_FT,
    ENVELOPE_EDGE_STRIP_MIN_LEAST_DIM_FACTOR,
    ENVELOPE_MAX_MEAN_ROOF_HEIGHT_FT,
    ENVELOPE_MIN_ROOF_PRESSURE_PSF,
    ENVELOPE_MIN_WALL_PRESSURE_PSF,
    ENVELOPE_TORSIONAL_EXEMPT_HEIGHT_FT,
    ENVELOPE_TORSIONAL_FACTOR,
    EnclosureClassification,
    EnvelopeLoadCase,
    ExposureCategory,
    RoofType,
    WindProcedure,
)
from .criteria import (
    build_wind_criteria,
    calc_ke,
    validate_enclosure_classification,
    validate_exposure_category,
)
from .mwfrs import (
    _interp_1d,
    _validate_roof_type,
    calc_mean_roof_height,
    calc_parapet_wind_load,
    calc_qz,
)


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
    length_parallel_ft: float,
    width_perpendicular_ft: float,
    enclosure_classification: EnclosureClassification | str = DEFAULT_ENCLOSURE_CLASSIFICATION,
    roof_type: RoofType | str = RoofType.FLAT,
    edition: Optional[AsceEdition | IbcEdition | str] = None,
) -> Dict[str, Any]:
    """
    Evaluate whether a building satisfies low-rise eligibility requirements for the
    Envelope Procedure.

    Applicable to:
    - ASCE 7-10 Section 26.2 & Section 28.1.2
    - ASCE 7-16 Section 26.2 & Section 28.1.2
    - ASCE 7-22 Section 26.2 & Section 28.1.2

    Args:
        mean_roof_height_ft: Mean roof height h in feet.
        length_parallel_ft: Horizontal dimension L parallel to wind in feet.
        width_perpendicular_ft: Horizontal dimension B perpendicular to wind in feet.
        enclosure_classification: Building enclosure classification.
        roof_type: Building roof geometry.
        edition: ASCE 7 edition or IBC alias (defaults to ASCE 7-22).

    Returns:
        Dictionary with eligible flag, blocking reasons, engineering advisories, and geometry limits.
    """
    h = float(mean_roof_height_ft)
    length_l = float(length_parallel_ft)
    width_b = float(width_perpendicular_ft)
    if h <= 0 or length_l <= 0 or width_b <= 0:
        raise ValueError("mean_roof_height_ft and building plan dimensions must be positive.")

    enc = validate_enclosure_classification(enclosure_classification)
    rt = _validate_roof_type(roof_type)
    ed = resolve_asce_edition(edition)

    least_dim = min(length_l, width_b)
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

    if rt in (RoofType.HIP, RoofType.MONOSLOPE):
        advisories.append(
            {
                "code": "non_gable_roof_envelope",
                "severity": "info",
                "message": (
                    f"Envelope pressure coefficients are tabulated for flat and gable roofs; "
                    f"verify applicability for {rt.value} roof geometry or cross-check with the directional procedure."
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
        "roof_type": rt.value,
        "edition": ed.value,
    }


def calc_end_zone_width_a(
    length_parallel_ft: float,
    width_perpendicular_ft: float,
    mean_roof_height_ft: float,
) -> Dict[str, Any]:
    """
    Calculate the Envelope Procedure edge-strip width (a), end-zone width (2a), and
    effective end-zone / interior-zone widths across the building face perpendicular to wind.

    Applicable to:
    - ASCE 7-10 Figure 28.4-1
    - ASCE 7-16 Figure 28.3-1
    - ASCE 7-22 Figure 28.3-1

    Args:
        length_parallel_ft: Horizontal building dimension L parallel to wind in feet.
        width_perpendicular_ft: Horizontal building dimension B perpendicular to wind in feet.
        mean_roof_height_ft: Mean roof height h in feet.

    Returns:
        Dictionary with a_ft, two_a_ft, end_zone_width_ft, interior_zone_width_ft, and least dimension.
    """
    length_l = float(length_parallel_ft)
    width_b = float(width_perpendicular_ft)
    h = float(mean_roof_height_ft)
    if length_l <= 0 or width_b <= 0 or h <= 0:
        raise ValueError("Building plan dimensions and mean_roof_height_ft must be positive.")

    least_dim = min(length_l, width_b)
    # a = min(0.10 * least_dim, 0.40 * h), but not less than max(0.04 * least_dim, 3.0 ft)
    # (ASCE 7-10 Fig. 28.4-1; ASCE 7-16/22 Fig. 28.3-1)
    a_upper = min(ENVELOPE_EDGE_STRIP_LEAST_DIM_FACTOR * least_dim, ENVELOPE_EDGE_STRIP_HEIGHT_FACTOR * h)
    a_ft = max(a_upper, ENVELOPE_EDGE_STRIP_MIN_LEAST_DIM_FACTOR * least_dim, ENVELOPE_EDGE_STRIP_MIN_FT)
    two_a_ft = 2.0 * a_ft

    end_zone_width_ft = min(two_a_ft, width_b)
    interior_zone_width_ft = max(0.0, width_b - end_zone_width_ft)

    return {
        "a_ft": round(a_ft, 4),
        "two_a_ft": round(two_a_ft, 4),
        "end_zone_width_ft": round(end_zone_width_ft, 4),
        "interior_zone_width_ft": round(interior_zone_width_ft, 4),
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


def _gable_triangle_zone_areas(
    width_b: float,
    roof_rise: float,
    end_zone_width: float,
) -> Tuple[float, float]:
    """Split a symmetric gable end-wall triangle area into [0, end_zone_width] and [end_zone_width, width_b]."""
    if roof_rise <= 0 or width_b <= 0:
        return 0.0, 0.0
    total_area = 0.5 * width_b * roof_rise
    w = max(0.0, min(end_zone_width, width_b))
    half_b = 0.5 * width_b
    if w <= half_b:
        area_end = (roof_rise * (w ** 2)) / width_b
    else:
        rem = width_b - w
        area_end = total_area - (roof_rise * (rem ** 2)) / width_b
    return area_end, max(0.0, total_area - area_end)


def calc_envelope_roof_thrust(
    q_h_psf: float,
    roof_rise_ft: float,
    width_perpendicular_ft: float,
    end_zone_width_ft: float,
    roof_type: RoofType | str = RoofType.GABLE,
    roof_pitch_deg: float = 0.0,
    slope_run_ft: float = 0.0,
    load_case: EnvelopeLoadCase | str = EnvelopeLoadCase.CASE_A,
    is_moment_resisting_frame: bool = False,
    load_factor: float = 1.0,
) -> Dict[str, float]:
    """
    Calculate projected horizontal wind line loads above eave height for sloped roofs
    (Case A) or gable/monoslope end-wall triangles (Case B) under the Envelope Procedure.

    Applicable to:
    - ASCE 7-10 Figure 28.4-1 (Note 6)
    - ASCE 7-16 Figure 28.3-1 (Note 6)
    - ASCE 7-22 Figure 28.3-1 (Note 6)

    Args:
        q_h_psf: Velocity pressure q_h evaluated at mean roof height h in psf.
        roof_rise_ft: Vertical rise from eave to ridge in feet.
        width_perpendicular_ft: Horizontal building dimension B perpendicular to wind in feet.
        end_zone_width_ft: Effective end-zone width along B in feet (min(2a, B)).
        roof_type: Building roof geometry (flat, gable, hip, or monoslope).
        roof_pitch_deg: Roof slope angle above horizontal in degrees.
        slope_run_ft: Horizontal run from eave to ridge in feet (used for hip projection).
        load_case: Basic wind load case ("A" or "B").
        is_moment_resisting_frame: If False, negative net horizontal roof drag is clamped to zero.
        load_factor: Load combination factor applied to wind effects.

    Returns:
        Dictionary with end_zone_line_load_plf, interior_zone_line_load_plf,
        projected_vertical_area_ft2, and total_force_kips.
    """
    q_h = float(q_h_psf)
    roof_rise = float(roof_rise_ft)
    width_b = float(width_perpendicular_ft)
    end_w = float(end_zone_width_ft)
    factor = float(load_factor)
    if q_h <= 0 or width_b <= 0 or factor <= 0:
        raise ValueError("q_h_psf, width_perpendicular_ft, and load_factor must be positive.")
    if roof_rise < 0 or end_w < 0:
        raise ValueError("roof_rise_ft and end_zone_width_ft must be non-negative.")

    rt = _validate_roof_type(roof_type)
    lc = validate_envelope_load_case(load_case)
    int_w = max(0.0, width_b - min(end_w, width_b))
    eff_end_w = min(end_w, width_b)

    if roof_rise == 0.0 or rt == RoofType.FLAT:
        return {
            "end_zone_line_load_plf": 0.0,
            "interior_zone_line_load_plf": 0.0,
            "projected_vertical_area_ft2": 0.0,
            "total_force_kips": 0.0,
        }

    gcpf = get_envelope_gcpf(roof_pitch_deg=roof_pitch_deg, load_case=lc)["zones"]
    end_plf = 0.0
    int_plf = 0.0
    proj_area = 0.0

    if lc == EnvelopeLoadCase.CASE_A:
        raw_end_psf = q_h * (gcpf["2E"] - gcpf["3E"]) * factor
        raw_int_psf = q_h * (gcpf["2"] - gcpf["3"]) * factor
        hip_ratio = max(0.5, 1.0 - (0.5 * float(slope_run_ft) / max(width_b, 1.0))) if rt == RoofType.HIP else 1.0
        # ASCE 7 Fig. 28.3-1 / 28.4-1 Note 6: non-MRF systems cannot reduce shear via negative roof drag
        eff_end_psf = raw_end_psf if is_moment_resisting_frame else max(0.0, raw_end_psf)
        eff_int_psf = raw_int_psf if is_moment_resisting_frame else max(0.0, raw_int_psf)
        end_plf = eff_end_psf * roof_rise * hip_ratio
        int_plf = eff_int_psf * roof_rise * hip_ratio
        proj_area = width_b * roof_rise * hip_ratio
    else:
        area_end, area_int = _gable_triangle_zone_areas(width_b, roof_rise, eff_end_w)
        proj_area = area_end + area_int
        if rt in (RoofType.GABLE, RoofType.MONOSLOPE):
            wall_end_psf = q_h * (gcpf["5E"] - gcpf["6E"]) * factor
            wall_int_psf = q_h * (gcpf["5"] - gcpf["6"]) * factor
            end_plf = (wall_end_psf * area_end) / eff_end_w if eff_end_w > 0 else 0.0
            int_plf = (wall_int_psf * area_int) / int_w if int_w > 0 else 0.0
        elif rt == RoofType.HIP:
            raw_end_psf = q_h * (gcpf["2E"] - gcpf["3E"]) * factor
            raw_int_psf = q_h * (gcpf["2"] - gcpf["3"]) * factor
            eff_end_psf = raw_end_psf if is_moment_resisting_frame else max(0.0, raw_end_psf)
            eff_int_psf = raw_int_psf if is_moment_resisting_frame else max(0.0, raw_int_psf)
            end_plf = (eff_end_psf * area_end) / eff_end_w if eff_end_w > 0 else 0.0
            int_plf = (eff_int_psf * area_int) / int_w if int_w > 0 else 0.0

    total_kips = (end_plf * eff_end_w + int_plf * int_w) / 1000.0
    return {
        "end_zone_line_load_plf": round(end_plf, 4),
        "interior_zone_line_load_plf": round(int_plf, 4),
        "projected_vertical_area_ft2": round(proj_area, 4),
        "total_force_kips": round(total_kips, 4),
    }


def calc_envelope_minimum_load(
    story_heights_ft: Sequence[float],
    width_perpendicular_ft: float,
    roof_projected_area_ft2: float = 0.0,
    parapet_height_ft: float = 0.0,
    load_factor: float = 1.0,
    k_h: Optional[float] = None,
    q_h_psf: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Calculate the minimum design wind loads for low-rise MWFRS buildings (16 psf on wall
    vertical area and 8 psf on roof vertical projection).

    Applicable to:
    - ASCE 7-10 Section 28.4.4
    - ASCE 7-16 Section 28.3.4
    - ASCE 7-22 Section 28.3.4

    Args:
        story_heights_ft: Sequence of story heights from ground to eave in feet.
        width_perpendicular_ft: Horizontal building dimension B perpendicular to wind in feet.
        roof_projected_area_ft2: Roof area projected onto a vertical plane normal to wind in sq ft.
        parapet_height_ft: Parapet height above eave in feet.
        load_factor: Load combination factor applied to wind effects (e.g., 1.0 LRFD or 0.6 ASD).
        k_h: Optional velocity pressure exposure coefficient K_h to attach to level records.
        q_h_psf: Optional velocity pressure q_h in psf to attach to level records.

    Returns:
        Dictionary with per-level minimum forces, ground tributary load, base_shear_kips,
        and base_shear_plf.
    """
    heights = [float(h) for h in story_heights_ft]
    width_b = float(width_perpendicular_ft)
    roof_area = float(roof_projected_area_ft2)
    parapet_h = float(parapet_height_ft)
    factor = float(load_factor)
    if not heights or any(h <= 0 for h in heights):
        raise ValueError("story_heights_ft must contain at least one positive story height.")
    if width_b <= 0 or factor <= 0:
        raise ValueError("width_perpendicular_ft and load_factor must be positive.")
    if roof_area < 0 or parapet_h < 0:
        raise ValueError("roof_projected_area_ft2 and parapet_height_ft must be non-negative.")

    elevations: List[float] = []
    running_z = 0.0
    for sh in heights:
        running_z += sh
        elevations.append(running_z)

    eave_h = elevations[-1]
    n_stories = len(heights)
    levels: List[Dict[str, Any]] = []
    total_plf = 0.0

    # Minimum pressures: 16 psf on walls, 8 psf on roof vertical projection (ASCE 7 Sec. 28.3.4 / 28.4.4)
    for idx in range(n_stories):
        z_lvl = elevations[idx]
        z_bot = z_lvl - 0.5 * heights[idx]
        z_top = eave_h if idx == n_stories - 1 else z_lvl + 0.5 * heights[idx + 1]
        trib_h = z_top - z_bot
        is_roof = idx == n_stories - 1

        wall_lbs = ENVELOPE_MIN_WALL_PRESSURE_PSF * trib_h * width_b
        extra_lbs = (
            (ENVELOPE_MIN_ROOF_PRESSURE_PSF * roof_area)
            + (ENVELOPE_MIN_WALL_PRESSURE_PSF * parapet_h * width_b)
            if is_roof
            else 0.0
        )
        force_kips = ((wall_lbs + extra_lbs) * factor) / 1000.0
        plf = (force_kips * 1000.0) / width_b
        total_plf += plf

        level_rec: Dict[str, Any] = {
            "level": idx + 1,
            "label": "Roof" if is_roof else f"Level {idx + 1}",
            "elevation_ft": round(z_lvl, 4),
            "tributary_bottom_ft": round(z_bot, 4),
            "tributary_top_ft": round(z_top, 4),
            "end_zone_line_load_plf": round(plf, 2),
            "interior_zone_line_load_plf": round(plf, 2),
            "line_load_plf": round(plf, 2),
            "force_kips": round(force_kips, 4),
        }
        if k_h is not None:
            level_rec["k_h"] = k_h
        if q_h_psf is not None:
            level_rec["q_h_psf"] = round(float(q_h_psf), 4)
        levels.append(level_rec)

    base_shear_kips = round(sum(item["force_kips"] for item in levels), 4)
    base_shear_plf = round((base_shear_kips * 1000.0) / width_b, 2)

    z_grade_top = 0.5 * heights[0]
    grade_plf = ENVELOPE_MIN_WALL_PRESSURE_PSF * z_grade_top * factor
    grade_force_kips = (grade_plf * width_b) / 1000.0

    return {
        "levels": levels,
        "ground_tributary": {
            "z_top_ft": round(z_grade_top, 4),
            "end_zone_line_load_plf": round(grade_plf, 2),
            "interior_zone_line_load_plf": round(grade_plf, 2),
            "line_load_plf": round(grade_plf, 2),
            "force_kips": round(grade_force_kips, 4),
        },
        "base_shear_kips": base_shear_kips,
        "base_shear_plf": base_shear_plf,
        "total_end_zone_plf": round(total_plf, 4),
        "total_interior_zone_plf": round(total_plf, 4),
    }


def calc_envelope_level_forces(
    story_heights_ft: Sequence[float],
    width_perpendicular_ft: float,
    end_zone_width_ft: float,
    wall_net_end_zone_psf: float,
    wall_net_interior_zone_psf: float,
    roof_end_zone_plf: float = 0.0,
    roof_interior_zone_plf: float = 0.0,
    parapet_plf: float = 0.0,
    k_h: Optional[float] = None,
    q_h_psf: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Distribute Envelope Procedure end-zone and interior-zone lateral pressures into
    per-level story forces, across-width line loads, ground tributary force, and base shear.

    Applicable to:
    - ASCE 7-10 Chapter 28 (Part 1)
    - ASCE 7-16 Chapter 28 (Part 1)
    - ASCE 7-22 Chapter 28 (Part 1)

    Args:
        story_heights_ft: Sequence of story heights from ground to eave in feet.
        width_perpendicular_ft: Horizontal building dimension B perpendicular to wind in feet.
        end_zone_width_ft: Effective end-zone width along B in feet (min(2a, B)).
        wall_net_end_zone_psf: Net lateral wall pressure in the end zone in psf.
        wall_net_interior_zone_psf: Net lateral wall pressure in the interior zone in psf.
        roof_end_zone_plf: Horizontal roof thrust in the end zone in plf.
        roof_interior_zone_plf: Horizontal roof thrust in the interior zone in plf.
        parapet_plf: Horizontal parapet line load in plf.
        k_h: Optional velocity pressure exposure coefficient K_h to attach to level records.
        q_h_psf: Optional velocity pressure q_h in psf to attach to level records.

    Returns:
        Dictionary with levels, ground_tributary, base_shear_kips, base_shear_plf, and
        elevated end/interior total line loads.
    """
    heights = [float(h) for h in story_heights_ft]
    width_b = float(width_perpendicular_ft)
    end_w = float(end_zone_width_ft)
    if not heights or any(h <= 0 for h in heights):
        raise ValueError("story_heights_ft must contain at least one positive story height.")
    if width_b <= 0:
        raise ValueError("width_perpendicular_ft must be positive.")
    if end_w < 0:
        raise ValueError("end_zone_width_ft must be non-negative.")

    eff_end_w = min(end_w, width_b)
    int_w = max(0.0, width_b - eff_end_w)

    elevations: List[float] = []
    running_z = 0.0
    for sh in heights:
        running_z += sh
        elevations.append(running_z)

    eave_h = elevations[-1]
    n_stories = len(heights)
    levels: List[Dict[str, Any]] = []
    total_end_plf = 0.0
    total_int_plf = 0.0

    for idx in range(n_stories):
        z_lvl = elevations[idx]
        z_bot = z_lvl - 0.5 * heights[idx]
        z_top = eave_h if idx == n_stories - 1 else z_lvl + 0.5 * heights[idx + 1]
        trib_h = z_top - z_bot
        is_roof = idx == n_stories - 1

        end_plf = float(wall_net_end_zone_psf) * trib_h + (
            (float(roof_end_zone_plf) + float(parapet_plf)) if is_roof else 0.0
        )
        int_plf = float(wall_net_interior_zone_psf) * trib_h + (
            (float(roof_interior_zone_plf) + float(parapet_plf)) if is_roof else 0.0
        )
        force_kips = (end_plf * eff_end_w + int_plf * int_w) / 1000.0
        avg_plf = (force_kips * 1000.0) / width_b

        total_end_plf += end_plf
        total_int_plf += int_plf

        level_rec: Dict[str, Any] = {
            "level": idx + 1,
            "label": "Roof" if is_roof else f"Level {idx + 1}",
            "elevation_ft": round(z_lvl, 4),
            "tributary_bottom_ft": round(z_bot, 4),
            "tributary_top_ft": round(z_top, 4),
            "end_zone_line_load_plf": round(end_plf, 2),
            "interior_zone_line_load_plf": round(int_plf, 2),
            "line_load_plf": round(avg_plf, 2),
            "force_kips": round(force_kips, 4),
        }
        if k_h is not None:
            level_rec["k_h"] = k_h
        if q_h_psf is not None:
            level_rec["q_h_psf"] = round(float(q_h_psf), 4)
        levels.append(level_rec)

    base_shear_kips = round(sum(item["force_kips"] for item in levels), 4)
    base_shear_plf = round((base_shear_kips * 1000.0) / width_b, 2)

    z_grade_top = 0.5 * heights[0]
    grade_end_plf = float(wall_net_end_zone_psf) * z_grade_top
    grade_int_plf = float(wall_net_interior_zone_psf) * z_grade_top
    grade_force_kips = (grade_end_plf * eff_end_w + grade_int_plf * int_w) / 1000.0

    return {
        "levels": levels,
        "ground_tributary": {
            "z_top_ft": round(z_grade_top, 4),
            "end_zone_line_load_plf": round(grade_end_plf, 2),
            "interior_zone_line_load_plf": round(grade_int_plf, 2),
            "line_load_plf": round((grade_force_kips * 1000.0) / width_b, 2),
            "force_kips": round(grade_force_kips, 4),
        },
        "base_shear_kips": base_shear_kips,
        "base_shear_plf": base_shear_plf,
        "total_end_zone_plf": round(total_end_plf, 4),
        "total_interior_zone_plf": round(total_int_plf, 4),
    }


def calc_envelope_torsional_loads(
    width_perpendicular_ft: float,
    end_zone_width_ft: float,
    end_zone_total_plf: float,
    interior_zone_total_plf: float,
    story_count: int,
    mean_roof_height_ft: float,
    is_light_frame_or_flexible_diaphragm: bool = False,
) -> Dict[str, Any]:
    """
    Evaluate Envelope Procedure torsional wind load applicability (25% reduced half-width
    loading), reduced torsional base shear, and net torsional moment about building centerline.

    Applicable to:
    - ASCE 7-10 Figure 28.4-1 (Note 5)
    - ASCE 7-16 Figure 28.3-1 (Note 5)
    - ASCE 7-22 Figure 28.3-1 (Note 5)

    Args:
        width_perpendicular_ft: Horizontal building dimension B perpendicular to wind in feet.
        end_zone_width_ft: Effective end-zone width along B in feet (min(2a, B)).
        end_zone_total_plf: Cumulative elevated lateral line load in the end zone in plf.
        interior_zone_total_plf: Cumulative elevated lateral line load in the interior zone in plf.
        story_count: Number of building stories.
        mean_roof_height_ft: Mean roof height h in feet.
        is_light_frame_or_flexible_diaphragm: True for light-frame construction or flexible diaphragms.

    Returns:
        Dictionary with required flag, exemption_reason, reduction_factor, half-width forces,
        total torsional base shear, and net torsional moment in kip-ft.
    """
    width_b = float(width_perpendicular_ft)
    end_w = float(end_zone_width_ft)
    n_stories = int(story_count)
    mean_h = float(mean_roof_height_ft)
    if width_b <= 0 or n_stories <= 0 or mean_h <= 0:
        raise ValueError("width_perpendicular_ft, story_count, and mean_roof_height_ft must be positive.")
    if end_w < 0:
        raise ValueError("end_zone_width_ft must be non-negative.")

    # Torsional exemptions (ASCE 7 Fig. 28.3-1 / 28.4-1 Note 5)
    exemption_reason: Optional[str] = None
    if n_stories == 1 and mean_h <= ENVELOPE_TORSIONAL_EXEMPT_HEIGHT_FT:
        exemption_reason = "One-story building with mean roof height at or below 30 ft."
    elif n_stories <= 2 and is_light_frame_or_flexible_diaphragm:
        exemption_reason = "Building of two stories or less with light-frame construction or flexible diaphragms."

    eff_end_w = min(end_w, width_b)
    half_b = 0.5 * width_b
    end_full_w = min(eff_end_w, half_b)
    end_red_w = max(0.0, eff_end_w - half_b)

    # Integrate force and moment about width centerline (x = width_b / 2)
    segments = [
        (0.0, end_full_w, float(end_zone_total_plf)),
        (end_full_w, half_b, float(interior_zone_total_plf)),
        (half_b, half_b + end_red_w, float(end_zone_total_plf) * ENVELOPE_TORSIONAL_FACTOR),
        (half_b + end_red_w, width_b, float(interior_zone_total_plf) * ENVELOPE_TORSIONAL_FACTOR),
    ]
    full_half_lbs = 0.0
    reduced_half_lbs = 0.0
    moment_lb_ft = 0.0
    for x0, x1, plf in segments:
        seg_w = x1 - x0
        if seg_w <= 0:
            continue
        seg_force = plf * seg_w
        lever_arm = half_b - 0.5 * (x0 + x1)
        moment_lb_ft += seg_force * lever_arm
        if x1 <= half_b + 1e-9:
            full_half_lbs += seg_force
        else:
            reduced_half_lbs += seg_force

    full_half_kips = full_half_lbs / 1000.0
    reduced_half_kips = reduced_half_lbs / 1000.0

    return {
        "required": exemption_reason is None,
        "exemption_reason": exemption_reason,
        "reduction_factor": ENVELOPE_TORSIONAL_FACTOR,
        "full_half_force_kips": round(full_half_kips, 4),
        "reduced_half_force_kips": round(reduced_half_kips, 4),
        "total_torsional_base_shear_kips": round(full_half_kips + reduced_half_kips, 4),
        "net_torsional_moment_kip_ft": round(moment_lb_ft / 1000.0, 4),
    }


def _collect_envelope_advisories(
    eligibility: Dict[str, Any],
    minimum_load_governs: bool,
    edition: AsceEdition,
    risk_category: str,
) -> List[Dict[str, str]]:
    """Collect non-blocking engineering advisories for an Envelope Procedure evaluation."""
    advisories: List[Dict[str, str]] = list(eligibility["advisories"])
    if not eligibility["eligible"]:
        for reason in eligibility["reasons"]:
            advisories.append({"code": "envelope_ineligible", "severity": "warning", "message": reason})
    if minimum_load_governs:
        advisories.append(
            {
                "code": "minimum_wind_load_governs",
                "severity": "info",
                "message": "Minimum design wind load governs over the calculated envelope wind forces.",
            }
        )
    if edition == AsceEdition.ASCE_7_22 and risk_category in ("III", "IV"):
        advisories.append(
            {
                "code": "tornado_load_check",
                "severity": "info",
                "message": (
                    "Risk Category III and IV structures may also require tornado load evaluation "
                    "in tornado-prone regions."
                ),
            }
        )
    return advisories


def calc_envelope_wind_loads(
    story_heights_ft: Sequence[float],
    length_parallel_ft: float,
    width_perpendicular_ft: float,
    basic_wind_speed_mph: float,
    exposure_category: ExposureCategory | str,
    risk_category: Optional[RiskCategory | str] = None,
    enclosure_classification: Optional[EnclosureClassification | str] = None,
    roof_type: RoofType | str = RoofType.FLAT,
    roof_pitch_deg: float = 0.0,
    parapet_height_ft: float = 0.0,
    elevation_ft: Optional[float] = None,
    conservative_ke: bool = DEFAULT_CONSERVATIVE_KE,
    k_zt: Optional[float] = None,
    edition: Optional[AsceEdition | IbcEdition | str] = None,
    load_factor: float = 1.0,
    wind_normal_to_ridge: bool = True,
    load_case: Optional[EnvelopeLoadCase | str] = None,
    apply_minimum_load: bool = True,
    is_moment_resisting_frame: bool = False,
    is_light_frame_or_flexible_diaphragm: bool = False,
    enforce_eligibility: bool = True,
) -> Dict[str, Any]:
    """
    Compose a full Envelope Procedure MWFRS lateral wind load evaluation by orchestrating
    the atomic wind criteria, eligibility, zone pressure, parapet, roof thrust, story-force,
    minimum wind load, and torsional primitives.

    Applicable to:
    - ASCE 7-10 Chapters 26 & 28 (Envelope Procedure, Part 1)
    - ASCE 7-16 Chapters 26 & 28 (Envelope Procedure, Part 1)
    - ASCE 7-22 Chapters 26 & 28 (Envelope Procedure, Part 1)
    - IBC 2015 / 2018 / 2021 / 2024 Section 1609

    Args:
        story_heights_ft: Sequence of story heights from ground to eave in feet.
        length_parallel_ft: Building horizontal dimension L parallel to wind direction in feet.
        width_perpendicular_ft: Building horizontal dimension B perpendicular to wind direction in feet.
        basic_wind_speed_mph: Basic wind speed V in mph.
        exposure_category: Surface roughness exposure category (B, C, or D).
        risk_category: Building risk category (defaults to II).
        enclosure_classification: Building enclosure classification (defaults to enclosed).
        roof_type: Roof shape (flat, gable, hip, or monoslope).
        roof_pitch_deg: Roof slope angle above horizontal in degrees.
        parapet_height_ft: Parapet height above eave in feet.
        elevation_ft: Site elevation above sea level in feet.
        conservative_ke: If True, use conservative K_e = 1.0.
        k_zt: Topographic factor K_zt (defaults to 1.0).
        edition: ASCE 7 edition or IBC alias (defaults to ASCE 7-22).
        load_factor: Load combination factor applied to wind effects (e.g., 1.0 LRFD or 0.6 ASD).
        wind_normal_to_ridge: True when wind blows normal to the roof ridge.
        load_case: Optional explicit basic load case ("A" or "B"). Defaults to "A" when
            wind_normal_to_ridge is True and "B" when False.
        apply_minimum_load: If True, enforce minimum design wind pressures (16 psf wall, 8 psf roof).
        is_moment_resisting_frame: If False, negative net horizontal roof drag cannot reduce total
            horizontal shear below the wall-only shear.
        is_light_frame_or_flexible_diaphragm: If True, applies torsional exemption for buildings up to
            two stories.
        enforce_eligibility: If True, raise ValueError when building violates low-rise limits.

    Returns:
        Dictionary composing criteria, eligibility, geometry, zone pressures, story loads,
        torsional summary, base shear, and advisories.
    """
    heights = [float(h) for h in story_heights_ft]
    if not heights or any(h <= 0 for h in heights):
        raise ValueError("story_heights_ft must contain at least one positive story height.")
    length_l, width_b = float(length_parallel_ft), float(width_perpendicular_ft)
    if length_l <= 0 or width_b <= 0:
        raise ValueError("Building plan dimensions must be positive.")
    parapet_h = float(parapet_height_ft)
    if parapet_h < 0:
        raise ValueError(f"parapet_height_ft must be non-negative, got {parapet_height_ft}.")
    factor = float(load_factor)
    if factor <= 0:
        raise ValueError(f"load_factor must be positive, got {load_factor}.")

    ed = resolve_asce_edition(edition)
    rt = _validate_roof_type(roof_type)
    exp = validate_exposure_category(exposure_category)
    enc = validate_enclosure_classification(
        DEFAULT_ENCLOSURE_CLASSIFICATION if enclosure_classification is None else enclosure_classification
    )
    lc = (
        validate_envelope_load_case(load_case)
        if load_case is not None
        else (EnvelopeLoadCase.CASE_A if wind_normal_to_ridge else EnvelopeLoadCase.CASE_B)
    )

    ke_res = calc_ke(elevation_ft, conservative=conservative_ke, edition=ed)
    criteria = build_wind_criteria(
        basic_wind_speed_mph=basic_wind_speed_mph,
        exposure_category=exp,
        risk_category=DEFAULT_RISK_CATEGORY if risk_category is None else risk_category,  # type: ignore[arg-type]
        enclosure_classification=enc,
        elevation_ft=elevation_ft,
        conservative_ke=True if ed == AsceEdition.ASCE_7_10 else conservative_ke,
        k_zt=DEFAULT_K_ZT if k_zt is None else k_zt,
        structure_type=DEFAULT_STRUCTURE_TYPE,
    )
    criteria["k_e"] = ke_res["value"]

    eave_h = sum(heights)
    slope_run = 0.0 if rt == RoofType.FLAT else (
        (length_l if wind_normal_to_ridge else width_b)
        if rt == RoofType.MONOSLOPE
        else 0.5 * (length_l if wind_normal_to_ridge else width_b)
    )
    roof_geom = calc_mean_roof_height(eave_h, rt, roof_pitch_deg, slope_run)
    mean_h = roof_geom["mean_roof_height_ft"]

    eligibility = validate_envelope_eligibility(mean_h, length_l, width_b, enc, rt, edition=ed)
    if enforce_eligibility and not eligibility["eligible"]:
        raise ValueError("Building is not eligible for the envelope procedure: " + " ".join(eligibility["reasons"]))

    qh_res = calc_qz(
        criteria["basic_wind_speed_mph"],
        mean_h,
        exp,
        k_d=criteria["k_d"],
        k_zt=criteria["k_zt"],
        k_e=criteria["k_e"],
        edition=ed,
        procedure=WindProcedure.ENVELOPE,
    )
    q_h = qh_res["q_z_psf"]

    zone_geom = calc_end_zone_width_a(length_l, width_b, mean_h)
    end_w = zone_geom["end_zone_width_ft"]

    pressures = calc_envelope_pressures(
        q_h_psf=q_h,
        roof_pitch_deg=roof_geom["roof_pitch_deg"],
        load_case=lc,
        gc_pi_pos=criteria["gc_pi_pos"],
        gc_pi_neg=criteria["gc_pi_neg"],
        load_factor=factor,
    )

    qp_psf = (
        calc_qz(
            criteria["basic_wind_speed_mph"],
            eave_h + parapet_h,
            exp,
            k_d=criteria["k_d"],
            k_zt=criteria["k_zt"],
            k_e=criteria["k_e"],
            edition=ed,
            procedure=WindProcedure.ENVELOPE,
        )["q_z_psf"]
        if parapet_h > 0
        else 0.0
    )
    parapet = calc_parapet_wind_load(qp_psf, parapet_h, load_factor=factor)

    roof_thrust = calc_envelope_roof_thrust(
        q_h_psf=q_h,
        roof_rise_ft=roof_geom["roof_rise_ft"],
        width_perpendicular_ft=width_b,
        end_zone_width_ft=end_w,
        roof_type=rt,
        roof_pitch_deg=roof_geom["roof_pitch_deg"],
        slope_run_ft=slope_run,
        load_case=lc,
        is_moment_resisting_frame=is_moment_resisting_frame,
        load_factor=factor,
    )

    calc_levels = calc_envelope_level_forces(
        story_heights_ft=heights,
        width_perpendicular_ft=width_b,
        end_zone_width_ft=end_w,
        wall_net_end_zone_psf=pressures["wall_net_end_zone_psf"],
        wall_net_interior_zone_psf=pressures["wall_net_interior_zone_psf"],
        roof_end_zone_plf=roof_thrust["end_zone_line_load_plf"],
        roof_interior_zone_plf=roof_thrust["interior_zone_line_load_plf"],
        parapet_plf=parapet["line_load_plf"],
        k_h=qh_res["k_z"],
        q_h_psf=q_h,
    )
    min_levels = calc_envelope_minimum_load(
        story_heights_ft=heights,
        width_perpendicular_ft=width_b,
        roof_projected_area_ft2=roof_thrust["projected_vertical_area_ft2"],
        parapet_height_ft=parapet_h,
        load_factor=factor,
        k_h=qh_res["k_z"],
        q_h_psf=q_h,
    )
    minimum_load_governs = bool(apply_minimum_load and min_levels["base_shear_kips"] > calc_levels["base_shear_kips"])
    governing = min_levels if minimum_load_governs else calc_levels

    torsional = calc_envelope_torsional_loads(
        width_perpendicular_ft=width_b,
        end_zone_width_ft=end_w,
        end_zone_total_plf=governing["total_end_zone_plf"],
        interior_zone_total_plf=governing["total_interior_zone_plf"],
        story_count=len(heights),
        mean_roof_height_ft=mean_h,
        is_light_frame_or_flexible_diaphragm=is_light_frame_or_flexible_diaphragm,
    )

    zone_pressures = pressures["zones"]
    wz = pressures["wall_zones"]
    surface_pressures = {
        "windward_end_zone_psf": zone_pressures[wz["windward_end"]]["external_psf"],
        "windward_interior_zone_psf": zone_pressures[wz["windward_interior"]]["external_psf"],
        "leeward_end_zone_psf": zone_pressures[wz["leeward_end"]]["external_psf"],
        "leeward_interior_zone_psf": zone_pressures[wz["leeward_interior"]]["external_psf"],
        "roof_windward_end_zone_psf": zone_pressures["2E"]["external_psf"],
        "roof_windward_interior_zone_psf": zone_pressures["2"]["external_psf"],
        "roof_leeward_end_zone_psf": zone_pressures["3E"]["external_psf"],
        "roof_leeward_interior_zone_psf": zone_pressures["3"]["external_psf"],
        "parapet_net_psf": round(parapet["net_lateral_psf"], 2),
        "internal_pos_psf": round(q_h * criteria["gc_pi_pos"] * factor, 2),
        "internal_neg_psf": round(q_h * criteria["gc_pi_neg"] * factor, 2),
    }

    pressure_profile = [
        {
            "z_ft": round(z_s, 4),
            "k_h": qh_res["k_z"],
            "q_h_psf": round(q_h, 4),
            "end_zone_net_lateral_psf": round(pressures["wall_net_end_zone_psf"], 2),
            "interior_zone_net_lateral_psf": round(pressures["wall_net_interior_zone_psf"], 2),
        }
        for z_s in sorted({0.0, *(lvl["elevation_ft"] for lvl in governing["levels"])})
    ]

    advisories = _collect_envelope_advisories(
        eligibility, minimum_load_governs, ed, criteria["risk_category"]
    )

    return {
        "procedure": WindProcedure.ENVELOPE.value,
        "load_case": lc.value,
        "edition": ed.value,
        "load_factor": factor,
        "criteria": criteria,
        "eligibility": eligibility,
        "geometry": {
            **roof_geom,
            "length_parallel_ft": round(length_l, 4),
            "width_perpendicular_ft": round(width_b, 4),
            "parapet_height_ft": round(parapet_h, 4),
            "story_count": len(heights),
            **zone_geom,
        },
        "k_h": qh_res["k_z"],
        "q_h_psf": round(q_h, 4),
        "gcpf": pressures["gcpf"],
        "zone_pressures": zone_pressures,
        "surface_pressures": surface_pressures,
        "pressure_profile": pressure_profile,
        "ground_tributary": governing["ground_tributary"],
        "levels": governing["levels"],
        "torsional": torsional,
        "minimum_load_governs": minimum_load_governs,
        "calculated_base_shear_kips": calc_levels["base_shear_kips"],
        "minimum_base_shear_kips": min_levels["base_shear_kips"],
        "base_shear_kips": governing["base_shear_kips"],
        "base_shear_plf": governing["base_shear_plf"],
        "advisories": advisories,
    }
