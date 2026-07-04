/// <reference types="cypress" />

// The same critical journeys the Selenium suite covers, expressed in Cypress.
// Cypress retries each assertion until it passes or times out, so the app's
// deliberately delayed re-render (RENDER_DELAY_MS) needs no explicit waits --
// the contrast with Selenium's WebDriverWait is the point of keeping both.

const login = () => {
  cy.visit("/login");
  cy.get("#username").type("trader1");
  cy.get("#password").type("Passw0rd!");
  cy.get("#submit").click();
  cy.url().should("include", "/portfolio");
};

describe("MiniExchange trading (Cypress)", () => {
  beforeEach(() => {
    // Test-only hook: reset the account world so tests are order-independent.
    cy.request("POST", "/api/testing/reset");
  });

  it("valid credentials reach the portfolio", () => {
    login();
    cy.get("#user").should("have.text", "trader1");
    cy.get("#cash").should("have.attr", "data-raw", "100000.00");
  });

  it("invalid credentials show an error", () => {
    cy.visit("/login");
    cy.get("#username").type("trader1");
    cy.get("#password").type("nope");
    cy.get("#submit").click();
    cy.get("#login-error").should("contain", "Invalid credentials");
  });

  it("a buy updates cash and holdings", () => {
    login();
    cy.get("#symbol").select("ACME");
    cy.get("#side").select("buy");
    cy.get("#qty").type("10");
    cy.get("#place-order").click();
    cy.get("#flash").should("contain", "Filled");
    // 100000.00 - (10 * 123.45) - 1.23 commission
    cy.get("#cash").should("have.attr", "data-raw", "98764.27");
    cy.get('#holdings tr[data-symbol="ACME"] .qty').should("have.attr", "data-raw", "60");
  });

  it("overselling is rejected by the server", () => {
    login();
    cy.get("#symbol").select("GLOBEX");
    cy.get("#side").select("sell");
    cy.get("#qty").type("999");
    cy.get("#place-order").click();
    cy.get("#flash").should("contain", "insufficient shares");
  });
});
