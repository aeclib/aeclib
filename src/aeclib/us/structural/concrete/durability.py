from __future__ import annotations

from enum import Enum
from typing import Dict

from aeclib.core import ComplianceResult, ComplianceStatus


class ConcreteCoverExposure(str, Enum):
    """Concrete exposure categories governing minimum specified reinforcement cover."""

    CAST_AGAINST_EARTH = "cast_against_earth"
    EXPOSED_TO_EARTH_OR_WEATHER_NO6_PLUS = "exposed_to_earth_or_weather_no6_plus"
    EXPOSED_TO_EARTH_OR_WEATHER_NO5_OR_SMALLER = "exposed_to_earth_or_weather_no5_or_smaller"
    NOT_EXPOSED_SLAB_WALL_JOIST_NO11_OR_SMALLER = "not_exposed_slab_wall_joist_no11_or_smaller"
    NOT_EXPOSED_BEAM_COLUMN = "not_exposed_beam_column"


class WeatheringExposure(str, Enum):
    """Regional freeze-thaw / weathering severity classification."""

    NEGLIGIBLE = "negligible"
    MODERATE = "moderate"
    SEVERE = "severe"


class ConcreteElementExposure(str, Enum):
    """Location and weather exposure category for structural concrete elements."""

    FOUNDATION_NOT_EXPOSED = "foundation_not_exposed"
    VERTICAL_EXPOSED_TO_WEATHER = "vertical_exposed_to_weather"
    EXTERIOR_SLAB_OR_GARAGE = "exterior_slab_or_garage"


# Minimum specified concrete cover in inches (ACI 318-19 Table 20.5.1.3.1; IRC 2024 R403.1.3.5.3)
MIN_CONCRETE_COVER_IN: Dict[ConcreteCoverExposure, float] = {
    ConcreteCoverExposure.CAST_AGAINST_EARTH: 3.0,
    ConcreteCoverExposure.EXPOSED_TO_EARTH_OR_WEATHER_NO6_PLUS: 2.0,
    ConcreteCoverExposure.EXPOSED_TO_EARTH_OR_WEATHER_NO5_OR_SMALLER: 1.5,
    ConcreteCoverExposure.NOT_EXPOSED_SLAB_WALL_JOIST_NO11_OR_SMALLER: 0.75,
    ConcreteCoverExposure.NOT_EXPOSED_BEAM_COLUMN: 1.5,
}

# Minimum specified 28-day compressive strength f'c (psi) — IBC/ACI 318 baseline
# Derived from ACI 318-19 Table 19.3.2.1 (F0/F1/F2/F3 exposure tiers)
MIN_CONCRETE_STRENGTH_COMMERCIAL_PSI: Dict[ConcreteElementExposure, Dict[WeatheringExposure, float]] = {
    ConcreteElementExposure.FOUNDATION_NOT_EXPOSED: {
        WeatheringExposure.NEGLIGIBLE: 2500.0,
        WeatheringExposure.MODERATE: 3000.0,
        WeatheringExposure.SEVERE: 3500.0,
    },
    ConcreteElementExposure.VERTICAL_EXPOSED_TO_WEATHER: {
        WeatheringExposure.NEGLIGIBLE: 2500.0,
        WeatheringExposure.MODERATE: 3500.0,
        WeatheringExposure.SEVERE: 4500.0,
    },
    ConcreteElementExposure.EXTERIOR_SLAB_OR_GARAGE: {
        WeatheringExposure.NEGLIGIBLE: 2500.0,
        WeatheringExposure.MODERATE: 4500.0,
        WeatheringExposure.SEVERE: 5000.0,
    },
}

# Minimum specified 28-day compressive strength f'c (psi) — Residential baseline
# IRC 2024 Table R402.2
MIN_CONCRETE_STRENGTH_RESIDENTIAL_PSI: Dict[ConcreteElementExposure, Dict[WeatheringExposure, float]] = {
    ConcreteElementExposure.FOUNDATION_NOT_EXPOSED: {
        WeatheringExposure.NEGLIGIBLE: 2500.0,
        WeatheringExposure.MODERATE: 2500.0,
        WeatheringExposure.SEVERE: 2500.0,
    },
    ConcreteElementExposure.VERTICAL_EXPOSED_TO_WEATHER: {
        WeatheringExposure.NEGLIGIBLE: 2500.0,
        WeatheringExposure.MODERATE: 3000.0,
        WeatheringExposure.SEVERE: 3000.0,
    },
    ConcreteElementExposure.EXTERIOR_SLAB_OR_GARAGE: {
        WeatheringExposure.NEGLIGIBLE: 2500.0,
        WeatheringExposure.MODERATE: 3000.0,
        WeatheringExposure.SEVERE: 3500.0,
    },
}


def get_min_concrete_cover_in(exposure: ConcreteCoverExposure) -> float:
    """
    Retrieve the minimum specified concrete cover (in inches) for cast-in-place reinforcement.

    Applicable to:
    - ACI 318-19 Table 20.5.1.3.1
    - IBC 2024 Section 1901.2
    - IRC 2024 Section R403.1.3.5.3

    Args:
        exposure: Concrete exposure condition for the reinforcement.

    Returns:
        Minimum required clear cover in inches.
    """
    if exposure not in MIN_CONCRETE_COVER_IN:
        raise ValueError(f"Unknown concrete cover exposure: {exposure}")
    return MIN_CONCRETE_COVER_IN[exposure]


def validate_concrete_cover(
    clear_cover_in: float,
    exposure: ConcreteCoverExposure = ConcreteCoverExposure.CAST_AGAINST_EARTH,
) -> ComplianceResult:
    """
    Validate specified clear concrete cover over reinforcing steel against minimum cover limits.

    Applicable to:
    - ACI 318-19 Table 20.5.1.3.1
    - IBC 2024 Section 1901.2
    - IRC 2024 Section R403.1.3.5.3

    Args:
        clear_cover_in: Specified clear concrete cover in inches.
        exposure: Concrete exposure condition (defaults to cast against earth).

    Returns:
        ComplianceResult (PASS or FAIL).
    """
    min_cover = get_min_concrete_cover_in(exposure)
    if clear_cover_in < min_cover:
        return ComplianceResult(
            status=ComplianceStatus.FAIL,
            message=(
                f"[FAIL] Concrete clear cover of {clear_cover_in} in is less than the minimum "
                f"required {min_cover} in for exposure '{exposure}'."
            ),
        )
    return ComplianceResult(status=ComplianceStatus.PASS)


def get_min_concrete_strength_psi(
    weathering: WeatheringExposure = WeatheringExposure.MODERATE,
    element_exposure: ConcreteElementExposure = ConcreteElementExposure.FOUNDATION_NOT_EXPOSED,
    is_residential: bool = False,
) -> float:
    """
    Retrieve the minimum specified 28-day concrete compressive strength f'c (in psi).

    Applicable to:
    - IBC 2024 Section 1904
    - ACI 318-19 Table 19.3.2.1
    - IRC 2024 Section R402.2, Table R402.2

    Args:
        weathering: Regional weathering / freeze-thaw severity.
        element_exposure: Structural element weather exposure category.
        is_residential: When True, applies less stringent residential concrete strength thresholds.

    Returns:
        Minimum specified compressive strength in psi.
    """
    table = MIN_CONCRETE_STRENGTH_RESIDENTIAL_PSI if is_residential else MIN_CONCRETE_STRENGTH_COMMERCIAL_PSI
    if element_exposure not in table:
        raise ValueError(f"Unknown concrete element exposure: {element_exposure}")
    weathering_map = table[element_exposure]
    if weathering not in weathering_map:
        raise ValueError(f"Unknown weathering exposure: {weathering}")
    return weathering_map[weathering]


def validate_concrete_strength(
    concrete_strength_psi: float,
    weathering: WeatheringExposure = WeatheringExposure.MODERATE,
    element_exposure: ConcreteElementExposure = ConcreteElementExposure.FOUNDATION_NOT_EXPOSED,
    is_residential: bool = False,
) -> ComplianceResult:
    """
    Validate specified 28-day concrete compressive strength f'c against minimum durability limits.

    Applicable to:
    - IBC 2024 Section 1904
    - ACI 318-19 Table 19.3.2.1
    - IRC 2024 Section R402.2, Table R402.2

    Args:
        concrete_strength_psi: Specified 28-day concrete compressive strength (f'c) in psi.
        weathering: Regional weathering / freeze-thaw severity.
        element_exposure: Structural element weather exposure category.
        is_residential: When True, applies less stringent residential concrete strength thresholds.

    Returns:
        ComplianceResult (PASS or FAIL).
    """
    min_fc = get_min_concrete_strength_psi(
        weathering=weathering,
        element_exposure=element_exposure,
        is_residential=is_residential,
    )
    if concrete_strength_psi < min_fc:
        return ComplianceResult(
            status=ComplianceStatus.FAIL,
            message=(
                f"[FAIL] Concrete strength of {concrete_strength_psi} psi is less than the minimum "
                f"required {min_fc} psi."
            ),
        )
    return ComplianceResult(status=ComplianceStatus.PASS)
