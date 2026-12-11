import re

import pytest

from aeclib.us.structural import AsceEdition
from aeclib.us.structural.wind import (
    ENVELOPE_MIN_ROOF_PRESSURE_PSF,
    ENVELOPE_MIN_WALL_PRESSURE_PSF,
    EnclosureClassification,
    EnvelopeLoadCase,
    ExposureCategory,
    WindProcedure,
    calc_end_zone_width_a,
    calc_envelope_pressures,
    calc_kz,
    calc_qz,
    check_envelope_torsional_exemption,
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
    r1 = calc_end_zone_width_a(least_horizontal_dim_ft=60.0, mean_roof_height_ft=25.0)
    assert r1["a_ft"] == 6.0
    assert r1["two_a_ft"] == 12.0

    # Controlled by 0.40 * h (0.40 * 15 = 6.0 < 0.10 * 100 = 10.0, and >= 0.04 * 100 = 4.0)
    r2 = calc_end_zone_width_a(least_horizontal_dim_ft=100.0, mean_roof_height_ft=15.0)
    assert r2["a_ft"] == 6.0

    # Controlled by 0.04 * least_dim lower bound (0.40 * 15 = 6.0 < 0.04 * 200 = 8.0)
    r3 = calc_end_zone_width_a(least_horizontal_dim_ft=200.0, mean_roof_height_ft=15.0)
    assert r3["a_ft"] == 8.0

    # Controlled by 3.0 ft absolute floor
    r4 = calc_end_zone_width_a(least_horizontal_dim_ft=20.0, mean_roof_height_ft=10.0)
    assert r4["a_ft"] == 3.0
    assert r4["two_a_ft"] == 6.0


def test_get_envelope_gcpf_case_a_and_b():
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
        least_horizontal_dim_ft=40.0,
        enclosure_classification=EnclosureClassification.ENCLOSED,
    )
    assert ok["eligible"] is True
    assert ok["reasons"] == []

    too_tall = validate_envelope_eligibility(65.0, 100.0)
    assert too_tall["eligible"] is False
    assert len(too_tall["reasons"]) == 1

    slender = validate_envelope_eligibility(35.0, 30.0)
    assert slender["eligible"] is False

    open_bldg = validate_envelope_eligibility(20.0, 40.0, enclosure_classification="open")
    assert open_bldg["eligible"] is False

    po_legacy = validate_envelope_eligibility(
        20.0,
        40.0,
        enclosure_classification="partially_open",
        edition="asce7_10",
    )
    assert any(a["code"] == "partially_open_legacy_edition" for a in po_legacy["advisories"])

    # Verify runtime strings do not embed code section/table identifiers
    code_ref_pattern = re.compile(r"\b(?:ASCE|IBC|Section|Sec\.|Table|Fig\.|Figure)\s*\d", re.IGNORECASE)
    for msg in too_tall["reasons"] + slender["reasons"] + open_bldg["reasons"]:
        assert not code_ref_pattern.search(msg)
    for adv in po_legacy["advisories"]:
        assert not code_ref_pattern.search(adv["message"])


def test_calc_envelope_pressures_and_minimum_constants():
    assert ENVELOPE_MIN_WALL_PRESSURE_PSF == 16.0
    assert ENVELOPE_MIN_ROOF_PRESSURE_PSF == 8.0

    p_a = calc_envelope_pressures(q_h_psf=30.0, roof_pitch_deg=0.0, load_case="A", load_factor=1.0)
    assert p_a["wall_net_end_zone_psf"] == pytest.approx(30.0 * (0.61 - (-0.43)), abs=1e-3)
    assert p_a["wall_net_interior_zone_psf"] == pytest.approx(30.0 * (0.40 - (-0.29)), abs=1e-3)
    assert p_a["zones"]["1"]["with_pos_gcpi_psf"] == pytest.approx(30.0 * (0.40 - 0.18), abs=0.05)
    assert p_a["zones"]["1"]["with_neg_gcpi_psf"] == pytest.approx(30.0 * (0.40 + 0.18), abs=0.05)

    p_b_asd = calc_envelope_pressures(q_h_psf=30.0, roof_pitch_deg=20.0, load_case="B", load_factor=0.6)
    assert p_b_asd["wall_zones"] == {
        "windward_interior": "5",
        "leeward_interior": "6",
        "windward_end": "5E",
        "leeward_end": "6E",
    }
    assert p_b_asd["wall_net_end_zone_psf"] == pytest.approx(30.0 * (0.61 - (-0.43)) * 0.6, abs=1e-3)


def test_check_envelope_torsional_exemption():
    exempt_1s = check_envelope_torsional_exemption(story_count=1, mean_roof_height_ft=25.0)
    assert exempt_1s["required"] is False
    assert exempt_1s["exemption_reason"] is not None

    exempt_2s_lf = check_envelope_torsional_exemption(
        story_count=2, mean_roof_height_ft=28.0, is_light_frame_or_flexible_diaphragm=True
    )
    assert exempt_2s_lf["required"] is False

    req_3s = check_envelope_torsional_exemption(story_count=3, mean_roof_height_ft=38.0)
    assert req_3s["required"] is True
    assert req_3s["exemption_reason"] is None
    assert req_3s["reduction_factor"] == 0.25
