import pytest

from aeclib.us.common import IbcEdition
from aeclib.us.common import RiskCategory as CommonRiskCategory
from aeclib.us.structural import (
    IBC_TO_ASCE_EDITION,
    AsceEdition,
    resolve_asce_edition,
)
from aeclib.us.structural.wind import (
    ExposureCategory,
    RoofType,
    calc_directional_level_forces,
    calc_directional_pressures,
    calc_directional_roof_thrust,
    calc_ke,
    calc_kz,
    calc_mean_roof_height,
    calc_qz,
    calc_wind_level_loads,
    get_roof_cp,
    get_wall_cp,
)
from aeclib.us.structural.wind import RiskCategory as WindRiskCategory


def test_shared_editions_and_risk_category():
    assert CommonRiskCategory is WindRiskCategory
    assert IBC_TO_ASCE_EDITION[IbcEdition.IBC_2015] == AsceEdition.ASCE_7_10
    assert IBC_TO_ASCE_EDITION[IbcEdition.IBC_2018] == AsceEdition.ASCE_7_16
    assert IBC_TO_ASCE_EDITION[IbcEdition.IBC_2021] == AsceEdition.ASCE_7_16
    assert IBC_TO_ASCE_EDITION[IbcEdition.IBC_2024] == AsceEdition.ASCE_7_22

    assert resolve_asce_edition(None) == AsceEdition.ASCE_7_22
    assert resolve_asce_edition(IbcEdition.IBC_2015) == AsceEdition.ASCE_7_10
    assert resolve_asce_edition("ibc2015") == AsceEdition.ASCE_7_10
    assert resolve_asce_edition("IBC-2018") == AsceEdition.ASCE_7_16
    assert resolve_asce_edition("ibc2021") == AsceEdition.ASCE_7_16
    assert resolve_asce_edition("ibc2024") == AsceEdition.ASCE_7_22
    assert resolve_asce_edition("asce7-16") == AsceEdition.ASCE_7_16

    with pytest.raises(ValueError):
        resolve_asce_edition("asce7_05")


@pytest.mark.parametrize(
    "height_ft,exposure,edition,expected_kz",
    [
        # ASCE 7-10 / 7-16 Table 26.10-1 benchmarks
        (10.0, ExposureCategory.B, AsceEdition.ASCE_7_16, 0.5747),
        (15.0, ExposureCategory.B, AsceEdition.ASCE_7_16, 0.5747),
        (30.0, ExposureCategory.B, AsceEdition.ASCE_7_16, 0.7006),
        (100.0, ExposureCategory.B, AsceEdition.ASCE_7_16, 0.9881),
        (15.0, ExposureCategory.C, AsceEdition.ASCE_7_16, 0.8489),
        (30.0, ExposureCategory.C, AsceEdition.ASCE_7_16, 0.9823),
        (15.0, ExposureCategory.D, AsceEdition.ASCE_7_16, 1.0302),
        # ASCE 7-22 Table 26.10-1 / Table 26.11-1 recalibrated benchmarks
        (15.0, ExposureCategory.B, AsceEdition.ASCE_7_22, 0.5729),
        (30.0, ExposureCategory.B, AsceEdition.ASCE_7_22, 0.6892),
        (100.0, ExposureCategory.B, AsceEdition.ASCE_7_22, 0.9501),
        (15.0, ExposureCategory.C, AsceEdition.ASCE_7_22, 0.8518),
        (33.0, ExposureCategory.C, AsceEdition.ASCE_7_22, 1.0001),
        (15.0, ExposureCategory.D, AsceEdition.ASCE_7_22, 1.0346),
    ],
)
def test_calc_kz_by_edition(height_ft, exposure, edition, expected_kz):
    res = calc_kz(height_ft, exposure, edition=edition)
    assert res["value"] == pytest.approx(expected_kz, abs=1e-3)


def test_calc_ke_edition_difference():
    # ASCE 7-10 has no elevation reduction factor (K_e = 1.0)
    ke_10 = calc_ke(5000.0, conservative=False, edition="ibc2015")
    ke_16 = calc_ke(5000.0, conservative=False, edition="ibc2018")
    ke_22 = calc_ke(5000.0, conservative=False, edition="ibc2024")
    assert ke_10["value"] == 1.0
    assert ke_16["value"] == pytest.approx(0.8344, abs=1e-4)
    assert ke_22["value"] == pytest.approx(0.8344, abs=1e-4)


def test_calc_qz_equation():
    # V=115 mph, z=30 ft, Exposure C, ASCE 7-16: 0.00256 * 0.9823 * 1.0 * 0.85 * 1.0 * 115^2
    res = calc_qz(115.0, 30.0, "C", k_d=0.85, k_zt=1.0, k_e=1.0, edition="asce7_16")
    expected = 0.00256 * 0.9823 * 1.0 * 0.85 * 1.0 * (115.0 ** 2)
    assert res["q_z_psf"] == pytest.approx(expected, abs=0.05)


def test_wall_cp_interpolation():
    assert get_wall_cp(40.0, 40.0)["leeward"] == -0.5
    assert get_wall_cp(60.0, 40.0)["leeward"] == pytest.approx(-0.4, abs=1e-4)
    assert get_wall_cp(80.0, 40.0)["leeward"] == -0.3
    assert get_wall_cp(120.0, 40.0)["leeward"] == pytest.approx(-0.25, abs=1e-4)
    assert get_wall_cp(200.0, 40.0)["leeward"] == -0.2
    assert get_wall_cp(40.0, 40.0)["windward"] == 0.8
    assert get_wall_cp(40.0, 40.0)["side"] == -0.7


def test_roof_cp_normal_and_flat():
    flat = get_roof_cp(30.0, 60.0, roof_pitch_deg=0.0, wind_normal_to_ridge=True)
    assert flat["mode"] == "parallel_or_flat"
    assert len(flat["zones"]) == 4
    assert flat["zones"][0]["cp_neg"] == pytest.approx(-0.9, abs=1e-4)

    gable = get_roof_cp(30.0, 60.0, roof_pitch_deg=20.0, wind_normal_to_ridge=True)
    assert gable["mode"] == "normal_to_ridge"
    assert gable["windward_neg"] == pytest.approx(-0.4, abs=1e-4)
    assert gable["windward_pos"] == pytest.approx(0.0, abs=1e-4)
    assert gable["leeward"] == pytest.approx(-0.6, abs=1e-4)


def test_calc_mean_roof_height_threshold():
    low_slope = calc_mean_roof_height(20.0, RoofType.GABLE, roof_pitch_deg=8.0, slope_run_ft=20.0)
    assert low_slope["mean_roof_height_ft"] == 20.0

    steep = calc_mean_roof_height(20.0, RoofType.GABLE, roof_pitch_deg=25.0, slope_run_ft=20.0)
    assert steep["mean_roof_height_ft"] == pytest.approx(20.0 + 0.5 * 20.0 * 0.46630766, abs=1e-3)


def test_calc_wind_level_loads_base_shear_reconciliation():
    res = calc_wind_level_loads(
        story_heights_ft=[12.0, 10.0, 10.0],
        length_parallel_ft=60.0,
        width_perpendicular_ft=40.0,
        basic_wind_speed_mph=115.0,
        exposure_category="C",
        roof_type=RoofType.GABLE,
        roof_pitch_deg=20.0,
        edition="ibc2024",
        load_factor=1.0,
    )
    assert len(res["levels"]) == 3
    sum_levels = round(sum(lvl["force_kips"] for lvl in res["levels"]), 4)
    assert res["base_shear_kips"] == sum_levels
    assert res["base_shear_kips"] > 0
    assert res["ground_tributary"]["force_kips"] > 0

    for lvl in res["levels"]:
        expected_plf = (lvl["force_kips"] * 1000.0) / 40.0
        assert lvl["line_load_plf"] == pytest.approx(expected_plf, abs=0.2)


def test_calc_wind_level_loads_asd_vs_lrfd_and_editions():
    common = dict(
        story_heights_ft=[14.0, 11.0, 11.0, 11.0, 11.0, 11.0],
        length_parallel_ft=80.0,
        width_perpendicular_ft=50.0,
        basic_wind_speed_mph=120.0,
        exposure_category="B",
        roof_type=RoofType.FLAT,
        parapet_height_ft=3.5,
        elevation_ft=5000.0,
        conservative_ke=False,
    )
    res_10 = calc_wind_level_loads(**common, edition="ibc2015", load_factor=1.0)
    res_16 = calc_wind_level_loads(**common, edition="ibc2018", load_factor=1.0)
    res_22 = calc_wind_level_loads(**common, edition="ibc2024", load_factor=1.0)
    res_22_asd = calc_wind_level_loads(**common, edition="ibc2024", load_factor=0.6)

    # At 5000 ft elevation, ASCE 7-10 has K_e=1.0 while 7-16 reduces K_e (~0.8344)
    assert res_10["base_shear_kips"] > res_16["base_shear_kips"]
    # For Exposure B at 69 ft height, ASCE 7-22 K_z is slightly lower than ASCE 7-16 K_z
    assert res_16["base_shear_kips"] > res_22["base_shear_kips"]
    # ASD 0.6W scales linearly relative to LRFD 1.0W
    assert res_22_asd["base_shear_kips"] == pytest.approx(0.6 * res_22["base_shear_kips"], abs=0.01)


def test_calc_wind_advisories():
    res = calc_wind_level_loads(
        story_heights_ft=[15.0] * 7,  # 105 ft > 100 ft
        length_parallel_ft=60.0,
        width_perpendicular_ft=40.0,
        basic_wind_speed_mph=115.0,
        exposure_category="C",
        risk_category="III",
        edition="ibc2024",
    )
    codes = {a["code"] for a in res["advisories"]}
    assert "height_over_100ft" in codes
    assert "tornado_load_check" in codes


def test_directional_atomic_primitives():
    # Standalone directional pressures
    press = calc_directional_pressures(
        q_h_psf=30.0,
        length_parallel_ft=60.0,
        width_perpendicular_ft=40.0,
        mean_roof_height_ft=30.0,
        roof_pitch_deg=20.0,
        gust_factor=0.85,
        load_factor=1.0,
    )
    assert press["windward_psf"] == pytest.approx(30.0 * 0.85 * 0.8, abs=1e-4)
    assert press["leeward_psf"] == pytest.approx(30.0 * 0.85 * -0.4, abs=1e-4)
    assert press["side_psf"] == pytest.approx(30.0 * 0.85 * -0.7, abs=1e-4)
    assert press["internal_pos_psf"] == pytest.approx(30.0 * 0.18, abs=1e-4)

    # Standalone sloped-roof horizontal thrust (gable vs flat)
    thrust = calc_directional_roof_thrust(
        q_h_psf=30.0,
        roof_rise_ft=10.0,
        mean_roof_height_ft=30.0,
        length_parallel_ft=60.0,
        width_perpendicular_ft=40.0,
        roof_type=RoofType.GABLE,
        roof_pitch_deg=20.0,
    )
    # At h/L=0.5, theta=20: windward_pos=0.0, leeward=-0.6 -> net=+0.6 -> 30*0.85*0.6 = 15.3 psf * 10 ft = 153 plf
    assert thrust["governing_lateral_psf"] == pytest.approx(15.3, abs=1e-3)
    assert thrust["line_load_plf"] == pytest.approx(153.0, abs=1e-2)
    assert thrust["total_force_kips"] == pytest.approx(6.12, abs=1e-3)

    flat_thrust = calc_directional_roof_thrust(
        q_h_psf=30.0,
        roof_rise_ft=0.0,
        mean_roof_height_ft=30.0,
        length_parallel_ft=60.0,
        width_perpendicular_ft=40.0,
        roof_type=RoofType.FLAT,
    )
    assert flat_thrust["line_load_plf"] == 0.0

    # Standalone story force integration
    lvl = calc_directional_level_forces(
        story_heights_ft=[12.0, 10.0, 10.0],
        width_perpendicular_ft=40.0,
        basic_wind_speed_mph=115.0,
        exposure_category="C",
        q_h_psf=30.0,
        leeward_cp=-0.4,
        edition="ibc2024",
    )
    assert len(lvl["levels"]) == 3
    assert lvl["base_shear_kips"] == round(sum(item["force_kips"] for item in lvl["levels"]), 4)


def test_directional_consumer_schema_and_benchmark_regression():
    res = calc_wind_level_loads(
        story_heights_ft=[12.0, 10.0, 10.0],
        length_parallel_ft=60.0,
        width_perpendicular_ft=40.0,
        basic_wind_speed_mph=115.0,
        exposure_category="C",
        roof_type=RoofType.GABLE,
        roof_pitch_deg=20.0,
        parapet_height_ft=3.0,
        edition="ibc2024",
        load_factor=0.6,
    )
    assert sorted(res.keys()) == [
        "advisories",
        "base_shear_kips",
        "base_shear_plf",
        "criteria",
        "edition",
        "geometry",
        "ground_tributary",
        "gust_factor",
        "k_h",
        "levels",
        "load_factor",
        "pressure_profile",
        "procedure",
        "q_h_psf",
        "roof_cp",
        "surface_pressures",
        "wall_cp",
    ]
    assert sorted(res["levels"][0].keys()) == [
        "elevation_ft",
        "force_kips",
        "k_z",
        "label",
        "leeward_psf",
        "level",
        "line_load_plf",
        "q_z_psf",
        "tributary_bottom_ft",
        "tributary_top_ft",
        "windward_psf",
    ]
    assert sorted(res["surface_pressures"].keys()) == [
        "internal_neg_psf",
        "internal_pos_psf",
        "leeward_psf",
        "parapet_net_psf",
        "roof_leeward_psf",
        "roof_windward_neg_psf",
        "roof_windward_pos_psf",
        "side_psf",
        "windward_at_eave_psf",
    ]
    assert res["base_shear_kips"] == pytest.approx(26.1751, abs=1e-4)
    assert res["base_shear_plf"] == pytest.approx(654.38, abs=0.02)
    assert res["ground_tributary"] == {"z_top_ft": 6.0, "line_load_plf": 96.1, "force_kips": 3.844}
