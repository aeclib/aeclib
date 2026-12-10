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
    PARAPET_LEEWARD_GCPN,
    PARAPET_WINDWARD_GCPN,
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


def _calc_torsional_summary(
    width_b: float,
    end_zone_width: float,
    end_zone_total_plf: float,
    interior_zone_total_plf: float,
    n_stories: int,
    mean_roof_height_ft: float,
    is_light_frame_or_flexible_diaphragm: bool,
) -> Dict[str, Any]:
    """Compute Envelope Procedure torsional load case applicability, forces, and moment."""
    # Torsional exemptions (ASCE 7 Fig. 28.3-1 / 28.4-1 Note 5)
    exemption_reason: Optional[str] = None
    if n_stories == 1 and mean_roof_height_ft <= ENVELOPE_TORSIONAL_EXEMPT_HEIGHT_FT:
        exemption_reason = "One-story building with mean roof height at or below 30 ft."
    elif n_stories <= 2 and is_light_frame_or_flexible_diaphragm:
        exemption_reason = "Building of two stories or less with light-frame construction or flexible diaphragms."

    required = exemption_reason is None
    half_b = 0.5 * width_b
    end_full_w = min(end_zone_width, half_b)
    end_red_w = max(0.0, end_zone_width - half_b)

    # Integrate force and moment about width centerline (x = width_b / 2)
    segments = [
        (0.0, end_full_w, end_zone_total_plf),
        (end_full_w, half_b, interior_zone_total_plf),
        (half_b, half_b + end_red_w, end_zone_total_plf * ENVELOPE_TORSIONAL_FACTOR),
        (half_b + end_red_w, width_b, interior_zone_total_plf * ENVELOPE_TORSIONAL_FACTOR),
    ]
    full_half_lbs = 0.0
    reduced_half_lbs = 0.0
    moment_lb_ft = 0.0
    for x0, x1, plf in segments:
        seg_w = x1 - x0
        if seg_w <= 0:
            continue
        seg_force = plf * seg_w
        centroid = 0.5 * (x0 + x1)
        lever_arm = half_b - centroid
        moment_lb_ft += seg_force * lever_arm
        if x1 <= half_b + 1e-9:
            full_half_lbs += seg_force
        else:
            reduced_half_lbs += seg_force

    full_half_kips = full_half_lbs / 1000.0
    reduced_half_kips = reduced_half_lbs / 1000.0
    total_torsional_kips = full_half_kips + reduced_half_kips

    return {
        "required": required,
        "exemption_reason": exemption_reason,
        "reduction_factor": ENVELOPE_TORSIONAL_FACTOR,
        "full_half_force_kips": round(full_half_kips, 4),
        "reduced_half_force_kips": round(reduced_half_kips, 4),
        "total_torsional_base_shear_kips": round(total_torsional_kips, 4),
        "net_torsional_moment_kip_ft": round(moment_lb_ft / 1000.0, 4),
    }


def _calc_envelope_zone_pressures(
    q_h: float,
    gcpf: Dict[str, float],
    gcpi_pos: float,
    gcpi_neg: float,
    load_case: EnvelopeLoadCase,
    factor: float,
) -> Dict[str, Any]:
    """Compute per-zone surface pressures and net lateral wall pressures for Case A or Case B."""
    # p = q_h * [(GC_pf) - (GC_pi)] (ASCE 7-10 Eq. 28.4-1; ASCE 7-16/22 Eq. 28.3-1)
    zone_pressures: Dict[str, Dict[str, float]] = {}
    for zone_name, coeff in gcpf.items():
        zone_pressures[zone_name] = {
            "gc_pf": coeff,
            "external_psf": round(q_h * coeff * factor, 2),
            "with_pos_gcpi_psf": round(q_h * (coeff - gcpi_pos) * factor, 2),
            "with_neg_gcpi_psf": round(q_h * (coeff - gcpi_neg) * factor, 2),
        }

    if load_case == EnvelopeLoadCase.CASE_A:
        ww_int, lw_int, ww_end, lw_end = "1", "4", "1E", "4E"
    else:
        ww_int, lw_int, ww_end, lw_end = "5", "6", "5E", "6E"

    # Internal pressures cancel across opposing windward/leeward walls
    wall_net_int_psf = q_h * (gcpf[ww_int] - gcpf[lw_int])
    wall_net_end_psf = q_h * (gcpf[ww_end] - gcpf[lw_end])

    return {
        "zone_pressures": zone_pressures,
        "wall_net_int_psf": wall_net_int_psf,
        "wall_net_end_psf": wall_net_end_psf,
        "wall_zones": (ww_int, lw_int, ww_end, lw_end),
    }


def _calc_envelope_parapet_loads(
    parapet_h: float,
    eave_h: float,
    criteria: Dict[str, Any],
    exposure_category: ExposureCategory,
    edition: AsceEdition,
) -> Tuple[float, float]:
    """Evaluate unfactored parapet net pressure (psf) and line load (plf) at top of parapet."""
    if parapet_h <= 0:
        return 0.0, 0.0
    # Parapet horizontal thrust evaluated at top of parapet q_p (ASCE 7 Sec. 28.3.2 / 28.4.2)
    qp_res = calc_qz(
        criteria["basic_wind_speed_mph"],
        eave_h + parapet_h,
        exposure_category,
        k_d=criteria["k_d"],
        k_zt=criteria["k_zt"],
        k_e=criteria["k_e"],
        edition=edition,
        procedure=WindProcedure.ENVELOPE,
    )
    net_psf = qp_res["q_z_psf"] * (PARAPET_WINDWARD_GCPN + abs(PARAPET_LEEWARD_GCPN))
    return net_psf, net_psf * parapet_h


def _calc_envelope_roof_thrust(
    roof_type: RoofType,
    roof_rise: float,
    slope_run: float,
    width_b: float,
    end_w: float,
    int_w: float,
    load_case: EnvelopeLoadCase,
    q_h: float,
    gcpf: Dict[str, float],
    wall_net_end_psf: float,
    wall_net_int_psf: float,
    is_moment_resisting_frame: bool,
) -> Tuple[float, float, float]:
    """Compute unfactored end/interior roof horizontal line loads (plf) and projected vertical area (ft^2)."""
    if roof_rise <= 0:
        return 0.0, 0.0, 0.0

    if load_case == EnvelopeLoadCase.CASE_A:
        raw_end_psf = q_h * (gcpf["2E"] - gcpf["3E"])
        raw_int_psf = q_h * (gcpf["2"] - gcpf["3"])
        hip_ratio = max(0.5, 1.0 - (0.5 * slope_run / max(width_b, 1.0))) if roof_type == RoofType.HIP else 1.0
        # ASCE 7 Fig. 28.3-1 Note 6: non-MRF systems cannot reduce horizontal shear via negative roof drag
        eff_end_psf = raw_end_psf if is_moment_resisting_frame else max(0.0, raw_end_psf)
        eff_int_psf = raw_int_psf if is_moment_resisting_frame else max(0.0, raw_int_psf)
        return (
            eff_end_psf * roof_rise * hip_ratio,
            eff_int_psf * roof_rise * hip_ratio,
            width_b * roof_rise * hip_ratio,
        )

    area_end, area_int = _gable_triangle_zone_areas(width_b, roof_rise, end_w)
    proj_area = area_end + area_int
    if roof_type in (RoofType.GABLE, RoofType.MONOSLOPE):
        end_plf = (wall_net_end_psf * area_end) / end_w if end_w > 0 else 0.0
        int_plf = (wall_net_int_psf * area_int) / int_w if int_w > 0 else 0.0
        return end_plf, int_plf, proj_area

    if roof_type == RoofType.HIP:
        raw_end_psf = q_h * (gcpf["2E"] - gcpf["3E"])
        raw_int_psf = q_h * (gcpf["2"] - gcpf["3"])
        eff_end_psf = raw_end_psf if is_moment_resisting_frame else max(0.0, raw_end_psf)
        eff_int_psf = raw_int_psf if is_moment_resisting_frame else max(0.0, raw_int_psf)
        end_plf = (eff_end_psf * area_end) / end_w if end_w > 0 else 0.0
        int_plf = (eff_int_psf * area_int) / int_w if int_w > 0 else 0.0
        return end_plf, int_plf, proj_area

    return 0.0, 0.0, 0.0


def _calc_envelope_level_loads(
    heights: List[float],
    width_b: float,
    end_w: float,
    int_w: float,
    k_h: float,
    q_h: float,
    wall_net_end_psf: float,
    wall_net_int_psf: float,
    roof_end_plf: float,
    roof_int_plf: float,
    roof_proj_area_ft2: float,
    parapet_h: float,
    parapet_force_plf: float,
    factor: float,
    apply_minimum_load: bool,
) -> Dict[str, Any]:
    """Assemble story loads, compare against 16/8 psf minimum wind loads, and reconcile base shear."""
    elevations: List[float] = []
    running_z = 0.0
    for sh in heights:
        running_z += sh
        elevations.append(running_z)

    eave_h = elevations[-1]
    n_stories = len(heights)
    calc_records: List[Dict[str, Any]] = []
    min_records: List[Dict[str, Any]] = []

    # Compare calculated (GC_pf) story forces vs minimum wind pressures (ASCE 7 Sec. 28.3.4 / 28.4.4)
    for idx in range(n_stories):
        z_lvl = elevations[idx]
        z_bot = z_lvl - 0.5 * heights[idx]
        z_top = eave_h if idx == n_stories - 1 else z_lvl + 0.5 * heights[idx + 1]
        trib_h = z_top - z_bot
        is_roof = idx == n_stories - 1

        end_plf = wall_net_end_psf * trib_h + ((roof_end_plf + parapet_force_plf) if is_roof else 0.0)
        int_plf = wall_net_int_psf * trib_h + ((roof_int_plf + parapet_force_plf) if is_roof else 0.0)
        calc_lbs = end_plf * end_w + int_plf * int_w

        min_wall_lbs = ENVELOPE_MIN_WALL_PRESSURE_PSF * trib_h * width_b
        min_extra_lbs = (
            (ENVELOPE_MIN_ROOF_PRESSURE_PSF * roof_proj_area_ft2)
            + (ENVELOPE_MIN_WALL_PRESSURE_PSF * parapet_h * width_b)
            if is_roof
            else 0.0
        )
        min_lbs = min_wall_lbs + min_extra_lbs
        min_plf = min_lbs / width_b

        base_meta = {
            "level": idx + 1,
            "label": "Roof" if is_roof else f"Level {idx + 1}",
            "elevation_ft": round(z_lvl, 4),
            "tributary_bottom_ft": round(z_bot, 4),
            "tributary_top_ft": round(z_top, 4),
        }
        calc_records.append({**base_meta, "end_plf": end_plf, "int_plf": int_plf, "force_lbs": calc_lbs})
        min_records.append({**base_meta, "end_plf": min_plf, "int_plf": min_plf, "force_lbs": min_lbs})

    calc_base_shear_kips = round(sum((r["force_lbs"] * factor) / 1000.0 for r in calc_records), 4)
    min_base_shear_kips = round(sum((r["force_lbs"] * factor) / 1000.0 for r in min_records), 4)
    minimum_load_governs = bool(apply_minimum_load and min_base_shear_kips > calc_base_shear_kips)

    active_records = min_records if minimum_load_governs else calc_records
    levels: List[Dict[str, Any]] = []
    total_end_plf = 0.0
    total_int_plf = 0.0
    for rec in active_records:
        end_plf_f = rec["end_plf"] * factor
        int_plf_f = rec["int_plf"] * factor
        force_kips = (rec["force_lbs"] * factor) / 1000.0
        total_end_plf += end_plf_f
        total_int_plf += int_plf_f
        levels.append(
            {
                "level": rec["level"],
                "label": rec["label"],
                "elevation_ft": rec["elevation_ft"],
                "tributary_bottom_ft": rec["tributary_bottom_ft"],
                "tributary_top_ft": rec["tributary_top_ft"],
                "k_h": k_h,
                "q_h_psf": round(q_h, 4),
                "end_zone_line_load_plf": round(end_plf_f, 2),
                "interior_zone_line_load_plf": round(int_plf_f, 2),
                "line_load_plf": round((force_kips * 1000.0) / width_b, 2),
                "force_kips": round(force_kips, 4),
            }
        )

    base_shear_kips = round(sum(item["force_kips"] for item in levels), 4)
    base_shear_plf = round((base_shear_kips * 1000.0) / width_b, 2)

    z_grade_top = 0.5 * heights[0]
    if minimum_load_governs:
        grade_end_plf = ENVELOPE_MIN_WALL_PRESSURE_PSF * z_grade_top * factor
        grade_int_plf = grade_end_plf
    else:
        grade_end_plf = wall_net_end_psf * z_grade_top * factor
        grade_int_plf = wall_net_int_psf * z_grade_top * factor
    grade_force_kips = (grade_end_plf * end_w + grade_int_plf * int_w) / 1000.0

    pressure_profile = [
        {
            "z_ft": round(z_s, 4),
            "k_h": k_h,
            "q_h_psf": round(q_h, 4),
            "end_zone_net_lateral_psf": round(wall_net_end_psf * factor, 2),
            "interior_zone_net_lateral_psf": round(wall_net_int_psf * factor, 2),
        }
        for z_s in sorted({0.0, *elevations})
    ]

    return {
        "levels": levels,
        "ground_tributary": {
            "z_top_ft": round(z_grade_top, 4),
            "end_zone_line_load_plf": round(grade_end_plf, 2),
            "interior_zone_line_load_plf": round(grade_int_plf, 2),
            "line_load_plf": round((grade_force_kips * 1000.0) / width_b, 2),
            "force_kips": round(grade_force_kips, 4),
        },
        "pressure_profile": pressure_profile,
        "minimum_load_governs": minimum_load_governs,
        "calculated_base_shear_kips": calc_base_shear_kips,
        "minimum_base_shear_kips": min_base_shear_kips,
        "base_shear_kips": base_shear_kips,
        "base_shear_plf": base_shear_plf,
        "total_end_plf_factored": total_end_plf,
        "total_int_plf_factored": total_int_plf,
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
    Calculate MWFRS low-rise wind pressures, zone line loads, per-level lateral forces,
    torsional load summary, and reconciled Base Shear using the Envelope Procedure.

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
        Dictionary containing procedure metadata, criteria, eligibility, geometry, end-zone widths,
        (GC_pf) zone pressures, vertical profile, per-level lateral loads, torsional summary,
        reconciled base shear, and non-blocking advisories.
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
    if rt == RoofType.FLAT:
        slope_run = 0.0
    elif rt == RoofType.MONOSLOPE:
        slope_run = length_l if wind_normal_to_ridge else width_b
    else:
        slope_run = 0.5 * (length_l if wind_normal_to_ridge else width_b)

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
    end_w, int_w = zone_geom["end_zone_width_ft"], zone_geom["interior_zone_width_ft"]
    gcpf_res = get_envelope_gcpf(roof_geom["roof_pitch_deg"], load_case=lc)
    gcpf = gcpf_res["zones"]

    pressure_data = _calc_envelope_zone_pressures(
        q_h, gcpf, criteria["gc_pi_pos"], criteria["gc_pi_neg"], lc, factor
    )
    zone_pressures = pressure_data["zone_pressures"]
    ww_int, lw_int, ww_end, lw_end = pressure_data["wall_zones"]

    parapet_net_psf, parapet_force_plf = _calc_envelope_parapet_loads(parapet_h, eave_h, criteria, exp, ed)
    roof_end_plf, roof_int_plf, roof_proj_area = _calc_envelope_roof_thrust(
        roof_type=rt,
        roof_rise=roof_geom["roof_rise_ft"],
        slope_run=slope_run,
        width_b=width_b,
        end_w=end_w,
        int_w=int_w,
        load_case=lc,
        q_h=q_h,
        gcpf=gcpf,
        wall_net_end_psf=pressure_data["wall_net_end_psf"],
        wall_net_int_psf=pressure_data["wall_net_int_psf"],
        is_moment_resisting_frame=is_moment_resisting_frame,
    )

    level_data = _calc_envelope_level_loads(
        heights=heights,
        width_b=width_b,
        end_w=end_w,
        int_w=int_w,
        k_h=qh_res["k_z"],
        q_h=q_h,
        wall_net_end_psf=pressure_data["wall_net_end_psf"],
        wall_net_int_psf=pressure_data["wall_net_int_psf"],
        roof_end_plf=roof_end_plf,
        roof_int_plf=roof_int_plf,
        roof_proj_area_ft2=roof_proj_area,
        parapet_h=parapet_h,
        parapet_force_plf=parapet_force_plf,
        factor=factor,
        apply_minimum_load=apply_minimum_load,
    )

    torsional = _calc_torsional_summary(
        width_b=width_b,
        end_zone_width=end_w,
        end_zone_total_plf=level_data["total_end_plf_factored"],
        interior_zone_total_plf=level_data["total_int_plf_factored"],
        n_stories=len(heights),
        mean_roof_height_ft=mean_h,
        is_light_frame_or_flexible_diaphragm=is_light_frame_or_flexible_diaphragm,
    )

    surface_pressures = {
        "windward_end_zone_psf": zone_pressures[ww_end]["external_psf"],
        "windward_interior_zone_psf": zone_pressures[ww_int]["external_psf"],
        "leeward_end_zone_psf": zone_pressures[lw_end]["external_psf"],
        "leeward_interior_zone_psf": zone_pressures[lw_int]["external_psf"],
        "roof_windward_end_zone_psf": zone_pressures["2E"]["external_psf"],
        "roof_windward_interior_zone_psf": zone_pressures["2"]["external_psf"],
        "roof_leeward_end_zone_psf": zone_pressures["3E"]["external_psf"],
        "roof_leeward_interior_zone_psf": zone_pressures["3"]["external_psf"],
        "parapet_net_psf": round(parapet_net_psf * factor, 2),
        "internal_pos_psf": round(q_h * criteria["gc_pi_pos"] * factor, 2),
        "internal_neg_psf": round(q_h * criteria["gc_pi_neg"] * factor, 2),
    }

    advisories = _collect_envelope_advisories(
        eligibility, level_data["minimum_load_governs"], ed, criteria["risk_category"]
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
        "gcpf": gcpf_res,
        "zone_pressures": zone_pressures,
        "surface_pressures": surface_pressures,
        "pressure_profile": level_data["pressure_profile"],
        "ground_tributary": level_data["ground_tributary"],
        "levels": level_data["levels"],
        "torsional": torsional,
        "minimum_load_governs": level_data["minimum_load_governs"],
        "calculated_base_shear_kips": level_data["calculated_base_shear_kips"],
        "minimum_base_shear_kips": level_data["minimum_base_shear_kips"],
        "base_shear_kips": level_data["base_shear_kips"],
        "base_shear_plf": level_data["base_shear_plf"],
        "advisories": advisories,
    }
