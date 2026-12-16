from __future__ import annotations

from typing import Any, Dict, List, Type, TypeVar

from .constants import (
    DEAD_LOAD_CODE_REFS,
    DEFAULT_EXTERIOR_WALL_ASSEMBLY,
    DEFAULT_FLOOR_FRAMING,
    DEFAULT_ROOF_COVERING,
    DEFAULT_ROOF_FRAMING,
    EXTERIOR_WALL_LOADS,
    FLOOR_FRAMING_LOADS,
    ROOF_COVERING_LOADS,
    ROOF_FRAMING_LOADS,
    SOLAR_PV_DEAD_LOAD_PSF,
    ExteriorWallAssembly,
    FloorFraming,
    RoofCovering,
    RoofFraming,
)

_EnumT = TypeVar("_EnumT", RoofCovering, RoofFraming, ExteriorWallAssembly, FloorFraming)


def _normalize_enum(value: _EnumT | str, enum_cls: Type[_EnumT], param_name: str) -> _EnumT:
    if isinstance(value, enum_cls):
        return value
    normalized = str(value).strip().lower().replace(" ", "_").replace("-", "_")
    try:
        return enum_cls(normalized)
    except ValueError as exc:
        valid = ", ".join(item.value for item in enum_cls)
        raise ValueError(f"Invalid {param_name} '{value}'. Expected one of: {valid}.") from exc


def calc_roof_dead_load(
    roof_covering: RoofCovering | str = DEFAULT_ROOF_COVERING,
    roof_framing: RoofFraming | str = DEFAULT_ROOF_FRAMING,
    has_solar_pv: bool = False,
    additional_psf: float = 0.0,
) -> Dict[str, Any]:
    """
    Calculate residential roof assembly dead load (psf) from standard material assemblies.

    Applicable to:
    - IRC 2021 / 2024 Section R301.4 (Dead Load — actual weights of materials & fixed equipment)
    - IBC 2024 Section 1606.1 & 1606.2
    - ASCE 7-22 Commentary Table C3.1-1a (Minimum Design Dead Loads)

    Args:
        roof_covering: Roof covering material classification.
        roof_framing: Roof framing and ceiling assembly classification.
        has_solar_pv: Whether to include a 3.0 psf allowance for flush-mounted solar PV panels.
        additional_psf: Optional extra dead load allowance (e.g., heavy mechanical or green roof) in psf.

    Returns:
        Dictionary with total `psf`, itemized `components`, assembly metadata, and `code_refs`.
    """
    extra = float(additional_psf)
    if extra < 0.0:
        raise ValueError(f"additional_psf must be non-negative, got {additional_psf}.")

    cov = _normalize_enum(roof_covering, RoofCovering, "roof_covering")
    frm = _normalize_enum(roof_framing, RoofFraming, "roof_framing")

    cov_entry = ROOF_COVERING_LOADS[cov]
    frm_entry = ROOF_FRAMING_LOADS[frm]

    cov_psf = float(cov_entry["psf"])  # type: ignore[arg-type]
    frm_psf = float(frm_entry["psf"])  # type: ignore[arg-type]
    pv_psf = SOLAR_PV_DEAD_LOAD_PSF if has_solar_pv else 0.0
    total_psf = round(cov_psf + frm_psf + pv_psf + extra, 2)

    components: Dict[str, float] = {}
    components.update(cov_entry["components"])  # type: ignore[arg-type]
    components.update(frm_entry["components"])  # type: ignore[arg-type]
    if has_solar_pv:
        components["solar_pv_allowance"] = pv_psf
    if extra > 0.0:
        components["additional_allowance"] = round(extra, 2)

    code_refs: List[str] = [
        str(cov_entry["code_ref"]),
        str(frm_entry["code_ref"]),
    ]
    if has_solar_pv:
        code_refs.append("IRC 2024 Sec. R301.4 / ASCE 7-22 Sec. 3.1.1 (Fixed service equipment: solar PV)")

    return {
        "psf": total_psf,
        "roof_covering": cov.value,
        "roof_covering_psf": cov_psf,
        "roof_framing": frm.value,
        "roof_framing_psf": frm_psf,
        "has_solar_pv": bool(has_solar_pv),
        "solar_pv_psf": pv_psf,
        "additional_psf": extra,
        "components": components,
        "code_refs": code_refs,
    }


def calc_wall_dead_load(
    wall_assembly: ExteriorWallAssembly | str = DEFAULT_EXTERIOR_WALL_ASSEMBLY,
    additional_psf: float = 0.0,
) -> Dict[str, Any]:
    """
    Calculate residential exterior wall assembly dead load (psf).

    Applicable to:
    - IRC 2021 / 2024 Section R301.4 (Dead Load) & Chapter 6 (Wall Construction)
    - IBC 2024 Section 1606.1 & 1606.2
    - ASCE 7-22 Commentary Table C3.1-1a (Frame Walls & Masonry)

    Args:
        wall_assembly: Exterior wall construction classification.
        additional_psf: Optional extra dead load allowance in psf.

    Returns:
        Dictionary with total `psf`, itemized `components`, assembly metadata, and `code_refs`.
    """
    extra = float(additional_psf)
    if extra < 0.0:
        raise ValueError(f"additional_psf must be non-negative, got {additional_psf}.")

    wall = _normalize_enum(wall_assembly, ExteriorWallAssembly, "wall_assembly")
    entry = EXTERIOR_WALL_LOADS[wall]
    base_psf = float(entry["psf"])  # type: ignore[arg-type]
    total_psf = round(base_psf + extra, 2)

    components: Dict[str, float] = dict(entry["components"])  # type: ignore[arg-type]
    if extra > 0.0:
        components["additional_allowance"] = round(extra, 2)

    return {
        "psf": total_psf,
        "wall_assembly": wall.value,
        "additional_psf": extra,
        "components": components,
        "code_refs": [str(entry["code_ref"])],
    }


def calc_floor_dead_load(
    floor_framing: FloorFraming | str = DEFAULT_FLOOR_FRAMING,
    additional_psf: float = 0.0,
) -> Dict[str, Any]:
    """
    Calculate elevated residential floor framing assembly dead load (psf).

    Applicable to:
    - IRC 2021 / 2024 Section R301.4 (Dead Load) & Chapter 5 (Floors)
    - IBC 2024 Section 1606.1 & 1606.2
    - ASCE 7-22 Commentary Table C3.1-1a (Floors & Floor Fills)

    Args:
        floor_framing: Elevated floor framing classification.
        additional_psf: Optional extra dead load allowance (e.g., partition allowance) in psf.

    Returns:
        Dictionary with total `psf`, itemized `components`, assembly metadata, and `code_refs`.
    """
    extra = float(additional_psf)
    if extra < 0.0:
        raise ValueError(f"additional_psf must be non-negative, got {additional_psf}.")

    floor = _normalize_enum(floor_framing, FloorFraming, "floor_framing")
    entry = FLOOR_FRAMING_LOADS[floor]
    base_psf = float(entry["psf"])  # type: ignore[arg-type]
    total_psf = round(base_psf + extra, 2)

    components: Dict[str, float] = dict(entry["components"])  # type: ignore[arg-type]
    if extra > 0.0:
        components["additional_allowance"] = round(extra, 2)

    return {
        "psf": total_psf,
        "floor_framing": floor.value,
        "additional_psf": extra,
        "components": components,
        "code_refs": [str(entry["code_ref"])],
    }


def get_dead_load_reference_note() -> Dict[str, Any]:
    """Return canonical IRC / IBC / ASCE 7-22 dead load code reference metadata."""
    return {
        "primary_residential_ref": "IRC 2024 Section R301.4",
        "material_weight_table_ref": "ASCE 7-22 Commentary Table C3.1-1a",
        "code_refs": list(DEAD_LOAD_CODE_REFS),
        "note": (
            "IRC Section R301.4 mandates using actual weights of materials and fixed service equipment "
            "(IRC does not publish a standalone unit-weight table); unit weights reference ASCE 7-22 "
            "Commentary Table C3.1-1a."
        ),
    }
