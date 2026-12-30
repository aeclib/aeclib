from __future__ import annotations

from enum import Enum
from typing import Dict


class DeadLoadBasis(str, Enum):
    """Unit basis for an ASCE 7-22 Table C3.1-1a dead load table entry."""

    PSF = "psf"
    PSF_PER_INCH = "psf_per_inch"
    PSF_PER_EIGHTH_INCH = "psf_per_eighth_inch"


class DeadLoadMaterial(str, Enum):
    """
    Individual building material and component dead load entries from ASCE 7-22
    Commentary Table C3.1-1a (Minimum Design Dead Loads, Imperial), used under
    IRC Section R301.4 and IBC Section 1606.1.
    """

    # Roof & wall coverings / sheathing
    ASPHALT_SHINGLES = "asphalt_shingles"
    WOOD_SHINGLES = "wood_shingles"
    CLAY_TILE_LUDOWICI = "clay_tile_ludowici"
    CLAY_TILE_ROMAN = "clay_tile_roman"
    CLAY_TILE_SPANISH = "clay_tile_spanish"
    CORRUGATED_METAL_SHEET = "corrugated_metal_sheet"
    SINGLE_PLY_MEMBRANE = "single_ply_membrane"
    COMPOSITION_3_PLY_READY_ROOFING = "composition_3_ply_ready_roofing"
    BUILT_UP_3_PLY_FELT_GRAVEL = "built_up_3_ply_felt_gravel"
    PLYWOOD_PER_EIGHTH_IN = "plywood_per_eighth_in"
    WOOD_SHEATHING_PER_IN = "wood_sheathing_per_in"
    EXTERIOR_STUCCO_7_8_IN = "exterior_stucco_7_8_in"

    # Insulation
    RIGID_INSULATION_HALF_IN = "rigid_insulation_half_in"
    INSULATION_FIBROUS_GLASS_PER_IN = "insulation_fibrous_glass_per_in"
    INSULATION_FIBERBOARD_PER_IN = "insulation_fiberboard_per_in"
    INSULATION_POLYSTYRENE_FOAM_PER_IN = "insulation_polystyrene_foam_per_in"

    # Ceilings & interior finishes
    GYPSUM_BOARD_PER_EIGHTH_IN = "gypsum_board_per_eighth_in"
    ACOUSTICAL_FIBERBOARD = "acoustical_fiberboard"
    SUSPENDED_STEEL_CHANNEL_SYSTEM = "suspended_steel_channel_system"
    MECHANICAL_DUCT_ALLOWANCE = "mechanical_duct_allowance"

    # Wood framing, decking & floor finishes
    WOOD_DECKING_DOUGLAS_FIR_2_IN = "wood_decking_douglas_fir_2_in"
    WOOD_DECKING_DOUGLAS_FIR_3_IN = "wood_decking_douglas_fir_3_in"
    WOOD_JOIST_FLOOR_2X8_16OC = "wood_joist_floor_2x8_16oc"
    WOOD_JOIST_FLOOR_2X12_16OC = "wood_joist_floor_2x12_16oc"
    HARDWOOD_FLOORING_7_8_IN = "hardwood_flooring_7_8_in"
    CERAMIC_OR_QUARRY_TILE_3_4_IN = "ceramic_or_quarry_tile_3_4_in"

    # Frame walls & concrete masonry (8 in., 105 pcf hollow CMU)
    EXTERIOR_STUD_WALL_WOOD_SIDING = "exterior_stud_wall_wood_siding"
    WOOD_STUDS_2X4_UNPLASTERED = "wood_studs_2x4_unplastered"
    WOOD_STUDS_2X4_GYP_BOTH_SIDES = "wood_studs_2x4_gyp_both_sides"
    CMU_8_IN_105_PCF_NO_GROUT = "cmu_8_in_105_pcf_no_grout"
    CMU_8_IN_105_PCF_GROUT_48OC = "cmu_8_in_105_pcf_grout_48oc"
    CMU_8_IN_105_PCF_GROUT_32OC = "cmu_8_in_105_pcf_grout_32oc"
    CMU_8_IN_105_PCF_GROUT_24OC = "cmu_8_in_105_pcf_grout_24oc"
    CMU_8_IN_105_PCF_GROUT_16OC = "cmu_8_in_105_pcf_grout_16oc"

    # Floor fills & concrete slabs
    LIGHTWEIGHT_CONCRETE_FILL_PER_IN = "lightweight_concrete_fill_per_in"
    NORMAL_WEIGHT_CONCRETE_PER_IN = "normal_weight_concrete_per_in"


# Verbatim unit weights from ASCE 7-22 Commentary Table C3.1-1a (Imperial, psf)
# Applicable to: IRC 2024 Section R301.4; IBC 2024 Section 1606.1; ASCE 7-22 Table C3.1-1a
MATERIAL_DEAD_LOADS: Dict[DeadLoadMaterial, Dict[str, object]] = {
    # Roof & wall coverings / sheathing
    DeadLoadMaterial.ASPHALT_SHINGLES: {
        "unit_psf": 2.0,
        "basis": DeadLoadBasis.PSF,
        "code_ref": "ASCE 7-22 Table C3.1-1a (Coverings: Asphalt shingles)",
    },
    DeadLoadMaterial.WOOD_SHINGLES: {
        "unit_psf": 3.0,
        "basis": DeadLoadBasis.PSF,
        "code_ref": "ASCE 7-22 Table C3.1-1a (Coverings: Wood shingles)",
    },
    DeadLoadMaterial.CLAY_TILE_LUDOWICI: {
        "unit_psf": 10.0,
        "basis": DeadLoadBasis.PSF,
        "code_ref": "ASCE 7-22 Table C3.1-1a (Coverings: Clay tile, Ludowici)",
    },
    DeadLoadMaterial.CLAY_TILE_ROMAN: {
        "unit_psf": 12.0,
        "basis": DeadLoadBasis.PSF,
        "code_ref": "ASCE 7-22 Table C3.1-1a (Coverings: Clay tile, Roman)",
    },
    DeadLoadMaterial.CLAY_TILE_SPANISH: {
        "unit_psf": 19.0,
        "basis": DeadLoadBasis.PSF,
        "code_ref": "ASCE 7-22 Table C3.1-1a (Coverings: Clay tile, Spanish)",
    },
    DeadLoadMaterial.CORRUGATED_METAL_SHEET: {
        "unit_psf": 2.0,
        "basis": DeadLoadBasis.PSF,
        "code_ref": "ASCE 7-22 Table C3.1-1a (Coverings: Metal sheet / deck)",
    },
    DeadLoadMaterial.SINGLE_PLY_MEMBRANE: {
        "unit_psf": 0.7,
        "basis": DeadLoadBasis.PSF,
        "code_ref": "ASCE 7-22 Table C3.1-1a (Coverings: Single-ply sheet membrane)",
    },
    DeadLoadMaterial.COMPOSITION_3_PLY_READY_ROOFING: {
        "unit_psf": 1.0,
        "basis": DeadLoadBasis.PSF,
        "code_ref": "ASCE 7-22 Table C3.1-1a (Coverings: 3-ply ready roofing)",
    },
    DeadLoadMaterial.BUILT_UP_3_PLY_FELT_GRAVEL: {
        "unit_psf": 5.5,
        "basis": DeadLoadBasis.PSF,
        "code_ref": "ASCE 7-22 Table C3.1-1a (Coverings: 3-ply felt and gravel)",
    },
    DeadLoadMaterial.PLYWOOD_PER_EIGHTH_IN: {
        "unit_psf": 0.4,
        "basis": DeadLoadBasis.PSF_PER_EIGHTH_INCH,
        "code_ref": "ASCE 7-22 Table C3.1-1a (Coverings: Plywood, per 1/8 in.)",
    },
    DeadLoadMaterial.WOOD_SHEATHING_PER_IN: {
        "unit_psf": 3.0,
        "basis": DeadLoadBasis.PSF_PER_INCH,
        "code_ref": "ASCE 7-22 Table C3.1-1a (Coverings: Wood sheathing, per in.)",
    },
    DeadLoadMaterial.EXTERIOR_STUCCO_7_8_IN: {
        "unit_psf": 10.0,
        "basis": DeadLoadBasis.PSF,
        "code_ref": "ASCE 7-22 Table C3.1-1a (Coverings: Cement plaster / stucco on lath)",
    },
    # Insulation
    DeadLoadMaterial.RIGID_INSULATION_HALF_IN: {
        "unit_psf": 0.75,
        "basis": DeadLoadBasis.PSF,
        "code_ref": "ASCE 7-22 Table C3.1-1a (Coverings: Rigid insulation, 1/2 in.)",
    },
    DeadLoadMaterial.INSULATION_FIBROUS_GLASS_PER_IN: {
        "unit_psf": 1.1,
        "basis": DeadLoadBasis.PSF_PER_INCH,
        "code_ref": "ASCE 7-22 Table C3.1-1a (Insulation: Fibrous glass, per in.)",
    },
    DeadLoadMaterial.INSULATION_FIBERBOARD_PER_IN: {
        "unit_psf": 1.5,
        "basis": DeadLoadBasis.PSF_PER_INCH,
        "code_ref": "ASCE 7-22 Table C3.1-1a (Insulation: Fiberboard, per in.)",
    },
    DeadLoadMaterial.INSULATION_POLYSTYRENE_FOAM_PER_IN: {
        "unit_psf": 0.2,
        "basis": DeadLoadBasis.PSF_PER_INCH,
        "code_ref": "ASCE 7-22 Table C3.1-1a (Insulation: Polystyrene/polyiso foam, per in.)",
    },
    # Ceilings & interior finishes
    DeadLoadMaterial.GYPSUM_BOARD_PER_EIGHTH_IN: {
        "unit_psf": 0.55,
        "basis": DeadLoadBasis.PSF_PER_EIGHTH_INCH,
        "code_ref": "ASCE 7-22 Table C3.1-1a (Ceilings: Gypsum board, per 1/8 in.)",
    },
    DeadLoadMaterial.ACOUSTICAL_FIBERBOARD: {
        "unit_psf": 1.0,
        "basis": DeadLoadBasis.PSF,
        "code_ref": "ASCE 7-22 Table C3.1-1a (Ceilings: Acoustical fiberboard)",
    },
    DeadLoadMaterial.SUSPENDED_STEEL_CHANNEL_SYSTEM: {
        "unit_psf": 2.0,
        "basis": DeadLoadBasis.PSF,
        "code_ref": "ASCE 7-22 Table C3.1-1a (Ceilings: Suspended steel channel system)",
    },
    DeadLoadMaterial.MECHANICAL_DUCT_ALLOWANCE: {
        "unit_psf": 4.0,
        "basis": DeadLoadBasis.PSF,
        "code_ref": "ASCE 7-22 Table C3.1-1a (Ceilings: Mechanical duct allowance)",
    },
    # Wood framing, decking & floor finishes
    DeadLoadMaterial.WOOD_DECKING_DOUGLAS_FIR_2_IN: {
        "unit_psf": 5.0,
        "basis": DeadLoadBasis.PSF,
        "code_ref": "ASCE 7-22 Table C3.1-1a (Coverings: Wood decking, 2 in. Douglas fir)",
    },
    DeadLoadMaterial.WOOD_DECKING_DOUGLAS_FIR_3_IN: {
        "unit_psf": 8.0,
        "basis": DeadLoadBasis.PSF,
        "code_ref": "ASCE 7-22 Table C3.1-1a (Coverings: Wood decking, 3 in. Douglas fir)",
    },
    DeadLoadMaterial.WOOD_JOIST_FLOOR_2X8_16OC: {
        "unit_psf": 6.0,
        "basis": DeadLoadBasis.PSF,
        "code_ref": "ASCE 7-22 Table C3.1-1a (Wood-joist floors, double wood floor, 2x8 @ 16 in. o.c.)",
    },
    DeadLoadMaterial.WOOD_JOIST_FLOOR_2X12_16OC: {
        "unit_psf": 7.0,
        "basis": DeadLoadBasis.PSF,
        "code_ref": "ASCE 7-22 Table C3.1-1a (Wood-joist floors, double wood floor, 2x12 @ 16 in. o.c.)",
    },
    DeadLoadMaterial.HARDWOOD_FLOORING_7_8_IN: {
        "unit_psf": 4.0,
        "basis": DeadLoadBasis.PSF,
        "code_ref": "ASCE 7-22 Table C3.1-1a (Floor finishes: Hardwood, 7/8 in.)",
    },
    DeadLoadMaterial.CERAMIC_OR_QUARRY_TILE_3_4_IN: {
        "unit_psf": 10.0,
        "basis": DeadLoadBasis.PSF,
        "code_ref": "ASCE 7-22 Table C3.1-1a (Floor finishes: Ceramic or quarry tile, 3/4 in.)",
    },
    # Frame walls & concrete masonry
    DeadLoadMaterial.EXTERIOR_STUD_WALL_WOOD_SIDING: {
        "unit_psf": 11.0,
        "basis": DeadLoadBasis.PSF,
        "code_ref": "ASCE 7-22 Table C3.1-1a (Frame walls: Exterior stud walls w/ gyp, insulation & siding)",
    },
    DeadLoadMaterial.WOOD_STUDS_2X4_UNPLASTERED: {
        "unit_psf": 4.0,
        "basis": DeadLoadBasis.PSF,
        "code_ref": "ASCE 7-22 Table C3.1-1a (Frame partitions: Wood studs 2x4, unplastered)",
    },
    DeadLoadMaterial.WOOD_STUDS_2X4_GYP_BOTH_SIDES: {
        "unit_psf": 8.0,
        "basis": DeadLoadBasis.PSF,
        "code_ref": "ASCE 7-22 Table C3.1-1a (Frame partitions: Wood studs 2x4 w/ 1/2 in. gyp both sides)",
    },
    DeadLoadMaterial.CMU_8_IN_105_PCF_NO_GROUT: {
        "unit_psf": 31.0,
        "basis": DeadLoadBasis.PSF,
        "code_ref": "ASCE 7-22 Table C3.1-1a (Masonry: 8 in. hollow CMU, 105 pcf, no grout)",
    },
    DeadLoadMaterial.CMU_8_IN_105_PCF_GROUT_48OC: {
        "unit_psf": 47.0,
        "basis": DeadLoadBasis.PSF,
        "code_ref": "ASCE 7-22 Table C3.1-1a (Masonry: 8 in. hollow CMU, 105 pcf, grout @ 48 in. o.c.)",
    },
    DeadLoadMaterial.CMU_8_IN_105_PCF_GROUT_32OC: {
        "unit_psf": 52.0,
        "basis": DeadLoadBasis.PSF,
        "code_ref": "ASCE 7-22 Table C3.1-1a (Masonry: 8 in. hollow CMU, 105 pcf, grout @ 32 in. o.c.)",
    },
    DeadLoadMaterial.CMU_8_IN_105_PCF_GROUT_24OC: {
        "unit_psf": 57.0,
        "basis": DeadLoadBasis.PSF,
        "code_ref": "ASCE 7-22 Table C3.1-1a (Masonry: 8 in. hollow CMU, 105 pcf, grout @ 24 in. o.c.)",
    },
    DeadLoadMaterial.CMU_8_IN_105_PCF_GROUT_16OC: {
        "unit_psf": 66.0,
        "basis": DeadLoadBasis.PSF,
        "code_ref": "ASCE 7-22 Table C3.1-1a (Masonry: 8 in. hollow CMU, 105 pcf, grout @ 16 in. o.c.)",
    },
    # Floor fills & concrete slabs
    DeadLoadMaterial.LIGHTWEIGHT_CONCRETE_FILL_PER_IN: {
        "unit_psf": 8.0,
        "basis": DeadLoadBasis.PSF_PER_INCH,
        "code_ref": "ASCE 7-22 Table C3.1-1a (Floor fill: Lightweight concrete, per in.)",
    },
    DeadLoadMaterial.NORMAL_WEIGHT_CONCRETE_PER_IN: {
        "unit_psf": 12.5,
        "basis": DeadLoadBasis.PSF_PER_INCH,
        "code_ref": "ASCE 7-22 Table C3.1-1a (Reinforced concrete, normal weight 150 pcf, per in.)",
    },
}
