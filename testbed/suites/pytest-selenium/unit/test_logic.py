"""Unit layer: the pure business logic, no server, no browser."""

from decimal import Decimal

import pytest

from testbed.app.logic import apply_order, commission, order_cost, validate_order

PRICES = {"ACME": Decimal("123.45"), "PENNY": Decimal("0.03")}


def acct(cash="100000.00", positions=None):
    return {"cash": Decimal(cash), "positions": dict(positions or {"ACME": 50})}


class TestCommission:
    def test_minimum_commission_floor(self):
        assert commission(1, Decimal("10.00")) == Decimal("1.00")

    def test_ten_bps_above_the_floor(self):
        # 100 * 123.45 = 12,345.00 notional -> 12.345 -> half-up -> 12.35
        assert commission(100, Decimal("123.45")) == Decimal("12.35")

    def test_rounds_half_up_at_the_half_cent(self):
        # 50 * 123.50 = 6,175.00 notional -> raw fee 6.175 -> half-up -> 6.18
        assert commission(50, Decimal("123.50")) == Decimal("6.18")

    def test_order_cost_is_notional_plus_commission(self):
        assert order_cost(10, Decimal("123.45")) == Decimal("1235.73")


class TestValidateOrder:
    @pytest.mark.parametrize("qty", [0, -1, -100])
    def test_non_positive_quantities_rejected(self, qty):
        assert "positive" in validate_order("ACME", "buy", qty, acct(), PRICES)

    @pytest.mark.parametrize("qty", ["5", 2.5, None, True])
    def test_non_integer_quantities_rejected(self, qty):
        assert "integer" in validate_order("ACME", "buy", qty, acct(), PRICES)

    def test_unknown_symbol_rejected(self):
        assert "unknown symbol" in validate_order("WOOF", "buy", 1, acct(), PRICES)

    def test_invalid_side_rejected(self):
        assert "side" in validate_order("ACME", "hold", 1, acct(), PRICES)

    def test_max_order_size_boundary(self):
        rich = acct(cash="200000000.00")
        assert validate_order("ACME", "buy", 1_000_000, rich, PRICES) is None
        assert "max order size" in validate_order("ACME", "buy", 1_000_001, rich, PRICES)

    def test_buy_insufficient_funds_boundary(self):
        # cost of 1 ACME = 123.45 notional + 1.00 minimum commission = 124.45
        assert validate_order("ACME", "buy", 1, acct(cash="124.44"), PRICES) == "insufficient funds"
        assert validate_order("ACME", "buy", 1, acct(cash="124.45"), PRICES) is None

    def test_sell_boundary_at_position_size(self):
        assert validate_order("ACME", "sell", 50, acct(), PRICES) is None
        assert validate_order("ACME", "sell", 51, acct(), PRICES) == "insufficient shares"

    def test_sell_of_symbol_not_held_rejected(self):
        assert validate_order("PENNY", "sell", 1, acct(), PRICES) == "insufficient shares"


class TestApplyOrder:
    def test_buy_debits_notional_plus_commission(self):
        account = acct()
        fill = apply_order("ACME", "buy", 10, account, PRICES)
        # 10 * 123.45 = 1,234.50 notional + 1.23 commission
        assert account["cash"] == Decimal("98764.27")
        assert account["positions"]["ACME"] == 60
        assert fill["commission"] == "1.23"
        assert fill["position"] == 60

    def test_sell_credits_notional_minus_commission(self):
        account = acct()
        apply_order("ACME", "sell", 50, account, PRICES)
        # 50 * 123.45 = 6,172.50 proceeds - 6.17 commission
        assert account["cash"] == Decimal("106166.33")
        assert "ACME" not in account["positions"]

    def test_apply_refuses_an_invalid_order(self):
        with pytest.raises(AssertionError):
            apply_order("ACME", "buy", 0, acct(), PRICES)
