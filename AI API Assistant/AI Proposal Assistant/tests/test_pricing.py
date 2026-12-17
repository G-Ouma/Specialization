from decimal import Decimal

import pytest

from backend.pricing import calculate_project_price, load_pricing_profile


def test_default_profile_loads_required_fields():
    profile = load_pricing_profile()
    for field in (
        "currency",
        "daily_rate",
        "minimum_project_fee",
        "working_hours_per_day",
        "payment_terms",
        "delivery_buffer_multiplier",
    ):
        assert profile[field] is not None


def test_overrides_replace_profile_values():
    profile = load_pricing_profile({"currency": "USD", "daily_rate": 100})
    assert profile["currency"] == "USD"
    assert profile["daily_rate"] == 100


def test_missing_setting_raises():
    with pytest.raises(ValueError, match="daily_rate"):
        load_pricing_profile({"daily_rate": None})


def test_price_is_days_times_daily_rate():
    result = calculate_project_price(
        5, overrides={"daily_rate": 3500, "minimum_project_fee": 10000}
    )
    assert result["final_price"] == Decimal("17500")
    assert result["daily_rate"] == Decimal("3500")


def test_minimum_fee_applies_to_small_projects():
    result = calculate_project_price(
        1, overrides={"daily_rate": 3000, "minimum_project_fee": 7500}
    )
    assert result["final_price"] == Decimal("7500")


def test_fractional_days_are_priced_exactly():
    result = calculate_project_price(
        2.5, overrides={"daily_rate": 4000, "minimum_project_fee": 0}
    )
    assert result["final_price"] == Decimal("10000.0")


def test_delivery_days_round_up_after_buffer():
    result = calculate_project_price(
        5, overrides={"delivery_buffer_multiplier": 1.5}
    )
    assert result["estimated_days"] == 5
    assert result["delivery_days"] == 8


@pytest.mark.parametrize("days", [0, -1])
def test_non_positive_days_rejected(days):
    with pytest.raises(ValueError, match="positive"):
        calculate_project_price(days)


def test_buffer_below_one_rejected():
    with pytest.raises(ValueError, match="at least 1"):
        calculate_project_price(5, overrides={"delivery_buffer_multiplier": 0.9})
