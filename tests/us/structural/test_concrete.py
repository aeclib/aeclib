import math

import pytest

from aeclib.core import ComplianceStatus
from aeclib.us.structural.concrete import (
    ConcreteCoverExposure,
    ConcreteElementExposure,
    WeatheringExposure,
    calculate_development_length,
    calculate_hooked_development_length,
    calculate_one_way_shear_capacity,
    calculate_required_flexural_steel_area,
    calculate_two_way_shear_capacity,
    get_min_concrete_cover_in,
    get_min_concrete_strength_psi,
    validate_concrete_cover,
    validate_concrete_strength,
    validate_minimum_reinforcement,
    validate_prescriptive_monolithic_footing_rebar,
)


def test_calculate_one_way_shear_capacity():
    # Example: f'c = 3000 psi, b = 12 in, d = 10 in
    # Vc = 2 * sqrt(3000) * 12 * 10 = 13145.34 lb
    # phi*Vc = 0.75 * 13145.34 / 1000 = 9.859 kips
    phi_vc = calculate_one_way_shear_capacity(
        concrete_strength_psi=3000.0,
        width_in=12.0,
        effective_depth_in=10.0,
    )
    assert math.isclose(phi_vc, 9.859, rel_tol=0.01)


def test_calculate_two_way_shear_capacity():
    # Example: f'c = 3000 psi, interior column 12x12, d = 10
    # b0 = 2*(12+10) + 2*(12+10) = 88 in
    # v_c limit will be Eq (c): 4 * sqrt(3000) = 219.089 psi
    # Vc = 219.089 * 88 * 10 = 192798 lb
    # phi*Vc = 0.75 * 192798 / 1000 = 144.598 kips
    phi_vc = calculate_two_way_shear_capacity(
        concrete_strength_psi=3000.0,
        column_width_in=12.0,
        column_length_in=12.0,
        effective_depth_in=10.0,
        column_type="interior",
    )
    assert math.isclose(phi_vc, 144.599, rel_tol=0.01)

    # Example: Edge column
    # alpha_s = 30. Eq (b) might govern if b0 is large.
    phi_vc_edge = calculate_two_way_shear_capacity(
        concrete_strength_psi=3000.0,
        column_width_in=12.0,
        column_length_in=12.0,
        effective_depth_in=10.0,
        column_type="edge",
    )
    # The equation still safely computes a capacity.
    assert phi_vc_edge > 0.0


def test_calculate_required_flexural_steel_area():
    # Example: Mu = 100 kip-ft, f'c = 3000, fy = 60000, b = 12, d = 10
    # Returns approximately 3.27 sq in
    ast = calculate_required_flexural_steel_area(
        factored_moment_kip_ft=100.0,
        concrete_strength_psi=3000.0,
        steel_yield_strength_psi=60000.0,
        width_in=12.0,
        effective_depth_in=10.0,
    )
    assert math.isclose(ast, 3.27, rel_tol=0.05)

    # Zero or negative moment should require zero flexural steel
    assert calculate_required_flexural_steel_area(-10.0, 3000, 60000, 12, 10) == 0.0

    # Very massive moment beyond section capacity
    # Causes math domain error internally (sqrt of negative) or handled gracefully
    ast_huge = calculate_required_flexural_steel_area(
        factored_moment_kip_ft=10000.0,
        concrete_strength_psi=3000.0,
        steel_yield_strength_psi=60000.0,
        width_in=12.0,
        effective_depth_in=10.0,
    )
    # Based on function logic, if Rn is too large, it sets temp = 0.0 and returns max valid rho
    # rho_max = 0.85 * f'c / fy * (1 - 0) = 0.0425 -> As = 0.0425 * 12 * 10 = 5.1
    assert math.isclose(ast_huge, 5.1, rel_tol=0.01)


def test_validate_minimum_reinforcement():
    # Minimum ratio 0.0018 * 12 * 12 = 0.2592
    res_pass = validate_minimum_reinforcement(0.3, width_in=12.0, thickness_in=12.0)
    assert res_pass.status == ComplianceStatus.PASS
    assert bool(res_pass) is True

    res_fail = validate_minimum_reinforcement(0.2, width_in=12.0, thickness_in=12.0)
    assert res_fail.status == ComplianceStatus.FAIL
    assert bool(res_fail) is False
    assert "less than" in res_fail.message


def test_calculate_development_length():
    # #5 bar, fy=60ksi, f'c=3ksi. Eq <= 6
    # ld = (60000 / (25 * sqrt(3000))) * 0.625 = 27.38 inches
    ld_5 = calculate_development_length(
        bar_size=5,
        steel_yield_strength_psi=60000.0,
        concrete_strength_psi=3000.0,
    )
    assert math.isclose(ld_5, 27.38, rel_tol=0.01)

    # #8 bar, fy=60ksi, f'c=3ksi. Eq > 6
    # ld = (60000 / (20 * sqrt(3000))) * 1.0 = 54.77 inches
    ld_8 = calculate_development_length(
        bar_size=8,
        steel_yield_strength_psi=60000.0,
        concrete_strength_psi=3000.0,
    )
    assert math.isclose(ld_8, 54.77, rel_tol=0.01)

    # Check top bar multiplier
    ld_5_top = calculate_development_length(
        bar_size=5,
        steel_yield_strength_psi=60000.0,
        concrete_strength_psi=3000.0,
        is_top_bar=True,
    )
    assert math.isclose(ld_5_top, 27.38 * 1.3, rel_tol=0.01)

    # Check max modifier limit (1.7)
    ld_5_max = calculate_development_length(
        bar_size=5,
        steel_yield_strength_psi=60000.0,
        concrete_strength_psi=3000.0,
        is_top_bar=True,  # 1.3
        is_epoxy_coated=True,  # 1.2
    )
    # 1.3 * 1.2 = 1.56, which is <= 1.7, so 1.56 is used.
    assert math.isclose(ld_5_max, 27.38 * 1.56, rel_tol=0.01)

    # Unsupported bar
    with pytest.raises(ValueError, match="Unsupported bar size"):
        calculate_development_length(2, 60000, 3000)


def test_calculate_hooked_development_length():
    # #5 bar, fy=60ksi, f'c=3ksi. psi_e = 1.0
    # l_dh = (0.02 * 1.0 * 60000 / sqrt(3000)) * 0.625 = 13.69 inches
    ldh_5 = calculate_hooked_development_length(
        bar_size=5,
        steel_yield_strength_psi=60000.0,
        concrete_strength_psi=3000.0,
    )
    assert math.isclose(ldh_5, 13.69, rel_tol=0.01)

    # #5 bar, fy=60ksi, f'c=3ksi, epoxy coated. psi_e = 1.2
    # l_dh = 13.69 * 1.2 = 16.43 inches
    ldh_5_epoxy = calculate_hooked_development_length(
        bar_size=5,
        steel_yield_strength_psi=60000.0,
        concrete_strength_psi=3000.0,
        is_epoxy_coated=True,
    )
    assert math.isclose(ldh_5_epoxy, 16.43, rel_tol=0.01)

    # #3 bar, fy=40ksi, f'c=8ksi. psi_e = 1.0
    # Basic l_dh = (0.02 * 1.0 * 40000 / sqrt(8000)) * 0.375 = 3.35 inches
    # Absolute minimum controls: 6.0 inches (since 8 * d_b = 3.0 inches)
    ldh_3_min = calculate_hooked_development_length(
        bar_size=3,
        steel_yield_strength_psi=40000.0,
        concrete_strength_psi=8000.0,
    )
    assert math.isclose(ldh_3_min, 6.0, rel_tol=0.01)

    # Unsupported bar size
    with pytest.raises(ValueError, match="Unsupported bar size"):
        calculate_hooked_development_length(2, 60000, 3000)


def test_concrete_cover():
    assert get_min_concrete_cover_in(ConcreteCoverExposure.CAST_AGAINST_EARTH) == 3.0
    assert get_min_concrete_cover_in(ConcreteCoverExposure.EXPOSED_TO_EARTH_OR_WEATHER_NO6_PLUS) == 2.0
    assert get_min_concrete_cover_in(ConcreteCoverExposure.EXPOSED_TO_EARTH_OR_WEATHER_NO5_OR_SMALLER) == 1.5

    with pytest.raises(ValueError, match="Unknown concrete cover exposure"):
        get_min_concrete_cover_in("invalid")

    assert validate_concrete_cover(3.0).status == ComplianceStatus.PASS
    assert validate_concrete_cover(2.5).status == ComplianceStatus.FAIL
    assert (
        validate_concrete_cover(2.0, exposure=ConcreteCoverExposure.EXPOSED_TO_EARTH_OR_WEATHER_NO6_PLUS).status
        == ComplianceStatus.PASS
    )


def test_concrete_strength_commercial_vs_residential():
    # Moderate foundation: 3000 psi commercial baseline vs 2500 psi residential
    assert (
        get_min_concrete_strength_psi(
            weathering=WeatheringExposure.MODERATE,
            element_exposure=ConcreteElementExposure.FOUNDATION_NOT_EXPOSED,
            is_residential=False,
        )
        == 3000.0
    )
    assert (
        get_min_concrete_strength_psi(
            weathering=WeatheringExposure.MODERATE,
            element_exposure=ConcreteElementExposure.FOUNDATION_NOT_EXPOSED,
            is_residential=True,
        )
        == 2500.0
    )

    # 2500 psi fails commercial moderate foundation, passes residential moderate foundation
    assert (
        validate_concrete_strength(
            2500.0,
            weathering=WeatheringExposure.MODERATE,
            element_exposure=ConcreteElementExposure.FOUNDATION_NOT_EXPOSED,
            is_residential=False,
        ).status
        == ComplianceStatus.FAIL
    )
    assert (
        validate_concrete_strength(
            2500.0,
            weathering=WeatheringExposure.MODERATE,
            element_exposure=ConcreteElementExposure.FOUNDATION_NOT_EXPOSED,
            is_residential=True,
        ).status
        == ComplianceStatus.PASS
    )

    # Severe exterior slab: 5000 psi commercial vs 3500 psi residential
    assert (
        get_min_concrete_strength_psi(
            weathering=WeatheringExposure.SEVERE,
            element_exposure=ConcreteElementExposure.EXTERIOR_SLAB_OR_GARAGE,
            is_residential=False,
        )
        == 5000.0
    )
    assert (
        get_min_concrete_strength_psi(
            weathering=WeatheringExposure.SEVERE,
            element_exposure=ConcreteElementExposure.EXTERIOR_SLAB_OR_GARAGE,
            is_residential=True,
        )
        == 3500.0
    )

    with pytest.raises(ValueError, match="Unknown concrete element exposure"):
        get_min_concrete_strength_psi(element_exposure="invalid")

    with pytest.raises(ValueError, match="Unknown weathering exposure"):
        get_min_concrete_strength_psi(weathering="invalid")


def test_prescriptive_monolithic_footing_rebar():
    # SDC A-C not applicable
    assert validate_prescriptive_monolithic_footing_rebar("B").status == ComplianceStatus.NOT_APPLICABLE
    assert validate_prescriptive_monolithic_footing_rebar("C").status == ComplianceStatus.NOT_APPLICABLE

    # SDC D0-D2 / D-F option 1: 1-#4 top and 1-#4 bottom
    assert (
        validate_prescriptive_monolithic_footing_rebar(
            "D1",
            top_bar_count=1,
            top_bar_size=4,
            bottom_bar_count=1,
            bottom_bar_size=4,
        ).status
        == ComplianceStatus.PASS
    )

    # Option 2: 1-#5 or 2-#4 in middle third
    assert (
        validate_prescriptive_monolithic_footing_rebar("D2", middle_third_bar_count=1, middle_third_bar_size=5).status
        == ComplianceStatus.PASS
    )
    assert (
        validate_prescriptive_monolithic_footing_rebar("D", middle_third_bar_count=2, middle_third_bar_size=4).status
        == ComplianceStatus.PASS
    )

    # Insufficient reinforcement in SDC D0
    assert (
        validate_prescriptive_monolithic_footing_rebar(
            "D0",
            top_bar_count=1,
            top_bar_size=3,
            bottom_bar_count=1,
            bottom_bar_size=4,
        ).status
        == ComplianceStatus.FAIL
    )
    assert (
        validate_prescriptive_monolithic_footing_rebar("D1", middle_third_bar_count=1, middle_third_bar_size=4).status
        == ComplianceStatus.FAIL
    )

    with pytest.raises(ValueError, match="Unknown seismic design category"):
        validate_prescriptive_monolithic_footing_rebar("Z")

    with pytest.raises(ValueError, match="Unsupported bar size"):
        validate_prescriptive_monolithic_footing_rebar("D1", top_bar_count=1, top_bar_size=2)
