// The same MiniExchange journeys as the Selenium and Cypress suites, in
// WebdriverIO. expect-webdriverio auto-waits and retries, which absorbs the
// app's delayed re-render without explicit sleeps.

const BASE = "http://127.0.0.1:5000";

// The spec runs in Node, so reset the server state over HTTP between tests.
const reset = () => fetch(`${BASE}/api/testing/reset`, { method: "POST" });

async function login() {
  await browser.url("/login");
  await $("#username").setValue("trader1");
  await $("#password").setValue("Passw0rd!");
  await $("#submit").click();
  await browser.waitUntil(async () => (await browser.getUrl()).includes("/portfolio"), {
    timeoutMsg: "did not land on /portfolio after sign-in",
  });
}

describe("MiniExchange trading (WebdriverIO)", () => {
  beforeEach(async () => {
    await reset();
  });

  it("valid credentials reach the portfolio", async () => {
    await login();
    await expect($("#user")).toHaveText("trader1");
    await expect($("#cash")).toHaveAttribute("data-raw", "100000.00");
  });

  it("invalid credentials show an error", async () => {
    await browser.url("/login");
    await $("#username").setValue("trader1");
    await $("#password").setValue("nope");
    await $("#submit").click();
    await expect($("#login-error")).toHaveText(expect.stringContaining("Invalid credentials"));
  });

  it("a buy updates cash and holdings", async () => {
    await login();
    await $("#symbol").selectByAttribute("value", "ACME");
    await $("#side").selectByAttribute("value", "buy");
    await $("#qty").setValue("10");
    await $("#place-order").click();
    await expect($("#flash")).toHaveText(expect.stringContaining("Filled"));
    // 100000.00 - (10 * 123.45) - 1.23 commission
    await expect($("#cash")).toHaveAttribute("data-raw", "98764.27");
    await expect($('#holdings tr[data-symbol="ACME"] .qty')).toHaveAttribute("data-raw", "60");
  });

  it("overselling is rejected by the server", async () => {
    await login();
    await $("#symbol").selectByAttribute("value", "GLOBEX");
    await $("#side").selectByAttribute("value", "sell");
    await $("#qty").setValue("999");
    await $("#place-order").click();
    await expect($("#flash")).toHaveText(expect.stringContaining("insufficient shares"));
  });
});
