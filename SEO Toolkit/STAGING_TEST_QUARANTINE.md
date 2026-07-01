# SEO Staging Test Quarantine

The staging runtime gate executes `npm run test:staging`. The following legacy
content-generation contract modules remain visible but are not counted as
runtime approval:

| Module | Existing mismatch |
| --- | --- |
| `article-backlog-factory.test.js` | Assumes the generic 10,000-item taxonomy while the Ecomom profile currently yields 7,560 unique candidates. |
| `automated-article-factory.test.js` | Assumes every service path begins with `/services/`; Ecomom uses product-specific paths. |
| `programmatic-seo.test.js` | Assumes the generic 22-page inventory; current generic data yields 20 and Ecomom yields 3. |
| `pseo-governance.test.js` | Applies generic taxonomy depth and local-intent fixtures to Ecomom. |
| `static-site.test.js` | Contains stale unconditional verification-meta and unsliced-homepage expectations. |
| `validate-seo.test.js` | Builds against profile/template state that is not isolated per test. |

These failures predate the staging migration and must not be reported as
passing. They block changes to automated SEO content generation, but they do
not block testing the unchanged SEO API runtime in isolated staging. Production
content-generation timers remain outside the staging canary until these
contracts are repaired and the quarantine is empty.
