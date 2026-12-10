import pytest

from aeclib.us.common import IbcEdition
from aeclib.us.structural import AsceEdition, resolve_asce_edition
from aeclib.us.structural.seismic import (
    LfrsType,
    SeismicSiteClass,
    calc_approx_period,
    calc_cs,
    calc_design_spectrum,
    calc_seismic_base_shear,
    calc_seismic_level_loads,
    calc_seismic_vertical_distribution,
    calc_seismic_weights,
    calc_vertical_exponent_k,
    get_fa,
    get_fv,
    get_seismic_design_category,
    get_seismic_importance_factor,
    validate_site_class,
)


def test_validate_seismic_edition_and_site_class():
    assert resolve_asce_edition(IbcEdition.IBC_2015) == AsceEdition.ASCE_7_10
    assert resolve_asce_edition("ibc2018") == AsceEdition.ASCE_7_16
    assert resolve_asce_edition("ibc2021") == AsceEdition.ASCE_7_16
    assert resolve_asce_edition("ibc2024") == AsceEdition.ASCE_7_22

    # Intermediate site class CD maps conservatively to D in ASCE 7-16, stays CD in ASCE 7-22
    req16, eff16, mapped16 = validate_site_class("CD", edition=IbcEdition.IBC_2018)
    assert req16 == SeismicSiteClass.CD
    assert eff16 == SeismicSiteClass.D
    assert mapped16 is True

    req22, eff22, mapped22 = validate_site_class("CD", edition=IbcEdition.IBC_2024)
    assert req22 == SeismicSiteClass.CD
    assert eff22 == SeismicSiteClass.CD
    assert mapped22 is False


def test_site_coefficients_edition_differences():
    # Site Class B: ASCE 7-10 uses F_a=1.0, F_v=1.0; ASCE 7-16 uses F_a=0.9, F_v=0.8
    assert get_fa(1.0, "B", edition="asce7_10")["value"] == 1.0
    assert get_fa(1.0, "B", edition="asce7_16")["value"] == 0.9
    assert get_fv(0.3, "B", edition="asce7_10")["value"] == 1.0
    assert get_fv(0.3, "B", edition="asce7_16")["value"] == 0.8

    # Site Class D at S_1=0.20: ASCE 7-10 F_v=2.0 vs ASCE 7-16 Supplement 1 F_v=2.2
    assert get_fv(0.2, "D", edition="asce7_10")["value"] == 2.0
    assert get_fv(0.2, "D", edition="asce7_16")["value"] == 2.2

    # ASCE 7-22 intermediate class CD lies midway between C and D
    fa_c = get_fa(0.5, "C", edition="asce7_22")["value"]
    fa_d = get_fa(0.5, "D", edition="asce7_22")["value"]
    fa_cd = get_fa(0.5, "CD", edition="asce7_22")["value"]
    assert fa_cd == pytest.approx(0.5 * (fa_c + fa_d), abs=1e-4)

    with pytest.raises(ValueError):
        get_fa(0.5, "F", edition="asce7_16")


def test_design_spectrum_mapped_and_direct():
    mapped = calc_design_spectrum(s_s=1.0, s_1=0.4, site_class="D", edition="asce7_16")
    # F_a=1.1 -> S_MS=1.1 -> S_DS=0.7333; F_v=1.9 -> S_M1=0.76 -> S_D1=0.5067
    assert mapped["s_ds"] == pytest.approx(1.1 * 2.0 / 3.0, abs=1e-4)
    assert mapped["s_d1"] == pytest.approx(0.76 * 2.0 / 3.0, abs=1e-4)
    assert any(a["code"] == "site_specific_ground_motion" for a in mapped["advisories"])

    direct = calc_design_spectrum(s_ds_override=0.95, s_d1_override=0.55, site_class="CD", edition="asce7_22")
    assert direct["input_mode"] == "direct"
    assert direct["s_ds"] == 0.95
    assert direct["s_d1"] == 0.55
    assert direct["f_a"] is None


def test_seismic_design_category_and_importance():
    assert get_seismic_importance_factor("II")["value"] == 1.0
    assert get_seismic_importance_factor("III")["value"] == 1.25
    assert get_seismic_importance_factor("IV")["value"] == 1.5

    assert get_seismic_design_category(0.10, 0.04, "II")["sdc"] == "A"
    assert get_seismic_design_category(0.25, 0.10, "II")["sdc"] == "B"
    assert get_seismic_design_category(0.45, 0.15, "II")["sdc"] == "C"
    assert get_seismic_design_category(0.75, 0.30, "II")["sdc"] == "D"
    assert get_seismic_design_category(0.75, 0.30, "II", s_1=0.80)["sdc"] == "E"
    assert get_seismic_design_category(0.75, 0.30, "IV", s_1=0.80)["sdc"] == "F"


def test_period_k_and_cs_bounds():
    ta = calc_approx_period(40.0, LfrsType.WOOD_SHEAR)
    assert ta["period_sec"] == pytest.approx(0.02 * (40.0 ** 0.75), abs=1e-4)

    assert calc_vertical_exponent_k(0.4) == 1.0
    assert calc_vertical_exponent_k(1.5) == 1.5
    assert calc_vertical_exponent_k(3.0) == 2.0

    # Short-period building governed by base C_s = S_DS / (R / I_e)
    cs_base = calc_cs(s_ds=0.8, s_d1=0.4, r_factor=6.5, importance_factor=1.0, period_sec=0.3)
    assert cs_base["governing"] == "base"
    assert cs_base["c_s"] == pytest.approx(0.8 / 6.5, abs=1e-5)

    # Longer-period building capped by C_s,max = S_D1 / (T * R / I_e)
    cs_cap = calc_cs(s_ds=0.8, s_d1=0.3, r_factor=6.5, importance_factor=1.0, period_sec=1.0)
    assert cs_cap["governing"] == "max_cap"
    assert cs_cap["c_s"] == pytest.approx(0.3 / 6.5, abs=1e-5)

    # Low seismic governed by minimum floor
    cs_min = calc_cs(s_ds=0.05, s_d1=0.02, r_factor=8.0, importance_factor=1.0, period_sec=0.5)
    assert cs_min["governing"] == "min_floor"
    assert cs_min["c_s"] == 0.01


def test_calc_seismic_level_loads_base_shear_reconciliation():
    res = calc_seismic_level_loads(
        story_heights_ft=[12.0, 10.0, 10.0],
        length_parallel_ft=60.0,
        width_perpendicular_ft=40.0,
        floor_dead_load_psf=25.0,
        roof_dead_load_psf=15.0,
        wall_dead_load_psf=15.0,
        s_s=1.0,
        s_1=0.4,
        site_class="D",
        risk_category="II",
        lfrs_type=LfrsType.WOOD_SHEAR,
        edition="ibc2024",
        load_factor=1.0,
    )

    assert len(res["levels"]) == 3
    sum_levels = round(sum(lvl["force_kips"] for lvl in res["levels"]), 4)
    assert res["base_shear_kips"] == sum_levels
    assert res["base_shear_kips"] == pytest.approx(res["unfactored_base_shear_kips"], abs=0.001)
    assert sum(lvl["c_vx"] for lvl in res["levels"]) == pytest.approx(1.0, abs=1e-5)

    # Across-width line load matches level force / width
    for lvl in res["levels"]:
        expected_plf = (lvl["force_kips"] * 1000.0) / 40.0
        assert lvl["line_load_plf"] == pytest.approx(expected_plf, abs=0.2)

    # ASD 0.7E scales linearly
    res_asd = calc_seismic_level_loads(
        story_heights_ft=[12.0, 10.0, 10.0],
        length_parallel_ft=60.0,
        width_perpendicular_ft=40.0,
        s_s=1.0,
        s_1=0.4,
        site_class="D",
        edition="ibc2024",
        load_factor=0.7,
    )
    assert res_asd["base_shear_kips"] == pytest.approx(0.7 * res["base_shear_kips"], abs=0.01)


def test_calc_seismic_level_loads_edition_diff():
    common = dict(
        story_heights_ft=[14.0, 11.0, 11.0, 11.0],
        length_parallel_ft=80.0,
        width_perpendicular_ft=50.0,
        s_s=0.90,
        s_1=0.35,
        site_class="B",
        lfrs_type=LfrsType.STEEL_SMF,
    )
    res_10 = calc_seismic_level_loads(**common, edition="ibc2015")
    res_16 = calc_seismic_level_loads(**common, edition="ibc2018")
    # Site Class B F_a/F_v dropped from 1.0 in ASCE 7-10 to 0.9/0.8 in ASCE 7-16
    assert res_10["base_shear_kips"] > res_16["base_shear_kips"]


def test_seismic_atomic_primitives():
    # Standalone seismic weight calculation
    w = calc_seismic_weights(
        story_heights_ft=[12.0, 10.0, 10.0],
        length_parallel_ft=60.0,
        width_perpendicular_ft=40.0,
        floor_dead_load_psf=25.0,
        roof_dead_load_psf=15.0,
        wall_dead_load_psf=15.0,
    )
    assert w["elevations_ft"] == [12.0, 22.0, 32.0]
    assert w["total_weight_kips"] == pytest.approx(234.0, abs=1e-4)

    # Standalone base shear V = C_s * W
    v = calc_seismic_base_shear(c_s=0.12, total_weight_kips=234.0, load_factor=0.7)
    assert v["unfactored_base_shear_kips"] == pytest.approx(28.08, abs=1e-4)
    assert v["factored_base_shear_kips"] == pytest.approx(19.656, abs=1e-4)

    # Standalone vertical distribution with and without building width
    dist = calc_seismic_vertical_distribution(
        story_weights_kips=[100.0, 100.0],
        elevations_ft=[10.0, 20.0],
        base_shear_kips=30.0,
        k_exponent=1.0,
    )
    assert dist["levels"][0]["c_vx"] == pytest.approx(1.0 / 3.0, abs=1e-5)
    assert dist["levels"][1]["c_vx"] == pytest.approx(2.0 / 3.0, abs=1e-5)
    assert dist["levels"][0]["force_kips"] == pytest.approx(10.0, abs=1e-4)
    assert dist["levels"][1]["force_kips"] == pytest.approx(20.0, abs=1e-4)
    assert "line_load_plf" not in dist["levels"][0]

    dist_w = calc_seismic_vertical_distribution(
        story_weights_kips=[100.0, 100.0],
        elevations_ft=[10.0, 20.0],
        base_shear_kips=30.0,
        k_exponent=1.0,
        width_perpendicular_ft=50.0,
    )
    assert dist_w["levels"][1]["line_load_plf"] == pytest.approx(400.0, abs=0.01)
    assert dist_w["base_shear_plf"] == pytest.approx(600.0, abs=0.01)


def test_seismic_consumer_schema_and_benchmark_regression():
    res = calc_seismic_level_loads(
        story_heights_ft=[12.0, 10.0, 10.0],
        length_parallel_ft=60.0,
        width_perpendicular_ft=40.0,
        s_s=1.0,
        s_1=0.4,
        site_class="D",
        lfrs_type=LfrsType.WOOD_SHEAR,
        edition="ibc2024",
        load_factor=0.7,
    )
    assert sorted(res.keys()) == [
        "advisories",
        "approx_period_sec",
        "base_shear_kips",
        "base_shear_plf",
        "cs",
        "edition",
        "importance_factor",
        "k_exponent",
        "levels",
        "lfrs_type",
        "load_factor",
        "period_sec",
        "r_factor",
        "risk_category",
        "sdc",
        "spectrum",
        "t_l_sec",
        "total_weight_kips",
        "unfactored_base_shear_kips",
    ]
    assert sorted(res["levels"][0].keys()) == [
        "c_vx",
        "elevation_ft",
        "force_kips",
        "label",
        "level",
        "line_load_plf",
        "weight_kips",
    ]
    assert res["base_shear_kips"] == pytest.approx(18.4791, abs=1e-4)
    assert res["base_shear_plf"] == pytest.approx(461.98, abs=0.02)
    assert res["total_weight_kips"] == pytest.approx(234.0, abs=1e-4)
