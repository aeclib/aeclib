from __future__ import annotations

from enum import Enum
from typing import Dict, Tuple


class SeismicSiteClass(str, Enum):
    """Soil Site Classes across ASCE 7-10/16 (A-F) and ASCE 7-22 (A-F with BC, CD, DE)."""

    A = "A"
    B = "B"
    BC = "BC"
    C = "C"
    CD = "CD"
    D = "D"
    DE = "DE"
    E = "E"
    F = "F"


class LfrsType(str, Enum):
    """Seismic Lateral Force-Resisting System presets (supplies R, C_t, and x for ELF base shear)."""

    WOOD_SHEAR = "wood_shear"
    STEEL_SMF = "steel_smf"
    STEEL_SCBF = "steel_scbf"
    CONC_SW = "conc_sw"
    MASONRY_SW = "masonry_sw"


DEFAULT_SITE_CLASS: SeismicSiteClass = SeismicSiteClass.D
DEFAULT_LFRS_TYPE: LfrsType = LfrsType.WOOD_SHEAR
DEFAULT_LONG_PERIOD_TL_SEC: float = 8.0

# Seismic Importance Factor I_e by Risk Category (ASCE 7-10/16/22 Table 1.5-2)
SEISMIC_IMPORTANCE_FACTORS: Dict[str, float] = {
    "I": 1.0,
    "II": 1.0,
    "III": 1.25,
    "IV": 1.5,
}

# LFRS parameters: (R, C_t, x) per ASCE 7 Table 12.2-1 & Table 12.8-2
LFRS_PARAMETERS: Dict[LfrsType, Dict[str, float]] = {
    LfrsType.WOOD_SHEAR: {"r": 6.5, "c_t": 0.02, "x": 0.75},
    LfrsType.STEEL_SMF: {"r": 8.0, "c_t": 0.028, "x": 0.80},
    LfrsType.STEEL_SCBF: {"r": 6.0, "c_t": 0.02, "x": 0.75},
    LfrsType.CONC_SW: {"r": 5.0, "c_t": 0.02, "x": 0.75},
    LfrsType.MASONRY_SW: {"r": 5.0, "c_t": 0.02, "x": 0.75},
}

# Intermediate ASCE 7-22 site class conservative fallback mapping for 6-class ASCE 7-10 / 7-16 editions
LEGACY_SITE_CLASS_FALLBACK: Dict[SeismicSiteClass, SeismicSiteClass] = {
    SeismicSiteClass.BC: SeismicSiteClass.C,
    SeismicSiteClass.CD: SeismicSiteClass.D,
    SeismicSiteClass.DE: SeismicSiteClass.E,
}

# Short-period site coefficient F_a tables
# ASCE 7-10 Table 11.4-1
FA_BREAKPOINTS_7_10: Tuple[float, ...] = (0.25, 0.50, 0.75, 1.00, 1.25)
FA_TABLE_7_10: Dict[SeismicSiteClass, Tuple[float, ...]] = {
    SeismicSiteClass.A: (0.8, 0.8, 0.8, 0.8, 0.8),
    SeismicSiteClass.B: (1.0, 1.0, 1.0, 1.0, 1.0),
    SeismicSiteClass.C: (1.2, 1.2, 1.1, 1.0, 1.0),
    SeismicSiteClass.D: (1.6, 1.4, 1.2, 1.1, 1.0),
    SeismicSiteClass.E: (2.5, 1.7, 1.2, 0.9, 0.9),
}

# ASCE 7-16 Table 11.4-1
FA_BREAKPOINTS_7_16: Tuple[float, ...] = (0.25, 0.50, 0.75, 1.00, 1.25, 1.50)
FA_TABLE_7_16: Dict[SeismicSiteClass, Tuple[float, ...]] = {
    SeismicSiteClass.A: (0.8, 0.8, 0.8, 0.8, 0.8, 0.8),
    SeismicSiteClass.B: (0.9, 0.9, 0.9, 0.9, 0.9, 0.9),
    SeismicSiteClass.C: (1.3, 1.3, 1.2, 1.2, 1.2, 1.2),
    SeismicSiteClass.D: (1.6, 1.4, 1.2, 1.1, 1.0, 1.0),
    SeismicSiteClass.E: (2.4, 1.7, 1.2, 0.9, 0.8, 0.8),
}

# 1-second period site coefficient F_v tables
# ASCE 7-10 Table 11.4-2
FV_BREAKPOINTS_7_10: Tuple[float, ...] = (0.10, 0.20, 0.30, 0.40, 0.50)
FV_TABLE_7_10: Dict[SeismicSiteClass, Tuple[float, ...]] = {
    SeismicSiteClass.A: (0.8, 0.8, 0.8, 0.8, 0.8),
    SeismicSiteClass.B: (1.0, 1.0, 1.0, 1.0, 1.0),
    SeismicSiteClass.C: (1.7, 1.6, 1.5, 1.4, 1.3),
    SeismicSiteClass.D: (2.4, 2.0, 1.8, 1.6, 1.5),
    SeismicSiteClass.E: (3.5, 3.2, 2.8, 2.4, 2.4),
}

# ASCE 7-16 Supplement 1 Table 11.4-2
FV_BREAKPOINTS_7_16: Tuple[float, ...] = (0.10, 0.20, 0.30, 0.40, 0.50, 0.60)
FV_TABLE_7_16: Dict[SeismicSiteClass, Tuple[float, ...]] = {
    SeismicSiteClass.A: (0.8, 0.8, 0.8, 0.8, 0.8, 0.8),
    SeismicSiteClass.B: (0.8, 0.8, 0.8, 0.8, 0.8, 0.8),
    SeismicSiteClass.C: (1.5, 1.5, 1.5, 1.5, 1.5, 1.4),
    SeismicSiteClass.D: (2.4, 2.2, 2.0, 1.9, 1.8, 1.7),
    SeismicSiteClass.E: (4.2, 3.3, 2.8, 2.4, 2.2, 2.0),
}
