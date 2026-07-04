"""MiniExchange: a deliberately small brokerage web app used as the system under test.

The app is hermetic by design: in-memory state, deterministic seed data, and
an opt-in reset hook so every test starts from a known world. It also renders
order results asynchronously with a small delay (see static/app.js), which
makes sleep-based automation flaky on purpose -- the Selenium suite's
explicit waits are how you test it reliably.
"""

import os
from decimal import Decimal
from functools import wraps

from flask import (Flask, jsonify, redirect, render_template, request,
                   session, url_for)

from testbed.app import logic

USERS = {"trader1": "Passw0rd!"}

PRICES = {
    "ACME": Decimal("123.45"),
    "GLOBEX": Decimal("42.10"),
    "INITECH": Decimal("7.77"),
}


def seed_account() -> dict:
    return {"cash": Decimal("100000.00"), "positions": {"ACME": 50, "GLOBEX": 10}}


def create_app(testing_hooks: bool = False) -> Flask:
    app = Flask(__name__)
    app.secret_key = "miniexchange-dev-secret"  # demo target app, not a production system

    accounts: dict = {}

    def account_for(user) -> dict:
        if user not in accounts:
            accounts[user] = seed_account()
        return accounts[user]

    def current_user():
        return session.get("user")

    def api_auth_required(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            if session.get("user") is None:
                return jsonify(error="authentication required"), 401
            return view(*args, **kwargs)
        return wrapper

    # ------------------------------------------------------------- pages ---

    @app.get("/")
    def index():
        return redirect(url_for("portfolio" if current_user() else "login"))

    @app.route("/login", methods=["GET", "POST"])
    def login():
        error = None
        if request.method == "POST":
            username = request.form.get("username", "")
            password = request.form.get("password", "")
            if not username or not password:
                error = "Username and password are required."
            elif USERS.get(username) != password:
                error = "Invalid credentials."
            else:
                session["user"] = username
                return redirect(url_for("portfolio"))
        status = 200 if error is None else 401
        return render_template("login.html", error=error), status

    @app.get("/portfolio")
    def portfolio():
        user = current_user()
        if user is None:
            return redirect(url_for("login"))
        acct = account_for(user)
        rows = [
            {"symbol": sym, "qty": qty, "price": str(PRICES[sym])}
            for sym, qty in sorted(acct["positions"].items())
        ]
        return render_template("portfolio.html", user=user, cash=str(acct["cash"]),
                               rows=rows, symbols=sorted(PRICES))

    @app.post("/logout")
    def logout():
        session.clear()
        return redirect(url_for("login"))

    # ---------------------------------------------------------- JSON API ---

    @app.get("/api/portfolio")
    @api_auth_required
    def api_portfolio():
        acct = account_for(current_user())
        return jsonify(
            user=current_user(),
            cash=str(acct["cash"]),
            positions=dict(sorted(acct["positions"].items())),
        )

    @app.get("/api/quote/<symbol>")
    def api_quote(symbol):
        price = PRICES.get(symbol.upper())
        if price is None:
            return jsonify(error=f"unknown symbol: {symbol}"), 404
        return jsonify(symbol=symbol.upper(), price=str(price))

    @app.post("/api/orders")
    @api_auth_required
    def api_orders():
        payload = request.get_json(silent=True) or {}
        symbol = payload.get("symbol", "")
        side = payload.get("side", "")
        qty = payload.get("qty")
        acct = account_for(current_user())
        error = logic.validate_order(symbol, side, qty, acct, PRICES)
        if error is not None:
            return jsonify(error=error), 400
        fill = logic.apply_order(symbol, side, qty, acct, PRICES)
        return jsonify(status="filled", **fill)

    # ------------- test-only hooks, absent from the normal serving path ---

    if testing_hooks:
        @app.post("/api/testing/reset")
        def testing_reset():
            accounts.clear()
            return jsonify(status="reset")

    return app


def main():
    app = create_app(testing_hooks=os.getenv("MINIEXCHANGE_TEST_HOOKS") == "1")
    app.run(host="127.0.0.1", port=5000, debug=False)


if __name__ == "__main__":
    main()
