import pytest

from aeclib.us.structural.wind import (
    EnclosureClassification,
    ExposureCategory,
    RiskCategory,
    WindStructureType,
    build_wind_criteria,
    calc_ke,
    get_basic_wind_speed,
    get_exposure_category,
    get_gcpi,
    get_kd,
    get_kzt,
    validate_enclosure_classification,
    validate_exposure_category,
    validate_risk_category,
)


def test_validate_risk_category():
    assert validate_risk_category(RiskCategory.II) == RiskCategory.II
    assert validate_risk_category(" i ") == RiskCategory.I
    assert validate_risk_category("iv") == RiskCategory.IV

    with pytest.raises(ValueError):
        validate_risk_category("V")
    with pytest.raises(ValueError):
        validate_risk_category("2")


def test_validate_exposure_category():
    assert validate_exposure_category(ExposureCategory.B) == ExposureCategory.B
    assert validate_exposure_category(" c ") == ExposureCategory.C
    assert validate_exposure_category("d") == ExposureCategory.D

    with pytest.raises(ValueError):
        validate_exposure_category("A")


def test_validate_enclosure_classification():
    assert validate_enclosure_classification(EnclosureClassification.ENCLOSED) == EnclosureClassification.ENCLOSED
    assert (
        validate_enclosure_classification("Partially-Enclosed") == EnclosureClassification.PARTIALLY_ENCLOSED
    )
    assert validate_enclosure_classification("partially open") == EnclosureClassification.PARTIALLY_OPEN

    with pytest.raises(ValueError):
        validate_enclosure_classification("sealed")


@pytest.mark.parametrize(
    "structure_type,expected_kd",
    [
        (WindStructureType.BUILDINGS, 0.85),
        (WindStructureType.ARCHED_ROOFS, 0.85),
        (WindStructureType.CIRCULAR_DOMES, 1.00),
        (WindStructureType.CHIMNEYS_SQUARE, 0.90),
        (WindStructureType.CHIMNEYS_HEXAGONAL, 0.95),
        (WindStructureType.CHIMNEYS_OCTAGONAL, 1.00),
        (WindStructureType.CHIMNEYS_ROUND, 1.00),
        (WindStructureType.SOLID_FREESTANDING_WALLS_AND_SIGNS, 0.85),
        (WindStructureType.OPEN_SIGNS_AND_FRAMES, 0.85),
        (WindStructureType.TRUSSED_TOWERS_TRIANGULAR_SQUARE_RECTANGULAR, 0.85),
        (WindStructureType.TRUSSED_TOWERS_OTHER, 0.95),
    ],
)
def test_get_kd_values(structure_type, expected_kd):
    result = get_kd(structure_type)
    assert result["value"] == expected_kd
    assert result["structure_type"] == structure_type.value


def test_get_kd_string_and_invalid():
    assert get_kd("buildings")["value"] == 0.85
    assert get_kd("Circular-Domes")["value"] == 1.00

    with pytest.raises(ValueError):
        get_kd("unknown_structure")


@pytest.mark.parametrize(
    "elevation_ft,expected_ke",
    [
        (0.0, 1.0),
        (1000.0, 0.9644),
        (2000.0, 0.9302),
        (3000.0, 0.8971),
        (5000.0, 0.8344),
        (6000.0, 0.8048),
    ],
)
def test_calc_ke_elevation_curve(elevation_ft, expected_ke):
    result = calc_ke(elevation_ft, conservative=False)
    assert result["value"] == pytest.approx(expected_ke, abs=1e-4)
    assert result["elevation_ft"] == elevation_ft
    assert result["conservative"] is False


def test_calc_ke_conservative():
    result = calc_ke(5280.0, conservative=True)
    assert result["value"] == 1.0
    assert result["elevation_ft"] == 5280.0
    assert result["conservative"] is True

    # Elevation may be omitted when using conservative K_e
    omitted = calc_ke(None, conservative=True)
    assert omitted["value"] == 1.0
    assert omitted["elevation_ft"] is None

    with pytest.raises(ValueError):
        calc_ke(None, conservative=False)


@pytest.mark.parametrize(
    "enclosure,expected_pos,expected_neg",
    [
        (EnclosureClassification.OPEN, 0.0, 0.0),
        (EnclosureClassification.PARTIALLY_OPEN, 0.18, -0.18),
        (EnclosureClassification.ENCLOSED, 0.18, -0.18),
        (EnclosureClassification.PARTIALLY_ENCLOSED, 0.55, -0.55),
    ],
)
def test_get_gcpi(enclosure, expected_pos, expected_neg):
    result = get_gcpi(enclosure)
    assert result["positive"] == expected_pos
    assert result["negative"] == expected_neg
    assert result["enclosure_classification"] == enclosure.value


def test_build_wind_criteria_residential_default():
    result = build_wind_criteria(
        basic_wind_speed_mph=98.0,
        risk_category="II",
        exposure_category="B",
        elevation_ft=30.0,
        conservative_ke=True,
    )
    assert result == {
        "basic_wind_speed_mph": 98.0,
        "risk_category": "II",
        "exposure_category": "B",
        "site_elevation_ft": 30.0,
        "k_d": 0.85,
        "k_e": 1.0,
        "k_zt": 1.0,
        "enclosure_classification": "enclosed",
        "gc_pi_pos": 0.18,
        "gc_pi_neg": -0.18,
    }


def test_build_wind_criteria_non_conservative_and_topography():
    result = build_wind_criteria(
        basic_wind_speed_mph=115.0,
        risk_category=RiskCategory.III,
        exposure_category=ExposureCategory.C,
        enclosure_classification=EnclosureClassification.PARTIALLY_ENCLOSED,
        elevation_ft=5000.0,
        conservative_ke=False,
        k_zt=1.25,
    )
    assert result["k_e"] == pytest.approx(0.8344, abs=1e-4)
    assert result["k_zt"] == 1.25
    assert result["gc_pi_pos"] == 0.55
    assert result["gc_pi_neg"] == -0.55


def test_build_wind_criteria_partial_inputs_use_defaults():
    result = build_wind_criteria(
        basic_wind_speed_mph=98.0,
        exposure_category="B",
    )
    assert result == {
        "basic_wind_speed_mph": 98.0,
        "risk_category": "II",
        "exposure_category": "B",
        "site_elevation_ft": None,
        "k_d": 0.85,
        "k_e": 1.0,
        "k_zt": 1.0,
        "enclosure_classification": "enclosed",
        "gc_pi_pos": 0.18,
        "gc_pi_neg": -0.18,
    }


def test_build_wind_criteria_bounds():
    with pytest.raises(ValueError):
        build_wind_criteria(basic_wind_speed_mph=0.0, risk_category="II", exposure_category="B")

    with pytest.raises(ValueError):
        build_wind_criteria(basic_wind_speed_mph=-10.0, risk_category="II", exposure_category="B")

    with pytest.raises(ValueError):
        build_wind_criteria(basic_wind_speed_mph=100.0, risk_category="II", exposure_category="B", k_zt=0.95)

    with pytest.raises(ValueError):
        build_wind_criteria(basic_wind_speed_mph=100.0, exposure_category="B", conservative_ke=False)


def test_build_wind_criteria_topographic_sheltering():
    result = build_wind_criteria(
        basic_wind_speed_mph=105.0,
        exposure_category="B",
        k_zt=0.94,
        allow_topographic_sheltering=True,
    )
    assert result["k_zt"] == 0.94

    with pytest.raises(ValueError):
        build_wind_criteria(
            basic_wind_speed_mph=105.0,
            exposure_category="B",
            k_zt=0.85,
            allow_topographic_sheltering=True,
        )


@pytest.mark.parametrize(
    "lat,lon,expected_interp,expected_rounded_up",
    [
        (21.33162, -157.87052, 1.34, 1.4),  # Kalihi
        (21.3069, -157.8583, 1.19, 1.2),  # Downtown Honolulu
        (21.3972, -157.7394, 1.1, 1.1),  # Kailua (exact contour)
        (21.5928, -158.1034, 1.12, 1.2),  # Haleiwa
        (21.4022, -157.7945, 1.36, 1.4),  # Kaneohe
    ],
)
def test_get_kzt_honolulu_coordinates(lat, lon, expected_interp, expected_rounded_up):
    assert get_kzt(lat, lon) == pytest.approx(expected_interp, abs=1e-6)
    assert get_kzt(lat, lon, round_up=True) == pytest.approx(expected_rounded_up, abs=1e-6)


@pytest.mark.parametrize(
    "lat,lon,expected_exposure",
    [
        (21.33162, -157.87052, ExposureCategory.B),  # Kalihi
        (21.3972, -157.7394, ExposureCategory.C),  # Kailua (Coastal C -> C)
        (21.5928, -158.1034, ExposureCategory.D),  # Haleiwa
    ],
)
def test_get_exposure_category_honolulu_coordinates(lat, lon, expected_exposure):
    assert get_exposure_category(lat, lon) == expected_exposure


def test_coordinate_lookups_outside_supported_boundaries():
    # Unmapped mainland coordinate (Seattle, WA)
    assert get_kzt(47.6062, -122.3321) is None
    assert get_exposure_category(47.6062, -122.3321) is None
    assert get_basic_wind_speed(47.6062, -122.3321, risk_category="II") is None

    # Open ocean (nodata)
    assert get_kzt(21.20, -158.00) is None
    assert get_exposure_category(21.20, -158.00) is None
    assert get_basic_wind_speed(21.20, -158.00, risk_category="II") is None


@pytest.mark.parametrize(
    "lat,lon,expected_interp,expected_rounded_up",
    [
        (21.269810, -157.794517, 144.91, 150.0),  # 5066 Kilauea Ave (Kahala/Waialae)
        (21.33162, -157.87052, 141.0, 150.0),  # Kalihi
        (21.3069, -157.8583, 138.0, 140.0),  # Downtown Honolulu
        (21.3972, -157.7394, 130.0, 130.0),  # Kailua (exact contour)
        (21.5928, -158.1034, 132.0, 140.0),  # Haleiwa
        (21.4022, -157.7945, 151.67, 160.0),  # Kaneohe
    ],
)
def test_get_basic_wind_speed_honolulu_coordinates(lat, lon, expected_interp, expected_rounded_up):
    assert get_basic_wind_speed(lat, lon, risk_category="II") == pytest.approx(expected_interp, abs=1e-6)
    assert get_basic_wind_speed(lat, lon, risk_category=RiskCategory.II) == pytest.approx(expected_interp, abs=1e-6)
    assert get_basic_wind_speed(lat, lon, risk_category="ii", round_up=True) == pytest.approx(
        expected_rounded_up, abs=1e-6
    )


@pytest.mark.parametrize("bad_risk", ["I", "III", "IV", "2", 2, "V", "invalid"])
def test_get_basic_wind_speed_requires_risk_category_ii(bad_risk):
    with pytest.raises(ValueError):
        get_basic_wind_speed(21.33162, -157.87052, risk_category=bad_risk)
