// MiniExchange front-end.
//
// The RENDER_DELAY_MS pause before the DOM is updated is deliberate: it
// simulates a slow ticker re-render, so automation that polls nothing and
// asserts immediately (or sprinkles fixed sleeps) becomes flaky against this
// app. The test framework's explicit expected-condition waits are the fix.
const RENDER_DELAY_MS = 250;

const form = document.getElementById("order-form");
const flash = document.getElementById("flash");
const cashEl = document.getElementById("cash");
const button = document.getElementById("place-order");

function showFlash(kind, text) {
  flash.textContent = text;
  flash.className = "flash " + kind;
}

function render(payload) {
  if (payload.error) {
    showFlash("error", payload.error);
    return;
  }
  cashEl.dataset.raw = payload.cash;
  cashEl.textContent = "$" + payload.cash;
  const qtyCell = document.querySelector(
    `#holdings tr[data-symbol="${payload.symbol}"] .qty`
  );
  if (qtyCell) {
    qtyCell.dataset.raw = String(payload.position);
    qtyCell.textContent = String(payload.position);
  }
  showFlash(
    "success",
    `Filled: ${payload.side.toUpperCase()} ${payload.qty} ${payload.symbol} ` +
      `(commission $${payload.commission})`
  );
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  button.disabled = true;
  flash.className = "flash hidden";
  const rawQty = document.getElementById("qty").value;
  const parsed = Number.parseInt(rawQty, 10);
  const body = {
    symbol: document.getElementById("symbol").value,
    side: document.getElementById("side").value,
    // Non-numeric input is sent as-is so the server, not the client,
    // is the authority on validation.
    qty: Number.isNaN(parsed) ? rawQty : parsed,
  };
  try {
    const response = await fetch("/api/orders", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const payload = await response.json();
    setTimeout(() => {
      render(payload);
      button.disabled = false;
    }, RENDER_DELAY_MS);
  } catch (err) {
    showFlash("error", "network error: " + err);
    button.disabled = false;
  }
});
