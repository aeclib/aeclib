from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Tuple

from aeclib.us.common.constants import (
    DEFAULT_RISK_CATEGORY,
    IbcEdition,
    RiskCategory,
    validate_risk_category,
)
from aeclib.us.structural.constants import AsceEdition, resolve_asce_edition

from .constants import (
    DEFAULT_SITE_CLASS,
    FA_BREAKPOINTS_7_10,
    FA_BREAKPOINTS_7_16,
    FA_TABLE_7_10,
    FA_TABLE_7_16,
    FV_BREAKPOINTS_7_10,
    FV_BREAKPOINTS_7_16,
    FV_TABLE_7_10,
    FV_TABLE_7_16,
    LEGACY_SITE_CLASS_FALLBACK,
    SEISMIC_IMPORTANCE_FACTORS,
    SeismicSiteClass,
)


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


def validate_site_class(
    site_class: Optional[SeismicSiteClass | str],
    edition: Optional[AsceEdition | IbcEdition | str] = None,
) -> Tuple[SeismicSiteClass, SeismicSiteClass, bool]:
    """
    Validate a seismic Site Class and map intermediate classes when evaluating legacy editions.

    Applicable to:
    - ASCE 7-10 Chapter 20
    - ASCE 7-16 Chapter 20
    - ASCE 7-22 Chapter 20 (9-class shear-wave velocity site classification)

    Args:
        site_class: Requested soil site class (defaults to D).
        edition: Standard edition.

    Returns:
        Tuple of (requested_site_class, effective_site_class, was_mapped).
    """
    ed = resolve_asce_edition(edition)
    if site_class is None:
        req = DEFAULT_SITE_CLASS
    elif isinstance(site_class, SeismicSiteClass):
        req = site_class
    else:
        normalized = str(site_class).strip().upper()
        try:
            req = SeismicSiteClass(normalized)
        except ValueError as exc:
            valid = ", ".join(item.value for item in SeismicSiteClass)
            raise ValueError(f"Invalid site_class '{site_class}'. Expected one of: {valid}.") from exc

    if ed in (AsceEdition.ASCE_7_10, AsceEdition.ASCE_7_16) and req in LEGACY_SITE_CLASS_FALLBACK:
        return req, LEGACY_SITE_CLASS_FALLBACK[req], True

    return req, req, False


def get_seismic_importance_factor(risk_category: Optional[RiskCategory | str] = None) -> Dict[str, Any]:
    """
    Retrieve the Seismic Importance Factor (I_e) for a building Risk Category.

    Applicable to:
    - ASCE 7-10 Table 1.5-2
    - ASCE 7-16 Table 1.5-2
    - ASCE 7-22 Table 1.5-2

    Args:
        risk_category: Building risk category (I, II, III, or IV; defaults to II).

    Returns:
        Dictionary with value and risk_category.
    """
    rc = validate_risk_category(DEFAULT_RISK_CATEGORY if risk_category is None else risk_category)  # type: ignore[arg-type]
    return {
        "value": SEISMIC_IMPORTANCE_FACTORS[rc.value],
        "risk_category": rc.value,
    }


def _lookup_site_coeff(
    accel: float,
    site_class: SeismicSiteClass,
    breakpoints: Sequence[float],
    table: Dict[SeismicSiteClass, Tuple[float, ...]],
) -> float:
    """Lookup F_a or F_v supporting intermediate ASCE 7-22 classes via midpoint interpolation."""
    if site_class == SeismicSiteClass.F:
        raise ValueError("Site Class F requires a site-specific geotechnical ground motion hazard analysis.")

    if site_class in table:
        return _interp_1d(accel, breakpoints, table[site_class])

    # Intermediate classes (BC, CD, DE) for two-period preliminary estimates under ASCE 7-22
    neighbor_pairs: Dict[SeismicSiteClass, Tuple[SeismicSiteClass, SeismicSiteClass]] = {
        SeismicSiteClass.BC: (SeismicSiteClass.B, SeismicSiteClass.C),
        SeismicSiteClass.CD: (SeismicSiteClass.C, SeismicSiteClass.D),
        SeismicSiteClass.DE: (SeismicSiteClass.D, SeismicSiteClass.E),
    }
    lo, hi = neighbor_pairs[site_class]
    v_lo = _interp_1d(accel, breakpoints, table[lo])
    v_hi = _interp_1d(accel, breakpoints, table[hi])
    return 0.5 * (v_lo + v_hi)


def get_fa(
    s_s: float,
    site_class: SeismicSiteClass | str = DEFAULT_SITE_CLASS,
    edition: Optional[AsceEdition | IbcEdition | str] = None,
) -> Dict[str, Any]:
    """
    Calculate the short-period seismic site coefficient (F_a).

    Applicable to:
    - ASCE 7-10 Table 11.4-1
    - ASCE 7-16 Table 11.4-1
    - ASCE 7-22 Section 11.4 (two-period preliminary approximation when multi-period spectra are not provided)

    Args:
        s_s: Mapped short-period spectral response acceleration S_S (in g).
        site_class: Soil site class.
        edition: ASCE 7 edition or IBC alias.

    Returns:
        Dictionary with value, site_class, effective_site_class, and edition.
    """
    ss_val = float(s_s)
    if ss_val < 0:
        raise ValueError(f"s_s must be non-negative, got {s_s}.")

    ed = resolve_asce_edition(edition)
    req, eff, mapped = validate_site_class(site_class, edition=ed)

    if ed == AsceEdition.ASCE_7_10:
        val = _lookup_site_coeff(ss_val, eff, FA_BREAKPOINTS_7_10, FA_TABLE_7_10)
    else:
        val = _lookup_site_coeff(ss_val, eff, FA_BREAKPOINTS_7_16, FA_TABLE_7_16)

    return {
        "value": round(val, 4),
        "s_s": ss_val,
        "site_class": req.value,
        "effective_site_class": eff.value,
        "site_class_mapped": mapped,
        "edition": ed.value,
    }


def get_fv(
    s_1: float,
    site_class: SeismicSiteClass | str = DEFAULT_SITE_CLASS,
    edition: Optional[AsceEdition | IbcEdition | str] = None,
) -> Dict[str, Any]:
    """
    Calculate the 1-second period seismic site coefficient (F_v).

    Applicable to:
    - ASCE 7-10 Table 11.4-2
    - ASCE 7-16 Supplement 1 Table 11.4-2
    - ASCE 7-22 Section 11.4 (two-period preliminary approximation when multi-period spectra are not provided)

    Args:
        s_1: Mapped 1-second spectral response acceleration S_1 (in g).
        site_class: Soil site class.
        edition: ASCE 7 edition or IBC alias.

    Returns:
        Dictionary with value, site_class, effective_site_class, and edition.
    """
    s1_val = float(s_1)
    if s1_val < 0:
        raise ValueError(f"s_1 must be non-negative, got {s_1}.")

    ed = resolve_asce_edition(edition)
    req, eff, mapped = validate_site_class(site_class, edition=ed)

    if ed == AsceEdition.ASCE_7_10:
        val = _lookup_site_coeff(s1_val, eff, FV_BREAKPOINTS_7_10, FV_TABLE_7_10)
    else:
        val = _lookup_site_coeff(s1_val, eff, FV_BREAKPOINTS_7_16, FV_TABLE_7_16)

    return {
        "value": round(val, 4),
        "s_1": s1_val,
        "site_class": req.value,
        "effective_site_class": eff.value,
        "site_class_mapped": mapped,
        "edition": ed.value,
    }


def calc_design_spectrum(
    s_s: Optional[float] = None,
    s_1: Optional[float] = None,
    site_class: SeismicSiteClass | str = DEFAULT_SITE_CLASS,
    edition: Optional[AsceEdition | IbcEdition | str] = None,
    s_ds_override: Optional[float] = None,
    s_d1_override: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Calculate design spectral response acceleration parameters S_DS and S_D1.

    Applicable to:
    - ASCE 7-10 Section 11.4.3 & Section 11.4.4
    - ASCE 7-16 Section 11.4.4 & Section 11.4.5
    - ASCE 7-22 Section 11.4.5 (direct multi-period S_DS / S_D1 or two-period estimate)

    Args:
        s_s: Mapped short-period acceleration S_S (in g), required if s_ds_override is omitted.
        s_1: Mapped 1-second acceleration S_1 (in g), required if s_d1_override is omitted.
        site_class: Soil site class.
        edition: ASCE 7 edition or IBC alias.
        s_ds_override: Direct design short-period acceleration S_DS (in g).
        s_d1_override: Direct design 1-second acceleration S_D1 (in g).

    Returns:
        Dictionary containing s_ms, s_m1, s_ds, s_d1, f_a, f_v, site_class metadata, and advisories.
    """
    ed = resolve_asce_edition(edition)
    req, eff, mapped = validate_site_class(site_class, edition=ed)
    advisories: List[Dict[str, str]] = []

    direct_mode = s_ds_override is not None and s_d1_override is not None
    if direct_mode:
        s_ds = float(s_ds_override)  # type: ignore[arg-type]
        s_d1 = float(s_d1_override)  # type: ignore[arg-type]
        if s_ds < 0 or s_d1 < 0:
            raise ValueError("Direct design spectral accelerations must be non-negative.")
        s_ms = 1.5 * s_ds
        s_m1 = 1.5 * s_d1
        f_a = None
        f_v = None
    else:
        if s_s is None or s_1 is None:
            raise ValueError(
                "Both s_s and s_1 are required when direct s_ds_override / s_d1_override are not provided."
            )
        fa_res = get_fa(s_s, site_class=req, edition=ed)
        fv_res = get_fv(s_1, site_class=req, edition=ed)
        f_a = fa_res["value"]
        f_v = fv_res["value"]
        s_ms = f_a * float(s_s)
        s_m1 = f_v * float(s_1)
        # Design spectral acceleration equals 2/3 of MCE_R spectral acceleration
        s_ds = (2.0 / 3.0) * s_ms
        s_d1 = (2.0 / 3.0) * s_m1

        if mapped:
            advisories.append(
                {
                    "code": "site_class_legacy_mapping",
                    "severity": "info",
                    "message": (
                        f"Intermediate site class {req.value} is conservatively mapped to site class {eff.value} "
                        "for this earlier code edition."
                    ),
                }
            )
        if ed == AsceEdition.ASCE_7_16 and eff in (SeismicSiteClass.D, SeismicSiteClass.E) and float(s_1) >= 0.2:
            advisories.append(
                {
                    "code": "site_specific_ground_motion",
                    "severity": "warning",
                    "message": (
                        "Site Class D or E with elevated 1-second spectral acceleration may require a "
                        "site-specific ground motion hazard analysis or amplified seismic coefficient."
                    ),
                }
            )
        if ed == AsceEdition.ASCE_7_22:
            advisories.append(
                {
                    "code": "multi_period_spectrum_note",
                    "severity": "info",
                    "message": (
                        "Using two-period site factor estimate; enter direct design spectral accelerations from "
                        "USGS multi-period geodata for final design."
                    ),
                }
            )

    return {
        "edition": ed.value,
        "input_mode": "direct" if direct_mode else "mapped",
        "site_class": req.value,
        "effective_site_class": eff.value,
        "site_class_mapped": mapped,
        "f_a": f_a,
        "f_v": f_v,
        "s_ms": round(s_ms, 4),
        "s_m1": round(s_m1, 4),
        "s_ds": round(s_ds, 4),
        "s_d1": round(s_d1, 4),
        "advisories": advisories,
    }


def get_seismic_design_category(
    s_ds: float,
    s_d1: float,
    risk_category: Optional[RiskCategory | str] = None,
    s_1: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Determine the Seismic Design Category (SDC A through F).

    Applicable to:
    - ASCE 7-10 Section 11.6, Table 11.6-1 & Table 11.6-2
    - ASCE 7-16 Section 11.6, Table 11.6-1 & Table 11.6-2
    - ASCE 7-22 Section 11.6, Table 11.6-1 & Table 11.6-2

    Args:
        s_ds: Design short-period spectral acceleration S_DS (in g).
        s_d1: Design 1-second spectral acceleration S_D1 (in g).
        risk_category: Building risk category (I, II, III, or IV).
        s_1: Mapped 1-second acceleration S_1 (in g) used to check SDC E/F trigger.

    Returns:
        Dictionary with sdc, sdc_from_sds, sdc_from_sd1, and risk_category.
    """
    rc = validate_risk_category(DEFAULT_RISK_CATEGORY if risk_category is None else risk_category)  # type: ignore[arg-type]
    is_rc4 = rc == RiskCategory.IV

    # High-seismic S_1 >= 0.75 override (ASCE 7 Section 11.6)
    if s_1 is not None and float(s_1) >= 0.75:
        sdc = "F" if is_rc4 else "E"
        return {
            "sdc": sdc,
            "sdc_from_sds": sdc,
            "sdc_from_sd1": sdc,
            "risk_category": rc.value,
        }

    # Short-period SDC (Table 11.6-1)
    if s_ds < 0.167:
        sdc_s = "A"
    elif s_ds < 0.33:
        sdc_s = "C" if is_rc4 else "B"
    elif s_ds < 0.50:
        sdc_s = "D" if is_rc4 else "C"
    else:
        sdc_s = "D"

    # 1-second period SDC (Table 11.6-2)
    if s_d1 < 0.067:
        sdc_1 = "A"
    elif s_d1 < 0.133:
        sdc_1 = "C" if is_rc4 else "B"
    elif s_d1 < 0.20:
        sdc_1 = "D" if is_rc4 else "C"
    else:
        sdc_1 = "D"

    order = {"A": 0, "B": 1, "C": 2, "D": 3, "E": 4, "F": 5}
    sdc = sdc_s if order[sdc_s] >= order[sdc_1] else sdc_1

    return {
        "sdc": sdc,
        "sdc_from_sds": sdc_s,
        "sdc_from_sd1": sdc_1,
        "risk_category": rc.value,
    }
