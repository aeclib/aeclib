from __future__ import annotations

from enum import Enum
from typing import Dict, Tuple

from aeclib.us.common.constants import DEFAULT_RISK_CATEGORY, RiskCategory
from aeclib.us.structural.constants import AsceEdition


class ExposureCategory(str, Enum):
    """Surface Roughness Exposure Categories per ASCE 7-22 Section 26.7.3."""

    B = "B"
    C = "C"
    D = "D"


class EnclosureClassification(str, Enum):
    """Building Enclosure Classifications per ASCE 7-22 Section 26.2."""

    OPEN = "open"
    PARTIALLY_OPEN = "partially_open"
    PARTIALLY_ENCLOSED = "partially_enclosed"
    ENCLOSED = "enclosed"


class WindStructureType(str, Enum):
    """Structure types for Wind Directionality Factor K_d per ASCE 7-22 Table 26.6-1."""

    BUILDINGS = "buildings"
    ARCHED_ROOFS = "arched_roofs"
    CIRCULAR_DOMES = "circular_domes"
    CHIMNEYS_SQUARE = "chimneys_square"
    CHIMNEYS_HEXAGONAL = "chimneys_hexagonal"
    CHIMNEYS_OCTAGONAL = "chimneys_octagonal"
    CHIMNEYS_ROUND = "chimneys_round"
    SOLID_FREESTANDING_WALLS_AND_SIGNS = "solid_freestanding_walls_and_signs"
    OPEN_SIGNS_AND_FRAMES = "open_signs_and_frames"
    TRUSSED_TOWERS_TRIANGULAR_SQUARE_RECTANGULAR = "trussed_towers_triangular_square_rectangular"
    TRUSSED_TOWERS_OTHER = "trussed_towers_other"


class RoofType(str, Enum):
    """Supported building roof geometries for MWFRS lateral wind load evaluation."""

    FLAT = "flat"
    GABLE = "gable"
    HIP = "hip"
    MONOSLOPE = "monoslope"


# Velocity pressure constant (0.00256 in Imperial units, ASCE 7-10/16/22 Eq. 26.10-1)
VELOCITY_PRESSURE_CONSTANT_IMPERIAL: float = 0.00256

# Rigid-building gust-effect factor G (ASCE 7-10/16/22 Section 26.11.1)
DEFAULT_GUST_EFFECT_FACTOR: float = 0.85

# Minimum height z for MWFRS velocity pressure exposure coefficient K_z (ASCE 7 Table 26.10-1)
MWFRS_KZ_MIN_HEIGHT_FT: float = 15.0

# Edition-specific K_z power-law leading factor:
# K_z = factor * (z / z_g) ** (2 / alpha)
# ASCE 7-10 Table 27.3-1 & ASCE 7-16 Table 26.10-1 use 2.01; ASCE 7-22 Table 26.10-1 uses 2.41.
KZ_FORMULA_FACTOR: Dict[AsceEdition, float] = {
    AsceEdition.ASCE_7_10: 2.01,
    AsceEdition.ASCE_7_16: 2.01,
    AsceEdition.ASCE_7_22: 2.41,
}

# Terrain exposure constants (alpha, z_g in feet) by edition and exposure category:
# ASCE 7-10/16 Table 26.9-1 / 26.11-1 vs. recalibrated ASCE 7-22 Table 26.11-1.
KZ_TERRAIN_CONSTANTS: Dict[AsceEdition, Dict[ExposureCategory, Tuple[float, float]]] = {
    AsceEdition.ASCE_7_10: {
        ExposureCategory.B: (7.0, 1200.0),
        ExposureCategory.C: (9.5, 900.0),
        ExposureCategory.D: (11.5, 700.0),
    },
    AsceEdition.ASCE_7_16: {
        ExposureCategory.B: (7.0, 1200.0),
        ExposureCategory.C: (9.5, 900.0),
        ExposureCategory.D: (11.5, 700.0),
    },
    AsceEdition.ASCE_7_22: {
        ExposureCategory.B: (7.5, 3280.0),
        ExposureCategory.C: (9.8, 2460.0),
        ExposureCategory.D: (11.5, 1935.0),
    },
}

# MWFRS wall external pressure coefficients C_p (ASCE 7-10 Fig. 27.4-1; ASCE 7-16/22 Fig. 27.3-1)
WALL_WINDWARD_CP: float = 0.8
WALL_SIDE_CP: float = -0.7
WALL_LEEWARD_CP_POINTS: Tuple[Tuple[float, float], ...] = (
    (1.0, -0.5),
    (2.0, -0.3),
    (4.0, -0.2),
)

# Combined net pressure coefficients GC_pn for parapets (ASCE 7-10/16/22 Section 27.3.4)
PARAPET_WINDWARD_GCPN: float = 1.5
PARAPET_LEEWARD_GCPN: float = -1.0


# ASCE 7-22 Table 26.6-1: Wind Directionality Factor, K_d
KD_VALUES: Dict[WindStructureType, float] = {
    WindStructureType.BUILDINGS: 0.85,
    WindStructureType.ARCHED_ROOFS: 0.85,
    WindStructureType.CIRCULAR_DOMES: 1.00,
    WindStructureType.CHIMNEYS_SQUARE: 0.90,
    WindStructureType.CHIMNEYS_HEXAGONAL: 0.95,
    WindStructureType.CHIMNEYS_OCTAGONAL: 1.00,
    WindStructureType.CHIMNEYS_ROUND: 1.00,
    WindStructureType.SOLID_FREESTANDING_WALLS_AND_SIGNS: 0.85,
    WindStructureType.OPEN_SIGNS_AND_FRAMES: 0.85,
    WindStructureType.TRUSSED_TOWERS_TRIANGULAR_SQUARE_RECTANGULAR: 0.85,
    WindStructureType.TRUSSED_TOWERS_OTHER: 0.95,
}

# ASCE 7-22 Table 26.13-1: Main Wind Force Resisting System and Components & Cladding
# Internal Pressure Coefficient, (GC_pi) as (positive, negative)
GCPI_VALUES: Dict[EnclosureClassification, Tuple[float, float]] = {
    EnclosureClassification.OPEN: (0.0, 0.0),
    EnclosureClassification.PARTIALLY_OPEN: (0.18, -0.18),
    EnclosureClassification.ENCLOSED: (0.18, -0.18),
    EnclosureClassification.PARTIALLY_ENCLOSED: (0.55, -0.55),
}

# ASCE 7-22 Table 26.9-1 Note 1 exponent coefficient for elevation z_e in feet
KE_ELEVATION_COEFFICIENT_FT: float = 0.0000362

# Default design criteria for typical enclosed building structures on flat terrain
# Risk Category II (ASCE 7-22 Table 1.5-1), Enclosed (Section 26.2),
# K_zt = 1.0 (Section 26.8), conservative K_e = 1.0 (Table 26.9-1 Note 2)
DEFAULT_ENCLOSURE_CLASSIFICATION: EnclosureClassification = EnclosureClassification.ENCLOSED
DEFAULT_K_ZT: float = 1.0
DEFAULT_CONSERVATIVE_KE: bool = True
DEFAULT_STRUCTURE_TYPE: WindStructureType = WindStructureType.BUILDINGS

# Re-export RiskCategory and DEFAULT_RISK_CATEGORY for backwards compatibility
__all_reexports__ = (RiskCategory, DEFAULT_RISK_CATEGORY)

# Minimum topographic factor when sheltered valley contours are adopted (ROH Ch. 16 Fig. 1609.3.3)
MIN_SHELTERED_K_ZT: float = 0.9
