from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence

from .constants import (
    DEFAULT_LFRS_TYPE,
    DEFAULT_LONG_PERIOD_TL_SEC,
    LFRS_PARAMETERS,
    LfrsType,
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
) -> Dict[str, Any]:
    """
    Distribute total seismic base shear vertically across elevated levels using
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

    Returns:
        Dictionary with per-level C_vx and force_kips records and reconciled base_shear_kips.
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

    # Vertical distribution: C_vx = (w_x * h_x^k) / sum(w_i * h_i^k) (ASCE 7 Eq. 12.8-12)
    whk_terms = [weights[i] * (elevs[i] ** k_val) for i in range(len(weights))]
    sum_whk = sum(whk_terms)
    if sum_whk <= 0:
        raise ValueError("Sum of w_i * h_i^k must be positive.")

    levels: List[Dict[str, Any]] = []
    for idx in range(len(weights)):
        c_vx = whk_terms[idx] / sum_whk
        force_kips = round(c_vx * v_target, 4)
        levels.append(
            {
                "level": idx + 1,
                "elevation_ft": round(elevs[idx], 4),
                "weight_kips": round(weights[idx], 2),
                "c_vx": round(c_vx, 6),
                "force_kips": force_kips,
            }
        )

    # Guarantee exact equilibrium: sum(F_i) == base_shear_kips
    reconciled_v = round(sum(item["force_kips"] for item in levels), 4)
    return {
        "levels": levels,
        "base_shear_kips": reconciled_v,
    }
