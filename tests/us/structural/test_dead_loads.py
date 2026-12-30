import pytest

from aeclib.us.structural.dead_loads import (
    MATERIAL_DEAD_LOADS,
    DeadLoadBasis,
    DeadLoadMaterial,
    get_material_dead_load,
    sum_dead_loads,
    validate_dead_load_material,
)


def test_all_enum_materials_have_table_entries():
    for mat in DeadLoadMaterial:
        assert mat in MATERIAL_DEAD_LOADS
        entry = MATERIAL_DEAD_LOADS[mat]
        assert entry["unit_psf"] > 0
        assert isinstance(entry["basis"], DeadLoadBasis)
        assert "ASCE 7-22 Table C3.1-1a" in str(entry["code_ref"])


def test_validate_dead_load_material():
    assert validate_dead_load_material(DeadLoadMaterial.ASPHALT_SHINGLES) == DeadLoadMaterial.ASPHALT_SHINGLES
    assert validate_dead_load_material("asphalt-shingles") == DeadLoadMaterial.ASPHALT_SHINGLES
    assert validate_dead_load_material("  CORRUGATED METAL SHEET ") == DeadLoadMaterial.CORRUGATED_METAL_SHEET

    with pytest.raises(ValueError, match="Invalid dead load material"):
        validate_dead_load_material("unobtanium_roof")


@pytest.mark.parametrize(
    "material,thickness_in,expected_psf",
    [
        (DeadLoadMaterial.ASPHALT_SHINGLES, None, 2.0),
        (DeadLoadMaterial.CORRUGATED_METAL_SHEET, None, 2.0),
        (DeadLoadMaterial.CLAY_TILE_ROMAN, None, 12.0),
        (DeadLoadMaterial.EXTERIOR_STUCCO_7_8_IN, None, 10.0),
        (DeadLoadMaterial.CMU_8_IN_105_PCF_GROUT_32OC, None, 52.0),
        (DeadLoadMaterial.PLYWOOD_PER_EIGHTH_IN, 0.5, 1.6),
        (DeadLoadMaterial.PLYWOOD_PER_EIGHTH_IN, 0.625, 2.0),
        (DeadLoadMaterial.GYPSUM_BOARD_PER_EIGHTH_IN, 0.5, 2.2),
        (DeadLoadMaterial.GYPSUM_BOARD_PER_EIGHTH_IN, 0.625, 2.75),
        (DeadLoadMaterial.LIGHTWEIGHT_CONCRETE_FILL_PER_IN, 1.5, 12.0),
        (DeadLoadMaterial.NORMAL_WEIGHT_CONCRETE_PER_IN, 6.0, 75.0),
        ("insulation_fibrous_glass_per_in", 3.5, 3.85),
    ],
)
def test_get_material_dead_load(material, thickness_in, expected_psf):
    res = get_material_dead_load(material, thickness_in=thickness_in)
    assert res["psf"] == pytest.approx(expected_psf)
    assert res["thickness_in"] == thickness_in
    assert "ASCE 7-22 Table C3.1-1a" in res["code_ref"]


def test_get_material_dead_load_validation_errors():
    with pytest.raises(ValueError, match="fixed psf entry"):
        get_material_dead_load(DeadLoadMaterial.ASPHALT_SHINGLES, thickness_in=0.5)

    with pytest.raises(ValueError, match="requires a positive thickness_in"):
        get_material_dead_load(DeadLoadMaterial.PLYWOOD_PER_EIGHTH_IN)

    with pytest.raises(ValueError, match="requires a positive thickness_in"):
        get_material_dead_load(DeadLoadMaterial.NORMAL_WEIGHT_CONCRETE_PER_IN)

    with pytest.raises(ValueError, match="thickness_in must be positive"):
        get_material_dead_load(DeadLoadMaterial.GYPSUM_BOARD_PER_EIGHTH_IN, thickness_in=0.0)

    with pytest.raises(ValueError, match="thickness_in must be positive"):
        get_material_dead_load(DeadLoadMaterial.LIGHTWEIGHT_CONCRETE_FILL_PER_IN, thickness_in=-1.0)


def test_sum_dead_loads_mixed_table_and_custom():
    res = sum_dead_loads(
        [
            {"material": DeadLoadMaterial.CORRUGATED_METAL_SHEET, "label": "standing_seam_metal"},
            {"material": DeadLoadMaterial.PLYWOOD_PER_EIGHTH_IN, "thickness_in": 0.625, "label": "sheathing_5_8_in"},
            {"material": DeadLoadMaterial.GYPSUM_BOARD_PER_EIGHTH_IN, "thickness_in": 0.625, "label": "gypsum_5_8_in"},
            {"label": "solar_pv_allowance", "psf": 3.0, "code_ref": "IRC 2024 Sec. R301.4 (solar PV)"},
        ]
    )
    assert res["total_psf"] == pytest.approx(9.75)
    assert len(res["components"]) == 4
    assert res["components"][0]["label"] == "standing_seam_metal"
    assert res["components"][1]["psf"] == pytest.approx(2.0)
    assert res["components"][2]["psf"] == pytest.approx(2.75)
    assert res["components"][3]["psf"] == pytest.approx(3.0)
    assert len(res["code_refs"]) == 4


def test_sum_dead_loads_deduplicates_refs_and_validates():
    res = sum_dead_loads(
        [
            {"material": DeadLoadMaterial.GYPSUM_BOARD_PER_EIGHTH_IN, "thickness_in": 0.5, "label": "interior_gyp"},
            {"material": DeadLoadMaterial.GYPSUM_BOARD_PER_EIGHTH_IN, "thickness_in": 0.5, "label": "exterior_gyp"},
        ]
    )
    assert res["total_psf"] == pytest.approx(4.4)
    assert len(res["code_refs"]) == 1

    with pytest.raises(ValueError, match="non-negative"):
        sum_dead_loads([{"label": "bad", "psf": -1.0}])

    with pytest.raises(ValueError, match="must contain 'material' or 'psf'"):
        sum_dead_loads([{"label": "missing_value"}])
