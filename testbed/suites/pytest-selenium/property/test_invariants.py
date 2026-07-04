"""Property-based layer: invariants that must hold for *any* order sequence.

White-box tests -- they assert on internal accounting identities (cash never
goes negative, net worth is conserved), not just observable outputs.
Hypothesis searches the input space for a counterexample and shrinks it to a
minimal failing case.
"""

from decimal import Decimal

from hypothesis import given, settings
from hypothesis import strategies as st

from testbed.app import logic

PRICES = {"ACME": Decimal("123.45"), "GLOBEX": Decimal("42.10"),
          "INITECH": Decimal("7.77")}
SYMBOLS = sorted(PRICES)


def fresh_account():
    return {"cash": Decimal("100000.00"), "positions": {"ACME": 50, "GLOBEX": 10}}


def net_worth(account):
    equity = sum(PRICES[sym] * qty for sym, qty in account["positions"].items())
    return account["cash"] + equity


orders = st.lists(
    st.tuples(
        st.sampled_from(SYMBOLS),
        st.sampled_from(["buy", "sell"]),
        st.integers(min_value=1, max_value=200),
    ),
    max_size=30,
)


@given(orders)
@settings(max_examples=200)
def test_cash_never_goes_negative(sequence):
    """No accepted order sequence can overdraw the account."""
    account = fresh_account()
    for symbol, side, qty in sequence:
        if logic.validate_order(symbol, side, qty, account, PRICES) is None:
            logic.apply_order(symbol, side, qty, account, PRICES)
        assert account["cash"] >= Decimal("0")


@given(orders)
@settings(max_examples=200)
def test_positions_never_go_negative(sequence):
    """No accepted order sequence can create a short position."""
    account = fresh_account()
    for symbol, side, qty in sequence:
        if logic.validate_order(symbol, side, qty, account, PRICES) is None:
            logic.apply_order(symbol, side, qty, account, PRICES)
        assert all(qty >= 0 for qty in account["positions"].values())


@given(orders)
@settings(max_examples=200)
def test_net_worth_only_decreases_by_commission(sequence):
    """Every fill is zero-sum except for commission: net worth after a fill
    equals net worth before, minus exactly that fill's commission. This is
    the accounting identity that would catch a mispriced or double-counted
    trade -- the kind of bug functional output checks miss."""
    account = fresh_account()
    for symbol, side, qty in sequence:
        if logic.validate_order(symbol, side, qty, account, PRICES) is not None:
            continue
        before = net_worth(account)
        fill = logic.apply_order(symbol, side, qty, account, PRICES)
        after = net_worth(account)
        assert before - after == Decimal(fill["commission"])


@given(
    qty=st.integers(min_value=1, max_value=1_000_000),
    price=st.decimals(min_value="0.01", max_value="10000.00", places=2),
)
@settings(max_examples=200)
def test_commission_is_never_below_the_floor(qty, price):
    assert logic.commission(qty, price) >= logic.MIN_COMMISSION


@given(
    qty=st.integers(min_value=1, max_value=1_000_000),
    price=st.decimals(min_value="0.01", max_value="10000.00", places=2),
)
@settings(max_examples=200)
def test_commission_quantized_to_cents(qty, price):
    """Commission always has at most two decimal places -- no sub-cent dust."""
    fee = logic.commission(qty, price)
    assert fee == fee.quantize(Decimal("0.01"))
