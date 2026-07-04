// WebdriverIO v9 auto-manages the browser driver, so no separate chromedriver
// install is needed. JUnit output feeds `flakeguard ingest --source wdio`.
exports.config = {
  runner: "local",
  specs: ["./test/specs/**/*.e2e.js"],
  maxInstances: 1,
  capabilities: [
    {
      browserName: "chrome",
      "goog:chromeOptions": {
        args: ["--headless=new", "--disable-gpu", "--window-size=1280,900"],
      },
    },
  ],
  logLevel: "warn",
  baseUrl: "http://127.0.0.1:5000",
  waitforTimeout: 5000,
  connectionRetryTimeout: 90000,
  connectionRetryCount: 3,
  framework: "mocha",
  reporters: [
    "spec",
    ["junit", { outputDir: "./results", outputFileFormat: (opts) => `wdio-${opts.cid}.xml` }],
  ],
  mochaOpts: {
    ui: "bdd",
    timeout: 60000,
  },
};
