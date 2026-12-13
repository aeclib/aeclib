from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from aeclib.us.common.constants import (
    DEFAULT_RISK_CATEGORY,
    IbcEdition,
    RiskCategory,
    validate_risk_category,
)
from aeclib.us.structural.constants import AsceEdition, resolve_asce_edition
from aeclib.utils.raster import (
    parse_utm_epsg,
    sample_categorical_grid,
    sample_continuous_grid,
    wgs84_to_utm,
)

from .constants import (
    DEFAULT_CONSERVATIVE_KE,
    DEFAULT_ENCLOSURE_CLASSIFICATION,
    DEFAULT_K_ZT,
    DEFAULT_STRUCTURE_TYPE,
    GCPI_VALUES,
    KD_VALUES,
    KE_ELEVATION_COEFFICIENT_FT,
    MIN_SHELTERED_K_ZT,
    EnclosureClassification,
    ExposureCategory,
    WindStructureType,
)

_WIND_DATA_DIR = Path(__file__).parent / "data"


@lru_cache(maxsize=1)
def _load_grid_datasets() -> Tuple[Tuple[Path, Dict[str, Any]], ...]:
    """Load all registered spatial wind grid metadata files under wind/data/."""
    if not _WIND_DATA_DIR.exists():
        return ()
    datasets: List[Tuple[Path, Dict[str, Any]]] = []
    for meta_path in sorted(_WIND_DATA_DIR.rglob("metadata.json")):
        with meta_path.open("r", encoding="utf-8") as handle:
            datasets.append((meta_path.parent, json.load(handle)))
    return tuple(datasets)


def _find_matching_dataset(lat: float, lon: float) -> Optional[Tuple[Path, Dict[str, Any], float, float]]:
    """Find the first registered grid dataset covering (lat, lon) and return projected (E, N)."""
    for data_dir, meta in _load_grid_datasets():
        min_lon, min_lat, max_lon, max_lat = meta["bbox_wgs84"]
        if not (min_lon <= lon <= max_lon and min_lat <= lat <= max_lat):
            continue
        zone, northern = parse_utm_epsg(meta["crs"])
        easting, northing = wgs84_to_utm(lon, lat, zone, northern)
        return data_dir, meta, easting, northing
    return None


def validate_exposure_category(exposure_category: ExposureCategory) -> ExposureCategory:
    """
    Validate and normalize a surface roughness Exposure Category.

    Applicable to:
    - ASCE 7-22 Section 26.7.3

    Args:
        exposure_category: Surface roughness exposure category (B, C, or D).

    Returns:
        Normalized ExposureCategory enum member.
    """
    if isinstance(exposure_category, ExposureCategory):
        return exposure_category
    normalized = str(exposure_category).strip().upper()
    try:
        return ExposureCategory(normalized)
    except ValueError as exc:
        valid = ", ".join(item.value for item in ExposureCategory)
        raise ValueError(f"Invalid exposure_category '{exposure_category}'. Expected one of: {valid}.") from exc


def validate_enclosure_classification(
    enclosure_classification: EnclosureClassification,
) -> EnclosureClassification:
    """
    Validate and normalize a building Enclosure Classification.

    Applicable to:
    - ASCE 7-22 Section 26.2

    Args:
        enclosure_classification: Building enclosure classification.

    Returns:
        Normalized EnclosureClassification enum member.
    """
    if isinstance(enclosure_classification, EnclosureClassification):
        return enclosure_classification
    normalized = str(enclosure_classification).strip().lower().replace(" ", "_").replace("-", "_")
    try:
        return EnclosureClassification(normalized)
    except ValueError as exc:
        valid = ", ".join(item.value for item in EnclosureClassification)
        raise ValueError(
            f"Invalid enclosure_classification '{enclosure_classification}'. Expected one of: {valid}."
        ) from exc


def get_kd(structure_type: WindStructureType = WindStructureType.BUILDINGS) -> Dict[str, Any]:
    """
    Retrieve the Wind Directionality Factor (K_d) for a given structure type.

    Applicable to:
    - ASCE 7-22 Table 26.6-1

    Args:
        structure_type: Structure classification.

    Returns:
        Dictionary with "value" and "structure_type" keys.
    """
    if isinstance(structure_type, WindStructureType):
        st = structure_type
    else:
        normalized = str(structure_type).strip().lower().replace(" ", "_").replace("-", "_")
        try:
            st = WindStructureType(normalized)
        except ValueError as exc:
            valid = ", ".join(item.value for item in WindStructureType)
            raise ValueError(f"Invalid structure_type '{structure_type}'. Expected one of: {valid}.") from exc

    return {
        "value": KD_VALUES[st],
        "structure_type": st.value,
    }


def calc_ke(
    elevation_ft: Optional[float] = None,
    conservative: bool = False,
    edition: Optional[AsceEdition | IbcEdition | str] = None,
) -> Dict[str, Any]:
    """
    Calculate the Ground Elevation Factor (K_e) from ground elevation above sea level.

    Applicable to:
    - ASCE 7-10 Section 26.9 (no elevation reduction factor; K_e = 1.0)
    - ASCE 7-16 Section 26.9 & Table 26.9-1
    - ASCE 7-22 Section 26.9 & Table 26.9-1

    Args:
        elevation_ft: Ground elevation above sea level in feet (z_e). Optional when conservative is True.
        conservative: If True, return the permitted conservative factor of 1.00.
        edition: Standard edition (ASCE 7-10 fixes K_e = 1.0 regardless of elevation).

    Returns:
        Dictionary with "value", "elevation_ft", and "conservative" keys.
    """
    resolved_edition = resolve_asce_edition(edition)
    if resolved_edition == AsceEdition.ASCE_7_10:
        # Ground elevation factor K_e was introduced in ASCE 7-16; ASCE 7-10 uses 1.0.
        return {
            "value": 1.0,
            "elevation_ft": float(elevation_ft) if elevation_ft is not None else None,
            "conservative": True,
        }

    if conservative:
        # Conservative factor K_e = 1.00 permitted for all elevations (ASCE 7-22 Table 26.9-1 Note 2)
        return {
            "value": 1.0,
            "elevation_ft": float(elevation_ft) if elevation_ft is not None else None,
            "conservative": True,
        }

    if elevation_ft is None:
        raise ValueError("elevation_ft is required when conservative is False.")

    z_e = float(elevation_ft)
    # K_e = exp(-0.0000362 * z_e) for z_e in feet (ASCE 7-16/22 Table 26.9-1 Note 1)
    value = round(math.exp(-KE_ELEVATION_COEFFICIENT_FT * z_e), 4)
    return {
        "value": value,
        "elevation_ft": z_e,
        "conservative": False,
    }


def get_gcpi(enclosure_classification: EnclosureClassification) -> Dict[str, Any]:
    """
    Retrieve the Internal Pressure Coefficient (GC_pi) for a building enclosure classification.

    Applicable to:
    - ASCE 7-22 Table 26.13-1

    Args:
        enclosure_classification: Building enclosure classification.

    Returns:
        Dictionary with "positive", "negative", and "enclosure_classification" keys.
    """
    enc = validate_enclosure_classification(enclosure_classification)
    pos, neg = GCPI_VALUES[enc]
    return {
        "positive": pos,
        "negative": neg,
        "enclosure_classification": enc.value,
    }


def get_kzt(lat: float, lon: float, round_up: bool = False) -> Optional[float]:
    """
    Retrieve the Wind Topographic Factor (K_zt) for a geographic coordinate when covered
    by an embedded regional lookup grid.

    Applicable to:
    - ASCE 7-22 Section 26.8
    - Revised Ordinances of Honolulu Chapter 16 Section 1609.3.3

    Args:
        lat: WGS84 latitude in decimal degrees.
        lon: WGS84 longitude in decimal degrees.
        round_up: If True, round up to the next contour interval instead of returning the
            interpolated value.

    Returns:
        Topographic factor K_zt as a float, or None if coordinates fall outside supported
        lookup boundaries.
    """
    match = _find_matching_dataset(float(lat), float(lon))
    if match is None:
        return None
    data_dir, meta, easting, northing = match
    grid_spec = meta.get("kzt")
    if not grid_spec:
        return None

    value = sample_continuous_grid(
        png_path=data_dir / grid_spec["file"],
        bounds_projected=grid_spec["bounds_projected"],
        easting=easting,
        northing=northing,
        scale=float(grid_spec.get("scale", 0.01)),
        nodata=int(grid_spec.get("nodata", 0)),
    )
    if value is None:
        return None

    if round_up:
        step = float(grid_spec.get("contour_step", 0.1))
        max_v = float(grid_spec.get("max_value", value))
        rounded = math.ceil((value - 1e-9) / step) * step
        return round(min(max_v, rounded), 2)

    return value


def get_exposure_category(lat: float, lon: float) -> Optional[ExposureCategory]:
    """
    Retrieve the surface roughness Exposure Category for a geographic coordinate when
    covered by an embedded regional lookup grid.

    Applicable to:
    - ASCE 7-22 Section 26.7.3
    - Revised Ordinances of Honolulu Chapter 16 Section 1609

    Args:
        lat: WGS84 latitude in decimal degrees.
        lon: WGS84 longitude in decimal degrees.

    Returns:
        ExposureCategory enum member, or None if coordinates fall outside supported
        lookup boundaries.
    """
    match = _find_matching_dataset(float(lat), float(lon))
    if match is None:
        return None
    data_dir, meta, easting, northing = match
    grid_spec = meta.get("exposure")
    if not grid_spec:
        return None

    code = sample_categorical_grid(
        png_path=data_dir / grid_spec["file"],
        bounds_projected=grid_spec["bounds_projected"],
        easting=easting,
        northing=northing,
        nodata=int(grid_spec.get("nodata", 0)),
    )
    if code is None:
        return None

    label = grid_spec.get("classes", {}).get(str(code))
    if label is None:
        return None
    return validate_exposure_category(label)


def get_basic_wind_speed(
    lat: float,
    lon: float,
    risk_category: RiskCategory | str = DEFAULT_RISK_CATEGORY,
    round_up: bool = False,
) -> Optional[float]:
    """
    Retrieve the Basic Wind Speed V (mph, 3-second gust) for a geographic coordinate when
    covered by an embedded regional lookup grid.

    Currently embedded regional wind-speed grids support Risk Category II only.

    Applicable to:
    - ASCE 7-16 / 7-22 Section 26.5
    - Revised Ordinances of Honolulu Chapter 16 (Risk Category II Ultimate Wind Speed Map)

    Args:
        lat: WGS84 latitude in decimal degrees.
        lon: WGS84 longitude in decimal degrees.
        risk_category: Building Risk Category; must be Risk Category II ('II').
        round_up: If True, round up to the next published contour level instead of returning
            the bilinearly interpolated value.

    Returns:
        Basic wind speed V in mph as a float, or None if coordinates fall outside supported
        lookup boundaries.

    Raises:
        ValueError: If risk_category is invalid or not Risk Category II.
    """
    rc = validate_risk_category(risk_category)
    if rc != RiskCategory.II:
        raise ValueError(
            f"Embedded basic wind speed lookup currently only supports Risk Category II, got '{risk_category}'."
        )

    match = _find_matching_dataset(float(lat), float(lon))
    if match is None:
        return None
    data_dir, meta, easting, northing = match
    wind_speed_grids = meta.get("wind_speed") or {}
    grid_spec = wind_speed_grids.get(rc.value)
    if not grid_spec:
        return None

    value = sample_continuous_grid(
        png_path=data_dir / grid_spec["file"],
        bounds_projected=grid_spec["bounds_projected"],
        easting=easting,
        northing=northing,
        scale=float(grid_spec.get("scale", 1.0)),
        nodata=int(grid_spec.get("nodata", 0)),
    )
    if value is None:
        return None

    if round_up:
        levels = grid_spec.get("contour_levels")
        if levels:
            sorted_levels = sorted(float(lv) for lv in levels)
            for lv in sorted_levels:
                if lv >= value - 1e-9:
                    return round(lv, 2)
            return round(sorted_levels[-1], 2)
        step = float(grid_spec.get("contour_step", 10.0))
        max_v = float(grid_spec.get("max_value", value))
        rounded = math.ceil((value - 1e-9) / step) * step
        return round(min(max_v, rounded), 2)

    return value


def build_wind_criteria(
    basic_wind_speed_mph: float,
    exposure_category: ExposureCategory,
    risk_category: Optional[RiskCategory] = None,
    enclosure_classification: Optional[EnclosureClassification] = None,
    elevation_ft: Optional[float] = None,
    conservative_ke: bool = DEFAULT_CONSERVATIVE_KE,
    k_zt: Optional[float] = None,
    structure_type: Optional[WindStructureType] = None,
    allow_topographic_sheltering: bool = False,
) -> Dict[str, Any]:
    """
    Validate and assemble site wind design criteria parameters.

    Applicable to:
    - ASCE 7-22 Chapter 26
    - ASCE 7-22 Table 1.5-1
    - ASCE 7-22 Table 26.6-1
    - ASCE 7-22 Section 26.7.3
    - ASCE 7-22 Section 26.8
    - ASCE 7-22 Table 26.9-1
    - ASCE 7-22 Table 26.13-1
    - Revised Ordinances of Honolulu Chapter 16 Section 1609.3.3

    Args:
        basic_wind_speed_mph: Basic wind speed V (3-second gust at 33 ft, Exposure C) in mph.
        exposure_category: Surface roughness exposure category.
        risk_category: Building risk category (defaults to Risk Category II when omitted).
        enclosure_classification: Building enclosure classification (defaults to enclosed when omitted).
        elevation_ft: Site elevation above sea level in feet (optional when conservative_ke is True).
        conservative_ke: Whether to apply the conservative K_e = 1.00 factor.
        k_zt: Topographic factor K_zt (defaults to 1.0 when omitted; must be >= 1.0 unless
            allow_topographic_sheltering is True, which permits >= 0.9).
        structure_type: Structure classification for K_d lookup (defaults to buildings when omitted).
        allow_topographic_sheltering: Permit locally adopted sheltered K_zt contours down to 0.9.

    Returns:
        Dictionary of normalized wind design criteria parameters.
    """
    speed = float(basic_wind_speed_mph)
    if speed <= 0:
        raise ValueError(f"basic_wind_speed_mph must be positive, got {basic_wind_speed_mph}.")

    # Topographic factor K_zt defaults to 1.0; generic ASCE 7-22 Sec. 26.8 requires >= 1.0,
    # while adopted local wind-tunnel contour maps (e.g., ROH Ch. 16 Fig. 1609.3.3) extend down to 0.9.
    min_kzt = MIN_SHELTERED_K_ZT if allow_topographic_sheltering else DEFAULT_K_ZT
    topo = DEFAULT_K_ZT if k_zt is None else float(k_zt)
    if topo < min_kzt:
        raise ValueError(f"k_zt must be >= {min_kzt}, got {k_zt}.")

    risk = validate_risk_category(DEFAULT_RISK_CATEGORY if risk_category is None else risk_category)
    exposure = validate_exposure_category(exposure_category)
    enclosure = DEFAULT_ENCLOSURE_CLASSIFICATION if enclosure_classification is None else enclosure_classification
    st = DEFAULT_STRUCTURE_TYPE if structure_type is None else structure_type

    kd_res = get_kd(st)
    ke_res = calc_ke(elevation_ft, conservative=conservative_ke)
    gcpi_res = get_gcpi(enclosure)

    return {
        "basic_wind_speed_mph": speed,
        "risk_category": risk.value,
        "exposure_category": exposure.value,
        "site_elevation_ft": ke_res["elevation_ft"],
        "k_d": kd_res["value"],
        "k_e": ke_res["value"],
        "k_zt": topo,
        "enclosure_classification": gcpi_res["enclosure_classification"],
        "gc_pi_pos": gcpi_res["positive"],
        "gc_pi_neg": gcpi_res["negative"],
    }
