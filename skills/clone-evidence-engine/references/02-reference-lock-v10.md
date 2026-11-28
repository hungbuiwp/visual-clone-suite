# Reference Lock V10

The reference is immutable during the repair loop.

## Failure mode prevented

A visual system can "pass" by accidentally replacing or updating its baseline.
V10 forbids this.

```text
capture reference
→ review
→ hash every baseline artifact
→ write reference-lock.json
→ repair DEV
→ verify hashes before every final gate
```

Do not run snapshot update commands such as Playwright `--update-snapshots` against the
approved reference during clone repair.

A legitimate source design update requires a new reference-lock version and an explicit
new baseline acquisition phase.
