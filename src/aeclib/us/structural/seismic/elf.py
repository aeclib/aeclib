from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence

from aeclib.us.common.constants import (
    DEFAULT_RISK_CATEGORY,
    IbcEdition,
    RiskCategory,
    validate_risk_category,
)
from aeclib.us.structural.constants import AsceEdition, resolve_asce_edition

from .constants import (
    DEFAULT_LFRS_TYPE,
    DEFAULT_LONG_PERIOD_TL_SEC,
    DEFAULT_SITE_CLASS,
    LFRS_PARAMETERS,
    LfrsType,
    SeismicSiteClass,
)
from .criteria import (
    calc_design_spectrum,
    get_seismic_design_category,
    get_seismic_importance_factor,
)


def _validate_lfrs_type(lfrs_type: Optional[LfrsType | str]) -> LfrsType:
    if lfrs_type is None:
        return DEFAULT_LFRS_TYPE
    if isinstance(lfrs_type, LfrsType):
        return lfrs_type
    normalized = str(lfrs_type).strip().lower().replace("-", "_").replace(" ", "_")
    try:
        return LfrsType(normalized)
    except ValueError as exc:
        valid = ", ".join(item.value for item in LfrsType)
        raise ValueError(f"Invalid lfrs_type '{lfrs_type}'. Expected one of: {valid}.") from exc


def calc_approx_period(
    height_ft: float,
    lfrs_type: Optional[LfrsType | str] = DEFAULT_LFRS_TYPE,
    c_t: Optional[float] = None,
    x: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Calculate the approximate fundamental building period (T_a = C_t * h_n^x).

    Applicable to:
    - ASCE 7-10 Section 12.8.2.1 & Eq. 12.8-7
    - ASCE 7-16 Section 12.8.2.1 & Eq. 12.8-7
    - ASCE 7-22 Section 12.8.2.1 & Eq. 12.8-7

    Args:
        height_ft: Structural height h_n from base to highest level in feet.
        lfrs_type: LFRS preset supplying default C_t and x coefficients.
        c_t: Optional explicit period coefficient C_t.
        x: Optional explicit period exponent x.

    Returns:
        Dictionary with period_sec, height_ft, lfrs_type, c_t, and x.
    """
    h_n = float(height_ft)
    if h_n <= 0:
        raise ValueError(f"height_ft must be positive, got {height_ft}.")

    lfrs = _validate_lfrs_type(lfrs_type)
    preset = LFRS_PARAMETERS[lfrs]
    ct_val = preset["c_t"] if c_t is None else float(c_t)
    x_val = preset["x"] if x is None else float(x)

    t_a = ct_val * (h_n ** x_val)
    return {
        "period_sec": round(t_a, 4),
        "height_ft": round(h_n, 4),
        "lfrs_type": lfrs.value,
        "c_t": ct_val,
        "x": x_val,
    }


def calc_vertical_exponent_k(period_sec: float) -> float:
    """
    Calculate the seismic vertical force distribution exponent k as a function of period T.

    Applicable to:
    - ASCE 7-10 Section 12.8.3
    - ASCE 7-16 Section 12.8.3
    - ASCE 7-22 Section 12.8.3

    Args:
        period_sec: Fundamental structural period T in seconds.

    Returns:
        Exponent k (1.0 for T <= 0.5 s, 2.0 for T >= 2.5 s, linearly interpolated between).
    """
    t = float(period_sec)
    if t <= 0:
        raise ValueError(f"period_sec must be positive, got {period_sec}.")
    if t <= 0.5:
        return 1.0
    if t >= 2.5:
        return 2.0
    return round(1.0 + 0.5 * (t - 0.5), 4)


def calc_cs(
    s_ds: float,
    s_d1: float,
    r_factor: float,
    importance_factor: float = 1.0,
    period_sec: float = 0.3,
    t_l_sec: float = DEFAULT_LONG_PERIOD_TL_SEC,
    s_1: float = 0.0,
) -> Dict[str, Any]:
    """
    Calculate the Seismic Response Coefficient (C_s) bounded by code maximum and minimum limits.

    Applicable to:
    - ASCE 7-10 Section 12.8.1.1 (Eqs. 12.8-2 through 12.8-6)
    - ASCE 7-16 Section 12.8.1.1 (Eqs. 12.8-2 through 12.8-6)
    - ASCE 7-22 Section 12.8.1.1 (Eqs. 12.8-2 through 12.8-6)

    Args:
        s_ds: Design short-period spectral acceleration S_DS (in g).
        s_d1: Design 1-second spectral acceleration S_D1 (in g).
        r_factor: Response modification coefficient R.
        importance_factor: Seismic importance factor I_e.
        period_sec: Fundamental structural period T in seconds.
        t_l_sec: Long-period transition period T_L in seconds.
        s_1: Mapped 1-second spectral acceleration S_1 (in g) for high-seismic floor check.

    Returns:
        Dictionary with c_s, c_s_base, c_s_max, c_s_min, and governing bound label.
    """
    sds = float(s_ds)
    sd1 = float(s_d1)
    r = float(r_factor)
    ie = float(importance_factor)
    t = float(period_sec)
    tl = float(t_l_sec)
    s1 = float(s_1)

    if r <= 0 or ie <= 0 or t <= 0 or tl <= 0:
        raise ValueError("r_factor, importance_factor, period_sec, and t_l_sec must be positive.")

    r_over_ie = r / ie
    # Base short-period seismic response coefficient (Eq. 12.8-2)
    c_s_base = sds / r_over_ie

    # Upper bound C_s,max (Eq. 12.8-3 for T <= T_L; Eq. 12.8-4 for T > T_L)
    if t <= tl:
        c_s_max = sd1 / (t * r_over_ie)
    else:
        c_s_max = (sd1 * tl) / ((t ** 2) * r_over_ie)

    # Lower bound C_s,min (Eq. 12.8-5 and high-seismic Eq. 12.8-6 for S_1 >= 0.6)
    c_s_min_general = max(0.044 * sds * ie, 0.01)
    c_s_min_high_s1 = (0.5 * s1) / r_over_ie if s1 >= 0.6 else 0.0
    c_s_min = max(c_s_min_general, c_s_min_high_s1)

    c_s = min(c_s_base, c_s_max)
    governing = "base" if c_s_base <= c_s_max else "max_cap"
    if c_s < c_s_min:
        c_s = c_s_min
        governing = "min_floor"

    return {
        "c_s": round(c_s, 6),
        "c_s_base": round(c_s_base, 6),
        "c_s_max": round(c_s_max, 6),
        "c_s_min": round(c_s_min, 6),
        "governing": governing,
    }


def calc_seismic_weights(
    story_heights_ft: Sequence[float],
    length_parallel_ft: float,
    width_perpendicular_ft: float,
    floor_dead_load_psf: float = 25.0,
    roof_dead_load_psf: float = 15.0,
    wall_dead_load_psf: float = 15.0,
) -> Dict[str, Any]:
    """
    Calculate effective seismic story weights (w_x) and total building seismic weight (W)
    from floor, roof, and tributary exterior perimeter wall dead loads.

    Applicable to:
    - ASCE 7-10 Section 12.7.2
    - ASCE 7-16 Section 12.7.2
    - ASCE 7-22 Section 12.7.2

    Args:
        story_heights_ft: Sequence of story heights from ground to roof in feet.
        length_parallel_ft: Building horizontal dimension L parallel to seismic axis in feet.
        width_perpendicular_ft: Building horizontal dimension B perpendicular to seismic axis in feet.
        floor_dead_load_psf: Effective seismic dead load of elevated floors in psf.
        roof_dead_load_psf: Effective seismic dead load of roof in psf.
        wall_dead_load_psf: Exterior perimeter wall dead load per vertical sq ft in psf.

    Returns:
        Dictionary with elevations_ft, story_weights_kips, total_weight_kips,
        plan_area_ft2, and perimeter_ft.
    """
    heights = [float(h) for h in story_heights_ft]
    if not heights or any(h <= 0 for h in heights):
        raise ValueError("story_heights_ft must contain at least one positive story height.")
    length_l, width_b = float(length_parallel_ft), float(width_perpendicular_ft)
    if length_l <= 0 or width_b <= 0:
        raise ValueError("Building plan dimensions must be positive.")

    dl_floor, dl_roof, dl_wall = float(floor_dead_load_psf), float(roof_dead_load_psf), float(wall_dead_load_psf)
    if dl_floor < 0 or dl_roof < 0 or dl_wall < 0:
        raise ValueError("Dead loads must be non-negative.")

    plan_area = length_l * width_b
    perimeter = 2.0 * (length_l + width_b)
    n_stories = len(heights)

    elevations: List[float] = []
    running_z = 0.0
    for sh in heights:
        running_z += sh
        elevations.append(round(running_z, 4))

    weights_kips: List[float] = []
    for idx in range(n_stories):
        is_roof = idx == n_stories - 1
        slab_psf = dl_roof if is_roof else dl_floor
        trib_wall_h = 0.5 * heights[idx] if is_roof else 0.5 * (heights[idx] + heights[idx + 1])
        w_lbs = plan_area * slab_psf + perimeter * trib_wall_h * dl_wall
        weights_kips.append(w_lbs / 1000.0)

    total_weight_kips = sum(weights_kips)
    if total_weight_kips <= 0:
        raise ValueError("Total building seismic weight must be positive.")

    return {
        "elevations_ft": elevations,
        "story_weights_kips": [round(w, 4) for w in weights_kips],
        "total_weight_kips": round(total_weight_kips, 2),
        "plan_area_ft2": round(plan_area, 4),
        "perimeter_ft": round(perimeter, 4),
    }


def calc_seismic_base_shear(
    c_s: float,
    total_weight_kips: float,
    load_factor: float = 1.0,
) -> Dict[str, float]:
    """
    Calculate the Equivalent Lateral Force (ELF) seismic base shear (V = C_s * W).

    Applicable to:
    - ASCE 7-10 Section 12.8.1 & Eq. 12.8-1
    - ASCE 7-16 Section 12.8.1 & Eq. 12.8-1
    - ASCE 7-22 Section 12.8.1 & Eq. 12.8-1

    Args:
        c_s: Seismic response coefficient C_s.
        total_weight_kips: Effective total seismic weight W in kips.
        load_factor: Load combination factor applied to seismic effects (e.g., 1.0 LRFD or 0.7 ASD).

    Returns:
        Dictionary with c_s, total_weight_kips, load_factor, unfactored_base_shear_kips,
        and factored_base_shear_kips.
    """
    cs_val = float(c_s)
    weight = float(total_weight_kips)
    factor = float(load_factor)
    if cs_val < 0:
        raise ValueError(f"c_s must be non-negative, got {c_s}.")
    if weight <= 0:
        raise ValueError(f"total_weight_kips must be positive, got {total_weight_kips}.")
    if factor <= 0:
        raise ValueError(f"load_factor must be positive, got {load_factor}.")

    # V = C_s * W (ASCE 7 Eq. 12.8-1)
    unfactored = cs_val * weight
    factored = unfactored * factor

    return {
        "c_s": round(cs_val, 6),
        "total_weight_kips": round(weight, 2),
        "load_factor": factor,
        "unfactored_base_shear_kips": round(unfactored, 4),
        "factored_base_shear_kips": round(factored, 4),
    }


def calc_seismic_vertical_distribution(
    story_weights_kips: Sequence[float],
    elevations_ft: Sequence[float],
    base_shear_kips: float,
    k_exponent: float,
    width_perpendicular_ft: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Distribute total seismic base shear vertically across story levels using
    C_vx = (w_x * h_x^k) / sum(w_i * h_i^k) and F_x = C_vx * V.

    Applicable to:
    - ASCE 7-10 Section 12.8.3, Eq. 12.8-11 & Eq. 12.8-12
    - ASCE 7-16 Section 12.8.3, Eq. 12.8-11 & Eq. 12.8-12
    - ASCE 7-22 Section 12.8.3, Eq. 12.8-11 & Eq. 12.8-12

    Args:
        story_weights_kips: Effective seismic weight w_x at each elevated level in kips.
        elevations_ft: Height h_x from base to each elevated level in feet.
        base_shear_kips: Total seismic base shear V to distribute in kips.
        k_exponent: Vertical distribution exponent k (1.0 to 2.0).
        width_perpendicular_ft: Optional building width perpendicular to seismic axis in feet
            for computing across-width line loads (plf).

    Returns:
        Dictionary with levels, reconciled base_shear_kips, and optional base_shear_plf.
    """
    weights = [float(w) for w in story_weights_kips]
    elevs = [float(z) for z in elevations_ft]
    if not weights or len(weights) != len(elevs):
        raise ValueError("story_weights_kips and elevations_ft must be non-empty sequences of equal length.")
    if any(w < 0 for w in weights) or any(z <= 0 for z in elevs):
        raise ValueError("Story weights must be non-negative and elevations must be positive.")

    v_target = float(base_shear_kips)
    k_val = float(k_exponent)
    if v_target < 0:
        raise ValueError(f"base_shear_kips must be non-negative, got {base_shear_kips}.")
    if k_val <= 0:
        raise ValueError(f"k_exponent must be positive, got {k_exponent}.")

    width_b: Optional[float] = None
    if width_perpendicular_ft is not None:
        width_b = float(width_perpendicular_ft)
        if width_b <= 0:
            raise ValueError(f"width_perpendicular_ft must be positive, got {width_perpendicular_ft}.")

    # Vertical distribution: C_vx = (w_x * h_x^k) / sum(w_i * h_i^k) (ASCE 7 Eq. 12.8-12)
    whk_terms = [weights[i] * (elevs[i] ** k_val) for i in range(len(weights))]
    sum_whk = sum(whk_terms)
    if sum_whk <= 0:
        raise ValueError("Sum of w_i * h_i^k must be positive.")

    n_stories = len(weights)
    levels: List[Dict[str, Any]] = []
    for idx in range(n_stories):
        c_vx = whk_terms[idx] / sum_whk
        force_kips = round(c_vx * v_target, 4)
        level_rec: Dict[str, Any] = {
            "level": idx + 1,
            "label": "Roof" if idx == n_stories - 1 else f"Level {idx + 1}",
            "elevation_ft": round(elevs[idx], 4),
            "weight_kips": round(weights[idx], 2),
            "c_vx": round(c_vx, 6),
            "force_kips": force_kips,
        }
        if width_b is not None:
            level_rec["line_load_plf"] = round((force_kips * 1000.0) / width_b, 2)
        levels.append(level_rec)

    # Guarantee exact equilibrium: sum(F_i) == base_shear_kips
    reconciled_v = round(sum(item["force_kips"] for item in levels), 4)
    result: Dict[str, Any] = {
        "levels": levels,
        "base_shear_kips": reconciled_v,
    }
    if width_b is not None:
        result["base_shear_plf"] = round((reconciled_v * 1000.0) / width_b, 2)
    return result


def _collect_seismic_advisories(
    spectrum_advisories: Sequence[Dict[str, str]],
    total_height_ft: float,
    lfrs: LfrsType,
    sdc: str,
) -> List[Dict[str, str]]:
    """Collect non-blocking engineering advisories for a Seismic ELF evaluation."""
    advisories: List[Dict[str, str]] = list(spectrum_advisories)
    if total_height_ft > 100.0:
        advisories.append(
            {
                "code": "height_over_100ft",
                "severity": "warning",
                "message": "Total building height exceeds the 100 ft low/mid-rise visualization scope.",
            }
        )
    if lfrs == LfrsType.WOOD_SHEAR and sdc in ("D", "E", "F") and total_height_ft > 65.0:
        advisories.append(
            {
                "code": "lfrs_height_advisory",
                "severity": "warning",
                "message": (
                    "Light-frame wood shear wall systems have a 65 ft height limit in high seismic design categories."
                ),
            }
        )
    return advisories


def calc_seismic_level_loads(
    story_heights_ft: Sequence[float],
    length_parallel_ft: float,
    width_perpendicular_ft: float,
    floor_dead_load_psf: float = 25.0,
    roof_dead_load_psf: float = 15.0,
    wall_dead_load_psf: float = 15.0,
    s_s: Optional[float] = 0.50,
    s_1: Optional[float] = 0.20,
    site_class: SeismicSiteClass | str = DEFAULT_SITE_CLASS,
    risk_category: Optional[RiskCategory | str] = DEFAULT_RISK_CATEGORY,
    lfrs_type: Optional[LfrsType | str] = DEFAULT_LFRS_TYPE,
    r_factor: Optional[float] = None,
    period_override_sec: Optional[float] = None,
    t_l_sec: float = DEFAULT_LONG_PERIOD_TL_SEC,
    s_ds_override: Optional[float] = None,
    s_d1_override: Optional[float] = None,
    edition: Optional[AsceEdition | IbcEdition | str] = None,
    load_factor: float = 1.0,
) -> Dict[str, Any]:
    """
    Calculate Equivalent Lateral Force (ELF) per-level seismic lateral loads, across-width line loads,
    and exact Base Shear (V_s = sum of per-level lateral forces).

    Applicable to:
    - ASCE 7-10 Chapters 11 & 12 (Equivalent Lateral Force Procedure)
    - ASCE 7-16 Chapters 11 & 12 (Equivalent Lateral Force Procedure)
    - ASCE 7-22 Chapters 11 & 12 (Equivalent Lateral Force Procedure)
    - IBC 2015 / 2018 / 2021 / 2024 Section 1613

    Args:
        story_heights_ft: Sequence of story heights from ground to roof in feet.
        length_parallel_ft: Building horizontal dimension L parallel to seismic axis in feet.
        width_perpendicular_ft: Building horizontal dimension B perpendicular to seismic axis in feet.
        floor_dead_load_psf: Effective seismic dead load of elevated floors in psf.
        roof_dead_load_psf: Effective seismic dead load of roof in psf.
        wall_dead_load_psf: Exterior perimeter wall dead load per vertical sq ft in psf.
        s_s: Mapped short-period spectral acceleration S_S (in g).
        s_1: Mapped 1-second spectral acceleration S_1 (in g).
        site_class: Soil site class.
        risk_category: Building risk category (I, II, III, or IV).
        lfrs_type: LFRS preset supplying R, C_t, and x for ELF base shear only.
        r_factor: Optional override for response modification coefficient R.
        period_override_sec: Optional explicit fundamental period T in seconds.
        t_l_sec: Long-period transition period T_L in seconds.
        s_ds_override: Direct design S_DS (in g) bypassing S_S / F_a lookup.
        s_d1_override: Direct design S_D1 (in g) bypassing S_1 / F_v lookup.
        edition: ASCE 7 edition or IBC alias.
        load_factor: Load combination factor applied to seismic effects (e.g., 1.0 LRFD or 0.7 ASD).

    Returns:
        Dictionary containing spectrum, SDC, C_s, seismic weights, per-level lateral loads,
        exact reconciled base shear, and non-blocking advisories.
    """
    factor = float(load_factor)
    if factor <= 0:
        raise ValueError(f"load_factor must be positive, got {load_factor}.")

    ed = resolve_asce_edition(edition)
    rc = validate_risk_category(DEFAULT_RISK_CATEGORY if risk_category is None else risk_category)  # type: ignore[arg-type]
    lfrs = _validate_lfrs_type(lfrs_type)
    r_val = LFRS_PARAMETERS[lfrs]["r"] if r_factor is None else float(r_factor)
    ie = get_seismic_importance_factor(rc)["value"]

    weights_res = calc_seismic_weights(
        story_heights_ft=story_heights_ft,
        length_parallel_ft=length_parallel_ft,
        width_perpendicular_ft=width_perpendicular_ft,
        floor_dead_load_psf=floor_dead_load_psf,
        roof_dead_load_psf=roof_dead_load_psf,
        wall_dead_load_psf=wall_dead_load_psf,
    )
    total_height = weights_res["elevations_ft"][-1]

    spectrum = calc_design_spectrum(
        s_s=s_s,
        s_1=s_1,
        site_class=site_class,
        edition=ed,
        s_ds_override=s_ds_override,
        s_d1_override=s_d1_override,
    )
    s_ds, s_d1 = spectrum["s_ds"], spectrum["s_d1"]
    s1_for_checks = 0.0 if s_1 is None else float(s_1)

    sdc_res = get_seismic_design_category(s_ds, s_d1, risk_category=rc, s_1=s_1)

    period_res = calc_approx_period(total_height, lfrs_type=lfrs)
    period_sec = period_res["period_sec"] if period_override_sec is None else float(period_override_sec)
    if period_sec <= 0:
        raise ValueError(f"period_override_sec must be positive, got {period_override_sec}.")

    cs_res = calc_cs(
        s_ds=s_ds,
        s_d1=s_d1,
        r_factor=r_val,
        importance_factor=ie,
        period_sec=period_sec,
        t_l_sec=t_l_sec,
        s_1=s1_for_checks,
    )
    k_exp = calc_vertical_exponent_k(period_sec)

    base_shear_res = calc_seismic_base_shear(
        c_s=cs_res["c_s"],
        total_weight_kips=weights_res["total_weight_kips"],
        load_factor=factor,
    )
    dist_res = calc_seismic_vertical_distribution(
        story_weights_kips=weights_res["story_weights_kips"],
        elevations_ft=weights_res["elevations_ft"],
        base_shear_kips=base_shear_res["factored_base_shear_kips"],
        k_exponent=k_exp,
        width_perpendicular_ft=width_perpendicular_ft,
    )

    advisories = _collect_seismic_advisories(spectrum["advisories"], total_height, lfrs, sdc_res["sdc"])

    return {
        "edition": ed.value,
        "load_factor": factor,
        "risk_category": rc.value,
        "importance_factor": ie,
        "lfrs_type": lfrs.value,
        "r_factor": r_val,
        "spectrum": spectrum,
        "sdc": sdc_res["sdc"],
        "period_sec": round(period_sec, 4),
        "approx_period_sec": period_res["period_sec"],
        "t_l_sec": float(t_l_sec),
        "k_exponent": k_exp,
        "cs": cs_res,
        "total_weight_kips": weights_res["total_weight_kips"],
        "unfactored_base_shear_kips": base_shear_res["unfactored_base_shear_kips"],
        "levels": dist_res["levels"],
        "base_shear_kips": dist_res["base_shear_kips"],
        "base_shear_plf": dist_res["base_shear_plf"],
        "advisories": advisories,
    }
