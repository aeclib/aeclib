from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Sequence, Tuple

from aeclib.us.common.constants import DEFAULT_RISK_CATEGORY, IbcEdition, RiskCategory
from aeclib.us.structural.constants import AsceEdition, resolve_asce_edition

from .constants import (
    DEFAULT_CONSERVATIVE_KE,
    DEFAULT_ENCLOSURE_CLASSIFICATION,
    DEFAULT_GUST_EFFECT_FACTOR,
    DEFAULT_K_ZT,
    DEFAULT_STRUCTURE_TYPE,
    DEFAULT_WIND_PROCEDURE,
    ENVELOPE_KZ_EXPOSURE_B_MIN_HEIGHT_FT,
    KZ_FORMULA_FACTOR,
    KZ_TERRAIN_CONSTANTS,
    MWFRS_KZ_MIN_HEIGHT_FT,
    PARAPET_LEEWARD_GCPN,
    PARAPET_WINDWARD_GCPN,
    VELOCITY_PRESSURE_CONSTANT_IMPERIAL,
    WALL_LEEWARD_CP_POINTS,
    WALL_SIDE_CP,
    WALL_WINDWARD_CP,
    EnclosureClassification,
    ExposureCategory,
    RoofType,
    WindProcedure,
)
from .criteria import (
    build_wind_criteria,
    calc_ke,
    validate_exposure_category,
)

# Roof windward C_p table for wind normal to ridge (theta >= 10 deg) as (cp_neg, cp_pos)
# ASCE 7-10 Fig. 27.4-1; ASCE 7-16 & ASCE 7-22 Fig. 27.3-1
_ROOF_THETA_BREAKPOINTS: Tuple[float, ...] = (10.0, 15.0, 20.0, 25.0, 30.0, 35.0, 45.0)
_ROOF_HL_BREAKPOINTS: Tuple[float, ...] = (0.25, 0.5, 1.0)

_ROOF_WINDWARD_CP_NEG: Dict[float, Tuple[float, ...]] = {
    0.25: (-0.7, -0.5, -0.3, -0.2, -0.2, 0.0, 0.0),
    0.5: (-0.9, -0.7, -0.4, -0.3, -0.2, -0.2, 0.0),
    1.0: (-1.3, -1.0, -0.7, -0.5, -0.3, -0.2, 0.0),
}

_ROOF_WINDWARD_CP_POS: Dict[float, Tuple[float, ...]] = {
    0.25: (-0.18, 0.0, 0.2, 0.3, 0.3, 0.4, 0.4),
    0.5: (-0.18, -0.18, 0.0, 0.2, 0.2, 0.3, 0.4),
    1.0: (-0.18, -0.18, -0.18, 0.0, 0.2, 0.2, 0.3),
}

# Roof leeward C_p table for wind normal to ridge (theta >= 10 deg)
# ASCE 7-10 Fig. 27.4-1; ASCE 7-16 & ASCE 7-22 Fig. 27.3-1
_ROOF_LEEWARD_THETA: Tuple[float, ...] = (10.0, 15.0, 20.0)
_ROOF_LEEWARD_CP: Dict[float, Tuple[float, ...]] = {
    0.25: (-0.3, -0.5, -0.6),
    0.5: (-0.5, -0.5, -0.6),
    1.0: (-0.7, -0.6, -0.6),
}


def _interp_1d(x: float, xs: Sequence[float], ys: Sequence[float]) -> float:
    """Clamped piecewise-linear interpolation."""
    if x <= xs[0]:
        return float(ys[0])
    if x >= xs[-1]:
        return float(ys[-1])
    for i in range(len(xs) - 1):
        x0, x1 = xs[i], xs[i + 1]
        if x0 <= x <= x1:
            t = (x - x0) / (x1 - x0)
            return float(ys[i] + t * (ys[i + 1] - ys[i]))
    return float(ys[-1])


def _validate_roof_type(roof_type: RoofType | str) -> RoofType:
    if isinstance(roof_type, RoofType):
        return roof_type
    normalized = str(roof_type).strip().lower()
    try:
        return RoofType(normalized)
    except ValueError as exc:
        valid = ", ".join(item.value for item in RoofType)
        raise ValueError(f"Invalid roof_type '{roof_type}'. Expected one of: {valid}.") from exc


def validate_wind_procedure(procedure: WindProcedure | str) -> WindProcedure:
    """
    Validate and normalize an MWFRS wind load procedure identifier.

    Applicable to:
    - ASCE 7-10 Chapters 27 & 28
    - ASCE 7-16 Chapters 27 & 28
    - ASCE 7-22 Chapters 27 & 28

    Args:
        procedure: Wind load procedure ("directional" or "envelope").

    Returns:
        Normalized WindProcedure enum member.
    """
    if isinstance(procedure, WindProcedure):
        return procedure
    normalized = str(procedure).strip().lower().replace("-", "_").replace(" ", "_")
    try:
        return WindProcedure(normalized)
    except ValueError as exc:
        valid = ", ".join(item.value for item in WindProcedure)
        raise ValueError(f"Invalid procedure '{procedure}'. Expected one of: {valid}.") from exc


def calc_mean_roof_height(
    eave_height_ft: float,
    roof_type: RoofType | str = RoofType.FLAT,
    roof_pitch_deg: float = 0.0,
    slope_run_ft: float = 0.0,
) -> Dict[str, Any]:
    """
    Calculate ridge height and mean roof height (h) for a building roof profile.

    Applicable to:
    - ASCE 7-10 Section 26.2 (Mean Roof Height)
    - ASCE 7-16 Section 26.2 (Mean Roof Height)
    - ASCE 7-22 Section 26.2 (Mean Roof Height)

    Args:
        eave_height_ft: Wall height from ground to eave in feet.
        roof_type: Roof shape (flat, gable, hip, or monoslope).
        roof_pitch_deg: Roof slope angle above horizontal in degrees.
        slope_run_ft: Horizontal run from eave to ridge in feet.

    Returns:
        Dictionary with eave_height_ft, ridge_height_ft, roof_rise_ft, and mean_roof_height_ft.
    """
    eave = float(eave_height_ft)
    if eave <= 0:
        raise ValueError(f"eave_height_ft must be positive, got {eave_height_ft}.")

    rt = _validate_roof_type(roof_type)
    pitch = 0.0 if rt == RoofType.FLAT else float(roof_pitch_deg)
    if not (0.0 <= pitch <= 60.0):
        raise ValueError(f"roof_pitch_deg must be between 0 and 60 degrees, got {roof_pitch_deg}.")

    run = max(0.0, float(slope_run_ft))
    rise = 0.0 if rt == RoofType.FLAT or pitch == 0.0 else run * math.tan(math.radians(pitch))
    ridge = eave + rise

    # For roof angles <= 10 degrees, mean roof height equals eave height (ASCE 7 Section 26.2)
    mean_h = eave if pitch <= 10.0 else eave + 0.5 * rise

    return {
        "roof_type": rt.value,
        "roof_pitch_deg": round(pitch, 2),
        "eave_height_ft": round(eave, 4),
        "roof_rise_ft": round(rise, 4),
        "ridge_height_ft": round(ridge, 4),
        "mean_roof_height_ft": round(mean_h, 4),
    }


def calc_kz(
    height_ft: float,
    exposure_category: ExposureCategory | str,
    edition: Optional[AsceEdition | IbcEdition | str] = None,
    procedure: WindProcedure | str = DEFAULT_WIND_PROCEDURE,
) -> Dict[str, Any]:
    """
    Calculate the MWFRS Velocity Pressure Exposure Coefficient (K_z or K_h).

    Applicable to:
    - ASCE 7-10 Table 27.3-1, Table 28.3-1 & Table 26.9-1
    - ASCE 7-16 Table 26.10-1 & Table 26.11-1
    - ASCE 7-22 Table 26.10-1 & Table 26.11-1

    Args:
        height_ft: Height z above ground level in feet.
        exposure_category: Surface roughness exposure category (B, C, or D).
        edition: ASCE 7 edition or IBC alias (defaults to ASCE 7-22).
        procedure: MWFRS wind procedure ("directional" or "envelope"). Under ASCE 7-10 and
            ASCE 7-16, the Envelope Procedure applies Case 1 Exposure B minimum height (30 ft).

    Returns:
        Dictionary with value, height_ft, effective_height_ft, exposure_category, edition, and procedure.
    """
    z = float(height_ft)
    if z < 0:
        raise ValueError(f"height_ft must be non-negative, got {height_ft}.")

    exp = validate_exposure_category(exposure_category)
    ed = resolve_asce_edition(edition)
    proc = validate_wind_procedure(procedure)

    alpha, z_g = KZ_TERRAIN_CONSTANTS[ed][exp]
    factor = KZ_FORMULA_FACTOR[ed]
    # ASCE 7-10 Table 28.3-1 & ASCE 7-16 Table 26.10-1 Case 1 apply z >= 30 ft for Exposure B
    # under the Envelope Procedure; ASCE 7-22 Table 26.10-1 unified all cases to z >= 15 ft.
    if (
        proc == WindProcedure.ENVELOPE
        and exp == ExposureCategory.B
        and ed in (AsceEdition.ASCE_7_10, AsceEdition.ASCE_7_16)
    ):
        min_height_ft = ENVELOPE_KZ_EXPOSURE_B_MIN_HEIGHT_FT
    else:
        min_height_ft = MWFRS_KZ_MIN_HEIGHT_FT

    # Enforce lower bound z >= min_height_ft and upper cap z <= z_g (ASCE 7 Table 26.10-1 Notes)
    z_eff = min(max(z, min_height_ft), z_g)
    k_z = factor * ((z_eff / z_g) ** (2.0 / alpha))

    return {
        "value": round(k_z, 4),
        "height_ft": round(z, 4),
        "effective_height_ft": round(z_eff, 4),
        "exposure_category": exp.value,
        "edition": ed.value,
        "procedure": proc.value,
        "alpha": alpha,
        "z_g_ft": z_g,
        "formula_factor": factor,
    }


def calc_qz(
    basic_wind_speed_mph: float,
    height_ft: float,
    exposure_category: ExposureCategory | str,
    k_d: float = 0.85,
    k_zt: float = 1.0,
    k_e: float = 1.0,
    edition: Optional[AsceEdition | IbcEdition | str] = None,
    procedure: WindProcedure | str = DEFAULT_WIND_PROCEDURE,
) -> Dict[str, Any]:
    """
    Calculate the Velocity Pressure (q_z) at height z in pounds per square foot (psf).

    Applicable to:
    - ASCE 7-10 Section 27.3.2 & Eq. 27.3-1; Section 28.3.2 & Eq. 28.3-1
    - ASCE 7-16 Section 26.10.2 & Eq. 26.10-1
    - ASCE 7-22 Section 26.10.2 & Eq. 26.10-1

    Args:
        basic_wind_speed_mph: Basic wind speed V in mph.
        height_ft: Height z above ground level in feet.
        exposure_category: Surface roughness exposure category (B, C, or D).
        k_d: Wind directionality factor K_d.
        k_zt: Topographic factor K_zt.
        k_e: Ground elevation factor K_e (forced to 1.0 under ASCE 7-10).
        edition: ASCE 7 edition or IBC alias (defaults to ASCE 7-22).
        procedure: MWFRS wind procedure ("directional" or "envelope").

    Returns:
        Dictionary with q_z_psf, k_z, effective k_e, and inputs.
    """
    v = float(basic_wind_speed_mph)
    if v <= 0:
        raise ValueError(f"basic_wind_speed_mph must be positive, got {basic_wind_speed_mph}.")

    ed = resolve_asce_edition(edition)
    proc = validate_wind_procedure(procedure)
    kz_res = calc_kz(height_ft, exposure_category, edition=ed, procedure=proc)
    eff_ke = 1.0 if ed == AsceEdition.ASCE_7_10 else float(k_e)

    # q_z = 0.00256 * K_z * K_zt * K_d * K_e * V^2 (ASCE 7 Eq. 26.10-1)
    q_z = VELOCITY_PRESSURE_CONSTANT_IMPERIAL * kz_res["value"] * float(k_zt) * float(k_d) * eff_ke * (v ** 2)

    return {
        "q_z_psf": round(q_z, 4),
        "k_z": kz_res["value"],
        "k_zt": float(k_zt),
        "k_d": float(k_d),
        "k_e": eff_ke,
        "height_ft": kz_res["height_ft"],
        "edition": ed.value,
        "procedure": proc.value,
    }


def get_wall_cp(
    length_parallel_ft: float,
    width_perpendicular_ft: float,
) -> Dict[str, Any]:
    """
    Calculate MWFRS external wall pressure coefficients (C_p) for windward, leeward, and side walls.

    Applicable to:
    - ASCE 7-10 Figure 27.4-1
    - ASCE 7-16 Figure 27.3-1
    - ASCE 7-22 Figure 27.3-1

    Args:
        length_parallel_ft: Building horizontal dimension L parallel to wind direction in feet.
        width_perpendicular_ft: Building horizontal dimension B perpendicular to wind direction in feet.

    Returns:
        Dictionary with windward, leeward, side C_p values and l_over_b ratio.
    """
    length_l = float(length_parallel_ft)
    width_b = float(width_perpendicular_ft)
    if length_l <= 0 or width_b <= 0:
        raise ValueError("Building plan dimensions must be positive.")

    l_over_b = length_l / width_b
    xs = [pt[0] for pt in WALL_LEEWARD_CP_POINTS]
    ys = [pt[1] for pt in WALL_LEEWARD_CP_POINTS]
    leeward_cp = _interp_1d(l_over_b, xs, ys)

    return {
        "windward": WALL_WINDWARD_CP,
        "leeward": round(leeward_cp, 4),
        "side": WALL_SIDE_CP,
        "l_over_b": round(l_over_b, 4),
    }


def get_roof_cp(
    mean_roof_height_ft: float,
    length_parallel_ft: float,
    roof_pitch_deg: float = 0.0,
    wind_normal_to_ridge: bool = True,
) -> Dict[str, Any]:
    """
    Calculate MWFRS external roof pressure coefficients (C_p) for flat, gable, hip, or monoslope roofs.

    Applicable to:
    - ASCE 7-10 Figure 27.4-1
    - ASCE 7-16 Figure 27.3-1
    - ASCE 7-22 Figure 27.3-1

    Args:
        mean_roof_height_ft: Mean roof height h in feet.
        length_parallel_ft: Horizontal building dimension L parallel to wind direction in feet.
        roof_pitch_deg: Roof slope angle in degrees.
        wind_normal_to_ridge: True when wind blows perpendicular to the roof ridge.

    Returns:
        Dictionary with windward_neg, windward_pos, leeward C_p values and parallel-to-ridge zones.
    """
    h = float(mean_roof_height_ft)
    length_l = float(length_parallel_ft)
    theta = float(roof_pitch_deg)
    if h <= 0 or length_l <= 0:
        raise ValueError("mean_roof_height_ft and length_parallel_ft must be positive.")
    if not (0.0 <= theta <= 60.0):
        raise ValueError(f"roof_pitch_deg must be between 0 and 60 degrees, got {roof_pitch_deg}.")

    h_over_l = h / length_l

    # Flat roofs or wind parallel to ridge (theta < 10 deg or parallel flow)
    if (not wind_normal_to_ridge) or theta < 10.0:
        # Interpolate between h/L <= 0.5 and h/L >= 1.0 zones (ASCE 7 Fig. 27.3-1)
        t_hl = max(0.0, min(1.0, (h_over_l - 0.5) / 0.5))
        z1_neg = -0.9 + t_hl * (-1.3 - (-0.9))
        z2_neg = -0.9 + t_hl * (-0.7 - (-0.9))
        z3_neg = -0.5 + t_hl * (-0.7 - (-0.5))
        z4_neg = -0.3 + t_hl * (-0.7 - (-0.3))

        zones = [
            {"zone": "0_to_h/2", "cp_neg": round(z1_neg, 4), "cp_pos": -0.18},
            {"zone": "h/2_to_h", "cp_neg": round(z2_neg, 4), "cp_pos": -0.18},
            {"zone": "h_to_2h", "cp_neg": round(z3_neg, 4), "cp_pos": -0.18},
            {"zone": "gt_2h", "cp_neg": round(z4_neg, 4), "cp_pos": -0.18},
        ]
        return {
            "mode": "parallel_or_flat",
            "h_over_l": round(h_over_l, 4),
            "roof_pitch_deg": round(theta, 2),
            "windward_neg": round(z1_neg, 4),
            "windward_pos": -0.18,
            "leeward": round(z3_neg, 4),
            "zones": zones,
        }

    # Wind normal to ridge with theta >= 10 degrees: bilinear interpolation in (h/L, theta)
    neg_by_hl: List[float] = []
    pos_by_hl: List[float] = []
    lee_by_hl: List[float] = []

    for hl_key in _ROOF_HL_BREAKPOINTS:
        if theta > 45.0:
            # For theta >= 60 deg, C_p = 0.01 * theta (ASCE 7 Fig. 27.3-1); interpolate 45..60
            t_steep = min(1.0, (theta - 45.0) / 15.0)
            cp_60 = min(0.8, 0.01 * theta)
            neg_val = _ROOF_WINDWARD_CP_NEG[hl_key][-1] * (1.0 - t_steep) + cp_60 * t_steep
            pos_val = _ROOF_WINDWARD_CP_POS[hl_key][-1] * (1.0 - t_steep) + cp_60 * t_steep
        else:
            neg_val = _interp_1d(theta, _ROOF_THETA_BREAKPOINTS, _ROOF_WINDWARD_CP_NEG[hl_key])
            pos_val = _interp_1d(theta, _ROOF_THETA_BREAKPOINTS, _ROOF_WINDWARD_CP_POS[hl_key])

        lee_val = _interp_1d(theta, _ROOF_LEEWARD_THETA, _ROOF_LEEWARD_CP[hl_key])
        neg_by_hl.append(neg_val)
        pos_by_hl.append(pos_val)
        lee_by_hl.append(lee_val)

    windward_neg = _interp_1d(h_over_l, _ROOF_HL_BREAKPOINTS, neg_by_hl)
    windward_pos = _interp_1d(h_over_l, _ROOF_HL_BREAKPOINTS, pos_by_hl)
    leeward = _interp_1d(h_over_l, _ROOF_HL_BREAKPOINTS, lee_by_hl)

    return {
        "mode": "normal_to_ridge",
        "h_over_l": round(h_over_l, 4),
        "roof_pitch_deg": round(theta, 2),
        "windward_neg": round(windward_neg, 4),
        "windward_pos": round(windward_pos, 4),
        "leeward": round(leeward, 4),
        "zones": [],
    }


def calc_parapet_wind_load(
    q_p_psf: float,
    parapet_height_ft: float,
    load_factor: float = 1.0,
) -> Dict[str, float]:
    """
    Calculate combined windward and leeward parapet wind pressures and horizontal line load.

    Applicable to:
    - ASCE 7-10 Section 27.4.5 & Section 28.4.2
    - ASCE 7-16 Section 27.3.4 & Section 28.3.2
    - ASCE 7-22 Section 27.3.4 & Section 28.3.2

    Args:
        q_p_psf: Velocity pressure q_p evaluated at the top of the parapet in psf.
        parapet_height_ft: Parapet height above eave in feet.
        load_factor: Load combination factor applied to wind effects (e.g., 1.0 LRFD or 0.6 ASD).

    Returns:
        Dictionary with windward_psf, leeward_psf, net_lateral_psf, and line_load_plf.
    """
    q_p = float(q_p_psf)
    parapet_h = float(parapet_height_ft)
    factor = float(load_factor)
    if q_p < 0:
        raise ValueError(f"q_p_psf must be non-negative, got {q_p_psf}.")
    if parapet_h < 0:
        raise ValueError(f"parapet_height_ft must be non-negative, got {parapet_height_ft}.")
    if factor <= 0:
        raise ValueError(f"load_factor must be positive, got {load_factor}.")

    if parapet_h == 0.0 or q_p == 0.0:
        return {
            "windward_psf": 0.0,
            "leeward_psf": 0.0,
            "net_lateral_psf": 0.0,
            "line_load_plf": 0.0,
        }

    # Combined parapet pressures: windward GC_pn = +1.5, leeward GC_pn = -1.0 (ASCE 7 Sec. 27.3.4 / 28.3.2)
    windward_psf = q_p * PARAPET_WINDWARD_GCPN * factor
    leeward_psf = q_p * PARAPET_LEEWARD_GCPN * factor
    net_lateral_psf = q_p * (PARAPET_WINDWARD_GCPN + abs(PARAPET_LEEWARD_GCPN)) * factor
    line_load_plf = net_lateral_psf * parapet_h

    return {
        "windward_psf": round(windward_psf, 4),
        "leeward_psf": round(leeward_psf, 4),
        "net_lateral_psf": round(net_lateral_psf, 4),
        "line_load_plf": round(line_load_plf, 4),
    }


def _integrate_windward_wall_pressure_plf(
    z_low: float,
    z_high: float,
    basic_wind_speed_mph: float,
    exposure_category: ExposureCategory,
    k_d: float,
    k_zt: float,
    k_e: float,
    gust_factor: float,
    edition: AsceEdition,
    steps: int = 8,
) -> float:
    """Integrate windward external wall pressure q_z * G * C_p over [z_low, z_high] (returns plf)."""
    if z_high <= z_low:
        return 0.0
    dz = (z_high - z_low) / steps
    total_plf = 0.0
    for i in range(steps):
        z_a = z_low + i * dz
        z_b = z_a + dz
        q_a = calc_qz(basic_wind_speed_mph, z_a, exposure_category, k_d, k_zt, k_e, edition)["q_z_psf"]
        q_b = calc_qz(basic_wind_speed_mph, z_b, exposure_category, k_d, k_zt, k_e, edition)["q_z_psf"]
        p_a = q_a * gust_factor * WALL_WINDWARD_CP
        p_b = q_b * gust_factor * WALL_WINDWARD_CP
        total_plf += 0.5 * (p_a + p_b) * dz
    return total_plf


def calc_wind_level_loads(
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
    gust_factor: float = DEFAULT_GUST_EFFECT_FACTOR,
    edition: Optional[AsceEdition | IbcEdition | str] = None,
    load_factor: float = 1.0,
    wind_normal_to_ridge: bool = True,
    procedure: WindProcedure | str = DEFAULT_WIND_PROCEDURE,
) -> Dict[str, Any]:
    """
    Calculate MWFRS wind pressures, per-level lateral forces, across-width line loads,
    and reconciled Base Shear (V = sum of elevated level lateral forces) using either
    the Directional Procedure or the low-rise Envelope Procedure.

    Applicable to:
    - ASCE 7-10 Chapters 26, 27 & 28 (Directional & Envelope Procedures)
    - ASCE 7-16 Chapters 26, 27 & 28 (Directional & Envelope Procedures)
    - ASCE 7-22 Chapters 26, 27 & 28 (Directional & Envelope Procedures)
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
        gust_factor: Rigid-building gust-effect factor G (Directional Procedure only; defaults to 0.85).
        edition: ASCE 7 edition or IBC alias (defaults to ASCE 7-22).
        load_factor: Load combination factor applied to wind effects (e.g., 1.0 LRFD or 0.6 ASD).
        wind_normal_to_ridge: True when wind blows normal to the roof ridge.
        procedure: MWFRS analytical procedure ("directional" or "envelope"; defaults to "directional").

    Returns:
        Dictionary containing criteria, geometry, surface pressures, vertical profile,
        per-level lateral loads, reconciled base shear, and non-blocking advisories.
    """
    proc = validate_wind_procedure(procedure)
    if proc == WindProcedure.ENVELOPE:
        from .envelope import calc_envelope_wind_loads

        return calc_envelope_wind_loads(
            story_heights_ft=story_heights_ft,
            length_parallel_ft=length_parallel_ft,
            width_perpendicular_ft=width_perpendicular_ft,
            basic_wind_speed_mph=basic_wind_speed_mph,
            exposure_category=exposure_category,
            risk_category=risk_category,
            enclosure_classification=enclosure_classification,
            roof_type=roof_type,
            roof_pitch_deg=roof_pitch_deg,
            parapet_height_ft=parapet_height_ft,
            elevation_ft=elevation_ft,
            conservative_ke=conservative_ke,
            k_zt=k_zt,
            edition=edition,
            load_factor=load_factor,
            wind_normal_to_ridge=wind_normal_to_ridge,
        )
    heights = [float(h) for h in story_heights_ft]
    if not heights or any(h <= 0 for h in heights):
        raise ValueError("story_heights_ft must contain at least one positive story height.")

    length_l = float(length_parallel_ft)
    width_b = float(width_perpendicular_ft)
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

    # Validate base site criteria via existing aeclib criteria builder
    ke_res = calc_ke(elevation_ft, conservative=conservative_ke, edition=ed)
    criteria = build_wind_criteria(
        basic_wind_speed_mph=basic_wind_speed_mph,
        exposure_category=exp,
        risk_category=DEFAULT_RISK_CATEGORY if risk_category is None else risk_category,  # type: ignore[arg-type]
        enclosure_classification=(
            DEFAULT_ENCLOSURE_CLASSIFICATION if enclosure_classification is None else enclosure_classification  # type: ignore[arg-type]
        ),
        elevation_ft=elevation_ft,
        conservative_ke=True if ed == AsceEdition.ASCE_7_10 else conservative_ke,
        k_zt=DEFAULT_K_ZT if k_zt is None else k_zt,
        structure_type=DEFAULT_STRUCTURE_TYPE,
    )
    criteria["k_e"] = ke_res["value"]

    eave_h = sum(heights)
    # Horizontal slope run depends on roof shape and wind orientation
    if rt == RoofType.FLAT:
        slope_run = 0.0
    elif rt == RoofType.MONOSLOPE:
        slope_run = length_l if wind_normal_to_ridge else width_b
    else:
        # Gable and hip roofs rise over half the spanned dimension
        slope_run = 0.5 * (length_l if wind_normal_to_ridge else width_b)

    roof_geom = calc_mean_roof_height(eave_h, rt, roof_pitch_deg, slope_run)
    mean_h = roof_geom["mean_roof_height_ft"]
    roof_rise = roof_geom["roof_rise_ft"]

    v = criteria["basic_wind_speed_mph"]
    k_d = criteria["k_d"]
    k_e = criteria["k_e"]
    k_zt_val = criteria["k_zt"]
    g = float(gust_factor)

    qh_res = calc_qz(v, mean_h, exp, k_d=k_d, k_zt=k_zt_val, k_e=k_e, edition=ed)
    q_h = qh_res["q_z_psf"]

    wall_cp = get_wall_cp(length_l, width_b)
    roof_cp = get_roof_cp(mean_h, length_l, roof_geom["roof_pitch_deg"], wind_normal_to_ridge=wind_normal_to_ridge)

    # Constant external leeward wall suction and side wall suction (evaluated at q_h)
    leeward_ext_psf = q_h * g * wall_cp["leeward"]  # negative (suction pulling leeward wall downwind)
    side_ext_psf = q_h * g * wall_cp["side"]

    # Net lateral pressure from leeward suction adds positively in the wind direction
    leeward_lateral_psf = abs(leeward_ext_psf)

    # Parapet horizontal thrust (evaluated at top of parapet q_p)
    parapet_net_psf = 0.0
    parapet_force_plf = 0.0
    if parapet_h > 0:
        qp_res = calc_qz(v, eave_h + parapet_h, exp, k_d=k_d, k_zt=k_zt_val, k_e=k_e, edition=ed)
        parapet_res = calc_parapet_wind_load(qp_res["q_z_psf"], parapet_h)
        parapet_net_psf = parapet_res["net_lateral_psf"]
        parapet_force_plf = parapet_res["line_load_plf"]

    # Projected horizontal roof thrust on sloped roofs (wind normal to ridge, theta >= 10 deg)
    # Uses governing positive-drag combination of windward & leeward slopes projected onto vertical rise.
    roof_horiz_plf = 0.0
    if roof_rise > 0 and roof_cp["mode"] == "normal_to_ridge":
        # Net horizontal pressure across windward + leeward projected vertical area:
        # Case A (windward_pos) vs Case B (windward_neg); take governing maximum downwind lateral thrust
        case_pos_psf = q_h * g * (roof_cp["windward_pos"] - roof_cp["leeward"])
        case_neg_psf = q_h * g * (roof_cp["windward_neg"] - roof_cp["leeward"])
        governing_roof_lateral_psf = max(0.0, case_pos_psf, case_neg_psf)
        if rt == RoofType.HIP:
            # Hip roof projected vertical trapezoid area is reduced relative to full rectangular gable projection
            hip_projection_ratio = max(0.5, 1.0 - (0.5 * slope_run / max(width_b, 1.0)))
            roof_horiz_plf = governing_roof_lateral_psf * roof_rise * hip_projection_ratio
        else:
            roof_horiz_plf = governing_roof_lateral_psf * roof_rise

    # Cumulative level elevations
    elevations: List[float] = []
    running_z = 0.0
    for sh in heights:
        running_z += sh
        elevations.append(running_z)

    # Ground-tributary half-story band [0, h_1 / 2] transfers directly to grade
    z_grade_top = 0.5 * heights[0]
    grade_ww_plf = _integrate_windward_wall_pressure_plf(0.0, z_grade_top, v, exp, k_d, k_zt_val, k_e, g, ed)
    grade_lw_plf = leeward_lateral_psf * z_grade_top
    grade_total_plf = (grade_ww_plf + grade_lw_plf) * factor
    grade_force_kips = (grade_total_plf * width_b) / 1000.0

    # Per-level lateral loads for elevated levels 1..N (roof is level N)
    levels: List[Dict[str, Any]] = []
    n_stories = len(heights)
    for idx in range(n_stories):
        lvl_num = idx + 1
        z_lvl = elevations[idx]
        z_bot = z_lvl - 0.5 * heights[idx]
        z_top = eave_h if idx == n_stories - 1 else z_lvl + 0.5 * heights[idx + 1]

        ww_plf = _integrate_windward_wall_pressure_plf(z_bot, z_top, v, exp, k_d, k_zt_val, k_e, g, ed)
        lw_plf = leeward_lateral_psf * (z_top - z_bot)
        extra_plf = (roof_horiz_plf + parapet_force_plf) if idx == n_stories - 1 else 0.0

        unfactored_plf = ww_plf + lw_plf + extra_plf
        factored_plf = unfactored_plf * factor
        force_kips = (factored_plf * width_b) / 1000.0

        qz_lvl = calc_qz(v, z_lvl, exp, k_d=k_d, k_zt=k_zt_val, k_e=k_e, edition=ed)
        ww_psf_at_lvl = qz_lvl["q_z_psf"] * g * WALL_WINDWARD_CP * factor

        levels.append(
            {
                "level": lvl_num,
                "label": "Roof" if idx == n_stories - 1 else f"Level {lvl_num}",
                "elevation_ft": round(z_lvl, 4),
                "tributary_bottom_ft": round(z_bot, 4),
                "tributary_top_ft": round(z_top, 4),
                "k_z": qz_lvl["k_z"],
                "q_z_psf": round(qz_lvl["q_z_psf"], 4),
                "windward_psf": round(ww_psf_at_lvl, 4),
                "leeward_psf": round(leeward_ext_psf * factor, 4),
                "line_load_plf": round(factored_plf, 2),
                "force_kips": round(force_kips, 4),
            }
        )

    # Exact reconciliation: base_shear_kips is strictly the sum of elevated level lateral forces
    base_shear_kips = round(sum(item["force_kips"] for item in levels), 4)
    base_shear_plf = round((base_shear_kips * 1000.0) / width_b, 2)

    # Vertical pressure profile samples for Elevation SVG plotting
    sample_zs = sorted({0.0, min(15.0, eave_h), *elevations})
    pressure_profile: List[Dict[str, Any]] = []
    for z_sample in sample_zs:
        qz_s = calc_qz(v, z_sample, exp, k_d=k_d, k_zt=k_zt_val, k_e=k_e, edition=ed)
        ww_psf = qz_s["q_z_psf"] * g * WALL_WINDWARD_CP * factor
        lw_psf = leeward_ext_psf * factor
        pressure_profile.append(
            {
                "z_ft": round(z_sample, 4),
                "k_z": qz_s["k_z"],
                "q_z_psf": round(qz_s["q_z_psf"], 4),
                "windward_psf": round(ww_psf, 2),
                "leeward_psf": round(lw_psf, 2),
                "net_lateral_psf": round(ww_psf + abs(lw_psf), 2),
            }
        )

    # Internal pressure contributions (evaluated at q_h)
    gc_pi_pos_psf = q_h * criteria["gc_pi_pos"] * factor
    gc_pi_neg_psf = q_h * criteria["gc_pi_neg"] * factor

    surface_pressures = {
        "windward_at_eave_psf": round(pressure_profile[-1]["windward_psf"], 2),
        "leeward_psf": round(leeward_ext_psf * factor, 2),
        "side_psf": round(side_ext_psf * factor, 2),
        "roof_windward_neg_psf": round(q_h * g * roof_cp["windward_neg"] * factor, 2),
        "roof_windward_pos_psf": round(q_h * g * roof_cp["windward_pos"] * factor, 2),
        "roof_leeward_psf": round(q_h * g * roof_cp["leeward"] * factor, 2),
        "parapet_net_psf": round(parapet_net_psf * factor, 2),
        "internal_pos_psf": round(gc_pi_pos_psf, 2),
        "internal_neg_psf": round(gc_pi_neg_psf, 2),
    }

    # Non-blocking engineering advisories (no code section numbers in runtime strings)
    advisories: List[Dict[str, str]] = []
    if mean_h > 100.0:
        advisories.append(
            {
                "code": "height_over_100ft",
                "severity": "warning",
                "message": "Mean roof height exceeds the 100 ft low/mid-rise visualization scope.",
            }
        )
    elif mean_h > 60.0:
        advisories.append(
            {
                "code": "height_over_60ft",
                "severity": "info",
                "message": (
                    "Mean roof height exceeds the 60 ft low-rise threshold; all-heights directional procedure applies."
                ),
            }
        )
    if mean_h / min(length_l, width_b) > 4.0:
        advisories.append(
            {
                "code": "slender_aspect_ratio",
                "severity": "warning",
                "message": (
                    "Building aspect ratio exceeds 4:1; verify rigid-building fundamental frequency "
                    "before using default gust factor."
                ),
            }
        )
    if ed == AsceEdition.ASCE_7_22 and criteria["risk_category"] in ("III", "IV"):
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

    return {
        "procedure": WindProcedure.DIRECTIONAL.value,
        "edition": ed.value,
        "load_factor": factor,
        "criteria": criteria,
        "geometry": {
            **roof_geom,
            "length_parallel_ft": round(length_l, 4),
            "width_perpendicular_ft": round(width_b, 4),
            "parapet_height_ft": round(parapet_h, 4),
            "story_count": n_stories,
        },
        "k_h": qh_res["k_z"],
        "q_h_psf": round(q_h, 4),
        "gust_factor": g,
        "wall_cp": wall_cp,
        "roof_cp": roof_cp,
        "surface_pressures": surface_pressures,
        "pressure_profile": pressure_profile,
        "ground_tributary": {
            "z_top_ft": round(z_grade_top, 4),
            "line_load_plf": round(grade_total_plf, 2),
            "force_kips": round(grade_force_kips, 4),
        },
        "levels": levels,
        "base_shear_kips": base_shear_kips,
        "base_shear_plf": base_shear_plf,
        "advisories": advisories,
    }
