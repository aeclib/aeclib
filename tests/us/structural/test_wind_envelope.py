import re

import pytest

from aeclib.us.structural import AsceEdition
from aeclib.us.structural.wind import (
    EnclosureClassification,
    EnvelopeLoadCase,
    ExposureCategory,
    RoofType,
    WindProcedure,
    calc_end_zone_width_a,
    calc_envelope_level_forces,
    calc_envelope_minimum_load,
    calc_envelope_pressures,
    calc_envelope_roof_thrust,
    calc_envelope_torsional_loads,
    calc_envelope_wind_loads,
    calc_kz,
    calc_parapet_wind_load,
    calc_qz,
    calc_wind_level_loads,
    get_envelope_gcpf,
    validate_envelope_eligibility,
    validate_envelope_load_case,
    validate_wind_procedure,
)


def test_validate_wind_procedure_and_load_case():
    assert validate_wind_procedure(WindProcedure.DIRECTIONAL) == WindProcedure.DIRECTIONAL
    assert validate_wind_procedure(" envelope ") == WindProcedure.ENVELOPE
    with pytest.raises(ValueError):
        validate_wind_procedure("simplified")

    assert validate_envelope_load_case(EnvelopeLoadCase.CASE_A) == EnvelopeLoadCase.CASE_A
    assert validate_envelope_load_case("a") == EnvelopeLoadCase.CASE_A
    assert validate_envelope_load_case("case_b") == EnvelopeLoadCase.CASE_B
    assert validate_envelope_load_case("Case A") == EnvelopeLoadCase.CASE_A
    with pytest.raises(ValueError):
        validate_envelope_load_case("C")


@pytest.mark.parametrize(
    "height_ft,exposure,edition,procedure,expected_kz,expected_eff_h",
    [
        # ASCE 7-10 & 7-16 Case 1 Exposure B uses 30 ft minimum height (K_h = 0.7006)
        (15.0, ExposureCategory.B, AsceEdition.ASCE_7_10, WindProcedure.ENVELOPE, 0.7006, 30.0),
        (20.0, ExposureCategory.B, AsceEdition.ASCE_7_16, WindProcedure.ENVELOPE, 0.7006, 30.0),
        (30.0, ExposureCategory.B, AsceEdition.ASCE_7_16, WindProcedure.ENVELOPE, 0.7006, 30.0),
        (40.0, ExposureCategory.B, AsceEdition.ASCE_7_16, WindProcedure.ENVELOPE, 0.7606, 40.0),
        # Directional Procedure still uses 15 ft minimum for Exposure B in ASCE 7-16
        (15.0, ExposureCategory.B, AsceEdition.ASCE_7_16, WindProcedure.DIRECTIONAL, 0.5747, 15.0),
        # ASCE 7-22 unified Table 26.10-1 uses 15 ft minimum for Exposure B under Envelope as well
        (15.0, ExposureCategory.B, AsceEdition.ASCE_7_22, WindProcedure.ENVELOPE, 0.5729, 15.0),
        # Exposures C and D remain at 15 ft minimum across all editions
        (15.0, ExposureCategory.C, AsceEdition.ASCE_7_16, WindProcedure.ENVELOPE, 0.8489, 15.0),
        (15.0, ExposureCategory.D, AsceEdition.ASCE_7_16, WindProcedure.ENVELOPE, 1.0302, 15.0),
    ],
)
def test_calc_kz_envelope_case1_by_edition(height_ft, exposure, edition, procedure, expected_kz, expected_eff_h):
    res = calc_kz(height_ft, exposure, edition=edition, procedure=procedure)
    assert res["value"] == pytest.approx(expected_kz, abs=1e-3)
    assert res["effective_height_ft"] == expected_eff_h
    assert res["procedure"] == procedure.value


def test_calc_qz_propagates_envelope_procedure():
    q_dir = calc_qz(115.0, 20.0, "B", edition="asce7_16", procedure="directional")
    q_env = calc_qz(115.0, 20.0, "B", edition="asce7_16", procedure="envelope")
    assert q_env["k_z"] == pytest.approx(0.7006, abs=1e-3)
    assert q_env["q_z_psf"] > q_dir["q_z_psf"]


def test_calc_end_zone_width_a_bounds():
    # Controlled by 0.10 * least_dim (0.10 * 60 = 6.0 < 0.40 * 25 = 10.0)
    r1 = calc_end_zone_width_a(length_parallel_ft=80.0, width_perpendicular_ft=60.0, mean_roof_height_ft=25.0)
    assert r1["a_ft"] == 6.0
    assert r1["two_a_ft"] == 12.0
    assert r1["end_zone_width_ft"] == 12.0
    assert r1["interior_zone_width_ft"] == 48.0

    # Controlled by 0.40 * h (0.40 * 15 = 6.0 < 0.10 * 100 = 10.0, and >= 0.04 * 100 = 4.0)
    r2 = calc_end_zone_width_a(length_parallel_ft=100.0, width_perpendicular_ft=100.0, mean_roof_height_ft=15.0)
    assert r2["a_ft"] == 6.0

    # Controlled by 0.04 * least_dim lower bound (0.40 * 15 = 6.0 < 0.04 * 200 = 8.0)
    r3 = calc_end_zone_width_a(length_parallel_ft=200.0, width_perpendicular_ft=250.0, mean_roof_height_ft=15.0)
    assert r3["a_ft"] == 8.0

    # Controlled by 3.0 ft absolute floor
    r4 = calc_end_zone_width_a(length_parallel_ft=20.0, width_perpendicular_ft=20.0, mean_roof_height_ft=10.0)
    assert r4["a_ft"] == 3.0

    # Narrow width where 2a > width_perpendicular_ft clamps end_zone_width to building width
    r5 = calc_end_zone_width_a(length_parallel_ft=40.0, width_perpendicular_ft=5.0, mean_roof_height_ft=10.0)
    assert r5["a_ft"] == 3.0
    assert r5["end_zone_width_ft"] == 5.0
    assert r5["interior_zone_width_ft"] == 0.0


def test_get_envelope_gcpf_case_a_and_b():
    # Case A exact breakpoints
    c0 = get_envelope_gcpf(0.0, "A")["zones"]
    c5 = get_envelope_gcpf(5.0, "A")["zones"]
    assert c0 == c5
    assert c0 == {
        "1": 0.40,
        "2": -0.69,
        "3": -0.37,
        "4": -0.29,
        "1E": 0.61,
        "2E": -1.07,
        "3E": -0.53,
        "4E": -0.43,
    }

    c20 = get_envelope_gcpf(20.0, "A")["zones"]
    assert c20["1"] == 0.53
    assert c20["2"] == -0.69
    assert c20["3"] == -0.48
    assert c20["4"] == -0.43
    assert c20["1E"] == 0.80
    assert c20["2E"] == -1.07

    # Midpoint linear interpolation at 12.5 deg (halfway between 5 and 20)
    c12_5 = get_envelope_gcpf(12.5, "A")["zones"]
    assert c12_5["1"] == pytest.approx(0.465, abs=1e-4)
    assert c12_5["3"] == pytest.approx(-0.425, abs=1e-4)
    assert c12_5["4"] == pytest.approx(-0.36, abs=1e-4)
    assert c12_5["1E"] == pytest.approx(0.705, abs=1e-4)

    # Midpoint linear interpolation at 25 deg (halfway between 20 and 30)
    c25 = get_envelope_gcpf(25.0, "A")["zones"]
    assert c25["2"] == pytest.approx(-0.24, abs=1e-4)
    assert c25["2E"] == pytest.approx(-0.40, abs=1e-4)

    # Flat plateau 30..45 deg
    c30 = get_envelope_gcpf(30.0, "A")["zones"]
    c45 = get_envelope_gcpf(45.0, "A")["zones"]
    assert c30 == c45
    assert c30["2"] == 0.21
    assert c30["2E"] == 0.27

    # Case B invariant across roof slope
    cb0 = get_envelope_gcpf(0.0, "B")["zones"]
    cb35 = get_envelope_gcpf(35.0, "B")["zones"]
    assert cb0 == cb35
    assert cb0["5"] == 0.40
    assert cb0["6"] == -0.29
    assert cb0["5E"] == 0.61
    assert cb0["6E"] == -0.43
    assert cb0["1"] == -0.45
    assert cb0["1E"] == -0.48

    with pytest.raises(ValueError):
        get_envelope_gcpf(95.0, "A")


def test_validate_envelope_eligibility():
    ok = validate_envelope_eligibility(
        mean_roof_height_ft=30.0,
        length_parallel_ft=60.0,
        width_perpendicular_ft=40.0,
        enclosure_classification=EnclosureClassification.ENCLOSED,
        roof_type=RoofType.GABLE,
    )
    assert ok["eligible"] is True
    assert ok["reasons"] == []

    too_tall = validate_envelope_eligibility(65.0, 100.0, 100.0)
    assert too_tall["eligible"] is False
    assert len(too_tall["reasons"]) == 1

    slender = validate_envelope_eligibility(35.0, 30.0, 80.0)
    assert slender["eligible"] is False

    open_bldg = validate_envelope_eligibility(20.0, 60.0, 40.0, enclosure_classification="open")
    assert open_bldg["eligible"] is False

    hip_bldg = validate_envelope_eligibility(20.0, 60.0, 40.0, roof_type=RoofType.HIP)
    assert hip_bldg["eligible"] is True
    assert any(a["code"] == "non_gable_roof_envelope" for a in hip_bldg["advisories"])

    po_legacy = validate_envelope_eligibility(
        20.0,
        60.0,
        40.0,
        enclosure_classification="partially_open",
        edition="asce7_10",
    )
    assert any(a["code"] == "partially_open_legacy_edition" for a in po_legacy["advisories"])


def test_calc_envelope_wind_loads_hand_verification_and_reconciliation():
    # Single-story flat-roof warehouse: h = 20 ft, L = 60 ft, B = 100 ft, V = 130 mph, Exp C, ASCE 7-22
    res = calc_envelope_wind_loads(
        story_heights_ft=[20.0],
        length_parallel_ft=60.0,
        width_perpendicular_ft=100.0,
        basic_wind_speed_mph=130.0,
        exposure_category="C",
        roof_type=RoofType.FLAT,
        edition="asce7_22",
        load_factor=1.0,
    )
    assert res["procedure"] == "envelope"
    assert res["load_case"] == "A"
    assert res["minimum_load_governs"] is False

    # Verify a = min(0.1*60, 0.4*20) = 6.0 ft -> 2a = 12 ft end zone, 88 ft interior zone
    assert res["geometry"]["a_ft"] == 6.0
    assert res["geometry"]["end_zone_width_ft"] == 12.0
    assert res["geometry"]["interior_zone_width_ft"] == 88.0

    q_h = res["q_h_psf"]
    # Roof level tributary height = 10 ft (upper half of 20 ft story)
    expected_end_plf = q_h * (0.61 - (-0.43)) * 10.0
    expected_int_plf = q_h * (0.40 - (-0.29)) * 10.0
    expected_v_kips = (expected_end_plf * 12.0 + expected_int_plf * 88.0) / 1000.0

    assert res["levels"][0]["end_zone_line_load_plf"] == pytest.approx(expected_end_plf, abs=0.05)
    assert res["levels"][0]["interior_zone_line_load_plf"] == pytest.approx(expected_int_plf, abs=0.05)
    assert res["base_shear_kips"] == pytest.approx(expected_v_kips, abs=0.01)
    assert res["base_shear_kips"] == round(sum(lvl["force_kips"] for lvl in res["levels"]), 4)
    # 1-story h <= 30 ft is exempt from torsional load cases
    assert res["torsional"]["required"] is False
    assert res["torsional"]["exemption_reason"] is not None

    # Verify combined internal pressure reporting on Zone 1 (GCpf=0.40, GCpi=+-0.18)
    z1 = res["zone_pressures"]["1"]
    assert z1["with_pos_gcpi_psf"] == pytest.approx(q_h * (0.40 - 0.18), abs=0.05)
    assert z1["with_neg_gcpi_psf"] == pytest.approx(q_h * (0.40 + 0.18), abs=0.05)


def test_calc_wind_level_loads_procedure_dispatch():
    common = dict(
        story_heights_ft=[12.0, 12.0],
        length_parallel_ft=60.0,
        width_perpendicular_ft=80.0,
        basic_wind_speed_mph=120.0,
        exposure_category="C",
        roof_type=RoofType.FLAT,
        edition="ibc2024",
    )
    res_dir = calc_wind_level_loads(**common, procedure="directional")
    res_env = calc_wind_level_loads(**common, procedure="envelope")
    res_env_direct = calc_envelope_wind_loads(**common)

    assert res_dir["procedure"] == "directional"
    assert res_env["procedure"] == "envelope"
    assert res_env == res_env_direct


def test_envelope_minimum_wind_load_governs_at_low_wind_speed():
    res = calc_envelope_wind_loads(
        story_heights_ft=[12.0, 12.0],
        length_parallel_ft=60.0,
        width_perpendicular_ft=80.0,
        basic_wind_speed_mph=85.0,
        exposure_category="B",
        roof_type=RoofType.FLAT,
        edition="asce7_22",
        load_factor=1.0,
    )
    assert res["minimum_load_governs"] is True
    assert res["minimum_base_shear_kips"] > res["calculated_base_shear_kips"]
    assert res["base_shear_kips"] == res["minimum_base_shear_kips"]
    # Elevated wall height = 18 ft (from 6 ft to 24 ft) * 80 ft width * 16 psf = 23.04 kips
    assert res["base_shear_kips"] == pytest.approx(18.0 * 80.0 * 16.0 / 1000.0, abs=0.01)
    assert any(a["code"] == "minimum_wind_load_governs" for a in res["advisories"])

    # Disabling minimum load returns calculated base shear
    res_no_min = calc_envelope_wind_loads(
        story_heights_ft=[12.0, 12.0],
        length_parallel_ft=60.0,
        width_perpendicular_ft=80.0,
        basic_wind_speed_mph=85.0,
        exposure_category="B",
        roof_type=RoofType.FLAT,
        edition="asce7_22",
        apply_minimum_load=False,
    )
    assert res_no_min["minimum_load_governs"] is False
    assert res_no_min["base_shear_kips"] == res_no_min["calculated_base_shear_kips"]


def test_envelope_sloped_roof_note6_and_case_b_gable():
    # At 20 deg gable, GCpf_2 (-0.69) - GCpf_3 (-0.48) < 0:
    # non-MRF neglects negative horizontal roof drag; MRF includes it (lower shear)
    common = dict(
        story_heights_ft=[16.0],
        length_parallel_ft=60.0,
        width_perpendicular_ft=80.0,
        basic_wind_speed_mph=140.0,
        exposure_category="C",
        roof_type=RoofType.GABLE,
        roof_pitch_deg=20.0,
        edition="asce7_22",
        apply_minimum_load=False,
    )
    non_mrf = calc_envelope_wind_loads(**common, is_moment_resisting_frame=False)
    mrf = calc_envelope_wind_loads(**common, is_moment_resisting_frame=True)
    assert non_mrf["base_shear_kips"] > mrf["base_shear_kips"]

    # At 35 deg gable, GCpf_2 (+0.21) - GCpf_3 (-0.43) = +0.64 > 0 -> adds positive roof shear
    steep = calc_envelope_wind_loads(
        story_heights_ft=[16.0],
        length_parallel_ft=60.0,
        width_perpendicular_ft=80.0,
        basic_wind_speed_mph=140.0,
        exposure_category="C",
        roof_type=RoofType.GABLE,
        roof_pitch_deg=35.0,
        edition="asce7_22",
        apply_minimum_load=False,
    )
    assert steep["base_shear_kips"] > non_mrf["base_shear_kips"]

    # Case B (wind parallel to ridge) includes gable triangle end-wall area above eave
    case_b_flat = calc_envelope_wind_loads(
        story_heights_ft=[16.0],
        length_parallel_ft=80.0,
        width_perpendicular_ft=60.0,
        basic_wind_speed_mph=140.0,
        exposure_category="C",
        roof_type=RoofType.FLAT,
        wind_normal_to_ridge=False,
        edition="asce7_22",
        apply_minimum_load=False,
    )
    case_b_gable = calc_envelope_wind_loads(
        story_heights_ft=[16.0],
        length_parallel_ft=80.0,
        width_perpendicular_ft=60.0,
        basic_wind_speed_mph=140.0,
        exposure_category="C",
        roof_type=RoofType.GABLE,
        roof_pitch_deg=20.0,
        wind_normal_to_ridge=False,
        edition="asce7_22",
        apply_minimum_load=False,
    )
    assert case_b_gable["load_case"] == "B"
    assert case_b_gable["base_shear_kips"] > case_b_flat["base_shear_kips"]


def test_envelope_torsional_and_editions_and_parapet():
    common = dict(
        story_heights_ft=[14.0, 12.0, 12.0],  # 3 stories, 38 ft -> torsional required
        length_parallel_ft=60.0,
        width_perpendicular_ft=80.0,
        basic_wind_speed_mph=130.0,
        exposure_category="B",
        roof_type=RoofType.FLAT,
        parapet_height_ft=3.0,
        elevation_ft=5000.0,
        conservative_ke=False,
        risk_category="III",
        apply_minimum_load=False,
    )
    res_10 = calc_envelope_wind_loads(**common, edition="ibc2015", load_factor=1.0)
    res_16 = calc_envelope_wind_loads(**common, edition="ibc2018", load_factor=1.0)
    res_22 = calc_envelope_wind_loads(**common, edition="ibc2024", load_factor=1.0)
    res_22_asd = calc_envelope_wind_loads(**common, edition="ibc2024", load_factor=0.6)

    # ASCE 7-10 has K_e=1.0 vs ASCE 7-16 reduced K_e (~0.8344)
    assert res_10["base_shear_kips"] > res_16["base_shear_kips"]
    # At h=38 ft Exposure B, ASCE 7-16 K_h > ASCE 7-22 K_h
    assert res_16["base_shear_kips"] > res_22["base_shear_kips"]
    # ASD 0.6W scales linearly
    assert res_22_asd["base_shear_kips"] == pytest.approx(0.6 * res_22["base_shear_kips"], abs=0.01)

    # Torsional checks for 3-story building
    assert res_22["torsional"]["required"] is True
    assert res_22["torsional"]["full_half_force_kips"] > res_22["torsional"]["reduced_half_force_kips"]
    assert res_22["torsional"]["total_torsional_base_shear_kips"] < res_22["base_shear_kips"]
    assert res_22["torsional"]["net_torsional_moment_kip_ft"] > 0

    # Two-story light-frame exemption
    two_story_lf = calc_envelope_wind_loads(
        story_heights_ft=[12.0, 12.0],
        length_parallel_ft=50.0,
        width_perpendicular_ft=60.0,
        basic_wind_speed_mph=120.0,
        exposure_category="C",
        is_light_frame_or_flexible_diaphragm=True,
    )
    assert two_story_lf["torsional"]["required"] is False

    # Tornado advisory in ASCE 7-22 Risk Category III
    assert any(a["code"] == "tornado_load_check" for a in res_22["advisories"])
    assert res_22["surface_pressures"]["parapet_net_psf"] > 0


def test_envelope_eligibility_enforcement_and_no_code_citations_in_runtime_strings():
    with pytest.raises(ValueError) as exc_info:
        calc_envelope_wind_loads(
            story_heights_ft=[15.0] * 5,  # 75 ft > 60 ft
            length_parallel_ft=80.0,
            width_perpendicular_ft=80.0,
            basic_wind_speed_mph=120.0,
            exposure_category="C",
        )
    err_msg = str(exc_info.value)
    assert not re.search(r"\b(ASCE|IBC|Table|Section|Fig\.?|Chapter)\b", err_msg, re.IGNORECASE)

    # Soft mode (enforce_eligibility=False) produces advisories without raising
    soft = calc_envelope_wind_loads(
        story_heights_ft=[15.0] * 5,
        length_parallel_ft=80.0,
        width_perpendicular_ft=80.0,
        basic_wind_speed_mph=120.0,
        exposure_category="C",
        roof_type=RoofType.HIP,
        enforce_eligibility=False,
    )
    assert soft["eligibility"]["eligible"] is False
    for adv in soft["advisories"]:
        assert not re.search(r"\b(ASCE|IBC|Table|Section|Fig\.?|Chapter)\b", adv["message"], re.IGNORECASE)


def test_atomic_parapet_and_envelope_primitives():
    # Standalone parapet calculation (shared by Directional & Envelope)
    parapet = calc_parapet_wind_load(q_p_psf=30.0, parapet_height_ft=4.0, load_factor=1.0)
    assert parapet["windward_psf"] == 45.0
    assert parapet["leeward_psf"] == -30.0
    assert parapet["net_lateral_psf"] == 75.0
    assert parapet["line_load_plf"] == 300.0
    assert calc_parapet_wind_load(30.0, 0.0)["line_load_plf"] == 0.0

    # Standalone zone pressures: p = q_h * [(GC_pf) - (GC_pi)]
    press = calc_envelope_pressures(q_h_psf=25.0, roof_pitch_deg=0.0, load_case="A", gc_pi_pos=0.18, gc_pi_neg=-0.18)
    assert press["zones"]["1"]["external_psf"] == pytest.approx(10.0, abs=0.01)
    assert press["zones"]["1"]["with_pos_gcpi_psf"] == pytest.approx(5.5, abs=0.01)
    assert press["zones"]["1"]["with_neg_gcpi_psf"] == pytest.approx(14.5, abs=0.01)
    assert press["wall_net_interior_zone_psf"] == pytest.approx(25.0 * (0.40 - (-0.29)), abs=1e-4)
    assert press["wall_net_end_zone_psf"] == pytest.approx(25.0 * (0.61 - (-0.43)), abs=1e-4)

    # Standalone roof thrust: 20 deg non-MRF clamped to 0, MRF negative, 35 deg positive
    thrust_20_non_mrf = calc_envelope_roof_thrust(
        q_h_psf=25.0,
        roof_rise_ft=10.0,
        width_perpendicular_ft=80.0,
        end_zone_width_ft=12.0,
        roof_type="gable",
        roof_pitch_deg=20.0,
        is_moment_resisting_frame=False,
    )
    assert thrust_20_non_mrf["total_force_kips"] == 0.0
    assert thrust_20_non_mrf["projected_vertical_area_ft2"] == 800.0

    thrust_20_mrf = calc_envelope_roof_thrust(
        q_h_psf=25.0,
        roof_rise_ft=10.0,
        width_perpendicular_ft=80.0,
        end_zone_width_ft=12.0,
        roof_type="gable",
        roof_pitch_deg=20.0,
        is_moment_resisting_frame=True,
    )
    assert thrust_20_mrf["total_force_kips"] < 0.0

    thrust_35 = calc_envelope_roof_thrust(
        q_h_psf=25.0,
        roof_rise_ft=10.0,
        width_perpendicular_ft=80.0,
        end_zone_width_ft=12.0,
        roof_type="gable",
        roof_pitch_deg=35.0,
    )
    assert thrust_35["end_zone_line_load_plf"] == pytest.approx(25.0 * (0.27 - (-0.53)) * 10.0, abs=0.05)
    assert thrust_35["interior_zone_line_load_plf"] == pytest.approx(25.0 * (0.21 - (-0.43)) * 10.0, abs=0.05)

    # Standalone minimum wind load (16 psf wall + 8 psf roof projection)
    min_load = calc_envelope_minimum_load(
        story_heights_ft=[12.0, 12.0],
        width_perpendicular_ft=80.0,
        roof_projected_area_ft2=400.0,
    )
    expected_min_kips = (18.0 * 80.0 * 16.0 + 400.0 * 8.0) / 1000.0
    assert min_load["base_shear_kips"] == pytest.approx(expected_min_kips, abs=1e-4)

    # Standalone story force distribution and torsional moment
    lvl_forces = calc_envelope_level_forces(
        story_heights_ft=[12.0, 12.0],
        width_perpendicular_ft=80.0,
        end_zone_width_ft=12.0,
        wall_net_end_zone_psf=30.0,
        wall_net_interior_zone_psf=20.0,
    )
    # Total elevated wall height = 18 ft: 12 ft * 30*18 + 68 ft * 20*18 = 6480 + 24480 = 30960 lb = 30.96 kips
    assert lvl_forces["base_shear_kips"] == pytest.approx(30.96, abs=1e-4)

    # Torsional uniform-load sanity check: exact moment = 0.09375 * w * W^2
    tors = calc_envelope_torsional_loads(
        width_perpendicular_ft=100.0,
        end_zone_width_ft=10.0,
        end_zone_total_plf=200.0,
        interior_zone_total_plf=200.0,
        story_count=3,
        mean_roof_height_ft=36.0,
    )
    assert tors["required"] is True
    assert tors["full_half_force_kips"] == pytest.approx(10.0, abs=1e-4)
    assert tors["reduced_half_force_kips"] == pytest.approx(2.5, abs=1e-4)
    assert tors["net_torsional_moment_kip_ft"] == pytest.approx(0.09375 * 200.0 * (100.0 ** 2) / 1000.0, abs=1e-4)
