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
    calc_directional_pressures,
    calc_ke,
    calc_kz,
    calc_mean_roof_height,
    calc_parapet_wind_pressures,
    calc_qz,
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


def test_calc_qz_equation_and_editions():
    # V=115 mph, z=30 ft, Exposure C, ASCE 7-16: 0.00256 * 0.9823 * 1.0 * 0.85 * 1.0 * 115^2
    res = calc_qz(115.0, 30.0, "C", k_d=0.85, k_zt=1.0, k_e=1.0, edition="asce7_16")
    expected = 0.00256 * 0.9823 * 1.0 * 0.85 * 1.0 * (115.0 ** 2)
    assert res["q_z_psf"] == pytest.approx(expected, abs=0.05)

    # ASCE 7-10 forces K_e = 1.0 even when a reduced K_e is passed
    q_10 = calc_qz(120.0, 60.0, "B", k_e=0.8344, edition="ibc2015")
    q_16 = calc_qz(120.0, 60.0, "B", k_e=0.8344, edition="ibc2018")
    q_22 = calc_qz(120.0, 60.0, "B", k_e=0.8344, edition="ibc2024")
    assert q_10["k_e"] == 1.0
    assert q_10["q_z_psf"] > q_16["q_z_psf"] > q_22["q_z_psf"]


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
    low_slope = calc_mean_roof_height(eave_height_ft=20.0, roof_pitch_deg=8.0, roof_rise_ft=2.8108)
    assert low_slope["mean_roof_height_ft"] == 20.0

    steep = calc_mean_roof_height(eave_height_ft=20.0, roof_pitch_deg=25.0, roof_rise_ft=9.3262)
    assert steep["mean_roof_height_ft"] == pytest.approx(20.0 + 0.5 * 9.3262, abs=1e-3)
    assert steep["ridge_height_ft"] == pytest.approx(29.3262, abs=1e-3)


def test_calc_parapet_wind_pressures():
    res = calc_parapet_wind_pressures(q_p_psf=30.0, load_factor=1.0)
    assert res["windward_psf"] == pytest.approx(45.0, abs=1e-4)
    assert res["leeward_psf"] == pytest.approx(-30.0, abs=1e-4)
    assert res["net_lateral_psf"] == pytest.approx(75.0, abs=1e-4)

    res_asd = calc_parapet_wind_pressures(q_p_psf=30.0, load_factor=0.6)
    assert res_asd["net_lateral_psf"] == pytest.approx(45.0, abs=1e-4)

    zero = calc_parapet_wind_pressures(q_p_psf=0.0)
    assert zero["net_lateral_psf"] == 0.0


def test_calc_directional_pressures():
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
    assert press["internal_neg_psf"] == pytest.approx(30.0 * -0.18, abs=1e-4)

    press_asd = calc_directional_pressures(
        q_h_psf=30.0,
        length_parallel_ft=60.0,
        width_perpendicular_ft=40.0,
        mean_roof_height_ft=30.0,
        roof_pitch_deg=20.0,
        gust_factor=0.85,
        load_factor=0.6,
    )
    assert press_asd["windward_psf"] == pytest.approx(0.6 * press["windward_psf"], abs=1e-3)
    assert press_asd["leeward_psf"] == pytest.approx(0.6 * press["leeward_psf"], abs=1e-3)
