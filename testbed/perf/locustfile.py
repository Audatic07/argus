"""Load profile for MiniExchange: a fleet of traders hammering the API.

Run it through the self-contained harness, which starts a server, drives
load, and checks the latency SLA:

    python -m testbed.perf.run_perf

or point plain Locust at an already-running instance:

    locust -f testbed/perf/locustfile.py --host http://127.0.0.1:5000
"""

from locust import HttpUser, between, task


class Trader(HttpUser):
    # A human-ish think time between actions; without it a handful of users
    # would busy-loop and the numbers would not resemble real traffic.
    wait_time = between(0.1, 0.5)

    def on_start(self):
        # Each simulated user signs in once; the session cookie rides along
        # on every subsequent request from this user's client.
        self.client.post("/login", name="POST /login",
                         data={"username": "trader1", "password": "Passw0rd!"})

    @task(3)
    def view_portfolio(self):
        self.client.get("/api/portfolio", name="GET /api/portfolio")

    @task(3)
    def quote(self):
        self.client.get("/api/quote/ACME", name="GET /api/quote")

    @task(1)
    def place_order(self):
        with self.client.post("/api/orders", name="POST /api/orders",
                              json={"symbol": "ACME", "side": "buy", "qty": 1},
                              catch_response=True) as response:
            # A 4xx here is the app correctly rejecting a business-invalid
            # order (e.g. insufficient funds once the cash runs low) -- that
            # is the system working, not a performance failure. Only 5xx
            # counts against the load test.
            if response.status_code < 500:
                response.success()
            else:
                response.failure(f"server error {response.status_code}")
