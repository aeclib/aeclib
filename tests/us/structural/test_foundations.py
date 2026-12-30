import logging

import pytest

from aeclib.core import ComplianceStatus
from aeclib.us.structural.foundations import (
    DEFAULT_ALLOWABLE_BEARING_PRESSURE,
    SoilClass,
    get_allowable_bearing_pressure,
    get_max_prescriptive_anchor_bolt_spacing_in,
    get_prescriptive_footing_dimensions,
    get_presumptive_soil_properties,
    validate_bearing_pressure,
    validate_footing_depth,
    validate_granular_base,
    validate_minimum_footing_dimensions,
    validate_passive_radon_subslab,
    validate_prescriptive_anchor_bolt_dimensions,
    validate_prescriptive_anchor_bolt_layout,
    validate_prescriptive_footing_dimensions,
    validate_prescriptive_seismic_plate_washer,
    validate_slab_thickness,
    validate_vapor_retarder,
)


def test_get_allowable_bearing_pressure():
    # Test default (unknown soil)
    assert get_allowable_bearing_pressure() == DEFAULT_ALLOWABLE_BEARING_PRESSURE
    assert get_allowable_bearing_pressure(None) == DEFAULT_ALLOWABLE_BEARING_PRESSURE

    # Test specific soil classes
    assert get_allowable_bearing_pressure(SoilClass.CRYSTALLINE_BEDROCK) == 12000.0
    assert get_allowable_bearing_pressure(SoilClass.SAND_SILTY_SAND) == 2000.0
    assert get_allowable_bearing_pressure(SoilClass.CLAY_SILTY_CLAY) == 1500.0

    # Test invalid soil class
    with pytest.raises(ValueError, match="Unknown soil class"):
        get_allowable_bearing_pressure("invalid_soil_class")


def test_validate_bearing_pressure_default():
    # Pass scenario (below default 1500.0 psf)
    result = validate_bearing_pressure(design_bearing_pressure=1000.0)
    assert result.status == ComplianceStatus.PASS
    assert bool(result) is True

    # Limit case (exactly equal to default 1500.0 psf)
    result = validate_bearing_pressure(design_bearing_pressure=1500.0)
    assert result.status == ComplianceStatus.PASS

    # Fail scenario (above default 1500.0 psf)
    result = validate_bearing_pressure(design_bearing_pressure=1600.0)
    assert result.status == ComplianceStatus.FAIL
    assert bool(result) is False
    assert "exceeds" in result.message


def test_validate_bearing_pressure_specific():
    # Pass scenario (below allowable 3000.0 psf for gravel)
    result = validate_bearing_pressure(design_bearing_pressure=2500.0, soil_class=SoilClass.SANDY_GRAVEL_GRAVEL)
    assert result.status == ComplianceStatus.PASS

    # Fail scenario (above allowable 3000.0 psf for gravel)
    result = validate_bearing_pressure(design_bearing_pressure=3500.0, soil_class=SoilClass.SANDY_GRAVEL_GRAVEL)
    assert result.status == ComplianceStatus.FAIL

    # Test invalid soil class
    with pytest.raises(ValueError, match="Unknown soil class"):
        validate_bearing_pressure(design_bearing_pressure=1000.0, soil_class="invalid")


def test_get_presumptive_soil_properties():
    # Test default
    default_props = get_presumptive_soil_properties()
    assert default_props["allowable_bearing_psf"] == 1500.0
    assert default_props["lateral_bearing_psf_per_ft"] == 100.0
    assert default_props["sliding_coefficient"] is None
    assert default_props["sliding_cohesion_psf"] == 130.0

    # Test specific class
    rock_props = get_presumptive_soil_properties(SoilClass.SEDIMENTARY_FOLIATED_ROCK)
    assert rock_props["allowable_bearing_psf"] == 4000.0
    assert rock_props["lateral_bearing_psf_per_ft"] == 400.0
    assert rock_props["sliding_coefficient"] == 0.35
    assert rock_props["sliding_cohesion_psf"] is None

    # Test invalid class
    with pytest.raises(ValueError, match="Unknown soil class"):
        get_presumptive_soil_properties("invalid_soil_class")


def test_validate_minimum_footing_dimensions():
    assert validate_minimum_footing_dimensions(12.0, 6.0).status == ComplianceStatus.PASS
    assert validate_minimum_footing_dimensions(12.0, 6.0, projection_in=3.0).status == ComplianceStatus.PASS
    assert validate_minimum_footing_dimensions(10.0, 6.0).status == ComplianceStatus.FAIL
    assert validate_minimum_footing_dimensions(12.0, 5.5).status == ComplianceStatus.FAIL
    assert validate_minimum_footing_dimensions(12.0, 6.0, projection_in=1.5).status == ComplianceStatus.FAIL
    assert validate_minimum_footing_dimensions(12.0, 6.0, projection_in=7.0).status == ComplianceStatus.FAIL


def test_validate_footing_depth_and_frost():
    # Exterior footing meeting 12 in minimum and 36 in frost line
    assert validate_footing_depth(36.0, is_exterior=True, frost_depth_in=36.0).status == ComplianceStatus.PASS
    # Exterior footing below 12 in minimum
    assert validate_footing_depth(10.0, is_exterior=True, frost_depth_in=0.0).status == ComplianceStatus.FAIL
    # Exterior footing above frost line
    assert validate_footing_depth(24.0, is_exterior=True, frost_depth_in=36.0).status == ComplianceStatus.FAIL
    # Frost-protected shallow foundation exempt from frost line, still needs 12 in exterior embedment
    assert (
        validate_footing_depth(12.0, is_exterior=True, frost_depth_in=36.0, is_frost_protected_shallow=True).status
        == ComplianceStatus.PASS
    )
    # Bearing on solid rock exempt from 12 in and frost depth
    assert (
        validate_footing_depth(6.0, is_exterior=True, frost_depth_in=36.0, bearing_on_solid_rock=True).status
        == ComplianceStatus.PASS
    )
    # Interior footing inside conditioned space exempt from exterior frost depth
    assert (
        validate_footing_depth(
            8.0,
            is_exterior=False,
            frost_depth_in=36.0,
            is_conditioned_interior=True,
        ).status
        == ComplianceStatus.PASS
    )
    # Interior unconditioned footing still requires frost protection
    assert (
        validate_footing_depth(
            12.0,
            is_exterior=False,
            frost_depth_in=36.0,
            is_conditioned_interior=False,
        ).status
        == ComplianceStatus.FAIL
    )
    # Never bear on frozen soil (even conditioned interior)
    assert (
        validate_footing_depth(
            12.0,
            is_exterior=False,
            frost_depth_in=36.0,
            is_conditioned_interior=True,
            bearing_on_frozen_soil=True,
        ).status
        == ComplianceStatus.FAIL
    )

    with pytest.raises(ValueError, match="Frost depth"):
        validate_footing_depth(12.0, frost_depth_in=-1.0)


def test_prescriptive_footing_dimensions():
    assert get_prescriptive_footing_dimensions(1) == {"min_width_in": 12.0, "min_thickness_in": 6.0}
    assert get_prescriptive_footing_dimensions(2) == {"min_width_in": 15.0, "min_thickness_in": 6.0}
    assert get_prescriptive_footing_dimensions(3, is_residential=False) == {
        "min_width_in": 18.0,
        "min_thickness_in": 8.0,
    }
    assert get_prescriptive_footing_dimensions(3, is_residential=True) == {
        "min_width_in": 18.0,
        "min_thickness_in": 6.0,
    }

    # 3-story 18x6 fails commercial prescriptive, passes residential prescriptive
    assert (
        validate_prescriptive_footing_dimensions(18.0, 6.0, stories_supported=3, is_residential=False).status
        == ComplianceStatus.FAIL
    )
    assert (
        validate_prescriptive_footing_dimensions(18.0, 6.0, stories_supported=3, is_residential=True).status
        == ComplianceStatus.PASS
    )
    # > 3 stories is outside prescriptive table
    assert validate_prescriptive_footing_dimensions(24.0, 12.0, stories_supported=4).status == (
        ComplianceStatus.NOT_APPLICABLE
    )

    with pytest.raises(ValueError):
        get_prescriptive_footing_dimensions(0)
    with pytest.raises(ValueError):
        validate_prescriptive_footing_dimensions(12.0, 6.0, stories_supported=0)


def test_slab_thickness_and_granular_base():
    assert validate_slab_thickness(3.5).status == ComplianceStatus.PASS
    assert validate_slab_thickness(4.0).status == ComplianceStatus.PASS
    assert validate_slab_thickness(3.0).status == ComplianceStatus.FAIL

    assert validate_granular_base(4.0, 2.0).status == ComplianceStatus.PASS
    assert validate_granular_base(3.5, 1.0).status == ComplianceStatus.FAIL
    assert validate_granular_base(4.0, 2.5).status == ComplianceStatus.FAIL
    assert validate_granular_base(4.0, 1.0, is_clean_graded=False).status == ComplianceStatus.FAIL
    assert (
        validate_granular_base(0.0, 0.0, is_well_drained_soil_exempt=True).status == ComplianceStatus.NOT_APPLICABLE
    )


def test_vapor_retarder_and_ibc_note(caplog):
    assert validate_vapor_retarder(10.0, lap_in=6.0, meets_astm_e1745_class_a=True).status == ComplianceStatus.PASS
    assert validate_vapor_retarder(0.0, is_unheated_or_exempt=True).status == ComplianceStatus.NOT_APPLICABLE

    # 6-mil fails strict 10-mil baseline but logs IBC 2024 Section 1907.4 acceptability
    with caplog.at_level(logging.INFO, logger="aeclib"):
        res_6mil = validate_vapor_retarder(6.0, lap_in=6.0, meets_astm_e1745_class_a=False)
    assert res_6mil.status == ComplianceStatus.FAIL
    assert "IBC 2024 Section 1907.4" in res_6mil.message
    assert any("IBC 2024 Section 1907.4" in rec.message for rec in caplog.records)

    # Below 6-mil fails without claiming IBC acceptability
    res_4mil = validate_vapor_retarder(4.0, lap_in=6.0, meets_astm_e1745_class_a=False)
    assert res_4mil.status == ComplianceStatus.FAIL
    assert "IBC 2024 Section 1907.4" not in res_4mil.message

    # Short lap fails
    assert validate_vapor_retarder(10.0, lap_in=4.0, meets_astm_e1745_class_a=True).status == ComplianceStatus.FAIL


def test_passive_radon_subslab():
    assert validate_passive_radon_subslab(True, True, 4.0, radon_control_required=True).status == ComplianceStatus.PASS
    assert (
        validate_passive_radon_subslab(False, False, 0.0, radon_control_required=False).status
        == ComplianceStatus.NOT_APPLICABLE
    )
    assert validate_passive_radon_subslab(False, True, 4.0).status == ComplianceStatus.FAIL
    assert validate_passive_radon_subslab(True, False, 4.0).status == ComplianceStatus.FAIL
    assert validate_passive_radon_subslab(True, True, 3.0).status == ComplianceStatus.FAIL


def test_prescriptive_anchor_bolts_and_plate_washers():
    assert get_max_prescriptive_anchor_bolt_spacing_in(stories_supported=1) == 72.0
    assert get_max_prescriptive_anchor_bolt_spacing_in(stories_supported=2) == 72.0
    assert get_max_prescriptive_anchor_bolt_spacing_in(stories_supported=3) == 48.0
    assert get_max_prescriptive_anchor_bolt_spacing_in(stories_supported=1, is_braced_wall=True) == 48.0

    assert validate_prescriptive_anchor_bolt_dimensions(0.5, 7.0).status == ComplianceStatus.PASS
    assert validate_prescriptive_anchor_bolt_dimensions(0.375, 7.0).status == ComplianceStatus.FAIL
    assert validate_prescriptive_anchor_bolt_dimensions(0.5, 5.0).status == ComplianceStatus.FAIL

    assert (
        validate_prescriptive_anchor_bolt_layout(
            spacing_in=72.0,
            end_distance_in=6.0,
            bolts_per_plate_piece=2,
            stories_supported=2,
        ).status
        == ComplianceStatus.PASS
    )
    # 72 in fails for 3-story or braced wall (max 48 in)
    assert (
        validate_prescriptive_anchor_bolt_layout(
            spacing_in=72.0,
            end_distance_in=6.0,
            bolts_per_plate_piece=2,
            stories_supported=3,
        ).status
        == ComplianceStatus.FAIL
    )
    assert (
        validate_prescriptive_anchor_bolt_layout(
            spacing_in=48.0,
            end_distance_in=6.0,
            bolts_per_plate_piece=2,
            is_braced_wall=True,
        ).status
        == ComplianceStatus.PASS
    )
    # End distance outside 4-12 in, < 2 bolts/piece, or not middle third
    assert validate_prescriptive_anchor_bolt_layout(48.0, 3.0, 2).status == ComplianceStatus.FAIL
    assert validate_prescriptive_anchor_bolt_layout(48.0, 14.0, 2).status == ComplianceStatus.FAIL
    assert validate_prescriptive_anchor_bolt_layout(48.0, 6.0, 1).status == ComplianceStatus.FAIL
    assert validate_prescriptive_anchor_bolt_layout(48.0, 6.0, 2, in_middle_third=False).status == ComplianceStatus.FAIL

    # Seismic plate washers
    assert validate_prescriptive_seismic_plate_washer("C").status == ComplianceStatus.NOT_APPLICABLE
    assert (
        validate_prescriptive_seismic_plate_washer("D1", washer_width_in=3.0, washer_thickness_in=0.229).status
        == ComplianceStatus.PASS
    )
    assert (
        validate_prescriptive_seismic_plate_washer("D2", washer_width_in=2.5, washer_thickness_in=0.229).status
        == ComplianceStatus.FAIL
    )
    assert (
        validate_prescriptive_seismic_plate_washer("D", washer_width_in=3.0, washer_thickness_in=0.125).status
        == ComplianceStatus.FAIL
    )
    assert validate_prescriptive_seismic_plate_washer("D0").status == ComplianceStatus.FAIL

    with pytest.raises(ValueError):
        get_max_prescriptive_anchor_bolt_spacing_in(stories_supported=0)
    with pytest.raises(ValueError, match="Unknown seismic design category"):
        validate_prescriptive_seismic_plate_washer("X")
