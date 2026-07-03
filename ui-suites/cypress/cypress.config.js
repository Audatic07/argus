const { defineConfig } = require("cypress");

// Emit JUnit XML so `flakeguard ingest` can fold these results into the same
// health history as the Selenium and WebdriverIO suites.
module.exports = defineConfig({
  reporter: "junit",
  reporterOptions: {
    mochaFile: "results/cypress-[hash].xml",
    toConsole: false,
  },
  e2e: {
    baseUrl: "http://127.0.0.1:5000",
    supportFile: false,
    fixturesFolder: false,
    specPattern: "cypress/e2e/**/*.cy.js",
    video: false,
  },
});
