from enum import Enum


class SoilClass(str, Enum):
    """
    Presumptive soil/material classifications.
    Based on IBC 2024 Table 1806.2 / IRC 2024 Table R401.4.1.
    """

    CRYSTALLINE_BEDROCK = "crystalline_bedrock"
    SEDIMENTARY_FOLIATED_ROCK = "sedimentary_foliated_rock"
    SANDY_GRAVEL_GRAVEL = "sandy_gravel_gravel"
    SAND_SILTY_SAND = "sand_silty_sand"
    CLAY_SILTY_CLAY = "clay_silty_clay"


DEFAULT_ALLOWABLE_BEARING_PRESSURE = 1500.0

# Mapping of SoilClass to presumptive soil properties
# Based on IBC Table 1806.2
PRESUMPTIVE_SOIL_VALUES = {
    SoilClass.CRYSTALLINE_BEDROCK: {
        "allowable_bearing_psf": 12000.0,
        "lateral_bearing_psf_per_ft": 1200.0,
        "sliding_coefficient": 0.70,
        "sliding_cohesion_psf": None,
    },
    SoilClass.SEDIMENTARY_FOLIATED_ROCK: {
        "allowable_bearing_psf": 4000.0,
        "lateral_bearing_psf_per_ft": 400.0,
        "sliding_coefficient": 0.35,
        "sliding_cohesion_psf": None,
    },
    SoilClass.SANDY_GRAVEL_GRAVEL: {
        "allowable_bearing_psf": 3000.0,
        "lateral_bearing_psf_per_ft": 200.0,
        "sliding_coefficient": 0.35,
        "sliding_cohesion_psf": None,
    },
    SoilClass.SAND_SILTY_SAND: {
        "allowable_bearing_psf": 2000.0,
        "lateral_bearing_psf_per_ft": 150.0,
        "sliding_coefficient": 0.25,
        "sliding_cohesion_psf": None,
    },
    SoilClass.CLAY_SILTY_CLAY: {
        "allowable_bearing_psf": 1500.0,
        "lateral_bearing_psf_per_ft": 100.0,
        "sliding_coefficient": None,
        "sliding_cohesion_psf": 130.0,
    },
}

# Footing minimum dimensional limits (IBC 2024 Section 1809.4, 1809.7; IRC 2024 R403.1.1, R403.1.4)
MIN_FOOTING_WIDTH_IN: float = 12.0
MIN_FOOTING_THICKNESS_IN: float = 6.0
MIN_FOOTING_PROJECTION_IN: float = 2.0
MIN_EXTERIOR_FOOTING_DEPTH_IN: float = 12.0

# Prescriptive light-frame footing dimensions by stories supported (width_in, thickness_in)
# IBC 2024 Table 1809.7; Footnote g permits 6 in thickness for 3-story residential plain concrete footings
PRESCRIPTIVE_FOOTING_COMMERCIAL_IN = {
    1: {"min_width_in": 12.0, "min_thickness_in": 6.0},
    2: {"min_width_in": 15.0, "min_thickness_in": 6.0},
    3: {"min_width_in": 18.0, "min_thickness_in": 8.0},
}
PRESCRIPTIVE_FOOTING_RESIDENTIAL_IN = {
    1: {"min_width_in": 12.0, "min_thickness_in": 6.0},
    2: {"min_width_in": 15.0, "min_thickness_in": 6.0},
    3: {"min_width_in": 18.0, "min_thickness_in": 6.0},
}

# Slab-on-ground, granular base, vapor retarder, and passive radon thresholds
# IRC 2024 R506.1, R506.2.2, R506.2.3, Appendix AF; IBC 2024 1907.3, 1907.4
MIN_SLAB_THICKNESS_IN: float = 3.5
MIN_GRANULAR_BASE_THICKNESS_IN: float = 4.0
MAX_GRANULAR_BASE_AGGREGATE_IN: float = 2.0
MIN_VAPOR_RETARDER_THICKNESS_MIL: float = 10.0
IBC_COMMERCIAL_VAPOR_RETARDER_THICKNESS_MIL: float = 6.0
MIN_VAPOR_RETARDER_LAP_IN: float = 6.0
MIN_RADON_AGGREGATE_THICKNESS_IN: float = 4.0

# Prescriptive foundation anchor bolt thresholds
# IRC 2024 R403.1.6, R602.11.1; IBC 2024 2308.3.1
MIN_ANCHOR_BOLT_DIAMETER_IN: float = 0.5
MIN_ANCHOR_BOLT_EMBEDMENT_IN: float = 7.0
MAX_ANCHOR_BOLT_SPACING_STANDARD_IN: float = 72.0
MAX_ANCHOR_BOLT_SPACING_HIGH_DEMAND_IN: float = 48.0
MIN_ANCHOR_BOLT_END_DISTANCE_IN: float = 4.0
MAX_ANCHOR_BOLT_END_DISTANCE_IN: float = 12.0
MIN_ANCHOR_BOLTS_PER_PLATE_PIECE: int = 2
MIN_SEISMIC_PLATE_WASHER_WIDTH_IN: float = 3.0
MIN_SEISMIC_PLATE_WASHER_THICKNESS_IN: float = 0.229
