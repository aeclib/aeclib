import pytest

from aeclib.us.structural.dead_loads import (
    ExteriorWallAssembly,
    FloorFraming,
    RoofCovering,
    RoofFraming,
    calc_floor_dead_load,
    calc_roof_dead_load,
    calc_wall_dead_load,
    get_dead_load_reference_note,
)


@pytest.mark.parametrize(
    "covering,framing,solar,expected_psf",
    [
        (RoofCovering.STANDING_SEAM_METAL, RoofFraming.PREFAB_TRUSSES_WITH_CEILING, False, 15.0),
        (RoofCovering.STANDING_SEAM_METAL, RoofFraming.PREFAB_TRUSSES_WITH_CEILING, True, 18.0),
        ("asphalt-shingle", "conventional_rafters_with_ceiling", False, 16.0),
        ("clay_or_concrete_tile", "exposed_rafters_vaulted", False, 20.0),
        ("membrane_flat", "exposed_rafters_vaulted", True, 17.0),
    ],
)
def test_calc_roof_dead_load(covering, framing, solar, expected_psf):
    res = calc_roof_dead_load(covering, framing, has_solar_pv=solar)
    assert res["psf"] == pytest.approx(expected_psf)
    assert sum(res["components"].values()) == pytest.approx(expected_psf)
    assert any("IRC 2024 Sec. R301.4" in ref for ref in res["code_refs"])
    assert any("ASCE 7-22 Table C3.1-1a" in ref for ref in res["code_refs"])
    if solar:
        assert res["solar_pv_psf"] == 3.0
        assert res["components"]["solar_pv_allowance"] == 3.0


def test_calc_roof_dead_load_additional_and_invalid():
    res = calc_roof_dead_load(additional_psf=2.5)
    assert res["psf"] == pytest.approx(17.5)
    assert res["components"]["additional_allowance"] == 2.5

    with pytest.raises(ValueError):
        calc_roof_dead_load("unknown_covering")
    with pytest.raises(ValueError):
        calc_roof_dead_load(roof_framing="unknown_framing")
    with pytest.raises(ValueError):
        calc_roof_dead_load(additional_psf=-1.0)


@pytest.mark.parametrize(
    "wall,expected_psf",
    [
        (ExteriorWallAssembly.WOOD_FRAME_SIDING_OR_EFS, 12.0),
        ("wood-frame-stucco", 18.0),
        (ExteriorWallAssembly.CMU_MASONRY, 55.0),
    ],
)
def test_calc_wall_dead_load(wall, expected_psf):
    res = calc_wall_dead_load(wall)
    assert res["psf"] == pytest.approx(expected_psf)
    assert sum(res["components"].values()) == pytest.approx(expected_psf)
    assert "IRC 2024 Sec. R301.4" in res["code_refs"][0]
    assert "ASCE 7-22 Table C3.1-1a" in res["code_refs"][0]


def test_calc_wall_dead_load_invalid():
    with pytest.raises(ValueError):
        calc_wall_dead_load("glass_curtain")
    with pytest.raises(ValueError):
        calc_wall_dead_load(additional_psf=-0.5)


@pytest.mark.parametrize(
    "floor,expected_psf",
    [
        (FloorFraming.WOOD_JOIST_OR_TRUSS, 15.0),
        ("wood_with_lightweight_concrete", 30.0),
        (FloorFraming.CONCRETE_SLAB, 75.0),
    ],
)
def test_calc_floor_dead_load(floor, expected_psf):
    res = calc_floor_dead_load(floor)
    assert res["psf"] == pytest.approx(expected_psf)
    assert sum(res["components"].values()) == pytest.approx(expected_psf)
    assert "IRC 2024 Sec. R301.4" in res["code_refs"][0]


def test_calc_floor_dead_load_invalid_and_reference_note():
    with pytest.raises(ValueError):
        calc_floor_dead_load("bamboo_deck")
    with pytest.raises(ValueError):
        calc_floor_dead_load(additional_psf=-2.0)

    note = get_dead_load_reference_note()
    assert note["primary_residential_ref"] == "IRC 2024 Section R301.4"
    assert note["material_weight_table_ref"] == "ASCE 7-22 Commentary Table C3.1-1a"
