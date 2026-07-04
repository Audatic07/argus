"""API layer: HTTP contract of the MiniExchange JSON endpoints."""

from decimal import Decimal


class TestAuth:
    def test_portfolio_requires_auth(self, api):
        assert api.portfolio().status_code == 401

    def test_orders_require_auth(self, api):
        assert api.place_order("ACME", "buy", 1).status_code == 401

    def test_login_rejects_bad_credentials(self, api):
        assert api.login(password="wrong").status_code == 401

    def test_login_then_portfolio(self, trader):
        response = trader.portfolio()
        assert response.status_code == 200
        body = response.json()
        assert body["user"] == "trader1"
        assert body["cash"] == "100000.00"
        assert body["positions"] == {"ACME": 50, "GLOBEX": 10}


class TestQuotes:
    def test_known_symbol(self, api):
        body = api.quote("acme").json()
        assert body == {"symbol": "ACME", "price": "123.45"}

    def test_unknown_symbol_404(self, api):
        assert api.quote("WOOF").status_code == 404


class TestOrders:
    def test_buy_updates_cash_and_position(self, trader):
        response = trader.place_order("ACME", "buy", 10)
        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "filled"
        # 10 * 123.45 = 1234.50 + 1.23 commission
        assert body["cash"] == "98764.27"
        assert body["position"] == 60
        assert trader.portfolio().json()["positions"]["ACME"] == 60

    def test_sell_entire_position_removes_symbol(self, trader):
        trader.place_order("GLOBEX", "sell", 10)
        assert "GLOBEX" not in trader.portfolio().json()["positions"]

    def test_insufficient_funds_rejected(self, trader):
        response = trader.place_order("ACME", "buy", 100000)
        assert response.status_code == 400
        assert response.json()["error"] == "insufficient funds"

    def test_insufficient_shares_rejected(self, trader):
        response = trader.place_order("INITECH", "sell", 1)
        assert response.status_code == 400
        assert response.json()["error"] == "insufficient shares"

    def test_non_integer_qty_rejected(self, trader):
        assert trader.place_order("ACME", "buy", "ten").status_code == 400

    def test_reset_restores_seed_state(self, trader):
        trader.place_order("ACME", "buy", 10)
        trader.reset()
        assert trader.portfolio().json()["cash"] == "100000.00"

    def test_round_trip_costs_only_commission(self, trader):
        """Buy then sell the same qty: net cash change equals the two
        commissions, and the position returns to its seed value."""
        start = Decimal(trader.portfolio().json()["cash"])
        buy = trader.place_order("ACME", "buy", 20).json()
        sell = trader.place_order("ACME", "sell", 20).json()
        end = Decimal(trader.portfolio().json()["cash"])
        assert end == start - Decimal(buy["commission"]) - Decimal(sell["commission"])
        assert trader.portfolio().json()["positions"]["ACME"] == 50
