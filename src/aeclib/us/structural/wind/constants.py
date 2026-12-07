from __future__ import annotations

from enum import Enum
from typing import Dict, Tuple


class RiskCategory(str, Enum):
    """Building Risk Categories per ASCE 7-22 Table 1.5-1."""

    I = "I"  # noqa: E741
    II = "II"
    III = "III"
    IV = "IV"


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
DEFAULT_RISK_CATEGORY: RiskCategory = RiskCategory.II
DEFAULT_ENCLOSURE_CLASSIFICATION: EnclosureClassification = EnclosureClassification.ENCLOSED
DEFAULT_K_ZT: float = 1.0
DEFAULT_CONSERVATIVE_KE: bool = True
DEFAULT_STRUCTURE_TYPE: WindStructureType = WindStructureType.BUILDINGS

# Minimum topographic factor when sheltered valley contours are adopted (ROH Ch. 16 Fig. 1609.3.3)
MIN_SHELTERED_K_ZT: float = 0.9
