# Isolated Staging Runbook

This runbook must be executed on a newly provisioned staging host. It refuses
to run its preflight on the current production host.

## External prerequisites

1. Provision a separate Ubuntu VM and an `ecomom-staging` Unix user.
2. Point a restricted staging hostname at that VM.
3. Obtain PhonePe sandbox and Google staging OAuth credentials.
4. Install a loopback-only Mailpit/MailHog SMTP sink.
5. Create `/srv/ecomom-staging/{releases,data,uploads,logs}`.
6. Store completed commerce and SEO environments at
   `/etc/ecomom/staging.env` and `/etc/ecomom/seo-staging.env`, mode `0600`.
7. Restrict ingress with IP allowlisting or Nginx basic authentication.
8. Install customer frontend dependencies cleanly with `npm ci`; do not copy
   `node_modules` from production.

Never copy the production environment file. Prefer synthetic fixtures over
customer data; a production snapshot requires a separate reviewed sanitizer.

The production checkout's current `customer-frontend/node_modules` is not an
acceptable staging artifact: its Playwright CLI contains corrupted template
syntax and cannot start. The immutable release excludes `node_modules`; staging
must reconstruct dependencies from `package-lock.json` and record the resulting
`npm ci` output before browser approval.

## Preflight

```bash
./scripts/stability/staging-preflight.sh \
  /etc/ecomom/staging.env \
  /etc/ecomom/seo-staging.env
```

Preflight must reject production database paths, upload paths, SMTP, payment
environment, origin, placeholders, and execution on the production host.
The staging host must provide Python 3.10 and Node 18; mismatched runtime
versions block browser and backend approval.

Create the isolated local PostgreSQL database used only by the SEO API:

```bash
export SEO_DATABASE_PASSWORD=...
export CONFIRM_STAGING_POSTGRES=CREATE_ISOLATED_STAGING_DATABASE
./scripts/stability/setup-staging-postgres.sh
```

After DNS and TLS are ready, install the restricted edge and loopback SMTP
capture:

```bash
export STAGING_HOST=staging.ecomom.in
export STAGING_CERTIFICATE=/absolute/path/to/staging/fullchain.pem
export STAGING_CERTIFICATE_KEY=/absolute/path/to/staging/privkey.pem
export STAGING_BASIC_USER=...
export STAGING_BASIC_PASSWORD=...
export CONFIRM_STAGING_SERVICE_INSTALL=INSTALL_ISOLATED_STAGING_SERVICES
./scripts/stability/install-staging-services.sh
```

The installer starts only the SMTP capture. It deliberately leaves the backend
stopped until immutable control and candidate releases are verified.

## Candidate checks

```bash
python3 -m pytest -q
node --test tests/test_ecomom_compatibility.js
bash scripts/stability/brand-audit.sh
```

Build both releases only from a clean committed tree:

```bash
./scripts/stability/build-release.sh \
  /srv/ecomom-staging/releases CANDIDATE_SHA CONTROL_SHA
./scripts/stability/build-release.sh \
  /srv/ecomom-staging/releases CONTROL_SHA CONTROL_SHA
```

Install dependencies from committed lockfiles after verifying the candidate:

```bash
export CONFIRM_STAGING_DEPENDENCIES=INSTALL_LOCKED_STAGING_DEPENDENCIES
./scripts/stability/prepare-staging-dependencies.sh \
  /srv/ecomom-staging/releases/CANDIDATE_SHA
```

Run browser checks from `customer-frontend`:

```bash
STAGING_BASE_URL=https://staging.ecomom.in \
STAGING_BASIC_USER=... \
STAGING_BASIC_PASSWORD=... \
npx playwright test
```

Write/payment journeys remain disabled until isolated test identities, the
SMTP sink, and PhonePe sandbox are verified.

## Rollback drill

1. Keep old and candidate releases immutable under `/srv/ecomom-staging/releases`.
2. Record the old release SHA in candidate metadata.
3. Verify candidate checksums.
4. Start candidate on its private port and verify health.
5. switch the `current` symlink atomically.
6. validate Nginx before reloading it.
7. run critical read-only browser/API probes.
8. simulate a candidate failure.
9. atomically restore the old `current` target.
10. verify health, browser probes, sessions, and data.
11. record start/end timestamps and require total recovery under five minutes.

No rollback drill passes if it requires database restoration; the candidate
must remain schema-compatible.

## Approval artifacts

Preserve:

- staging preflight output;
- Python, Node, Playwright, and brand-audit reports;
- candidate and rollback checksums;
- failure-injection evidence;
- rollback timestamps;
- PhonePe sandbox reconciliation;
- captured email evidence;
- Google OAuth callback evidence; and
- signed operator approval.

Use `FINAL_APPROVAL_CHECKLIST.md` for the operator review, then run
`create-approval-bundle.sh`. The bundle command refuses missing evidence or
any validation cycle not explicitly marked `PASS`.
