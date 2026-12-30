import pytest

from aeclib.core import ComplianceStatus
from aeclib.us.structural.wood import AwpaUseCategory, validate_sill_plate_decay_protection


def test_validate_sill_plate_decay_protection():
    # Not bearing on earth-contact concrete -> NOT_APPLICABLE
    assert (
        validate_sill_plate_decay_protection(
            resting_on_earth_contact_concrete=False,
            is_preservative_treated=False,
        ).status
        == ComplianceStatus.NOT_APPLICABLE
    )

    # Preservative-treated sill plate passes
    assert (
        validate_sill_plate_decay_protection(
            resting_on_earth_contact_concrete=True,
            is_preservative_treated=True,
        ).status
        == ComplianceStatus.PASS
    )
    assert (
        validate_sill_plate_decay_protection(
            resting_on_earth_contact_concrete=True,
            is_preservative_treated=True,
            awpa_use_category=AwpaUseCategory.UC4A,
        ).status
        == ComplianceStatus.PASS
    )
    assert (
        validate_sill_plate_decay_protection(
            resting_on_earth_contact_concrete=True,
            is_preservative_treated=True,
            awpa_use_category=AwpaUseCategory.UC2,
        ).status
        == ComplianceStatus.PASS
    )

    # Naturally durable heartwood passes without preservative treatment
    assert (
        validate_sill_plate_decay_protection(
            resting_on_earth_contact_concrete=True,
            is_preservative_treated=False,
            is_naturally_durable=True,
        ).status
        == ComplianceStatus.PASS
    )

    # Untreated non-durable wood fails
    assert (
        validate_sill_plate_decay_protection(
            resting_on_earth_contact_concrete=True,
            is_preservative_treated=False,
        ).status
        == ComplianceStatus.FAIL
    )

    # UC1 (interior dry) is insufficient for concrete in earth contact
    assert (
        validate_sill_plate_decay_protection(
            resting_on_earth_contact_concrete=True,
            is_preservative_treated=True,
            awpa_use_category=AwpaUseCategory.UC1,
        ).status
        == ComplianceStatus.FAIL
    )

    with pytest.raises(ValueError, match="Unknown AWPA use category"):
        validate_sill_plate_decay_protection(
            resting_on_earth_contact_concrete=True,
            is_preservative_treated=True,
            awpa_use_category="UC9",
        )
