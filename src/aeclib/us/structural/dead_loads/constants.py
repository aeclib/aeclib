from __future__ import annotations

from enum import Enum
from typing import Dict, Tuple


class RoofCovering(str, Enum):
    """
    Standard residential roof covering classifications.

    Applicable to:
    - IRC 2021 / 2024 Section R301.4 (actual weights of materials and construction)
    - IBC 2024 Section 1606.1 & 1606.2
    - ASCE 7-22 Commentary Table C3.1-1a (Minimum Design Dead Loads, Imperial)
    """

    STANDING_SEAM_METAL = "standing_seam_metal"
    ASPHALT_SHINGLE = "asphalt_shingle"
    MEMBRANE_FLAT = "membrane_flat"
    CLAY_OR_CONCRETE_TILE = "clay_or_concrete_tile"


class RoofFraming(str, Enum):
    """
    Standard residential roof framing and ceiling assembly classifications.

    Applicable to:
    - IRC 2021 / 2024 Section R301.4 (Dead Load) & Chapter 8 (Roof-Ceiling Construction)
    - ASCE 7-22 Commentary Table C3.1-1a
    """

    PREFAB_TRUSSES_WITH_CEILING = "prefab_trusses_with_ceiling"
    CONVENTIONAL_RAFTERS_WITH_CEILING = "conventional_rafters_with_ceiling"
    EXPOSED_RAFTERS_VAULTED = "exposed_rafters_vaulted"


class ExteriorWallAssembly(str, Enum):
    """
    Standard residential exterior wall assembly classifications.

    Applicable to:
    - IRC 2021 / 2024 Section R301.4 (Dead Load) & Chapter 6 (Wall Construction)
    - ASCE 7-22 Commentary Table C3.1-1a (Frame Walls & Masonry)
    """

    WOOD_FRAME_SIDING_OR_EFS = "wood_frame_siding_or_efs"
    WOOD_FRAME_STUCCO = "wood_frame_stucco"
    CMU_MASONRY = "cmu_masonry"


class FloorFraming(str, Enum):
    """
    Standard elevated floor framing assembly classifications.

    Applicable to:
    - IRC 2021 / 2024 Section R301.4 (Dead Load) & Chapter 5 (Floors)
    - ASCE 7-22 Commentary Table C3.1-1a (Floors & Floor Fills)
    """

    WOOD_JOIST_OR_TRUSS = "wood_joist_or_truss"
    WOOD_WITH_LIGHTWEIGHT_CONCRETE = "wood_with_lightweight_concrete"
    CONCRETE_SLAB = "concrete_slab"


DEFAULT_ROOF_COVERING: RoofCovering = RoofCovering.STANDING_SEAM_METAL
DEFAULT_ROOF_FRAMING: RoofFraming = RoofFraming.PREFAB_TRUSSES_WITH_CEILING
DEFAULT_EXTERIOR_WALL_ASSEMBLY: ExteriorWallAssembly = ExteriorWallAssembly.WOOD_FRAME_SIDING_OR_EFS
DEFAULT_FLOOR_FRAMING: FloorFraming = FloorFraming.WOOD_JOIST_OR_TRUSS

# Fixed service equipment dead load allowance for flush-mounted residential solar PV arrays
# Applicable to: IRC 2021 / 2024 Section R301.4 (fixed service equipment); ASCE 7-22 Section 3.1.1
SOLAR_PV_DEAD_LOAD_PSF: float = 3.0

# Canonical code citations
DEAD_LOAD_CODE_REFS: Tuple[str, ...] = (
    "IRC 2024 Section R301.4",
    "IBC 2024 Section 1606.1",
    "ASCE 7-22 Commentary Table C3.1-1a",
)

# Roof covering unit weights (psf) with itemized reference notes per ASCE 7-22 Table C3.1-1a
ROOF_COVERING_LOADS: Dict[RoofCovering, Dict[str, object]] = {
    RoofCovering.STANDING_SEAM_METAL: {
        "psf": 2.0,
        "components": {"standing_seam_metal_and_underlayment": 2.0},
        "code_ref": "IRC 2024 Sec. R301.4; ASCE 7-22 Table C3.1-1a (Metal roof deck/covering)",
    },
    RoofCovering.ASPHALT_SHINGLE: {
        "psf": 3.0,
        "components": {"asphalt_shingles": 2.0, "underlayment_felt": 1.0},
        "code_ref": "IRC 2024 Sec. R301.4; ASCE 7-22 Table C3.1-1a (Asphalt shingles + felt)",
    },
    RoofCovering.MEMBRANE_FLAT: {
        "psf": 4.0,
        "components": {"single_ply_or_mod_bit_membrane": 2.0, "rigid_insulation": 2.0},
        "code_ref": "IRC 2024 Sec. R301.4; ASCE 7-22 Table C3.1-1a (Roofing membranes + insulation)",
    },
    RoofCovering.CLAY_OR_CONCRETE_TILE: {
        "psf": 10.0,
        "components": {"clay_or_concrete_tile_dry_set": 10.0},
        "code_ref": "IRC 2024 Sec. R301.4; ASCE 7-22 Table C3.1-1a (Clay tile, standard/Ludowici)",
    },
}

# Roof framing & ceiling assembly unit weights (psf) per IRC R301.4 & ASCE 7-22 Table C3.1-1a
ROOF_FRAMING_LOADS: Dict[RoofFraming, Dict[str, object]] = {
    RoofFraming.PREFAB_TRUSSES_WITH_CEILING: {
        "psf": 13.0,
        "components": {
            "wood_roof_trusses": 4.0,
            "wood_structural_sheathing": 2.0,
            "roof_insulation": 1.5,
            "gypsum_board_ceiling": 2.8,
            "mep_and_misc": 2.7,
        },
        "code_ref": "IRC 2024 Sec. R301.4 / Ch. 8; ASCE 7-22 Table C3.1-1a (Ceilings & Roof Framing)",
    },
    RoofFraming.CONVENTIONAL_RAFTERS_WITH_CEILING: {
        "psf": 13.0,
        "components": {
            "wood_rafters_and_ceiling_joists": 4.0,
            "wood_structural_sheathing": 2.0,
            "roof_insulation": 1.5,
            "gypsum_board_ceiling": 2.8,
            "mep_and_misc": 2.7,
        },
        "code_ref": "IRC 2024 Sec. R301.4 / Tables R802.4.1 & R802.5.1; ASCE 7-22 Table C3.1-1a",
    },
    RoofFraming.EXPOSED_RAFTERS_VAULTED: {
        "psf": 10.0,
        "components": {
            "wood_rafters": 4.0,
            "wood_structural_sheathing_and_decking": 3.5,
            "rigid_or_batt_insulation": 1.5,
            "misc_hardware_and_lighting": 1.0,
        },
        "code_ref": "IRC 2024 Sec. R301.4 / Table R802.4.1(1) (10 psf DL); ASCE 7-22 Table C3.1-1a",
    },
}

# Exterior wall assembly unit weights (psf) per IRC R301.4 & ASCE 7-22 Table C3.1-1a
EXTERIOR_WALL_LOADS: Dict[ExteriorWallAssembly, Dict[str, object]] = {
    ExteriorWallAssembly.WOOD_FRAME_SIDING_OR_EFS: {
        "psf": 12.0,
        "components": {
            "wood_studs_and_plates": 3.0,
            "wood_structural_sheathing": 2.0,
            "siding_or_efs_cladding": 3.5,
            "wall_insulation": 1.0,
            "interior_gypsum_board": 2.5,
        },
        "code_ref": "IRC 2024 Sec. R301.4 / Ch. 6; ASCE 7-22 Table C3.1-1a (Exterior stud walls w/ siding)",
    },
    ExteriorWallAssembly.WOOD_FRAME_STUCCO: {
        "psf": 18.0,
        "components": {
            "wood_stud_framing_sheathing_and_gyp": 10.0,
            "three_coat_cement_stucco": 8.0,
        },
        "code_ref": "IRC 2024 Sec. R301.4 / Ch. 6; ASCE 7-22 Table C3.1-1a (Exterior stud walls w/ stucco)",
    },
    ExteriorWallAssembly.CMU_MASONRY: {
        "psf": 55.0,
        "components": {
            "8in_partially_grouted_medium_weight_cmu": 55.0,
        },
        "code_ref": "IRC 2024 Sec. R301.4 / Ch. 6; ASCE 7-22 Table C3.1-1a (Concrete masonry walls, 8 in.)",
    },
}

# Elevated floor framing assembly unit weights (psf) per IRC R301.4 & ASCE 7-22 Table C3.1-1a
FLOOR_FRAMING_LOADS: Dict[FloorFraming, Dict[str, object]] = {
    FloorFraming.WOOD_JOIST_OR_TRUSS: {
        "psf": 15.0,
        "components": {
            "wood_floor_joists_or_trusses": 4.0,
            "wood_subfloor_sheathing": 2.5,
            "floor_finish_wood_or_tile": 3.5,
            "gypsum_ceiling_below": 2.5,
            "mep_and_misc": 2.5,
        },
        "code_ref": "IRC 2024 Sec. R301.4 / Table R502.3.1; ASCE 7-22 Table C3.1-1a (Wood joist floors)",
    },
    FloorFraming.WOOD_WITH_LIGHTWEIGHT_CONCRETE: {
        "psf": 30.0,
        "components": {
            "wood_floor_framing_and_ceiling": 15.0,
            "lightweight_concrete_or_gypcrete_fill_1_5in": 15.0,
        },
        "code_ref": "IRC 2024 Sec. R301.4; ASCE 7-22 Table C3.1-1a (Floor fills, lightweight concrete)",
    },
    FloorFraming.CONCRETE_SLAB: {
        "psf": 75.0,
        "components": {
            "6in_normal_weight_concrete_slab": 75.0,
        },
        "code_ref": "IRC 2024 Sec. R301.4; ASCE 7-22 Table C3.1-1a (Concrete slab, 12.5 psf/in.)",
    },
}
