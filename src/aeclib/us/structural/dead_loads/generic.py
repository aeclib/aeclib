from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence

from .constants import MATERIAL_DEAD_LOADS, DeadLoadBasis, DeadLoadMaterial


def validate_dead_load_material(material: DeadLoadMaterial | str) -> DeadLoadMaterial:
    """Validate and normalize a DeadLoadMaterial enum member."""
    if isinstance(material, DeadLoadMaterial):
        return material
    normalized = str(material).strip().lower().replace(" ", "_").replace("-", "_")
    try:
        return DeadLoadMaterial(normalized)
    except ValueError as exc:
        valid = ", ".join(item.value for item in DeadLoadMaterial)
        raise ValueError(f"Invalid dead load material '{material}'. Expected one of: {valid}.") from exc


def get_material_dead_load(
    material: DeadLoadMaterial | str,
    thickness_in: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Retrieve the minimum design dead load (psf) for a single material or component
    from ASCE 7-22 Commentary Table C3.1-1a.

    Applicable to:
    - IRC 2021 / 2024 Section R301.4 (actual weights of materials and construction)
    - IBC 2024 Section 1606.1 & 1606.2
    - ASCE 7-22 Commentary Table C3.1-1a (Minimum Design Dead Loads, Imperial)

    Args:
        material: Material enum or string identifier from DeadLoadMaterial.
        thickness_in: Thickness in inches, required for per-inch and per-1/8-inch entries.

    Returns:
        Dictionary containing `material`, `psf`, `unit_psf`, `basis`, `thickness_in`, and `code_ref`.
    """
    mat = validate_dead_load_material(material)
    entry = MATERIAL_DEAD_LOADS[mat]
    unit_psf = float(entry["unit_psf"])  # type: ignore[arg-type]
    basis: DeadLoadBasis = entry["basis"]  # type: ignore[assignment]
    code_ref = str(entry["code_ref"])

    if basis == DeadLoadBasis.PSF:
        if thickness_in is not None:
            raise ValueError(f"Material '{mat.value}' is a fixed psf entry and does not take thickness_in.")
        psf = unit_psf
        used_thickness: Optional[float] = None
    else:
        if thickness_in is None:
            raise ValueError(
                f"Material '{mat.value}' has basis '{basis.value}' and requires a positive thickness_in."
            )
        t_in = float(thickness_in)
        if t_in <= 0.0:
            raise ValueError(f"thickness_in must be positive, got {thickness_in}.")
        if basis == DeadLoadBasis.PSF_PER_INCH:
            psf = round(unit_psf * t_in, 4)
        else:
            # DeadLoadBasis.PSF_PER_EIGHTH_INCH
            psf = round(unit_psf * (t_in / 0.125), 4)
        used_thickness = t_in

    return {
        "material": mat.value,
        "psf": psf,
        "unit_psf": unit_psf,
        "basis": basis.value,
        "thickness_in": used_thickness,
        "code_ref": code_ref,
    }


def sum_dead_loads(items: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Sum individual dead load components (psf) into a total surface dead load.

    Each item may be either:
    - A table lookup dict with `material` (`DeadLoadMaterial | str`), optional `thickness_in`, and optional `label`
    - A custom material/equipment dict with `label`, `psf`, and optional `code_ref`

    Applicable to:
    - IRC 2021 / 2024 Section R301.4
    - IBC 2024 Section 1606.1
    - ASCE 7-22 Chapter 3

    Args:
        items: Sequence of component dictionaries to sum.

    Returns:
        Dictionary with `total_psf`, itemized `components`, and deduplicated `code_refs`.
    """
    total = 0.0
    components: List[Dict[str, Any]] = []
    code_refs: List[str] = []

    for item in items:
        if "material" in item:
            res = get_material_dead_load(item["material"], thickness_in=item.get("thickness_in"))
            label = str(item.get("label") or res["material"])
            psf = float(res["psf"])
            ref = str(res["code_ref"])
        elif "psf" in item:
            psf = float(item["psf"])
            if psf < 0.0:
                raise ValueError(f"Component psf must be non-negative, got {psf}.")
            label = str(item.get("label") or "custom")
            ref = str(item.get("code_ref") or "IRC 2024 Sec. R301.4 (actual/manufacturer weight)")
        else:
            raise ValueError(f"Each dead load item must contain 'material' or 'psf', got: {item}.")

        total += psf
        components.append({"label": label, "psf": round(psf, 4), "code_ref": ref})
        if ref not in code_refs:
            code_refs.append(ref)

    return {
        "total_psf": round(total, 2),
        "components": components,
        "code_refs": code_refs,
    }
