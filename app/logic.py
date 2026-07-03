"""Pure business logic for the MiniExchange target app.

Everything here is deliberately side-effect free: plain data in, plain data
out. That is what makes the unit and property-based test layers possible
without a server or a browser.

Money is Decimal end to end; float never touches a balance.
"""

from decimal import Decimal, ROUND_HALF_UP

CENT = Decimal("0.01")
COMMISSION_RATE = Decimal("0.001")  # 10 basis points of notional
MIN_COMMISSION = Decimal("1.00")
MAX_ORDER_QTY = 1_000_000
VALID_SIDES = ("buy", "sell")


def commission(qty: int, price: Decimal) -> Decimal:
    """Commission: 10 bps of notional, floored at $1.00, rounded half-up to the cent."""
    notional = price * qty
    fee = (notional * COMMISSION_RATE).quantize(CENT, rounding=ROUND_HALF_UP)
    return max(fee, MIN_COMMISSION)


def order_cost(qty: int, price: Decimal) -> Decimal:
    """Total cash a buy moves: notional plus commission, exact to the cent."""
    return price * qty + commission(qty, price)


def validate_order(symbol: str, side: str, qty, account: dict, prices: dict) -> str | None:
    """Return a human-readable rejection reason, or None if the order is acceptable."""
    if symbol not in prices:
        return f"unknown symbol: {symbol!r}"
    if side not in VALID_SIDES:
        return f"side must be one of {VALID_SIDES}"
    if isinstance(qty, bool) or not isinstance(qty, int):
        return "quantity must be an integer"
    if qty <= 0:
        return "quantity must be positive"
    if qty > MAX_ORDER_QTY:
        return f"quantity exceeds max order size of {MAX_ORDER_QTY}"
    if side == "buy":
        if order_cost(qty, prices[symbol]) > account["cash"]:
            return "insufficient funds"
    else:
        held = account["positions"].get(symbol, 0)
        if qty > held:
            return "insufficient shares"
    return None


def apply_order(symbol: str, side: str, qty: int, account: dict, prices: dict) -> dict:
    """Execute an order against the account, mutating it in place.

    Callers must validate first; this re-checks and refuses rather than
    corrupt an account with a bad fill.
    """
    error = validate_order(symbol, side, qty, account, prices)
    assert error is None, f"apply_order called with invalid order: {error}"
    price = prices[symbol]
    fee = commission(qty, price)
    notional = price * qty
    if side == "buy":
        account["cash"] -= notional + fee
        account["positions"][symbol] = account["positions"].get(symbol, 0) + qty
    else:
        account["cash"] += notional - fee
        account["positions"][symbol] = account["positions"].get(symbol, 0) - qty
        if account["positions"][symbol] == 0:
            del account["positions"][symbol]
    return {
        "symbol": symbol,
        "side": side,
        "qty": qty,
        "price": str(price),
        "commission": str(fee),
        "cash": str(account["cash"]),
        "position": account["positions"].get(symbol, 0),
    }
