# Final Approval Checklist

Final production approval is forbidden until every item below is complete on
the separate staging VM.

## Isolation

- [ ] New VM identity and IP recorded.
- [ ] `staging.ecomom.in` resolves only to the staging VM.
- [ ] Edge access is restricted.
- [ ] `staging-preflight.sh` passes and its output is saved.
- [ ] Production database, uploads, SMTP, OAuth, and PhonePe endpoints are
      unreachable from staging.

## Candidate

- [ ] Candidate and control commits are recorded.
- [ ] Both immutable releases pass checksum verification.
- [ ] Release metadata declares no schema migration.
- [ ] Synthetic seed succeeds once and refuses a second run.
- [ ] No production/customer data exists in staging.

## Integrations

- [ ] PhonePe sandbox success, pending, failure, timeout, cancellation,
      invalid-signature, and duplicate-callback evidence is saved.
- [ ] Google staging OAuth returns only to the staging callback.
- [ ] Mailpit/MailHog captures order email and sends nothing externally.

## Validation

- [ ] Five Python/Node/brand-audit cycles pass.
- [ ] Five SEO staging-runtime cycles pass; quarantined content-generation
      modules are unchanged and disclosed.
- [ ] Five desktop/mobile Playwright cycles pass.
- [ ] No unexpected console errors or 5xx responses occur.
- [ ] No order, payment, session, or cart mismatch occurs.
- [ ] Brand audit has no unapproved legacy-brand finding.

## Rollback

- [ ] Control-to-candidate switch is recorded.
- [ ] Candidate failure is deliberately injected.
- [ ] Automatic/manual rollback restores the control release.
- [ ] Recovery completes in under five minutes.
- [ ] Recovery requires no database restore and loses no state.

## Operator sign-off

Create `operator-signoff.txt` in the evidence directory:

```text
operator=<name>
candidate_commit=<sha>
control_commit=<sha>
staging_host=<hostname>
approved_utc=<ISO-8601 timestamp>
decision=APPROVED_FOR_PRODUCTION_CANARY
```

The sign-off approves only a production canary; it does not authorize a direct
full-traffic deployment.
